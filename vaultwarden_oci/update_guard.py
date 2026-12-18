"""Fail-closed guard for an update that may have changed persistent state."""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Mapping

from . import durability

RECOVERY_REQUIRED_STATE = Path("/var/lib/vaultwarden-oci/state/update-recovery-required.json")
_MAX_GUARD_BYTES = 16 * 1024


class UpdateGuardError(RuntimeError):
    pass


def recovery_binding(state: Mapping[str, object]) -> dict[str, str]:
    """Validate the complete recorded transaction before offering recovery."""
    from . import install

    if (
        type(state.get("schema_version")) is not int
        or state["schema_version"] != 1
        or state.get("recovery_required") is not True
    ):
        raise UpdateGuardError("update recovery guard has invalid content")
    names = ("candidate_release", "previous_release", "recovery_artifact", "recovery_sha256")
    if any(not isinstance(state.get(name), str) or not state[name] for name in names):
        raise UpdateGuardError("update recovery guard has incomplete transaction metadata")
    binding = {name: str(state[name]) for name in names}
    try:
        install.validate_release_name(binding["candidate_release"])
        install.validate_release_name(binding["previous_release"])
    except install.InstallError as exc:
        raise UpdateGuardError("update recovery guard has an invalid release identity") from exc
    if binding["candidate_release"] == binding["previous_release"]:
        raise UpdateGuardError("update recovery guard must identify two distinct releases")
    artifact = binding["recovery_artifact"]
    path = Path(artifact)
    if (
        not path.is_absolute()
        or ".." in path.parts
        or path.suffix != ".vwrec"
        or any(ord(char) < 32 or ord(char) == 127 for char in artifact)
    ):
        raise UpdateGuardError("update recovery guard has an invalid recovery artifact path")
    if re.fullmatch(r"[0-9a-f]{64}", binding["recovery_sha256"]) is None:
        raise UpdateGuardError("update recovery guard has an invalid recovery SHA-256")
    return binding


def engage(
    *,
    candidate_release: str,
    previous_release: str,
    recovery_artifact: str | None = None,
    recovery_sha256: str | None = None,
    path: Path = RECOVERY_REQUIRED_STATE,
) -> None:
    """Atomically and durably block normal start/restart paths.

    File fsync alone is insufficient for a newly replaced directory entry.  The
    shared durability boundary fsyncs the recovery artifact first, the temporary
    guard file before publication, and the containing guard directory after
    ``replace`` returns.  Later /etc or /opt mutations therefore cannot be
    reached until both the rollback artifact and guard are durable on their
    respective filesystems.

    A SIGINT during this safety-critical publication is normalized to
    ``UpdateGuardError`` so callers already performing fail-closed cleanup can
    still quarantine or re-engage the guard instead of letting ``KeyboardInterrupt``
    escape after an ambiguous VFS publication.
    """
    payload: dict[str, object] = {
        "schema_version": 1,
        "recovery_required": True,
        "candidate_release": candidate_release,
        "previous_release": previous_release,
    }
    tmp: Path | None = None
    try:
        if recovery_artifact is not None:
            artifact = Path(recovery_artifact)
            durability.fsync_file_and_parent(artifact)
            payload["recovery_artifact"] = recovery_artifact
        if recovery_sha256 is not None:
            payload["recovery_sha256"] = recovery_sha256
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
        fd = os.open(
            tmp,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fchmod(handle.fileno(), 0o600)
            os.fsync(handle.fileno())
        durability.replace(tmp, path)
    except KeyboardInterrupt as exc:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise UpdateGuardError(
            "update recovery guard publication was interrupted; fail-closed cleanup is required"
        ) from exc
    except Exception:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise


def _expected_owner(path: Path) -> int:
    return 0 if path == RECOVERY_REQUIRED_STATE else os.geteuid()


def load(path: Path = RECOVERY_REQUIRED_STATE) -> dict[str, object] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except PermissionError:
        # A non-root caller unable to inspect the root-owned guard must fail
        # closed rather than accidentally permit a start/restart operation.
        if os.geteuid() != 0 and path == RECOVERY_REQUIRED_STATE:
            return {
                "schema_version": 1,
                "recovery_required": True,
                "detail": "root-owned recovery guard is not readable by this caller",
            }
        raise
    except OSError as exc:
        raise UpdateGuardError(f"cannot inspect update recovery guard: {exc}") from exc
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != _expected_owner(path)
        or info.st_mode & 0o022
        or info.st_size > _MAX_GUARD_BYTES
    ):
        raise UpdateGuardError(f"unsafe update recovery guard path: {path}")
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(handle.fileno())
            if (
                (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino)
                or not stat.S_ISREG(opened.st_mode)
                or opened.st_uid != _expected_owner(path)
                or opened.st_mode & 0o022
            ):
                raise UpdateGuardError("update recovery guard changed while being inspected")
            raw = handle.read(_MAX_GUARD_BYTES + 1)
        if len(raw) > _MAX_GUARD_BYTES:
            raise UpdateGuardError("update recovery guard is unexpectedly large")
        value = json.loads(raw.decode("utf-8"))
    except PermissionError:
        if os.geteuid() != 0 and path == RECOVERY_REQUIRED_STATE:
            return {
                "schema_version": 1,
                "recovery_required": True,
                "detail": "root-owned recovery guard is not readable by this caller",
            }
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise UpdateGuardError(f"cannot load update recovery guard: {exc}") from exc
    if (
        not isinstance(value, dict)
        or type(value.get("schema_version")) is not int
        or value["schema_version"] != 1
        or value.get("recovery_required") is not True
    ):
        raise UpdateGuardError("update recovery guard has invalid content")
    return value


def status_snapshot(path: Path = RECOVERY_REQUIRED_STATE) -> dict[str, str]:
    """Report guard evidence without clearing it or exposing recovery material."""
    from . import restore_transaction
    ordinary = restore_transaction.status_snapshot(path.parent / restore_transaction.NAME)
    if ordinary is not None:
        return ordinary
    try:
        value = load(path)
    except (UpdateGuardError, OSError):
        return {"state": "unknown", "detail": "update recovery guard is invalid or unreadable"}
    if value is None:
        return {"state": "absent", "detail": "no update recovery guard recorded"}
    if value.get("detail") == "root-owned recovery guard is not readable by this caller":
        return {"state": "unknown", "detail": "update recovery guard cannot be inspected by this caller"}
    return {"state": "active", "detail": "coherent update recovery is required"}


def active(path: Path = RECOVERY_REQUIRED_STATE) -> bool:
    return load(path) is not None


def clear(path: Path = RECOVERY_REQUIRED_STATE) -> None:
    """Clear only the exact regular expected-owner guard after coherent recovery succeeds."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    except OSError as exc:
        raise UpdateGuardError(f"cannot inspect update recovery guard: {exc}") from exc
    if path.is_symlink() or not path.is_file() or info.st_uid != _expected_owner(path):
        raise UpdateGuardError(f"unsafe update recovery guard path: {path}")
    try:
        durability.unlink(path)
    except OSError as exc:
        raise UpdateGuardError(f"cannot durably clear update recovery guard {path}: {exc}") from exc
