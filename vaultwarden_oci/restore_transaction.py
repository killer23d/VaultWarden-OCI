"""Durable ordinary-restore promotion journal (under the appliance mutation lock).

Unlike update rollback, ordinary restore has no release-selection transaction.
Keep the original namespace until all targets are durable, then publish a
commit decision before discarding originals. An unresolved journal inhibits
activation; explicit reconciliation never starts containers.
"""
from __future__ import annotations

import json
import os
import re
import stat
import uuid
from pathlib import Path
from typing import Sequence

from . import durability

NAME = "restore-transaction.json"
PATH = Path("/var/lib/vaultwarden-oci/state") / NAME


class RestoreTransactionError(RuntimeError):
    pass


def pending(path: Path = PATH) -> bool:
    """Absence alone is admission. Malformed/unreadable state fails closed."""
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return True


def status_snapshot(path: Path = PATH) -> dict[str, str] | None:
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        return {"state": "unknown", "detail": "ordinary restore transaction absence cannot be verified"}
    return {"state": "active", "detail": "ordinary restore transaction unresolved; run sudo vwctl recovery reconcile --confirm RECONCILE"}


def require_clear(path: Path = PATH) -> None:
    if pending(path):
        raise RestoreTransactionError(
            "ordinary restore transaction unresolved; keep services stopped and run "
            "sudo vwctl recovery reconcile --confirm RECONCILE"
        )


def _identity(path: Path) -> list[int] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise RestoreTransactionError("unsafe restore transaction object type")
    # Device/inode/type bind namespace renames without inspecting secrets.
    # A changed device identity (including after a remount) holds for review.
    return [info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode)]


def _valid_identity(value: object) -> bool:
    return isinstance(value, list) and len(value) == 3 and all(
        type(item) is int and item >= 0 for item in value
    ) and value[2] in (stat.S_IFREG, stat.S_IFDIR)


def _write(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    durability.fsync_directory(path.parent.parent)
    durability.atomic_write(path, (json.dumps(record, sort_keys=True) + "\n").encode(), 0o600)


def _load(path: Path, targets: Sequence[Path]) -> dict:
    # Journal is root-only production state. Never follow a symlink or accept
    # arbitrary target/rollback paths from persisted metadata.
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_size > 32768):
            raise RestoreTransactionError("unsafe restore transaction journal")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(handle.fileno())
            if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                raise RestoreTransactionError("restore transaction journal changed")
            raw = handle.read(32769)
        if len(raw) > 32768:
            raise RestoreTransactionError("oversized restore transaction journal")
        record = json.loads(raw)
        if (type(record["schema"]) is not int or record["schema"] != 1
                or record["phase"] not in ("promoting", "committed", "rolled_back")
                or re.fullmatch(r"[0-9a-f]{32}", record["id"]) is None):
            raise ValueError
        entries = record["entries"]
        allowed = [str(target) for target in targets]
        names = [entry["target"] for entry in entries]
        # The operational key is optional; all other targets are mandatory.
        if names not in (allowed, allowed[:-1]) or len(names) < 1:
            raise ValueError
        paths = set(names)
        for entry in entries:
            target = Path(entry["target"])
            candidate = Path(entry["candidate"])
            previous = Path(entry["previous"])
            if (candidate.parent != target.parent or previous != target.parent /
                    f".{target.name}.rollback-{record['id']}"
                    or not (re.fullmatch(re.escape(f".{target.name}.restore-") + r"[0-9a-f]{8}", candidate.name)
                            or re.fullmatch(re.escape(f".{target.stem}.restore-") + r"[0-9a-f]{8}" + re.escape(target.suffix), candidate.name))
                    or candidate == previous or str(candidate) in paths
                    or str(previous) in paths
                    or not _valid_identity(entry["new"])
                    or (entry["old"] is not None and not _valid_identity(entry["old"]))
                    or entry["old"] == entry["new"]):
                raise ValueError
            paths.update((str(candidate), str(previous)))
        return record
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        raise RestoreTransactionError(
            "restore transaction journal cannot be verified; preserve it and all staged/rollback objects"
        ) from exc


def _paths(entry: dict) -> tuple[Path, Path, Path]:
    return tuple(Path(entry[key]) for key in ("candidate", "target", "previous"))


