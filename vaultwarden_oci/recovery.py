"""Encrypted application recovery and rclone publication owner."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tarfile
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable, Mapping, Sequence

from . import durability, restore_transaction, runtime, runtime_health, secrets, storage, update_guard
from .cli import CommandResult, DoctorCheck, mutation_lock, run_command

FORMAT_VERSION = 2
ETC = Path("/etc/vaultwarden-oci")
STATE_ROOT = Path("/var/lib/vaultwarden-oci")
BACKUP_DIR = STATE_ROOT / "backups"
RECOVERY_STATE = STATE_ROOT / "state/recovery.json"
CONFIG = ETC / "config.toml"
ENCRYPTED_SECRETS = ETC / "secrets.sops.yaml"
OPERATIONAL_AGE_KEY = ETC / "age-key.txt"
_ALLOWED_TOP_LEVEL = {"manifest.json", "payload"}
DB_NAME = "db.sqlite3"
_DB_SIDECARS = {"db.sqlite3-wal", "db.sqlite3-shm"}
_FREE_SPACE_MARGIN = 16 * 1024 * 1024


class RecoveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class RecoveryPaths:
    backups: Path = BACKUP_DIR
    state_file: Path = RECOVERY_STATE
    config: Path = CONFIG
    encrypted_secrets: Path = ENCRYPTED_SECRETS
    operational_age_key: Path = OPERATIONAL_AGE_KEY
    data: Path = STATE_ROOT / "data"
    caddy_data: Path = STATE_ROOT / "caddy/data"
    caddy_config: Path = STATE_ROOT / "caddy/config"
    lock: Path = runtime.LOCK


def _restore_journal(paths: RecoveryPaths) -> Path:
    return paths.state_file.parent / restore_transaction.NAME


def _restore_targets(paths: RecoveryPaths) -> tuple[Path, ...]:
    return (paths.config, paths.encrypted_secrets, paths.data, paths.caddy_data,
            paths.caddy_config, paths.operational_age_key)


def _verify_production_storage(paths: RecoveryPaths) -> storage.StorageIdentity | None:
    if paths == RecoveryPaths():
        try:
            return storage.verify()
        except (storage.StorageError, OSError) as exc:
            raise RecoveryError("dedicated persistent storage cannot be verified") from exc
    return None


def _retention_storage_identity(paths: RecoveryPaths) -> tuple[storage.StorageIdentity, int, int, int] | None:
    """Bind state and backup locations to the verified mounted volume."""
    identity = _verify_production_storage(paths)
    if identity is None:  # Explicit isolated fixture paths only.
        return None
    state_dir = paths.state_file.parent
    _ensure_directory(state_dir, "recovery state directory")
    _ensure_directory(paths.backups, "recovery backup directory")
    try:
        volume = state_dir.parent.stat()
        state = state_dir.lstat()
        backups = paths.backups.lstat()
        if (state.st_dev != volume.st_dev or backups.st_dev != volume.st_dev
                or state_dir.is_mount() or paths.backups.is_mount()):
            raise RecoveryError("recovery state or backup directory is on a different mount")
    except OSError as exc:
        raise RecoveryError("recovery directories cannot be verified") from exc
    return identity, volume.st_dev, state.st_ino, backups.st_ino


def _retention_gate(paths: RecoveryPaths) -> Callable[[], None]:
    """Create and use only inside the common mutation lock."""
    expected = _retention_storage_identity(paths)

    def check() -> None:
        if _retention_storage_identity(paths) != expected:
            raise RecoveryError("dedicated recovery storage identity changed; further retention withheld")

    return check


def _require_restore_clear(paths: RecoveryPaths) -> None:
    try:
        restore_transaction.require_clear(_restore_journal(paths))
    except restore_transaction.RestoreTransactionError as exc:
        raise RecoveryError(str(exc)) from exc


def _guard_protected_name(paths: RecoveryPaths) -> str | None:
    """Called under the SAME mutation lock as guard engagement and deletion."""
    _require_restore_clear(paths)
    try:
        guard = update_guard.load(paths.state_file.parent / update_guard.RECOVERY_REQUIRED_STATE.name)
        if guard is None:
            return None
        binding = update_guard.recovery_binding(guard)
        artifact = Path(binding["recovery_artifact"])
        # Update-generated points must reside in the canonical flat inventory.
        # Refuse all pruning on a malformed, missing or altered binding.
        if artifact.parent != paths.backups or _recovery_name_time(artifact.name) is None:
            raise RecoveryError("guard-bound recovery point is outside the canonical backup inventory")
        _ensure_directory(paths.backups, "guard-bound recovery directory")
        _ensure_regular(artifact, "guard-bound recovery point", nonempty=True)
        if _sha256(artifact) != binding["recovery_sha256"]:
            raise RecoveryError("guard-bound recovery point digest mismatch")
        return artifact.name
    except (update_guard.UpdateGuardError, OSError, RecoveryError) as exc:
        raise RecoveryError("retention withheld: active recovery binding cannot be verified; "
                            "no recovery points were pruned") from exc


@dataclass(frozen=True)
class VerifiedRecovery:
    artifact: Path
    sha256: str
    size: int
    created_at: str


@dataclass(frozen=True)
class PruneDecision:
    keep: tuple[str, ...]
    delete: tuple[str, ...]


Runner = Callable[..., CommandResult]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_error(label: str, result: CommandResult) -> RecoveryError:
    detail = result.kind if result.returncode is None else f"exit {result.returncode}"
    return RecoveryError(f"{label} failed ({detail})")


def _ensure_regular(path: Path, label: str, *, nonempty: bool = False) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise RecoveryError(f"cannot inspect {label} {path}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise RecoveryError(f"{label} must be a regular file: {path}")
    if nonempty and info.st_size == 0:
        raise RecoveryError(f"{label} must be non-empty: {path}")


def _ensure_directory(path: Path, label: str) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise RecoveryError(f"cannot inspect {label} {path}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise RecoveryError(f"{label} must be a directory: {path}")


def _copy_tree(source: Path, destination: Path, *, skip_names: set[str] | None = None) -> None:
    skip_names = skip_names or set()
    destination.mkdir(parents=True, exist_ok=True)
    for entry in source.iterdir():
        if entry.name in skip_names:
            continue
        target = destination / entry.name
        info = entry.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise RecoveryError(f"recovery source contains unsupported symlink: {entry}")
        if stat.S_ISDIR(info.st_mode):
            _copy_tree(entry, target)
        elif stat.S_ISREG(info.st_mode):
            shutil.copy2(entry, target)
        else:
            raise RecoveryError(f"recovery source contains unsupported file type: {entry}")


def _sqlite_snapshot(source: Path, destination: Path) -> None:
    _ensure_regular(source, "Vaultwarden SQLite database", nonempty=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        source_db = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
        target_db = sqlite3.connect(destination)
        try:
            source_db.backup(target_db)
            row = target_db.execute("PRAGMA integrity_check").fetchone()
            if row != ("ok",):
                raise RecoveryError("SQLite snapshot integrity_check failed")
            target_db.commit()
        finally:
            target_db.close()
            source_db.close()
    except (sqlite3.Error, OSError) as exc:
        destination.unlink(missing_ok=True)
        raise RecoveryError(f"cannot create consistent SQLite snapshot: {exc}") from exc


def _manifest_files(payload: Path) -> list[dict[str, object]]:
    files: list[dict[str, object]] = []
    for path in sorted(payload.rglob("*")):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise RecoveryError(f"recovery payload contains unsupported symlink: {path}")
        if stat.S_ISREG(info.st_mode):
            files.append(
                {
                    "path": path.relative_to(payload.parent).as_posix(),
                    "sha256": _sha256(path),
                    "size": info.st_size,
                }
            )
    return files


def _write_manifest(staging: Path, *, created_at: str) -> dict[str, object]:
    manifest: dict[str, object] = {
        "format": "vaultwarden-oci-recovery",
        "format_version": FORMAT_VERSION,
        "created_at": created_at,
        "files": _manifest_files(staging / "payload"),
    }
    path = staging / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return manifest


def _validate_manifest(staging: Path) -> dict[str, object]:
    manifest_path = staging / "manifest.json"
    _ensure_regular(manifest_path, "recovery manifest", nonempty=True)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RecoveryError(f"invalid recovery manifest: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != "vaultwarden-oci-recovery":
        raise RecoveryError("unsupported recovery manifest")
    if manifest.get("format_version") != FORMAT_VERSION:
        raise RecoveryError("restore supports .vwrec format version 2 only")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise RecoveryError("recovery manifest has no files")
    seen: set[str] = set()
    for item in files:
        if not isinstance(item, dict):
            raise RecoveryError("invalid recovery manifest file entry")
        name, digest, size = item.get("path"), item.get("sha256"), item.get("size")
        if (
            not isinstance(name, str)
            or not isinstance(digest, str)
            or len(digest) != 64
            or not isinstance(size, int)
            or isinstance(size, bool)
            or size < 0
        ):
            raise RecoveryError("invalid recovery manifest file entry")
        pure = PurePosixPath(name)
        if pure.is_absolute() or ".." in pure.parts or not pure.parts or pure.parts[0] != "payload":
            raise RecoveryError("recovery manifest contains an unsafe path")
        if name in seen:
            raise RecoveryError("recovery manifest contains duplicate paths")
        seen.add(name)
        path = staging / Path(*pure.parts)
        _ensure_regular(path, "recovery payload file")
        if path.stat().st_size != size or _sha256(path) != digest:
            raise RecoveryError(f"recovery checksum mismatch: {name}")
    actual = {
        path.relative_to(staging).as_posix()
        for path in (staging / "payload").rglob("*")
        if path.is_file()
    }
    if actual != seen:
        raise RecoveryError("recovery payload and manifest file set differ")
    required = {
        "payload/etc/config.toml",
        "payload/etc/secrets.sops.yaml",
        "payload/data/db.sqlite3",
    }
    if not required <= seen:
        raise RecoveryError("recovery manifest is incomplete")
    if any(name.endswith("/age-key.txt") for name in seen):
        raise RecoveryError("operational Age private key must not appear in recovery artifacts")
    return manifest


def _inspect_absent(result: CommandResult) -> bool:
    if result.ok:
        return False
    message = (result.stderr or result.stdout).lower()
    return "no such object" in message or "no such container" in message


def _resume_paused_services(paused: Sequence[str], runner: Runner) -> None:
    failures = [
        container
        for container in reversed(paused)
        if not runner(["docker", "unpause", container]).ok
    ]
    if failures:
        raise RecoveryError("failed to resume quiesced recovery service(s): " + ", ".join(failures))


def _pause_live_services(runner: Runner) -> tuple[tuple[str, ...], dict[str, str]]:
    if not runner(["docker", "version", "--format", "{{.Server.Version}}"]).ok:
        raise RecoveryError("Docker Engine unavailable; cannot prove a quiescent recovery point")
    paused: list[str] = []
    health_fences: dict[str, str] = {}
    try:
        for service in ("caddy", "vaultwarden"):
            container = runtime.NAMES[service]
            observation = runtime.health_observation(service, runner=runner)
            status = observation.state
            was_healthy = observation.health == "healthy"
            if status == "running" and observation.paused is False:
                if not runner(["docker", "pause", container]).ok:
                    raise RecoveryError(f"failed to quiesce {container} for recovery")
                paused.append(container)
                if was_healthy:
                    fence = runtime.health_observation(service, runner=runner)
                    if fence.state != "running" or fence.paused is not True:
                        raise RecoveryError(
                            f"cannot prove {container} remained paused while capturing health evidence"
                        )
                    if fence.latest_successful_probe is None:
                        raise RecoveryError(
                            f"cannot capture a successful pre-resume health probe for {container}"
                        )
                    health_fences[service] = fence.latest_successful_probe
            elif status == "running" and observation.paused is True:
                continue
            elif status in {"created", "exited", "dead", "absent"}:
                continue
            else:
                raise RecoveryError(
                    f"unsupported container state for recovery consistency: {container}={status!r}"
                )
    except Exception as exc:
        try:
            _resume_paused_services(paused, runner)
        except RecoveryError as resume_exc:
            raise RecoveryError(f"{exc}; additionally {resume_exc}") from exc
        raise
    return tuple(paused), health_fences


def _wait_for_resumed_health(
    required: Mapping[str, str],
    runner: Runner,
    *,
    settle_seconds: float = runtime_health.SETTLE_SECONDS,
    poll_seconds: float = runtime_health.POLL_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> None:
    required_map = dict(required)
    if not required_map:
        return
    if not set(required_map) <= set(runtime.NAMES):
        raise RecoveryError("post-backup health proof received an unknown runtime service")
    if any(not isinstance(value, str) or not value for value in required_map.values()):
        raise RecoveryError("post-backup health proof is missing a pre-unpause health observation")

    def probe() -> tuple[bool, bool, str]:
        pending: list[str] = []
        unsafe: list[str] = []
        for service in sorted(required_map):
            baseline = required_map[service]
            observation = runtime.health_observation(service, runner=runner)
            if (
                observation.state == "running"
                and observation.paused is False
                and observation.health == "healthy"
            ):
                if (
                    observation.latest_successful_probe is not None
                    and observation.latest_successful_probe != baseline
                ):
                    continue
                pending.append(
                    f"{service}=running/healthy awaiting a fresh successful post-unpause health probe"
                )
                continue
            detail = f"{service}={observation.state}/{observation.health}"
            if observation.state == "running" and observation.paused is True:
                pending.append(detail + "/paused")
            elif (
                observation.state == "running"
                and observation.paused is False
                and observation.health in {"starting", "unhealthy"}
            ):
                pending.append(detail)
            else:
                unsafe.append(detail)
        if not pending and not unsafe:
            return True, False, "post-backup runtime health recovered with fresh successful probes"
        detail = ", ".join(unsafe + pending)
        return False, not unsafe, detail

    try:
        runtime_health.wait_until_ready(
            probe,
            settle_seconds=settle_seconds,
            poll_seconds=poll_seconds,
            sleep=sleep,
            monotonic=monotonic,
        )
    except runtime_health.RuntimeHealthError as exc:
        raise RecoveryError(f"post-backup runtime health did not recover: {exc}") from exc


def _build_candidate(paths: RecoveryPaths, staging: Path) -> dict[str, object]:
    _ensure_regular(paths.config, "operator config", nonempty=True)
    _ensure_regular(paths.encrypted_secrets, "encrypted secrets document", nonempty=True)
    _ensure_directory(paths.data, "Vaultwarden data")
    _ensure_directory(paths.caddy_data, "Caddy data")
    _ensure_directory(paths.caddy_config, "Caddy config")
    if paths.encrypted_secrets == paths.operational_age_key or paths.config == paths.operational_age_key:
        raise RecoveryError("operational Age private key cannot be a recovery input")
    payload = staging / "payload"
    etc = payload / "etc"
    etc.mkdir(parents=True)
    shutil.copy2(paths.config, etc / "config.toml")
    shutil.copy2(paths.encrypted_secrets, etc / "secrets.sops.yaml")
    _copy_tree(paths.data, payload / "data", skip_names={DB_NAME, *_DB_SIDECARS})
    _sqlite_snapshot(paths.data / DB_NAME, payload / "data" / DB_NAME)
    _copy_tree(paths.caddy_data, payload / "caddy/data")
    _copy_tree(paths.caddy_config, payload / "caddy/config")
    return _write_manifest(staging, created_at=_utc_now())


def _safe_extract(archive: Path, destination: Path) -> None:
    try:
        with tarfile.open(archive, "r") as tar:
            members = tar.getmembers()
            if not members:
                raise RecoveryError("recovery archive is empty")
            for member in members:
                pure = PurePosixPath(member.name)
                if pure.is_absolute() or ".." in pure.parts or not pure.parts:
                    raise RecoveryError("recovery archive contains an unsafe path")
                if pure.parts[0] not in _ALLOWED_TOP_LEVEL:
                    raise RecoveryError("recovery archive contains an unexpected top-level path")
                if not (member.isdir() or member.isreg()):
                    raise RecoveryError("recovery archive contains an unsupported file type")
            tar.extractall(destination, members=members)
    except (tarfile.TarError, OSError) as exc:
        raise RecoveryError(f"invalid recovery archive: {exc}") from exc


def _archive_candidate(staging: Path, archive: Path) -> None:
    with tarfile.open(archive, "w", format=tarfile.PAX_FORMAT) as tar:
        tar.add(staging / "manifest.json", arcname="manifest.json", recursive=False)
        tar.add(staging / "payload", arcname="payload", recursive=True)
    with tempfile.TemporaryDirectory(prefix="vwrec-verify-", dir=str(archive.parent)) as directory:
        extracted = Path(directory)
        _safe_extract(archive, extracted)
        _validate_manifest(extracted)


def _verify_age_artifact(path: Path, *, runner: Runner = run_command) -> None:
    _ensure_regular(path, "encrypted recovery artifact", nonempty=True)
    if path.stat().st_size < 64:
        raise RecoveryError("encrypted recovery artifact is unexpectedly small")
    try:
        secrets.inspect_hybrid_ciphertext(path, runner=runner)
    except secrets.SecretsError as exc:
        raise RecoveryError(f"encrypted recovery artifact is not valid hybrid Age ciphertext: {exc}") from exc


def _atomic_json(path: Path, payload: Mapping[str, object]) -> None:
    durability.atomic_write(path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"), 0o600)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate recovery state key")
        result[key] = value
    return result


def _read_state_bytes(path: Path) -> bytes | None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise RecoveryError("recovery state is not a regular file")
        return handle.read()


def _decode_state(raw: bytes | None) -> dict[str, object]:
    if raw is None:
        return {"schema_version": 1}
    try:
        state = json.loads(raw, object_pairs_hook=_unique_object)
    except (UnicodeError, ValueError, RecursionError):
        return {"schema_version": 1, "state_error": "unreadable recovery state"}
    if not isinstance(state, dict):
        return {"schema_version": 1, "state_error": "invalid recovery state"}
    if "schema_version" in state and (type(state["schema_version"]) is not int or state["schema_version"] != 1):
        raise RecoveryError("unsupported recovery state schema; original evidence retained")
    if "schema_version" not in state or state.get("state_error"):
        return {"schema_version": 1, "state_error": "invalid recovery state"}
    return state


def _load_state(path: Path) -> dict[str, object]:
    try:
        return _decode_state(_read_state_bytes(path))
    except (OSError, RecoveryError):
        return {"schema_version": 1, "state_error": "unavailable or unsupported recovery state"}


def _state_for_write(path: Path, *, check_storage: Callable[[], None] = lambda: None) -> dict[str, object]:
    """Read fresh state under the common mutation lock, preserving invalid bytes."""
    check_storage()
    raw = _read_state_bytes(path)
    state = _decode_state(raw)
    malformed = bool(state.get("state_error"))
    for key in ("local", "offsite", "verified_objects"):
        if key in state and not isinstance(state[key], dict):
            malformed = True
            del state[key]
    for key in ("local", "offsite"):
        if key in state and not valid_receipt_metadata(state[key]):
            malformed = True
    objects = state.get("verified_objects")
    if isinstance(objects, dict) and any(not valid_receipt_metadata(item) for item in objects.values()):
        malformed = True
    if malformed:
        assert raw is not None
        saved = path.with_name(path.name + ".invalid-" + hashlib.sha256(raw).hexdigest())
        check_storage()
        existing = _read_state_bytes(saved)
        if existing is None:
            durability.atomic_write(saved, raw, 0o600)
        else:
            info = saved.lstat()
            if existing != raw or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
                raise RecoveryError("malformed recovery evidence archive conflicts; original retained")
            durability.fsync_file_and_parent(saved)
        check_storage()
        if state.get("state_error"):
            return {"schema_version": 1}
    return state


def _record_local(paths: RecoveryPaths, verified: VerifiedRecovery, *, check_storage: Callable[[], None] | None = None) -> None:
    check_storage = check_storage or _retention_gate(paths)
    state = _state_for_write(paths.state_file, check_storage=check_storage)
    state.update(
        {
            "schema_version": 1,
            "local": {
                "artifact": str(verified.artifact),
                "created_at": verified.created_at,
                "verified_at": _utc_now(),
                "sha256": verified.sha256,
                "size": verified.size,
            },
        }
    )
    check_storage()
    _atomic_json(paths.state_file, state)


def _record_offsite(paths: RecoveryPaths, *, remote_object: str, verified: VerifiedRecovery, check_storage: Callable[[], None] | None = None) -> None:
    check_storage = check_storage or _retention_gate(paths)
    state = _state_for_write(paths.state_file, check_storage=check_storage)
    state.update(
        {
            "schema_version": 1,
            "offsite": {
                "remote_object": remote_object,
                "verified_at": _utc_now(),
                "sha256": verified.sha256,
                "size": verified.size,
            },
        }
    )
    check_storage()
    _atomic_json(paths.state_file, state)


def _secret_paths(encrypted: Path, age_key: Path) -> secrets.SecretPaths:
    unused = age_key.parent / ".recovery-unused-runtime-secrets"
    return secrets.SecretPaths(
        encrypted=encrypted,
        age_key=age_key,
        root=unused,
        vaultwarden=unused / "vaultwarden",
        caddy=unused / "caddy",
    )


def _validate_backup_secret_custody(
    offline_recipient: str,
    paths: RecoveryPaths,
    *,
    runner: Runner,
    uid: int,
) -> None:
    try:
        config = runtime.load_config(paths.config)
    except runtime.RuntimeConfigError as exc:
        raise RecoveryError(f"recovery config validation failed: {exc}") from exc
    if config.offline_recovery_recipient != offline_recipient:
        raise RecoveryError("backup recipient does not match config.toml offline recovery recipient")
    secret_paths = _secret_paths(paths.encrypted_secrets, paths.operational_age_key)
    try:
        secrets.validate_custody(offline_recipient, paths=secret_paths, runner=runner, uid=uid)
        secrets.decrypt(paths=secret_paths, runner=runner)
    except secrets.SecretsError as exc:
        raise RecoveryError(f"recovery secret custody is not recoverable: {exc}") from exc


def create_recovery(
    offline_recipient: str,
    *,
    paths: RecoveryPaths = RecoveryPaths(),
    runner: Runner = run_command,
    remote: str | None = None,
    require_current_remote: bool = False,
) -> VerifiedRecovery:
    default_paths = paths == RecoveryPaths()
    if default_paths and os.geteuid() != 0:
        raise RecoveryError("vwctl backup must run as root")
    try:
        secrets.validate_recipient(offline_recipient)
    except secrets.SecretsError as exc:
        raise RecoveryError(str(exc)) from exc
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"recovery-{stamp}-{uuid.uuid4().hex[:8]}.vwrec"
    final = paths.backups / name
    partial = paths.backups / f".{name}.partial"
    uid = 0 if default_paths else os.geteuid()

    with mutation_lock(paths.lock):
        check_storage = _retention_gate(paths)
        _guard_protected_name(paths)
        check_storage()
        paths.backups.mkdir(parents=True, exist_ok=True)
        os.chmod(paths.backups, 0o700)
        _validate_backup_secret_custody(offline_recipient, paths, runner=runner, uid=uid)
        if require_current_remote:
            # The timer reads operator config before acquiring the lock. If an
            # admin disabled/switched offsite in the meantime, never publish to
            # the stale destination after that deliberate configuration change.
            if runtime.load_config(paths.config).offsite_remote != remote:
                raise RecoveryError(
                    "saved offsite destination changed before backup lock was acquired; "
                    "no recovery snapshot or remote upload was started, retry the backup"
                )
        check_storage()
        with tempfile.TemporaryDirectory(prefix="vwrec-build-", dir=str(paths.backups)) as directory:
            staging = Path(directory) / "staging"
            staging.mkdir()
            paused, health_required = _pause_live_services(runner)
            try:
                manifest = _build_candidate(paths, staging)
            finally:
                _resume_paused_services(paused, runner)
            _validate_manifest(staging)
            tar_path = Path(directory) / "candidate.tar"
            _archive_candidate(staging, tar_path)
            result = secrets.run_crypto(
                [
                    str(secrets.AGE_BINARY),
                    "--encrypt",
                    "--recipient",
                    offline_recipient,
                    "--output",
                    str(partial),
                    str(tar_path),
                ], runner=runner
            )
            if not result.ok:
                partial.unlink(missing_ok=True)
                raise _safe_error("Age encryption", result)
            try:
                _verify_age_artifact(partial, runner=runner)
                os.replace(partial, final)
                os.chmod(final, 0o600)
            except Exception:
                partial.unlink(missing_ok=True)
                final.unlink(missing_ok=True)
                raise

        verified = VerifiedRecovery(
            artifact=final,
            sha256=_sha256(final),
            size=final.stat().st_size,
            created_at=str(manifest["created_at"]),
        )
        try:
            _wait_for_resumed_health(health_required, runner)
        except RecoveryError as exc:
            raise RecoveryError(
                f"verified recovery artifact {verified.artifact} was created, but {exc}"
            ) from exc
        check_storage()
        _record_local(paths, verified, check_storage=check_storage)
        if remote:
            try:
                remote_object = publish_offsite(verified, remote, paths=paths, runner=runner)
                check_storage()
                _record_offsite(paths, remote_object=remote_object, verified=verified, check_storage=check_storage)
            except (RecoveryError, OSError) as exc:
                raise RecoveryError(
                    f"offsite publication failed; verified local backup is retained at "
                    f"{verified.artifact} (sha256={verified.sha256}): {exc}"
                ) from exc
        return verified


def _remote_parts(remote: str) -> tuple[str, str]:
    if not isinstance(remote, str) or not remote or any(c in remote for c in "\0\r\n") or ":" not in remote:
        raise RecoveryError("rclone remote must use REMOTE:path syntax")
    name, path = remote.split(":", 1)
    if not name or not name.replace("-", "").replace("_", "").isalnum():
        raise RecoveryError("rclone remote name is invalid")
    return name, path.rstrip("/")


def rclone_local_diagnostics(remote: str | None = None, *, runner: Runner = run_command) -> tuple[bool, str]:
    """Inspect local rclone configuration without contacting any provider."""
    if not runner(["rclone", "version"]).ok:
        return False, "rclone is unavailable"
    if not runner(["rclone", "config", "file"]).ok:
        return False, "rclone configuration is unavailable"
    remotes = runner(["rclone", "listremotes"])
    if not remotes.ok:
        return False, "rclone remote listing failed"
    configured = {line.strip().rstrip(":") for line in remotes.stdout.splitlines() if line.strip()}
    if remote is None:
        return (
            (True, "rclone and configuration are available")
            if configured
            else (False, "rclone has no configured remotes")
        )
    name, _ = _remote_parts(remote)
    if name not in configured:
        return False, f"rclone remote {name!r} is not configured"
    return True, f"rclone remote {name!r} is configured locally"


def rclone_diagnostics(remote: str | None = None, *, runner: Runner = run_command) -> tuple[bool, str]:
    ok, message = rclone_local_diagnostics(remote, runner=runner)
    if not ok or remote is None:
        return ok, message
    name, _ = _remote_parts(remote)
    if not runner(["rclone", "lsf", f"{name}:", "--max-depth", "1"]).ok:
        return False, f"rclone remote {name!r} is not reachable"
    return True, f"rclone remote {name!r} is reachable"


def rclone_destination_diagnostics(
    remote: str,
    *,
    runner: Runner = run_command,
) -> tuple[bool, str]:
    ok, message = rclone_diagnostics(remote, runner=runner)
    if not ok:
        return False, message
    if not runner(["rclone", "lsf", remote, "--max-depth", "1"]).ok:
        return False, f"rclone destination {remote!r} is not accessible"
    return True, f"rclone destination {remote!r} is accessible"


def prepare_rclone_destination(
    remote: str,
    *,
    runner: Runner = run_command,
) -> tuple[bool, str]:
    ok, message = rclone_diagnostics(remote, runner=runner)
    if not ok:
        return False, message
    created = runner(["rclone", "mkdir", remote])
    if not created.ok:
        return False, f"rclone destination {remote!r} cannot be created or prepared"
    return rclone_destination_diagnostics(remote, runner=runner)


def _remote_object(remote: str, filename: str) -> str:
    name, path = _remote_parts(remote)
    return f"{name}:{path + '/' if path else ''}{filename}"


def publish_offsite(
    verified: VerifiedRecovery,
    remote: str,
    *,
    paths: RecoveryPaths = RecoveryPaths(),
    runner: Runner = run_command,
) -> str:
    _verify_age_artifact(verified.artifact, runner=runner)
    if verified.artifact.stat().st_size != verified.size or _sha256(verified.artifact) != verified.sha256:
        raise RecoveryError("local recovery artifact changed before offsite publication")
    # The backend's --immutable handling alone is insufficient as a safety
    # boundary: some older rclone/backend combinations can overwrite an object
    # despite that flag. Enumerate the exact destination folder first and
    # refuse an existing name, even when its content appears identical.
    # A failed listing must fail closed before any upload.
    existing = list_remote(remote, runner=runner)
    if any(
        str(item["Name"]).casefold() == verified.artifact.name.casefold()
        for item in existing
    ):
        raise RecoveryError(
            "offsite recovery object already exists; refusing to overwrite "
            f"{verified.artifact.name}"
        )
    destination = _remote_object(remote, verified.artifact.name)
    # The additional ignore-existing flag prevents updates if an object
    # appears between the listing and the transfer on a compliant backend.
    # Neither flag replaces the independent download/sha256 verification.
    upload = runner([
        "rclone", "copyto", str(verified.artifact), destination,
        "--immutable", "--ignore-existing",
    ])
    if not upload.ok:
        raise _safe_error("rclone publication", upload)
    with tempfile.TemporaryDirectory(prefix="vwrec-remote-verify-", dir=str(paths.backups)) as directory:
        downloaded = Path(directory) / verified.artifact.name
        check = runner(["rclone", "copyto", destination, str(downloaded)])
        if not check.ok:
            raise _safe_error("rclone remote verification download", check)
        _verify_age_artifact(downloaded, runner=runner)
        if downloaded.stat().st_size != verified.size or _sha256(downloaded) != verified.sha256:
            raise RecoveryError("rclone remote verification checksum mismatch")
    return destination


def download_remote(remote_object: str, destination: Path, *, runner: Runner = run_command) -> Path:
    _remote_parts(remote_object)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.parent / f".{destination.name}.partial"
    partial.unlink(missing_ok=True)
    result = runner(["rclone", "copyto", remote_object, str(partial)])
    if not result.ok:
        partial.unlink(missing_ok=True)
        raise _safe_error("rclone recovery download", result)
    try:
        _verify_age_artifact(partial, runner=runner)
        os.replace(partial, destination)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return destination


def _decrypt_and_validate(
    artifact: Path,
    identity: Path,
    staging: Path,
    *,
    runner: Runner,
) -> dict[str, object]:
    _ensure_regular(artifact, "encrypted recovery artifact", nonempty=True)
    _ensure_regular(identity, "offline recovery identity", nonempty=True)
    _verify_age_artifact(artifact, runner=runner)
    try:
        secrets.derive_recipient(identity, runner=runner)
    except secrets.SecretsError as exc:
        raise RecoveryError("offline identity must be a single native hybrid Age identity") from exc
    tar_path = staging.parent / "decrypted.tar"
    result = secrets.run_crypto(
        [
            str(secrets.AGE_BINARY),
            "--decrypt",
            "--identity",
            str(identity),
            "--output",
            str(tar_path),
            str(artifact),
        ], runner=runner
    )
    if not result.ok:
        tar_path.unlink(missing_ok=True)
        raise _safe_error("Age decryption", result)
    try:
        _safe_extract(tar_path, staging)
        return _validate_manifest(staging)
    finally:
        tar_path.unlink(missing_ok=True)


def _tree_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(child.stat().st_size for child in path.rglob("*") if child.is_file())


def _existing_ancestor(path: Path) -> Path:
    current = path
    while not current.exists():
        parent = current.parent
        if parent == current:
            raise RecoveryError(f"cannot find existing filesystem ancestor for {path}")
        current = parent
    return current


def _restore_sources(paths: RecoveryPaths, staging: Path) -> tuple[tuple[Path, Path], ...]:
    payload = staging / "payload"
    return (
        (payload / "etc/config.toml", paths.config),
        (payload / "etc/secrets.sops.yaml", paths.encrypted_secrets),
        (payload / "data", paths.data),
        (payload / "caddy/data", paths.caddy_data),
        (payload / "caddy/config", paths.caddy_config),
    )


def _preflight_targets(paths: RecoveryPaths, staging: Path) -> None:
    for path in (paths.config, paths.encrypted_secrets, paths.operational_age_key):
        if path.exists() or path.is_symlink():
            _ensure_regular(path, "restore target")
    for path in (paths.data, paths.caddy_data, paths.caddy_config):
        if path.exists() or path.is_symlink():
            _ensure_directory(path, "restore target")

    filesystems: dict[int, tuple[Path, int]] = {}
    for source, target in _restore_sources(paths, staging):
        anchor = _existing_ancestor(target.parent)
        device = anchor.stat().st_dev
        previous_anchor, current_size = filesystems.get(device, (anchor, 0))
        filesystems[device] = (previous_anchor, current_size + _tree_size(source))
    for anchor, incoming in filesystems.values():
        if shutil.disk_usage(anchor).free < incoming + _FREE_SPACE_MARGIN:
            raise RecoveryError(f"insufficient free space for staged restore on filesystem containing {anchor}")


def _copy_stage_to_target_parent(source: Path, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:8]
    if source.is_file() and target.suffix:
        candidate = target.parent / f".{target.stem}.restore-{token}{target.suffix}"
    else:
        candidate = target.parent / f".{target.name}.restore-{token}"
    if source.is_dir():
        shutil.copytree(source, candidate)
    else:
        shutil.copy2(source, candidate)
    return candidate


def _apply_permissions(
    path: Path,
    uid: int,
    gid: int,
    *,
    directory_mode: int = 0o700,
    file_mode: int = 0o600,
) -> None:
    targets: list[tuple[Path, int]] = []
    if path.is_dir():
        for current, directories, files in os.walk(path):
            current_path = Path(current)
            targets.append((current_path, directory_mode))
            targets.extend((current_path / name, directory_mode) for name in directories)
            targets.extend((current_path / name, file_mode) for name in files)
    else:
        targets.append((path, file_mode))
    for target, mode in targets:
        os.chown(target, uid, gid)
        os.chmod(target, mode)
        info = target.lstat()
        if stat.S_ISLNK(info.st_mode) or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (
            uid,
            gid,
            mode,
        ):
            raise RecoveryError(f"failed to establish restore ownership/mode at {target}")


def _stop_services(runner: Runner, *, cleanup_runtime_secrets: bool) -> None:
    if not runner(["docker", "version", "--format", "{{.Server.Version}}"]).ok:
        raise RecoveryError("Docker Engine unavailable; restore stop state unknown")
    existing: list[str] = []
    for container in (runtime.NAMES["caddy"], runtime.NAMES["vaultwarden"]):
        inspection = runner(["docker", "container", "inspect", container])
        if inspection.ok:
            existing.append(container)
        elif not _inspect_absent(inspection):
            raise RecoveryError("Docker container inspection failed; restore stop state unknown")
    if existing and not runner(["docker", "stop", *existing]).ok:
        raise RecoveryError("Docker stop failed during restore")
    if existing and not runner(["docker", "rm", *existing]).ok:
        raise RecoveryError("Docker container removal failed during restore")
    if cleanup_runtime_secrets:
        try:
            secrets.cleanup()
        except secrets.SecretsError as exc:
            raise RecoveryError(str(exc)) from exc


def _promote(staged: Sequence[tuple[Path, Path]], *, paths: RecoveryPaths) -> None:
    try:
        restore_transaction.promote_locked(staged, _restore_journal(paths), _restore_targets(paths))
    except (restore_transaction.RestoreTransactionError, OSError) as exc:
        raise RecoveryError(str(exc)) from exc


def reconcile_restore(*, paths: RecoveryPaths = RecoveryPaths(), runner: Runner = run_command) -> str:
    """Explicit operator recovery. Never start containers or discard ambiguous state."""
    if paths == RecoveryPaths() and os.geteuid() != 0:
        raise RecoveryError("restore reconciliation requires root")
    with mutation_lock(paths.lock):
        _verify_production_storage(paths)
        if not restore_transaction.pending(_restore_journal(paths)):
            return "absent"
        try:
            if update_guard.load(paths.state_file.parent / update_guard.RECOVERY_REQUIRED_STATE.name) is not None:
                raise RecoveryError("both update and ordinary restore state are present; preserve both for review")
        except (update_guard.UpdateGuardError, OSError) as exc:
            raise RecoveryError("update recovery guard cannot be verified") from exc
        _stop_services(runner, cleanup_runtime_secrets=paths == RecoveryPaths())
        try:
            return restore_transaction.reconcile_locked(_restore_journal(paths), _restore_targets(paths))
        except (restore_transaction.RestoreTransactionError, OSError) as exc:
            raise RecoveryError(str(exc)) from exc


def _validate_offline_sops(
    payload: Path,
    identity: Path,
    *,
    runner: Runner,
) -> tuple[runtime.RuntimeConfig, str]:
    try:
        config = runtime.load_config(payload / "etc/config.toml")
        offline = secrets.derive_recipient(identity, runner=runner)
        if offline != config.offline_recovery_recipient:
            raise RecoveryError("supplied offline identity does not match the recovery config recipient")
        encrypted = payload / "etc/secrets.sops.yaml"
        recipients = secrets.encrypted_recipients(encrypted)
        if offline not in recipients or len(recipients) != 2:
            raise RecoveryError("recovery SOPS document must carry exactly the offline and one operational hybrid recipient")
        secrets.validate_hybrid_sops(encrypted, recipients, runner=runner)
        secrets.decrypt(
            paths=_secret_paths(encrypted, identity),
            runner=runner,
        )
    except (runtime.RuntimeConfigError, secrets.SecretsError) as exc:
        raise RecoveryError(f"offline SOPS recovery preflight failed: {exc}") from exc
    return config, offline


def _existing_operational_recipient(path: Path, *, runner: Runner) -> str | None:
    if not (path.exists() or path.is_symlink()):
        return None
    _ensure_regular(path, "operational Age identity")
    if path.stat().st_size == 0:
        return None
    try:
        return secrets.derive_recipient(path, runner=runner)
    except secrets.SecretsError as exc:
        raise RecoveryError("existing operational Age identity is invalid; refusing automatic replacement") from exc


def _new_operational_identity(target: Path, uid: int, gid: int, *, runner: Runner) -> tuple[Path, str]:
    target.parent.mkdir(parents=True, exist_ok=True)
    candidate = target.parent / f".{target.name}.restore-{uuid.uuid4().hex[:8]}"
    result = secrets.run_crypto([str(secrets.AGE_KEYGEN_BINARY), "-o", str(candidate)], runner=runner)
    if not result.ok:
        candidate.unlink(missing_ok=True)
        raise _safe_error("generating replacement operational Age identity", result)
    try:
        _apply_permissions(candidate, uid, gid)
        recipient = secrets.derive_recipient(candidate, runner=runner)
    except Exception:
        candidate.unlink(missing_ok=True)
        raise
    return candidate, recipient


def _rekey_staged_sops(
    encrypted: Path,
    offline_identity: Path,
    offline_recipient: str,
    operational_recipient: str,
    *,
    runner: Runner,
) -> None:
    try:
        current = secrets.encrypted_recipients(encrypted)
    except secrets.SecretsError as exc:
        raise RecoveryError(f"cannot inspect restored SOPS recipients: {exc}") from exc
    if offline_recipient not in current or len(current) != 2:
        raise RecoveryError("restored SOPS document lacks exactly the intended hybrid custody pair")
    try:
        secrets.validate_hybrid_sops(encrypted, current, runner=runner)
    except secrets.SecretsError as exc:
        raise RecoveryError("restored SOPS ciphertext failed hybrid custody inspection") from exc
    desired = {offline_recipient, operational_recipient}
    add = operational_recipient not in current
    remove = sorted(current - desired)
    if add or remove:
        argv = [str(secrets.SOPS_BINARY), "rotate", "--in-place"]
        if add:
            argv.extend(["--add-age", operational_recipient])
        if remove:
            argv.extend(["--rm-age", ",".join(remove)])
        argv.append(str(encrypted))
        with secrets.sops_environment(offline_identity) as env:
            result = secrets.run_crypto(argv, runner=runner, env=env)
        if not result.ok:
            raise _safe_error("rekeying restored SOPS document", result)
    try:
        after = secrets.encrypted_recipients(encrypted)
    except secrets.SecretsError as exc:
        raise RecoveryError(f"cannot verify restored SOPS recipients: {exc}") from exc
    if after != desired:
        raise RecoveryError(
            "restored SOPS document does not have exactly offline and current operational Age recipients"
        )


def _prepare_operational_custody(
    paths: RecoveryPaths,
    staged_sops: Path,
    offline_identity: Path,
    offline_recipient: str,
    *,
    runner: Runner,
    uid: int,
    gid: int,
) -> Path | None:
    operational = _existing_operational_recipient(paths.operational_age_key, runner=runner)
    candidate: Path | None = None
    if operational is None:
        candidate, operational = _new_operational_identity(
            paths.operational_age_key,
            uid,
            gid,
            runner=runner,
        )
    if operational == offline_recipient:
        if candidate is not None:
            candidate.unlink(missing_ok=True)
        raise RecoveryError("operational and offline recovery Age identities must differ")
    try:
        _rekey_staged_sops(
            staged_sops,
            offline_identity,
            offline_recipient,
            operational,
            runner=runner,
        )
        _apply_permissions(staged_sops, uid, gid)
        validation_key = candidate if candidate is not None else paths.operational_age_key
        custody_paths = _secret_paths(staged_sops, validation_key)
        secrets.validate_custody(
            offline_recipient,
            paths=custody_paths,
            runner=runner,
            uid=uid,
        )
        secrets.decrypt(paths=custody_paths, runner=runner)
    except (RecoveryError, secrets.SecretsError, OSError) as exc:
        if candidate is not None:
            candidate.unlink(missing_ok=True)
        if isinstance(exc, RecoveryError):
            raise
        raise RecoveryError(f"replacement operational SOPS custody validation failed: {exc}") from exc
    return candidate


def restore_recovery(
    artifact: Path,
    identity: Path,
    *,
    paths: RecoveryPaths = RecoveryPaths(),
    runner: Runner = run_command,
    start: bool = False,
) -> dict[str, object]:
    default_paths = paths == RecoveryPaths()
    if default_paths and os.geteuid() != 0:
        raise RecoveryError("vwctl restore must run as root")
    _verify_production_storage(paths)
    paths.backups.mkdir(parents=True, exist_ok=True)
    uid, gid = (0, 0) if default_paths else (os.geteuid(), os.getegid())
    vw_uid, vw_gid = (
        (runtime.VAULTWARDEN_UID, runtime.VAULTWARDEN_GID) if default_paths else (uid, gid)
    )
    caddy_uid, caddy_gid = (
        (runtime.CADDY_UID, runtime.CADDY_GID) if default_paths else (uid, gid)
    )

    with mutation_lock(paths.lock):
        _verify_production_storage(paths)
        _require_restore_clear(paths)
        try:
            if update_guard.load(paths.state_file.parent / update_guard.RECOVERY_REQUIRED_STATE.name) is not None:
                raise RecoveryError("coherent update recovery is required before ordinary restore")
        except (update_guard.UpdateGuardError, OSError) as exc:
            raise RecoveryError("update recovery guard cannot be verified") from exc
        with tempfile.TemporaryDirectory(prefix="vwrec-restore-", dir=str(paths.backups)) as directory:
            root = Path(directory)
            extracted = root / "extracted"
            extracted.mkdir()
            manifest = _decrypt_and_validate(artifact, identity, extracted, runner=runner)
            payload = extracted / "payload"
            _, offline_recipient = _validate_offline_sops(payload, identity, runner=runner)
            _preflight_targets(paths, extracted)

            staged = [
                (_copy_stage_to_target_parent(source, target), target)
                for source, target in _restore_sources(paths, extracted)
            ]
            staged_by_target = {target: candidate for candidate, target in staged}
            operational_candidate: Path | None = None
            try:
                staged_sops = staged_by_target[paths.encrypted_secrets]
                _apply_permissions(staged_by_target[paths.config], uid, gid)
                _apply_permissions(staged_sops, uid, gid)
                _apply_permissions(staged_by_target[paths.data], vw_uid, vw_gid)
                _apply_permissions(staged_by_target[paths.caddy_data], caddy_uid, caddy_gid)
                _apply_permissions(staged_by_target[paths.caddy_config], caddy_uid, caddy_gid)
                _sqlite_snapshot(staged_by_target[paths.data] / DB_NAME, root / "sqlite-proof.db")

                operational_candidate = _prepare_operational_custody(
                    paths,
                    staged_sops,
                    identity,
                    offline_recipient,
                    runner=runner,
                    uid=uid,
                    gid=gid,
                )
                if operational_candidate is not None:
                    staged.append((operational_candidate, paths.operational_age_key))

                _stop_services(runner, cleanup_runtime_secrets=default_paths)
                _promote(staged, paths=paths)
            finally:
                # A surviving journal owns these paths until explicit reconciliation.
                if not restore_transaction.pending(_restore_journal(paths)):
                    for candidate, _ in staged:
                        if candidate.exists():
                            if candidate.is_dir():
                                shutil.rmtree(candidate, ignore_errors=True)
                            else:
                                candidate.unlink(missing_ok=True)
                    if operational_candidate is not None and operational_candidate.exists():
                        operational_candidate.unlink(missing_ok=True)

    if start:
        if not default_paths:
            raise RecoveryError("custom-path restore cannot start production services")
        try:
            runtime.lifecycle("start")
        except Exception as exc:
            raise RecoveryError(
                f"restore promoted successfully but requested start failed health gate: {exc}"
            ) from exc
        overall, _ = runtime.status(runner=runner)
        if overall != "running":
            raise RecoveryError("restore promoted but requested start did not reach healthy running state")
    return manifest


def restore_from_remote(
    remote_object: str,
    identity: Path,
    *,
    paths: RecoveryPaths = RecoveryPaths(),
    runner: Runner = run_command,
    start: bool = False,
) -> dict[str, object]:
    paths.backups.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vwrec-download-", dir=str(paths.backups)) as directory:
        local = download_remote(remote_object, Path(directory) / "remote.vwrec", runner=runner)
        return restore_recovery(local, identity, paths=paths, runner=runner, start=start)


def list_remote(
    remote: str,
    *,
    recursive: bool = False,
    runner: Runner = run_command,
) -> list[dict[str, object]]:
    """List recovery objects. Recursive discovery is read-only; pruning stays flat."""
    ok, message = rclone_diagnostics(remote, runner=runner)
    if not ok:
        raise RecoveryError(message)
    command = ["rclone", "lsjson", remote, "--files-only"]
    if recursive:
        command.append("--recursive")
    result = runner(command)
    if not result.ok:
        raise _safe_error("rclone remote listing", result)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RecoveryError("rclone remote listing returned invalid JSON") from exc
    if not isinstance(payload, list):
        raise RecoveryError("rclone remote listing returned invalid JSON")
    return [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("Name"), str)
        and item["Name"].casefold().endswith(".vwrec")
    ]


def _safe_flat_recovery_name(item: Mapping[str, object]) -> str | None:
    """Never construct destructive rclone paths from untrusted nested/unsafe names."""
    name = item.get("Name")
    if not isinstance(name, str) or _recovery_name_time(name) is None:
        return None
    if (
        "/" in name or "\\" in name
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
        or ("Path" in item and item["Path"] != name)
    ):
        raise RecoveryError("rclone reported an unsafe recovery object for pruning")
    return name


def pruning_decision(entries: Iterable[Mapping[str, object]], keep_last: int) -> PruneDecision:
    """Preview only valid flat recovery object names, never unrelated .vwrec files."""
    if keep_last < 1:
        raise RecoveryError("keep_last must be at least 1")
    names = {name for item in entries if (name := _safe_flat_recovery_name(item)) is not None}
    ordered = sorted(names, reverse=True)
    return PruneDecision(tuple(ordered[:keep_last]), tuple(ordered[keep_last:]))


def _recovery_name_time(name: str) -> datetime | None:
    match = re.fullmatch(r"recovery-(\d{8}T\d{6}Z)-[^/]+\.vwrec", name)
    if match is None:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _older_than_days(name: str, days: int, *, now: datetime) -> bool:
    created = _recovery_name_time(name)
    return created is not None and created < now - timedelta(days=days)


def age_pruning_decision(
    entries: Iterable[Mapping[str, object]],
    days: int,
    *,
    preserve_name: str | None = None,
    protected_name: str | None = None,
    now: datetime | None = None,
) -> PruneDecision:
    """Shared non-destructive age selection; only generated flat names qualify.

    The successful-backup caller protects its newly verified artifact explicitly.
    This is not the separate keep-last policy used by manual remote pruning.
    """
    cutoff_now = now or datetime.now(timezone.utc)
    names = dict.fromkeys(
        name for item in entries if (name := _safe_flat_recovery_name(item)) is not None
    )
    keep, delete = [], []
    for name in names:
        target = delete if days > 0 and name != preserve_name and (protected_name is None or name.casefold() != protected_name.casefold()) and _older_than_days(name, days, now=cutoff_now) else keep
        target.append(name)
    return PruneDecision(tuple(keep), tuple(delete))


def local_retention_inventory(paths: RecoveryPaths = RecoveryPaths()) -> list[dict[str, object]]:
    """Observe the exact local retention scope, retaining existing file safeguards."""
    if not paths.backups.exists() and not paths.backups.is_symlink():
        return []
    _ensure_directory(paths.backups, "local recovery directory")
    entries = []
    for artifact in sorted(paths.backups.iterdir()):
        if not artifact.name.startswith("recovery-") or not artifact.name.endswith(".vwrec"):
            continue
        _ensure_regular(artifact, "local recovery artifact", nonempty=True)
        info = artifact.lstat()
        entries.append({
            "Name": artifact.name, "Path": artifact.name, "Size": info.st_size,
            "device": info.st_dev, "inode": info.st_ino,
            "modified_ns": info.st_mtime_ns, "changed_ns": info.st_ctime_ns,
        })
    return entries


def prune_local_by_age(
    days: int,
    *,
    paths: RecoveryPaths = RecoveryPaths(),
    preserve: Path | None = None,
    protected_name: str | None = None,
    now: datetime | None = None,
    check_storage: Callable[[], None] = lambda: None,
) -> tuple[str, ...]:
    if days <= 0:
        return ()
    check_storage()
    entries = local_retention_inventory(paths)
    check_storage()
    deleted: list[str] = []
    preserve_resolved = preserve.resolve() if preserve is not None else None
    preserve_name = next(
        (str(item["Name"]) for item in entries
         if preserve_resolved is not None and (paths.backups / str(item["Name"])).resolve() == preserve_resolved),
        None,
    )
    decision = age_pruning_decision(entries, days, preserve_name=preserve_name, protected_name=protected_name, now=now)
    for name in decision.delete:
        artifact = paths.backups / name
        _ensure_regular(artifact, "local recovery artifact", nonempty=True)
        check_storage()
        durability.unlink(artifact)
        deleted.append(artifact.name)
    check_storage()
    return tuple(deleted)


def prune_remote_by_age(
    remote: str,
    days: int,
    *,
    preserve_name: str | None = None,
    protected_name: str | None = None,
    runner: Runner = run_command,
    now: datetime | None = None,
    check_storage: Callable[[], None] = lambda: None,
) -> tuple[str, ...]:
    if days <= 0:
        return ()
    check_storage()
    entries = list_remote(remote, runner=runner)
    check_storage()
    decision = age_pruning_decision(
        entries, days, preserve_name=preserve_name, protected_name=protected_name, now=now,
    )
    deleted: list[str] = []
    for name in decision.delete:
        check_storage()
        result = runner(["rclone", "deletefile", _remote_object(remote, name)])
        if not result.ok:
            raise _safe_error(f"rclone retention prune {name}", result)
        deleted.append(name)
    check_storage()
    return tuple(deleted)


def apply_retention(
    local_days: int,
    *,
    remote: str | None,
    remote_days: int,
    preserve: VerifiedRecovery,
    paths: RecoveryPaths = RecoveryPaths(),
    runner: Runner = run_command,
    expected_backup_policy: tuple[str | None, int, int] | None = None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if local_days <= 0 and (not remote or remote_days <= 0):
        return (), ()
    with mutation_lock(paths.lock):
        check_storage = _retention_gate(paths)
        protected_name = _guard_protected_name(paths)
        check_storage()
        if expected_backup_policy is not None:
            # A backup may finish, release the lock, and then enter retention.
            # No deletion may use stale settings after an administrator disables
            # or changes the destination/retention in that small interval.
            config = runtime.load_config(paths.config)
            current_policy = (
                config.offsite_remote,
                config.local_retention_days,
                config.remote_retention_days,
            )
            if current_policy != expected_backup_policy:
                raise RecoveryError(
                    "backup policy changed before retention; no recovery points "
                    "were pruned, retry under the current operator configuration"
                )
        if expected_backup_policy is not None:
            _ensure_regular(preserve.artifact, "new verified recovery point", nonempty=True)
            if (preserve.artifact.parent != paths.backups
                    or preserve.artifact.stat().st_size != preserve.size
                    or _sha256(preserve.artifact) != preserve.sha256):
                raise RecoveryError("new recovery point changed before retention; no recovery points were pruned")
        local_deleted = prune_local_by_age(
            local_days,
            paths=paths,
            preserve=preserve.artifact,
            protected_name=protected_name,
            check_storage=check_storage,
        )
        remote_deleted = (
            prune_remote_by_age(
                remote,
                remote_days,
                preserve_name=preserve.artifact.name,
                protected_name=protected_name,
                check_storage=check_storage,
                runner=runner,
            )
            if remote and remote_days > 0
            else ()
        )
        check_storage()
    return local_deleted, remote_deleted


def prune_remote(
    remote: str,
    keep_last: int,
    *,
    confirm: bool,
    runner: Runner = run_command,
    lock_path: Path = runtime.LOCK,
    paths: RecoveryPaths = RecoveryPaths(),
) -> PruneDecision:
    def plan(check_storage: Callable[[], None]) -> PruneDecision:
        check_storage()
        protected = _guard_protected_name(paths)
        check_storage()
        entries = list_remote(remote, runner=runner)
        check_storage()
        decision = pruning_decision(entries, keep_last)
        if protected is None:
            return decision
        kept = tuple(name for name in decision.delete if name.casefold() == protected.casefold())
        return PruneDecision(decision.keep + kept, tuple(name for name in decision.delete if name not in kept))

    with mutation_lock(lock_path):
        check_storage = _retention_gate(paths)
        decision = plan(check_storage)
        if not confirm:
            return decision
        current = plan(check_storage)
        if current != decision:
            raise RecoveryError(
                "remote recovery inventory changed since the deletion plan; "
                "no files were deleted, preview again before confirming"
            )
        for name in current.delete:
            check_storage()
            result = runner(["rclone", "deletefile", _remote_object(remote, name)])
            if not result.ok:
                raise _safe_error(f"rclone prune {name}", result)
        check_storage()
    return decision


def _valid_receipt_time(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed <= datetime.now(timezone.utc)
    except (ValueError, OverflowError):
        return False


def valid_receipt_metadata(receipt: object) -> bool:
    return (
        isinstance(receipt, dict)
        and _valid_receipt_time(receipt.get("verified_at"))
        and isinstance(receipt.get("sha256"), str)
        and re.fullmatch(r"[0-9a-f]{64}", receipt["sha256"]) is not None
        and type(receipt.get("size")) is int and receipt["size"] > 0
    )


def backup_receipt_evidence(
    remote: str | None,
    paths: RecoveryPaths = RecoveryPaths(),
    *,
    state: Mapping[str, object] | None = None,
) -> dict[str, dict[str, object]]:
    """Inspect backup receipts without decrypting, downloading or changing state.

    These are historical verification receipts, not proof of off-host custody.
    Only a receipt for the exact routine publication folder applies to its policy.
    """
    state = _load_state(paths.state_file) if state is None else state
    result: dict[str, dict[str, object]] = {}
    for kind, location_key in (("local", "artifact"), ("offsite", "remote_object")):
        row: dict[str, object] = {"state": "unknown", "verified_at": None}
        result[kind] = row
        if type(state.get("schema_version")) is not int or state["schema_version"] != 1 or state.get("state_error"):
            continue
        if kind not in state:
            row["state"] = "never_verified"
            continue
        receipt = state[kind]
        if not isinstance(receipt, dict):
            continue
        when, location = receipt.get("verified_at"), receipt.get(location_key)
        size = receipt.get("size")
        if not (
            valid_receipt_metadata(receipt)
            and isinstance(location, str) and location
        ):
            continue
        row["verified_at"] = when
        if kind == "local":
            artifact = Path(location)
            if artifact.parent != paths.backups or _recovery_name_time(artifact.name) is None:
                continue
            try:
                info = artifact.lstat()
            except FileNotFoundError:
                row["state"] = "failed"
                row["detail"] = "recorded local artifact is missing"
                continue
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                row["state"] = "failed"
                row["detail"] = "recorded local artifact is not a regular file of the recorded size"
                continue
        else:
            try:
                _, object_path = _remote_parts(location)
            except RecoveryError:
                continue
            name = PurePosixPath(object_path).name
            if _recovery_name_time(name) is None:
                continue
            row["matches_destination"] = remote is not None and location == _remote_object(remote, name)
        row["state"] = "verified"
    return result


def status_rows(paths: RecoveryPaths = RecoveryPaths()) -> list[dict[str, str]]:
    state = _load_state(paths.state_file)
    evidence = backup_receipt_evidence(None, paths, state=state)
    rows: list[dict[str, str]] = []
    for key, location_key in (("local", "artifact"), ("offsite", "remote_object")):
        value = state.get(key)
        row = evidence[key]
        status = str(row["state"])
        location = value.get(location_key) if isinstance(value, dict) else None
        rows.append({
            "kind": key,
            "state": "none" if status == "never_verified" else status,
            "verified_at": str(row["verified_at"] or "-"),
            "location": location if isinstance(location, str) and status == "verified" else "-",
        })
    return rows


def doctor_checks(
    paths: RecoveryPaths = RecoveryPaths(),
    *,
    runner: Runner = run_command,
    state_verified: bool = True,
) -> list[DoctorCheck]:
    if not state_verified:
        ok, message = rclone_local_diagnostics(runner=runner)
        return [
            DoctorCheck("recovery.local", "SKIP", "dedicated storage is not verified; receipt not inspected"),
            DoctorCheck("recovery.offsite", "SKIP", "dedicated storage is not verified; receipt not inspected"),
            DoctorCheck("recovery.rclone", "PASS" if ok else "WARN", message),
        ]
    if restore_transaction.pending(_restore_journal(paths)):
        return [
            DoctorCheck("recovery.local", "FAIL", "ordinary restore transaction unresolved; reconcile before activation"),
            DoctorCheck("recovery.offsite", "SKIP", "ordinary restore transaction unresolved"),
            DoctorCheck("recovery.rclone", "SKIP", "ordinary restore transaction unresolved"),
        ]
    rows = {row["kind"]: row for row in status_rows(paths)}
    local, offsite = rows["local"], rows["offsite"]
    rclone_ok, rclone_message = rclone_diagnostics(runner=runner)
    try:
        saved_destination = runtime.load_config(paths.config).offsite_remote
    except runtime.RuntimeConfigError:
        saved_destination = None
    offsite_message = (
        f"last verified offsite recovery: {offsite['verified_at']}"
        if offsite["state"] == "verified"
        else "no verified offsite recovery recorded"
    )
    if saved_destination is None:
        offsite_message += "; scheduled remote publishing DISABLED (local-only); prior success is historical"
    else:
        offsite_message += f"; automatic mirror destination: {saved_destination}"
    return [
        DoctorCheck(
            "recovery.local",
            "PASS" if local["state"] == "verified" else "WARN",
            f"last verified local recovery: {local['verified_at']}"
            if local["state"] == "verified"
            else "no verified local recovery recorded",
        ),
        DoctorCheck(
            "recovery.offsite",
            "PASS" if offsite["state"] == "verified" else "WARN",
            offsite_message,
        ),
        DoctorCheck(
            "recovery.rclone",
            "PASS" if rclone_ok else "WARN",
            rclone_message,
        ),
    ]