def _observe(entry: dict, phase: str) -> tuple:
    candidate, target, previous = _paths(entry)
    c, t, p = map(_identity, (candidate, target, previous))
    new, old = entry["new"], entry["old"]
    if phase == "promoting":
        # Normal pre-promotion, original renamed aside, or new published;
        # these are also the only legal intermediate rollback states.
        allowed = [(new, old, None), (new, None, old), (None, new, old)]
    elif phase == "rolled_back":
        allowed = [(new, old, None), (None, old, None)]
    else:
        allowed = [(None, new, old), (None, new, None)]
    if (c, t, p) not in allowed:
        raise RestoreTransactionError(
            "restore namespace is ambiguous; keep journal and originals for administrator review"
        )
    return c, t, p


def reconcile_locked(path: Path, targets: Sequence[Path]) -> str:
    """Idempotently return to original state or finish a durable commit."""
    if not pending(path):
        return "absent"
    record = _load(path, targets)
    phase = record["phase"]
    entries = record["entries"]
    # A previous atomic rename may have been visible before its directory
    # fsync failed. Re-establish durability before discarding either version.
    durability.fsync_file_and_parent(path)
    # Prove the complete namespace before changing any of it.
    for entry in entries:
        _observe(entry, phase)
    if phase == "promoting":
        for entry in reversed(entries):
            candidate, target, previous = _paths(entry)
            _, t, p = _observe(entry, phase)
            if t == entry["new"]:
                durability.replace(target, candidate)
            if p is not None:
                durability.replace(previous, target)
            if _identity(target) != entry["old"]:
                raise RestoreTransactionError("original restore target not established")
        durability.fsync_directories(Path(e["target"]).parent for e in entries)
        record["phase"] = phase = "rolled_back"
        _write(path, record)
    for entry in entries:
        _observe(entry, phase)
        candidate, _, previous = _paths(entry)
        # Never delete originals until the committed decision is durable.
        disposable = previous if phase == "committed" else candidate
        durability.remove(disposable, missing_ok=True)
    durability.fsync_directories(Path(e["target"]).parent for e in entries)
    durability.unlink(path)
    return phase


def promote_locked(staged: Sequence[tuple[Path, Path]], path: Path, targets: Sequence[Path]) -> None:
    require_clear(path)
    token = uuid.uuid4().hex
    entries = []
    for candidate, target in staged:
        previous = target.parent / f".{target.name}.rollback-{token}"
        if _identity(previous) is not None:
            raise RestoreTransactionError("restore rollback name already exists")
        new, old = _identity(candidate), _identity(target)
        if new is None:
            raise RestoreTransactionError("staged restore target missing")
        durability.fsync_tree(candidate)
        if old is not None:
            durability.fsync_tree(target)
        entries.append(dict(candidate=str(candidate), target=str(target), previous=str(previous),
                            new=new, old=old))
    for _, target in staged:
        durability.fsync_directories((target.parent, target.parent.parent))
    record = dict(schema=1, phase="promoting", id=token, entries=entries)
    try:
        _write(path, record)
        # Validate our own plan before mutation as well as during reconciliation.
        _load(path, targets)
        for entry in entries:
            _observe(entry, "promoting")
            candidate, target, previous = _paths(entry)
            if entry["old"] is not None:
                durability.replace(target, previous)
            durability.replace(candidate, target)
        for entry in entries:
            if _identity(Path(entry["target"])) != entry["new"]:
                raise RestoreTransactionError("restored target not established")
        durability.fsync_directories(Path(e["target"]).parent for e in entries)
        record["phase"] = "committed"
        _write(path, record)
        if reconcile_locked(path, targets) != "committed":
            raise RestoreTransactionError("restore commit not established")
    except (Exception, KeyboardInterrupt) as exc:
        # A write/rename may have succeeded before raising on its fsync. Use
        # only the durable journal and actual namespace, never in-memory phase.
        try:
            outcome = reconcile_locked(path, targets)
        except (Exception, KeyboardInterrupt) as rollback_exc:
            raise RestoreTransactionError(
                "restore interrupted; reconciliation incomplete; activation remains inhibited"
            ) from rollback_exc
        raise RestoreTransactionError(
            f"restore interrupted or failed; reconciliation outcome: {outcome}; services remain stopped"
        ) from exc
