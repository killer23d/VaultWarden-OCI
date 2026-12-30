"""Vaultwarden and Caddy runtime rendering and lifecycle."""
from __future__ import annotations

import grp
import hashlib
import json
import os
import pwd
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import durability, edge, host_logs, operator_settings, restore_transaction, secrets, update_guard
from .cli import CommandResult, DoctorCheck, mutation_lock, run_command
from .update_versions import CADDY_ALPINE_REPOSITORY, FrozenVersions, UpdateError, resolve_pinned_file

ETC = Path("/etc/vaultwarden-oci")
STATE = Path("/var/lib/vaultwarden-oci")
RUN = Path("/run/vaultwarden-oci")
CONFIG = ETC / "config.toml"
TRANSIENT = RUN / "transient"
LOCK = RUN / "lock"
VAULTWARDEN_UID = VAULTWARDEN_GID = 65532
CADDY_UID = CADDY_GID = 65533
CONTAINER_DATA = Path("/data")
CONTAINER_VAULTWARDEN_LOG = Path("/var/log/vaultwarden/vaultwarden.log")
CONTAINER_CADDY_LOG = Path("/var/log/caddy/access.log")
NAMES = {"vaultwarden": "vaultwarden-oci-vaultwarden", "caddy": "vaultwarden-oci-caddy"}
_HOST = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_OPTION_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_CADDY_WINDOW = re.compile(r"^[1-9][0-9]*(?:s|m|h)$")
_BACKUP_REMOTE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class RuntimeConfigError(ValueError):
    pass


class RuntimeOperationError(RuntimeError):
    pass


@dataclass(frozen=True)
class HealthObservation:
    state: str
    paused: bool | None
    health: str
    latest_successful_probe: str | None


@dataclass(frozen=True)
class RuntimeConfig:
    domain: str
    acme_email: str
    offline_recovery_recipient: str
    signups_allowed: bool
    smtp_host: str
    smtp_port: int
    smtp_security: str
    smtp_from_email: str
    smtp_from_name: str
    smtp_timeout_seconds: int
    vaultwarden_environment: tuple[tuple[str, str], ...] = ()
    smtp_embed_images: bool = True
    smtp_accept_invalid_certs: bool = False
    smtp_accept_invalid_hostnames: bool = False
    caddy_admin_rate_limit_events: int = 60
    caddy_admin_rate_limit_window: str = "1m"
    notification_provider: str | None = None
    notification_to_email: str | None = None
    notification_options: tuple[tuple[str, str], ...] = ()
    offsite_remote: str | None = None
    local_retention_days: int = 0
    remote_retention_days: int = 0


@dataclass(frozen=True)
class Paths:
    config: Path = CONFIG
    data: Path = STATE / "data"
    caddy_data: Path = STATE / "caddy/data"
    caddy_config: Path = STATE / "caddy/config"
    caddy_log: Path | None = None
    vaultwarden_log: Path | None = None
    run: Path = RUN
    transient: Path = TRANSIENT
    lock: Path = LOCK
    secret_root: Path = secrets.RUN

    @property
    def compose(self) -> Path:
        return self.transient / "compose.yaml"

    @property
    def caddyfile(self) -> Path:
        return self.transient / "Caddyfile"

    @property
    def dockerfile(self) -> Path:
        return self.transient / "Caddy.Dockerfile"

    @property
    def caddy_log_path(self) -> Path:
        if self.caddy_log is not None:
            return self.caddy_log
        return host_logs.CADDY.parent if self.caddy_data == STATE / "caddy/data" else self.caddy_data.parent / "log"

    @property
    def vaultwarden_log_path(self) -> Path:
        if self.vaultwarden_log is not None:
            return self.vaultwarden_log
        return host_logs.VAULTWARDEN.parent if self.data == STATE / "data" else self.data.parent / "vaultwarden/log"

    @property
    def vaultwarden_log_file(self) -> Path:
        return self.vaultwarden_log_path / CONTAINER_VAULTWARDEN_LOG.name

    def secret_paths(self) -> secrets.SecretPaths:
        return secrets.SecretPaths(
            root=self.secret_root,
            vaultwarden=self.secret_root / "vaultwarden",
            caddy=self.secret_root / "caddy",
        )


def managed_file_locations(paths: Paths = Paths()) -> int:
    """Administrator-only read-only inventory of managed locations, not health."""
    from . import install, recovery, update

    if os.geteuid() != 0:
        print("FAIL: use sudo vwctl config locations", file=sys.stderr)
        return 1
    secret_paths = paths.secret_paths()
    print("Managed file locations (configured; existence and health not verified)")
    print("Host paths:")
    print(f"  Vaultwarden application data: {paths.data}")
    print(f"  Local encrypted backups: {recovery.BACKUP_DIR}")
    print(f"  Config TOML: {paths.config}")
    print(f"  Encrypted SOPS document: {secret_paths.encrypted}")
    print(f"  Operational Age private key: {secret_paths.age_key} (root-only)")
    print(f"  Vaultwarden log: {paths.vaultwarden_log_file}")
    print(f"  Caddy access log: {paths.caddy_log_path / CONTAINER_CADDY_LOG.name}")
    try:
        _, _, directory = update._current(install.Layout(Path("/")))
    except (UpdateError, OSError):
        print("  Selected installed release: not established")
    else:
        print(f"  Selected installed release: {directory}")
    print("Container paths (within the containers, not host shell paths):")
    print(f"  Vaultwarden data: {CONTAINER_DATA}")
    try:
        config = load_config(paths.config)
    except (RuntimeConfigError, OSError):
        config = None
    if config is not None and dict(config.vaultwarden_environment).get(
        "CONFIG_FILE"
    ) == operator_settings.TMPFS_CONFIG_FILE:
        print(f"  Vaultwarden database: host {paths.data / recovery.DB_NAME}; container {CONTAINER_DATA / recovery.DB_NAME}")
        print(f"  Vaultwarden attachments: host {paths.data / 'attachments'}; container {CONTAINER_DATA / 'attachments'}")
    else:
        print("  Effective database and attachments: not established (invalid/unavailable config or unreconciled legacy Admin file)")
    print(f"  Vaultwarden log: {CONTAINER_VAULTWARDEN_LOG}")
    print(f"  Caddy access log: {CONTAINER_CADDY_LOG}")
    print("Remote destination (rclone, not a host filesystem path):")
    if config is None:
        print("  Offsite backup: not established (configuration unavailable or invalid)")
    else:
        print(f"  Offsite backup: {config.offsite_remote or 'not configured (local only)'}")
    print("Off-host custody:")
    print("  Offline recovery private identity: administrator off-host custody required; no persistent server path")
    print("Use Doctor and recovery verification separately to establish health and recoverability.")
    return 0


Runner = Callable[..., CommandResult]


def _mapping(data: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise RuntimeConfigError(f"config requires [{key}]")
    return value


def _unknown(data: Mapping[str, object], allowed: set[str], label: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise RuntimeConfigError(f"unknown {label} setting(s): {', '.join(unknown)}")


def _string(data: Mapping[str, object], key: str, label: str) -> str:
    value = data.get(key)
    if (
        not isinstance(value, str)
        or not value
        or value.strip() != value
        or any(c in value for c in "\0\r\n")
    ):
        raise RuntimeConfigError(f"{label}.{key} must be a non-empty single-line string")
    return value


def _bool(data: Mapping[str, object], key: str, label: str, default: bool) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise RuntimeConfigError(f"{label}.{key} must be true or false")
    return value


def _hostname(value: str, label: str, *, fqdn: bool = False) -> str:
    if "://" in value or "/" in value or ":" in value:
        raise RuntimeConfigError(f"{label} must be a hostname without scheme/path/port")
    value = value.lower().rstrip(".")
    parts = value.split(".")
    if len(value) > 253 or (fqdn and len(parts) < 2) or not all(_HOST.fullmatch(part) for part in parts):
        raise RuntimeConfigError(f"{label} is not a valid hostname")
    if fqdn and (value == "example.com" or value.endswith(".example")):
        raise RuntimeConfigError(f"{label} uses a reserved example domain")
    return value


def _email(value: str, label: str) -> str:
    if value.count("@") != 1 or value.startswith("@") or value.endswith("@") or " " in value:
        raise RuntimeConfigError(f"{label} must be a simple email address")
    return value


def _retention_days(value: object, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 36500:
        raise RuntimeConfigError(f"{label} must be an integer from 0 to 36500 days")
    return value


def backup_remote_destination(value: object) -> str | None:
    """Validate one explicit non-secret rclone publication prefix."""
    if value == "":
        return None
    if not isinstance(value, str) or value.strip() != value or ":" not in value:
        raise RuntimeConfigError("backup.remote must be REMOTE:folder or empty to disable offsite publication")
    name, prefix = value.split(":", 1)
    if not _BACKUP_REMOTE_NAME.fullmatch(name):
        raise RuntimeConfigError("backup.remote has an invalid rclone remote name")
    if (
        not prefix or prefix.startswith(("/", "\\"))
        or "\\" in prefix
        or any(part in {"", ".", ".."} for part in prefix.split("/"))
        or any(ord(char) < 32 or ord(char) == 127 for char in prefix)
    ):
        raise RuntimeConfigError("backup.remote requires a safe relative folder, such as offsite:Vaultwarden-OCI")
    return value


def parse_config(data: Mapping[str, object]) -> RuntimeConfig:
    _unknown(
        data,
        {"schema_version", "site", "secrets", "vaultwarden", "smtp", "caddy", "notifications", "backup"},
        "top-level",
    )
    if data.get("schema_version") != 1:
        raise RuntimeConfigError("config requires schema_version = 1")
    site, secret_cfg, vw, smtp = (
        _mapping(data, key) for key in ("site", "secrets", "vaultwarden", "smtp")
    )
    backup_raw = data.get("backup", {})
    if not isinstance(backup_raw, dict):
        raise RuntimeConfigError("config [backup] must be a table")
    _unknown(backup_raw, {"remote", "local_retention_days", "remote_retention_days"}, "backup")
    offsite_remote = backup_remote_destination(backup_raw.get("remote", ""))
    local_retention_days = _retention_days(
        backup_raw.get("local_retention_days", 0),
        "backup.local_retention_days",
    )
    remote_retention_days = _retention_days(
        backup_raw.get("remote_retention_days", 0),
        "backup.remote_retention_days",
    )

    caddy_raw = data.get("caddy", {})
    if not isinstance(caddy_raw, dict):
        raise RuntimeConfigError("config [caddy] must be a table")
    notifications_raw = data.get("notifications")
    if notifications_raw is None:
        notifications: Mapping[str, object] | None = None
    elif isinstance(notifications_raw, dict):
        notifications = notifications_raw
    else:
        raise RuntimeConfigError("config [notifications] must be a table")
    _unknown(site, {"domain", "acme_email"}, "site")
    _unknown(secret_cfg, {"offline_recovery_recipient"}, "secrets")
    try:
        vw_values = operator_settings.parse_vaultwarden_settings(vw)
    except operator_settings.OperatorSettingError as exc:
        raise RuntimeConfigError(str(exc)) from exc
    _unknown(
        smtp,
        {
            "host", "port", "security", "from_email", "from_name", "timeout_seconds",
            "embed_images", "accept_invalid_certs", "accept_invalid_hostnames",
        },
        "smtp",
    )
    _unknown(caddy_raw, {"admin_rate_limit_events", "admin_rate_limit_window"}, "caddy")
    offline = _string(secret_cfg, "offline_recovery_recipient", "secrets")
    try:
        secrets.validate_recipient(offline)
    except secrets.SecretsError as exc:
        raise RuntimeConfigError(str(exc)) from exc
    signups = bool(vw_values["signups_allowed"])
    port = smtp.get("port")
    timeout = smtp.get("timeout_seconds")
    security = _string(smtp, "security", "smtp")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise RuntimeConfigError("smtp.port must be 1..65535")
    if security not in {"starttls", "force_tls"}:
        raise RuntimeConfigError("smtp.security must be 'starttls' or 'force_tls'")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 120:
        raise RuntimeConfigError("smtp.timeout_seconds must be 1..120")
    smtp_embed_images = _bool(smtp, "embed_images", "smtp", True)
    smtp_accept_invalid_certs = _bool(smtp, "accept_invalid_certs", "smtp", False)
    smtp_accept_invalid_hostnames = _bool(smtp, "accept_invalid_hostnames", "smtp", False)

    admin_events = caddy_raw.get("admin_rate_limit_events", 60)
    admin_window = caddy_raw.get("admin_rate_limit_window", "1m")
    if not isinstance(admin_events, int) or isinstance(admin_events, bool) or not 10 <= admin_events <= 1000:
        raise RuntimeConfigError("caddy.admin_rate_limit_events must be 10..1000")
    if not isinstance(admin_window, str) or not _CADDY_WINDOW.fullmatch(admin_window):
        raise RuntimeConfigError("caddy.admin_rate_limit_window must be a duration such as 30s, 1m, or 1h")

    notification_provider = notification_to_email = None
    notification_options: tuple[tuple[str, str], ...] = ()
    if notifications is not None:
        _unknown(notifications, {"provider", "to_email", "options"}, "notifications")
        notification_provider = _string(notifications, "provider", "notifications").lower()
        notification_to_email = _email(
            _string(notifications, "to_email", "notifications"),
            "notifications.to_email",
        )
        options_raw = notifications.get("options", {})
        if not isinstance(options_raw, dict):
            raise RuntimeConfigError("notifications.options must be a table")
        supplied: dict[str, str] = {}
        for name, value in options_raw.items():
            if not isinstance(name, str) or not _OPTION_NAME.fullmatch(name):
                raise RuntimeConfigError("notifications.options keys must be lowercase provider option identifiers")
            if (
                not isinstance(value, str)
                or not value
                or value.strip() != value
                or any(c in value for c in "\0\r\n")
            ):
                raise RuntimeConfigError(
                    f"notifications.options.{name} must be a non-empty single-line string"
                )
            supplied[name] = value
        from . import notification
        try:
            provider = notification.load_catalog().resolve(notification_provider)
            notification.validate_provider_options(provider, supplied)
        except notification.CatalogError as exc:
            raise RuntimeConfigError(str(exc)) from exc
        notification_options = tuple(sorted(supplied.items()))

    return RuntimeConfig(
        domain=_hostname(_string(site, "domain", "site"), "site.domain", fqdn=True),
        acme_email=_email(_string(site, "acme_email", "site"), "site.acme_email"),
        offline_recovery_recipient=offline,
        signups_allowed=signups,
        smtp_host=_hostname(_string(smtp, "host", "smtp"), "smtp.host"),
        smtp_port=port,
        smtp_security=security,
        smtp_from_email=_email(_string(smtp, "from_email", "smtp"), "smtp.from_email"),
        smtp_from_name=_string(smtp, "from_name", "smtp").strip(),
        smtp_timeout_seconds=timeout,
        vaultwarden_environment=operator_settings.environment(vw_values),
        smtp_embed_images=smtp_embed_images,
        smtp_accept_invalid_certs=smtp_accept_invalid_certs,
        smtp_accept_invalid_hostnames=smtp_accept_invalid_hostnames,
        caddy_admin_rate_limit_events=admin_events,
        caddy_admin_rate_limit_window=admin_window,
        notification_provider=notification_provider,
        notification_to_email=notification_to_email,
        notification_options=notification_options,
        offsite_remote=offsite_remote,
        local_retention_days=local_retention_days,
        remote_retention_days=remote_retention_days,
    )


def load_config(path: Path = CONFIG) -> RuntimeConfig:
    try:
        with path.open("rb") as handle:
            return parse_config(tomllib.load(handle))
    except RuntimeConfigError:
        raise
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise RuntimeConfigError(f"cannot load config {path}: {exc}") from exc


def set_backup_remote(
    remote: str,
    *,
    path: Path = CONFIG,
    lock_path: Path = LOCK,
) -> None:
    """Atomically commit a validated destination in the sole operator TOML."""
    selected = backup_remote_destination(remote)
    if path == CONFIG and os.geteuid() != 0:
        raise RuntimeConfigError("offsite configuration must run as root")
    with mutation_lock(lock_path):
        if path == CONFIG and restore_transaction.pending():
            raise RuntimeConfigError("ordinary restore transaction unresolved; reconcile before editing configuration")
        if path.is_symlink() or not path.is_file() or path.lstat().st_uid != os.geteuid():
            raise RuntimeConfigError(f"operator config must be a regular owned file: {path}")
        load_config(path)
        original = path.read_text(encoding="utf-8")
        lines = original.splitlines(keepends=True)
        header = next(
            (i for i, line in enumerate(lines) if line.strip() == "[backup]"),
            None,
        )
        entry = "remote = " + json.dumps(selected or "") + "\n"
        if header is None:
            candidate_text = original.rstrip("\n") + "\n\n[backup]\n" + entry
        else:
            end = next(
                (i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")),
                len(lines),
            )
            index = next(
                (i for i in range(header + 1, end) if re.match(r"\s*remote\s*=", lines[i])),
                None,
            )
            if index is None:
                lines.insert(header + 1, entry)
            else:
                lines[index] = entry
            candidate_text = "".join(lines)
        descriptor, name = tempfile.mkstemp(prefix=".backup-config-", suffix=".toml", dir=str(path.parent))
        os.close(descriptor)
        candidate = Path(name)
        try:
            candidate.write_text(candidate_text, encoding="utf-8")
            os.chmod(candidate, 0o600)
            load_config(candidate)
            durability.fsync_file(candidate)
            durability.replace(candidate, path)
            os.chmod(path, 0o600)
            durability.fsync_file_and_parent(path)
        finally:
            candidate.unlink(missing_ok=True)


def set_backup_retention(
    local_days: int,
    remote_days: int,
    *,
    expected_config_sha256: str,
    verify_preview: Callable[[], None],
    path: Path = CONFIG,
    lock_path: Path = LOCK,
) -> None:
    """Save a reviewed age policy after a fresh preview check under the owner lock.

    This does not prune recovery points. The existing successful-backup pipeline
    remains the only automatic retention executor.
    """
    local_days = _retention_days(local_days, "backup.local_retention_days")
    remote_days = _retention_days(remote_days, "backup.remote_retention_days")
    if not isinstance(expected_config_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_config_sha256):
        raise RuntimeConfigError("retention requires the exact reviewed config fingerprint")
    if path == CONFIG and os.geteuid() != 0:
        raise RuntimeConfigError("retention configuration must run as root")
    with mutation_lock(lock_path):
        if path == CONFIG and restore_transaction.pending():
            raise RuntimeConfigError("ordinary restore transaction unresolved; reconcile before editing configuration")
        if path.is_symlink() or not path.is_file() or path.lstat().st_uid != os.geteuid():
            raise RuntimeConfigError(f"operator config must be a regular owned file: {path}")
        original = path.read_bytes()
        if hashlib.sha256(original).hexdigest() != expected_config_sha256:
            raise RuntimeConfigError("operator config changed since retention review; preview again")
        data = tomllib.loads(original.decode("utf-8"))
        config = parse_config(data)
        if config.offsite_remote is None and remote_days not in {0, config.remote_retention_days}:
            raise RuntimeConfigError("choose an offsite destination before changing remote retention")
        verify_preview()
        if path.is_symlink() or path.read_bytes() != original:
            raise RuntimeConfigError("operator config changed during retention review; preview again")

        lines = original.decode("utf-8").splitlines(keepends=True)
        header = next(
            (i for i, line in enumerate(lines) if re.fullmatch(r"\s*\[\s*backup\s*\]\s*(?:#.*)?", line.rstrip("\r\n"))),
            None,
        )
        policy = {
            "local_retention_days": local_days,
            "remote_retention_days": remote_days,
        }
        if header is None:
            candidate_text = original.decode("utf-8").rstrip("\n") + "\n\n[backup]\n"
            candidate_text += "".join(f"{key} = {value}\n" for key, value in policy.items())
        else:
            end = next(
                (i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")),
                len(lines),
            )
            # Rebuild only the two policy assignments. Validation below refuses
            # unusual TOML forms rather than overwriting unrelated configuration.
            kept = [line for line in lines[header + 1:end]
                    if not re.match(r"\s*(?:local_retention_days|remote_retention_days)\s*=", line)]
            lines[header + 1:end] = [*(f"{key} = {value}\n" for key, value in policy.items()), *kept]
            if not lines[header].endswith("\n"):
                lines[header] += "\n"
            candidate_text = "".join(lines)
        expected = dict(data)
        expected["backup"] = {**data.get("backup", {}), **policy}
        try:
            parsed = tomllib.loads(candidate_text)
        except tomllib.TOMLDecodeError as exc:
            raise RuntimeConfigError("retention settings could not be safely prepared; use the documented [backup] table form") from exc
        parse_config(parsed)
        if parsed != expected:
            raise RuntimeConfigError("retention edit would alter unrelated settings; original config preserved")
        descriptor, name = tempfile.mkstemp(prefix=".retention-config-", suffix=".toml", dir=str(path.parent))
        os.close(descriptor)
        candidate = Path(name)
        try:
            candidate.write_text(candidate_text, encoding="utf-8")
            os.chmod(candidate, 0o600)
            load_config(candidate)
            durability.fsync_file(candidate)
            durability.replace(candidate, path)
            os.chmod(path, 0o600)
            durability.fsync_file_and_parent(path)
        finally:
            candidate.unlink(missing_ok=True)


def _editor_command() -> list[str]:
    raw = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano"
    if not raw.strip() or any(char in raw for char in "\0\r\n"):
        raise RuntimeConfigError("VISUAL/EDITOR is invalid")
    command = shlex.split(raw)
    if not command:
        raise RuntimeConfigError("VISUAL/EDITOR is empty")
    return command


def edit_config(
    path: Path = CONFIG,
    *,
    editor: Sequence[str] | None = None,
    lock_path: Path = LOCK,
) -> None:
    """Edit the operator config and publish only a fully parsed candidate."""
    if path == CONFIG and os.geteuid() != 0:
        raise RuntimeConfigError("vwctl config edit must run as root")
    command = list(editor) if editor is not None else _editor_command()
    if not command or any(not isinstance(item, str) or not item or "\x00" in item for item in command):
        raise RuntimeConfigError("editor command is invalid")
    with mutation_lock(lock_path):
        if path == CONFIG and restore_transaction.pending():
            raise RuntimeConfigError("ordinary restore transaction unresolved; reconcile before editing configuration")
        if path.is_symlink() or not path.is_file():
            raise RuntimeConfigError(f"operator config is not a regular file: {path}")
        descriptor, name = tempfile.mkstemp(
            prefix=".config-edit-",
            suffix=".toml",
            dir=str(path.parent),
        )
        os.close(descriptor)
        candidate = Path(name)
        try:
            shutil.copyfile(path, candidate)
            os.chmod(candidate, 0o600)
            completed = subprocess.run([*command, str(candidate)], check=False)
            if completed.returncode != 0:
                raise RuntimeConfigError(
                    f"editor exited with status {completed.returncode}; original config was not changed"
                )
            load_config(candidate)
            durability.fsync_file(candidate)
            durability.replace(candidate, path)
            os.chmod(path, 0o600)
            durability.fsync_file_and_parent(path)
        finally:
            candidate.unlink(missing_ok=True)


def _pins(path: Path) -> FrozenVersions:
    try:
        return resolve_pinned_file(path)
    except UpdateError as exc:
        raise RuntimeOperationError(str(exc)) from exc


def _service_identity_error() -> str | None:
    collisions: list[str] = []
    for label, uid in (("Vaultwarden", VAULTWARDEN_UID), ("Caddy", CADDY_UID)):
        try:
            account = pwd.getpwuid(uid)
        except KeyError:
            pass
        else:
            collisions.append(f"{label} uid {uid} is allocated to host account {account.pw_name}")
    for label, gid in (("Vaultwarden", VAULTWARDEN_GID), ("Caddy", CADDY_GID)):
        try:
            group = grp.getgrgid(gid)
        except KeyError:
            pass
        else:
            collisions.append(f"{label} gid {gid} is allocated to host group {group.gr_name}")
    return "; ".join(collisions) if collisions else None


def validate_service_identities() -> None:
    problem = _service_identity_error()
    if problem:
        raise RuntimeOperationError(problem)


def _dir(path: Path, uid: int, gid: int, mode: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    os.chown(path, uid, gid)
    os.chmod(path, mode)
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise RuntimeOperationError(f"incompatible runtime path: {path}")
    if (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (uid, gid, mode):
        raise RuntimeOperationError(f"incompatible ownership/mode at runtime path: {path}")


def _file(path: Path, uid: int, gid: int, mode: int) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, mode)
        os.close(descriptor)
        os.chown(path, uid, gid)
        os.chmod(path, mode)
        info = path.lstat()
    except OSError as exc:
        raise RuntimeOperationError(f"cannot prepare runtime file {path}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise RuntimeOperationError(f"incompatible runtime file: {path}")
    if (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (uid, gid, mode):
        raise RuntimeOperationError(f"incompatible ownership/mode at runtime file: {path}")


def ensure_paths(
    paths: Paths,
    *,
    uid: int = 0,
    gid: int = 0,
    vaultwarden_uid: int = VAULTWARDEN_UID,
    vaultwarden_gid: int = VAULTWARDEN_GID,
    caddy_uid: int = CADDY_UID,
    caddy_gid: int = CADDY_GID,
) -> None:
    _dir(paths.run, uid, gid, 0o700)
    _dir(paths.transient, uid, gid, 0o700)
    _dir(paths.data, vaultwarden_uid, vaultwarden_gid, 0o700)
    if paths == Paths():
        try:
            host_logs.prepare(vaultwarden_uid=vaultwarden_uid, vaultwarden_gid=vaultwarden_gid,
                              caddy_uid=caddy_uid, caddy_gid=caddy_gid,
                              forbidden_device=host_logs.dedicated_device())
        except (host_logs.HostLogError, OSError) as exc:
            raise RuntimeOperationError("host security-log storage cannot be verified") from exc
    else:
        _dir(paths.vaultwarden_log_path, vaultwarden_uid, vaultwarden_gid, 0o700)
        _file(paths.vaultwarden_log_file, vaultwarden_uid, vaultwarden_gid, 0o600)
        _dir(paths.caddy_log_path, caddy_uid, caddy_gid, 0o700)
    _dir(paths.caddy_data, caddy_uid, caddy_gid, 0o700)
    _dir(paths.caddy_config, caddy_uid, caddy_gid, 0o700)
    secrets.ensure_runtime(
        paths.secret_paths(),
        uid=uid,
        gid=gid,
        vaultwarden_gid=vaultwarden_gid,
        caddy_gid=caddy_gid,
    )


def _write(path: Path, text: str, mode: int) -> None:
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    fd = os.open(
        tmp,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        mode,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        os.chmod(path, mode)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def render(
    config: RuntimeConfig,
    versions_path: Path,
    paths: Paths = Paths(),
    *,
    admin_enabled: bool = False,
) -> None:
    frozen = _pins(versions_path)
    q = json.dumps
    managed_environment = "\n".join(
        f"      {name}: {q(value)}" for name, value in config.vaultwarden_environment
    )
    vw_command = (
        'export SMTP_USERNAME="$(cat /run/vw-secrets/smtp_username)"; '
        'export SMTP_PASSWORD="$(cat /run/vw-secrets/smtp_password)"; '
        'if [ -s /run/vw-secrets/vaultwarden_admin_token ]; then '
        'export ADMIN_TOKEN="$(cat /run/vw-secrets/vaultwarden_admin_token)"; fi; exec /start.sh'
    )
    caddy_command = (
        'export CLOUDFLARE_DNS_TOKEN="$(cat /run/caddy-secrets/cloudflare_dns_token)"; '
        'if [ -s /run/caddy-secrets/admin_basic_auth_hash ]; then '
        'export ADMIN_BASIC_AUTH_HASH="$(cat /run/caddy-secrets/admin_basic_auth_hash)"; fi; '
        'exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile'
    )
    compose = f'''name: vaultwarden-oci
services:
  vaultwarden:
    image: {q(frozen.vaultwarden_image.reference)}
    container_name: {NAMES["vaultwarden"]}
    user: "{VAULTWARDEN_UID}:{VAULTWARDEN_GID}"
    # Recover from a container failure, not a Docker daemon/host restart.
    # The lifecycle owner must regenerate volatile secrets and origin policy.
    restart: "on-failure"
    command: ["/bin/sh", "-ec", {q(vw_command)}]
    environment:
      DOMAIN: {q("https://" + config.domain)}
      ROCKET_ADDRESS: "0.0.0.0"
      ROCKET_PORT: "8080"
{managed_environment}
      EXTENDED_LOGGING: "true"
      LOG_LEVEL: "info"
      LOG_FILE: {q(str(CONTAINER_VAULTWARDEN_LOG))}
      LOG_TIMESTAMP_FORMAT: "%Y-%m-%d %H:%M:%S.%3f%z"
      SMTP_HOST: {q(config.smtp_host)}
      SMTP_PORT: {q(str(config.smtp_port))}
      SMTP_SECURITY: {q(config.smtp_security)}
      SMTP_FROM: {q(config.smtp_from_email)}
      SMTP_FROM_NAME: {q(config.smtp_from_name)}
      SMTP_TIMEOUT: {q(str(config.smtp_timeout_seconds))}
      SMTP_EMBED_IMAGES: {q("true" if config.smtp_embed_images else "false")}
      SMTP_ACCEPT_INVALID_CERTS: {q("true" if config.smtp_accept_invalid_certs else "false")}
      SMTP_ACCEPT_INVALID_HOSTNAMES: {q("true" if config.smtp_accept_invalid_hostnames else "false")}
    volumes: [{q(str(paths.data) + ":" + str(CONTAINER_DATA))}, {q(str(paths.vaultwarden_log_path) + ":" + str(CONTAINER_VAULTWARDEN_LOG.parent))}, {q(str(paths.secret_root / "vaultwarden") + ":/run/vw-secrets:ro")}]
    read_only: true
    tmpfs: ["/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777"]
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 200
    mem_limit: 512m
    healthcheck: {{test: ["CMD", "/healthcheck.sh"], interval: 30s, timeout: 10s, retries: 5, start_period: 30s}}
    logging: {{driver: json-file, options: {{max-size: "10m", max-file: "3"}}}}
    networks: [backend]
  caddy:
    build: {{context: ., dockerfile: Caddy.Dockerfile}}
    image: {q(frozen.caddy_image)}
    container_name: {NAMES["caddy"]}
    user: "{CADDY_UID}:{CADDY_GID}"
    # Fail closed: Docker must not republish Caddy after daemon/host
    # restart before the project-owned DOCKER-USER policy is re-established.
    restart: "no"
    command: ["/bin/sh", "-ec", {q(caddy_command)}]
    depends_on: {{vaultwarden: {{condition: service_healthy}}}}
    environment: {{VAULTWARDEN_DOMAIN: {q(config.domain)}, ACME_EMAIL: {q(config.acme_email)}}}
    ports: ["443:443/tcp"]
    volumes: ["./Caddyfile:/etc/caddy/Caddyfile:ro", {q(str(paths.caddy_data) + ":/data")}, {q(str(paths.caddy_config) + ":/config")}, {q(str(paths.caddy_log_path) + ":" + str(CONTAINER_CADDY_LOG.parent))}, {q(str(paths.secret_root / "caddy") + ":/run/caddy-secrets:ro")}]
    read_only: true
    tmpfs: ["/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777"]
    cap_drop: [ALL]
    cap_add: [NET_BIND_SERVICE]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 100
    mem_limit: 256m
    healthcheck: {{test: ["CMD", "curl", "--fail", "--silent", "--show-error", "--output", "/dev/null", "http://127.0.0.1:2019/config/"], interval: 30s, timeout: 10s, retries: 3, start_period: 10s}}
    logging: {{driver: json-file, options: {{max-size: "10m", max-file: "3"}}}}
    networks: [backend]
networks:
  backend:
    name: vaultwarden-oci-backend
    driver: bridge
    enable_ipv6: true
    driver_opts:
      com.docker.network.bridge.name: {q(edge.BRIDGE_IFACE)}
      com.docker.network.bridge.gateway_mode_ipv4: nat
      com.docker.network.bridge.gateway_mode_ipv6: nat
'''
    proxy = '''reverse_proxy vaultwarden:8080 {
   header_up X-Real-IP {client_ip}
  }'''
    admin_route = f''' @admin path /admin*
 handle @admin {{
  rate_limit {{
   zone admin {{
    key {{client_ip}}
    events {config.caddy_admin_rate_limit_events}
    window {config.caddy_admin_rate_limit_window}
   }}
  }}
  request_body {{
   max_size 2MB
  }}
  basic_auth {{
   admin {{env.ADMIN_BASIC_AUTH_HASH}}
  }}
  {proxy}
 }}
''' if admin_enabled else ''' @admin path /admin*
 handle @admin {
  respond 404
 }
'''
    caddyfile = f'''{{
 email {{$ACME_EMAIL}}
 admin 127.0.0.1:2019
 persist_config off
 order rate_limit before basic_auth
 servers {{
  trusted_proxies cloudflare {{
   timeout 15s
  }}
  trusted_proxies_strict
  client_ip_headers CF-Connecting-IP
 }}
}}
{{$VAULTWARDEN_DOMAIN}} {{
 tls {{
  protocols tls1.2 tls1.3
  dns cloudflare {{env.CLOUDFLARE_DNS_TOKEN}}
  resolvers 1.1.1.1 1.0.0.1
 }}
 log {{
  output file {CONTAINER_CADDY_LOG} {{
   mode 0600
   roll_size 10MiB
   roll_keep 5
   roll_keep_for 168h
  }}
  format json
 }}
 header {{
  Strict-Transport-Security "max-age=31536000; includeSubDomains"
  X-Content-Type-Options "nosniff"
  Referrer-Policy "same-origin"
  -Server
 }}
 encode zstd gzip
{admin_route} @auth path /identity/connect/token* /api/accounts/prelogin* /api/accounts/register*
 handle @auth {{
  rate_limit {{
   zone auth {{
    key {{client_ip}}
    events 10
    window 1m
   }}
  }}
  request_body {{
   max_size 512KB
  }}
  {proxy}
 }}
 handle {{
  {proxy}
 }}
}}
'''
    module_replacements = "".join(
        f" --replace {module}={module}@{version}"
        for module, version in frozen.caddy_module_replacements
    )
    dockerfile = f'''FROM {frozen.caddy_builder_image.reference} AS builder
RUN GOTOOLCHAIN=local xcaddy build v{frozen.caddy} \\
    --with github.com/caddy-dns/cloudflare@{frozen.caddy_dns_cloudflare} \\
    --with github.com/WeidiDeng/caddy-cloudflare-ip@{frozen.caddy_cloudflare_ip} \\
    --with github.com/fvbommel/caddy-combine-ip-ranges@{frozen.caddy_combine_ip_ranges} \\
    --with github.com/mholt/caddy-ratelimit@{frozen.caddy_ratelimit}{module_replacements}
FROM {frozen.caddy_runtime_image.reference}
COPY --from=builder /usr/bin/caddy /usr/bin/caddy
'''
    if frozen.caddy_alpine_packages:
        # Only the six already-installed packages from the reviewed origins.
        # An explicit repository file prevents alternate repo selection; apk's
        # ordinary signature verification remains mandatory. Exact constraints
        # fail closed if the reviewed version is no longer published.
        pins = " ".join(f"{name}={version}" for name, version in frozen.caddy_alpine_packages)
        commands = [
            "set -euo pipefail",
            "grep -Eq '^3[.]24[.][0-9]+$' /etc/alpine-release",
            # Require the immutable base's ordinary supported repository list.
            # Reject edge, other branches, custom repositories and repo tags.
            "awk 'NF && $1 !~ /^#/ { if ($0 != \"" + CADDY_ALPINE_REPOSITORY
                + "\" && $0 != \"" + CADDY_ALPINE_REPOSITORY.removesuffix("main")
                + "community\") exit 1; if ($0 == \"" + CADDY_ALPINE_REPOSITORY
                + "\") main=1 } END { if (!main) exit 1 }' /etc/apk/repositories",
            "for file in /etc/apk/repositories.d/*; do [ ! -f \"$file\" ] || exit 1; done",
            "for pin in " + pins + "; do "
                "pkg=${pin%%=*}; want=${pin#*=}; "
                "current=$(apk info -v | sed -n \"s/^$pkg-\\([0-9].*\\)$/\\1/p\") || exit 1; "
                "test -n \"$current\" || exit 1; "
                "relation=$(apk version -t \"$current\" \"$want\") || exit 1; "
                "case \"$relation\" in '<'|'=') ;; *) exit 1;; esac; done",
            "printf '%s\\n' '" + CADDY_ALPINE_REPOSITORY + "' > /tmp/vwoci-apk-repositories",
            "apk --repositories-file /tmp/vwoci-apk-repositories add --no-cache " + pins,
            "rm /tmp/vwoci-apk-repositories",
            "for pin in " + pins + "; do "
                "apk info -v | grep -Fx \"${pin%%=*}-${pin#*=}\" || exit 1; done",
        ]
        dockerfile += "RUN " + " && ".join(commands) + "\n"
    _write(paths.compose, compose, 0o600)
    _write(paths.caddyfile, caddyfile, 0o444)
    _write(paths.dockerfile, dockerfile, 0o600)


def _compose(args: Sequence[str], paths: Paths, runner: Runner) -> CommandResult:
    return runner(["docker", "compose", "-f", str(paths.compose), *args])


def tools(runner: Runner = run_command) -> bool:
    docker = runner(["docker", "version", "--format", "{{.Server.Version}}"])
    compose = runner(["docker", "compose", "version", "--short"])
    help_result = runner(["docker", "compose", "up", "--help"]) if compose.ok else None
    return (
        docker.ok
        and compose.ok
        and help_result is not None
        and help_result.ok
        and "--wait" in help_result.stdout
        and "--wait-timeout" in help_result.stdout
    )


def _inspect_is_absent(result: CommandResult) -> bool:
    if result.ok:
        return False
    message = (result.stderr or result.stdout).lower()
    return "no such object" in message or "no such container" in message


def health_observation(service: str, *, runner: Runner = run_command) -> HealthObservation:
    """Return normalized runtime-owned Docker health evidence for one managed service."""
    if service not in NAMES:
        raise ValueError(service)
    result = runner(
        ["docker", "container", "inspect", "--format", "{{json .State}}", NAMES[service]]
    )
    if not result.ok:
        if _inspect_is_absent(result):
            return HealthObservation("absent", None, "-", None)
        return HealthObservation("unknown", None, "unknown", None)
    try:
        state = json.loads(result.stdout)
        if not isinstance(state, dict):
            raise TypeError
        current = str(state.get("Status", "unknown"))
        paused_value = state.get("Paused")
        paused = paused_value if isinstance(paused_value, bool) else None
        # Docker reports Status="paused" while the container remains the same
        # running service. Keep state compatible with the runtime owner while
        # preserving the pause fact separately for recovery ownership checks.
        if current == "paused" and paused is True:
            current = "running"
        health_state = state.get("Health")
        health = str(health_state.get("Status", "-")) if isinstance(health_state, dict) else "-"
        latest_successful_probe = None
        log = health_state.get("Log") if isinstance(health_state, dict) else None
        if isinstance(log, list):
            # The gate needs the latest completed probe itself to have
            # succeeded. A prior success followed by a newer failure must not
            # be accepted merely because aggregate Health.Status is still
            # "healthy" until Docker's retry threshold is reached.
            for entry in reversed(log):
                if not isinstance(entry, dict):
                    continue
                exit_code = entry.get("ExitCode")
                ended = entry.get("End")
                if (
                    isinstance(exit_code, int)
                    and not isinstance(exit_code, bool)
                    and isinstance(ended, str)
                    and ended
                ):
                    if exit_code == 0:
                        latest_successful_probe = ended
                    break
        return HealthObservation(current, paused, health, latest_successful_probe)
    except (json.JSONDecodeError, TypeError, AttributeError):
        return HealthObservation("unknown", None, "unknown", None)


def lifecycle(
    action: str,
    *,
    paths: Paths = Paths(),
    versions_path: Path | None = None,
    runner: Runner = run_command,
) -> None:
    if action not in {"start", "stop", "restart"}:
        raise ValueError(action)
    default_paths = paths == Paths()
    if default_paths and os.geteuid() != 0:
        raise RuntimeOperationError(f"vwctl {action} must run as root")
    versions_path = versions_path or Path(__file__).resolve().parents[1] / "versions.toml"
    if default_paths:
        validate_service_identities()
        uid = gid = 0
        vaultwarden_uid, vaultwarden_gid = VAULTWARDEN_UID, VAULTWARDEN_GID
        caddy_uid, caddy_gid = CADDY_UID, CADDY_GID
    else:
        uid, gid = os.geteuid(), os.getegid()
        vaultwarden_uid = caddy_uid = uid
        vaultwarden_gid = caddy_gid = gid

    with mutation_lock(paths.lock):
        if action == "stop":
            if not runner(["docker", "version", "--format", "{{.Server.Version}}"] ).ok:
                raise RuntimeOperationError("Docker Engine unavailable; stop state unknown")
            existing: list[str] = []
            for name in ("caddy", "vaultwarden"):
                container = NAMES[name]
                inspection = runner(["docker", "container", "inspect", container])
                if inspection.ok:
                    existing.append(container)
                elif not _inspect_is_absent(inspection):
                    raise RuntimeOperationError("Docker container inspection failed; stop state unknown")
            if existing and not runner(["docker", "stop", *existing]).ok:
                raise RuntimeOperationError("Docker stop failed")
            removed = not existing or runner(["docker", "rm", *existing]).ok
            secrets.cleanup(paths.secret_paths())
            if not removed:
                raise RuntimeOperationError("Docker container removal failed after stop")
            return

        if default_paths:
            from . import storage
            try:
                storage.verify()
            except (storage.StorageError, OSError) as exc:
                raise RuntimeOperationError("dedicated storage cannot be verified; activation blocked") from exc
        journal = paths.data.parent / "state" / restore_transaction.NAME
        if restore_transaction.pending(journal):
            raise RuntimeOperationError("ordinary restore transaction unresolved; run sudo vwctl recovery reconcile --confirm RECONCILE")
        try:
            if update_guard.load(journal.parent / update_guard.RECOVERY_REQUIRED_STATE.name) is not None:
                raise RuntimeOperationError("coherent update recovery is required before activation")
        except (update_guard.UpdateGuardError, OSError) as exc:
            raise RuntimeOperationError("update recovery guard cannot be verified; activation blocked") from exc
        if not tools(runner):
            raise RuntimeOperationError("Docker Engine + Compose with up --wait --wait-timeout are required")
        ensure_paths(
            paths,
            uid=uid,
            gid=gid,
            vaultwarden_uid=vaultwarden_uid,
            vaultwarden_gid=vaultwarden_gid,
            caddy_uid=caddy_uid,
            caddy_gid=caddy_gid,
        )
        config = load_config(paths.config)
        if default_paths:
            try:
                edge.refresh_origin_policy(runner=runner)
            except edge.EdgeError as exc:
                raise RuntimeOperationError(str(exc)) from exc
        values = secrets.load(
            config.offline_recovery_recipient,
            paths=paths.secret_paths(),
            runner=runner,
            uid=uid,
        )
        admin_enabled = secrets.admin_enabled(values)
        derived: dict[str, str] = {}
        if admin_enabled:
            from . import admin

            frozen = _pins(versions_path)
            source_admin_token = values["vaultwarden_admin_token"]
            derived["admin_basic_auth_hash"] = secrets.derive_admin_basic_auth_hash(
                values["admin_basic_auth_password"], frozen.caddy_runtime_image.reference
            )
            try:
                vaultwarden_admin_phc = admin.derive_vaultwarden_admin_phc(
                    source_admin_token,
                    frozen.vaultwarden_image.reference,
                )
            except admin.AdminCredentialError as exc:
                raise RuntimeOperationError(str(exc)) from exc
            values = dict(values)
            values["vaultwarden_admin_token"] = vaultwarden_admin_phc
        render(config, versions_path, paths, admin_enabled=admin_enabled)
        if not _compose(["config", "--quiet"], paths, runner).ok:
            raise RuntimeOperationError("rendered Compose validation failed")
        secrets.materialize(
            values,
            derived=derived,
            paths=paths.secret_paths(),
            uid=uid,
            gid=gid,
            vaultwarden_gid=vaultwarden_gid,
            caddy_gid=caddy_gid,
        )
        args = ["up", "-d", "--build", "--wait", "--wait-timeout", "120"]
        if action == "restart":
            args.append("--force-recreate")
        if not _compose(args, paths, runner).ok:
            _compose(["down"], paths, runner)
            secrets.cleanup(paths.secret_paths())
            raise RuntimeOperationError("Docker Compose lifecycle failed")


def status(*, runner: Runner = run_command) -> tuple[str, list[dict[str, str]]]:
    if not runner(["docker", "version", "--format", "{{.Server.Version}}"] ).ok:
        return "unavailable", [
            {"service": name, "state": "unknown", "health": "unknown"}
            for name in ("vaultwarden", "caddy")
        ]
    rows: list[dict[str, str]] = []
    for name in ("vaultwarden", "caddy"):
        result = runner(
            ["docker", "container", "inspect", "--format", "{{json .State}}", NAMES[name]]
        )
        if not result.ok:
            if _inspect_is_absent(result):
                rows.append({"service": name, "state": "absent", "health": "-"})
            else:
                rows.append({"service": name, "state": "unknown", "health": "unknown"})
            continue
        try:
            state = json.loads(result.stdout)
            if not isinstance(state, dict):
                raise TypeError
            current = state.get("Status", "unknown")
            health_state = state.get("Health")
            health = health_state.get("Status", "-") if isinstance(health_state, dict) else "-"
        except (json.JSONDecodeError, TypeError, AttributeError):
            current = health = "unknown"
        rows.append({"service": name, "state": str(current), "health": str(health)})

    if all(row["state"] == "absent" for row in rows):
        overall = "stopped"
    elif all(
        row["state"] == "running" and row["health"] in {"healthy", "-"}
        for row in rows
    ):
        overall = "running"
    else:
        overall = "degraded"
    return overall, rows


def logs(service: str | None, *, tail: int = 200, runner: Runner = run_command):
    results = []
    code = 0
    for name in ((service,) if service else ("vaultwarden", "caddy")):
        result = runner(["docker", "logs", "--tail", str(tail), NAMES[name]])
        results.append((name, result))
        if not result.ok:
            code = 1
    return code, results


def _directory_problem(path: Path, uid: int, gid: int, mode: int) -> str | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return f"missing directory {path}"
    except OSError as exc:
        return f"cannot inspect {path}: {exc}"
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        return f"expected directory at {path}"
    actual_mode = stat.S_IMODE(info.st_mode)
    if (info.st_uid, info.st_gid, actual_mode) != (uid, gid, mode):
        return (
            f"incompatible ownership/mode at {path}: "
            f"got {info.st_uid}:{info.st_gid} {actual_mode:04o}, expected {uid}:{gid} {mode:04o}"
        )
    return None


def _file_problem(path: Path, uid: int, gid: int, mode: int) -> str | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return f"missing file {path}"
    except OSError as exc:
        return f"cannot inspect {path}: {exc}"
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        return f"expected regular file at {path}"
    actual_mode = stat.S_IMODE(info.st_mode)
    if (info.st_uid, info.st_gid, actual_mode) != (uid, gid, mode):
        return (
            f"incompatible ownership/mode at {path}: "
            f"got {info.st_uid}:{info.st_gid} {actual_mode:04o}, expected {uid}:{gid} {mode:04o}"
        )
    return None


def runtime_paths_check(
    paths: Paths = Paths(),
    *,
    uid: int = 0,
    gid: int = 0,
    vaultwarden_uid: int = VAULTWARDEN_UID,
    vaultwarden_gid: int = VAULTWARDEN_GID,
    caddy_uid: int = CADDY_UID,
    caddy_gid: int = CADDY_GID,
    check_service_identities: bool = True,
) -> DoctorCheck:
    if check_service_identities:
        identity_problem = _service_identity_error()
        if identity_problem:
            return DoctorCheck("runtime.paths", "FAIL", identity_problem)

    base_checks = (
        _directory_problem(paths.run, uid, gid, 0o700),
        _directory_problem(paths.transient, uid, gid, 0o700),
        _directory_problem(paths.secret_root, uid, gid, 0o700),
        _file_problem(paths.lock, uid, gid, 0o600),
    )
    problems = [problem for problem in base_checks if problem]
    if problems:
        return DoctorCheck("runtime.paths", "FAIL", "; ".join(problems))

    secret_paths = paths.secret_paths()
    runtime_directories = (
        (paths.data, vaultwarden_uid, vaultwarden_gid, 0o700),
        (paths.vaultwarden_log_path, vaultwarden_uid, vaultwarden_gid, 0o700),
        (paths.caddy_data, caddy_uid, caddy_gid, 0o700),
        (paths.caddy_config, caddy_uid, caddy_gid, 0o700),
        (paths.caddy_log_path, caddy_uid, caddy_gid, 0o700),
        (secret_paths.vaultwarden, uid, vaultwarden_gid, 0o750),
        (secret_paths.caddy, uid, caddy_gid, 0o750),
    )
    present = [path.exists() or path.is_symlink() for path, *_ in runtime_directories]
    if not any(present):
        return DoctorCheck("runtime.paths", "SKIP", "runtime paths are not materialized yet")
    if not all(present):
        return DoctorCheck("runtime.paths", "FAIL", "runtime paths are only partially materialized")

    problems = [
        problem
        for path, owner_uid, owner_gid, mode in runtime_directories
        if (problem := _directory_problem(path, owner_uid, owner_gid, mode))
    ]
    log_problem = _file_problem(paths.vaultwarden_log_file, vaultwarden_uid, vaultwarden_gid, 0o600)
    if log_problem:
        problems.append(log_problem)
    rendered = (
        (paths.compose, uid, gid, 0o600),
        (paths.caddyfile, uid, gid, 0o444),
        (paths.dockerfile, uid, gid, 0o600),
    )
    rendered_present = [path.exists() or path.is_symlink() for path, *_ in rendered]
    if any(rendered_present) and not all(rendered_present):
        problems.append("rendered runtime files are only partially materialized")
    elif all(rendered_present):
        problems.extend(
            problem
            for path, owner_uid, owner_gid, mode in rendered
            if (problem := _file_problem(path, owner_uid, owner_gid, mode))
        )

    secret_files = [secret_paths.file(key) for key in secrets.REQUIRED]
    secret_present = [path.exists() or path.is_symlink() for path in secret_files]
    if any(secret_present) and not all(secret_present):
        problems.append("required volatile secret files are only partially materialized")
    elif all(secret_present):
        for key in secrets.REQUIRED:
            path = secret_paths.file(key)
            secret_gid = caddy_gid if key == "cloudflare_dns_token" else vaultwarden_gid
            problem = _file_problem(path, uid, secret_gid, 0o440)
            if problem:
                problems.append(problem)

    if problems:
        return DoctorCheck("runtime.paths", "FAIL", "; ".join(problems))
    return DoctorCheck("runtime.paths", "PASS", "runtime ownership and modes are valid")


def doctor_checks(
    *,
    config_path: Path = CONFIG,
    paths: Paths = Paths(),
    runner: Runner = run_command,
    **_,
):
    checks = [
        DoctorCheck(
            "runtime.docker",
            "PASS" if runner(["docker", "version", "--format", "{{.Server.Version}}"] ).ok else "FAIL",
            "Docker Engine availability",
        ),
        DoctorCheck(
            "runtime.compose",
            "PASS" if tools(runner) else "FAIL",
            "Compose up --wait support",
        ),
        runtime_paths_check(paths),
    ]

    try:
        config = load_config(config_path)
    except RuntimeConfigError:
        checks.extend(
            [
                DoctorCheck("secrets.custody", "SKIP", "valid runtime config is required"),
                DoctorCheck("secrets.decrypt", "SKIP", "valid runtime config is required"),
            ]
        )
        return checks

    secret_paths = paths.secret_paths()
    try:
        secrets.validate_custody(
            config.offline_recovery_recipient,
            paths=secret_paths,
            runner=runner,
        )
    except secrets.SecretsError as exc:
        checks.extend(
            [
                DoctorCheck("secrets.custody", "FAIL", str(exc)),
                DoctorCheck("secrets.decrypt", "SKIP", "secret custody validation failed"),
            ]
        )
        return checks

    checks.append(DoctorCheck("secrets.custody", "PASS", "Age/SOPS custody valid"))
    try:
        values = secrets.decrypt(paths=secret_paths, runner=runner)
    except secrets.SecretsError as exc:
        checks.append(DoctorCheck("secrets.decrypt", "FAIL", str(exc)))
    else:
        if "cloudflare_remediation_token" not in values:
            checks.append(
                DoctorCheck(
                    "secrets.decrypt",
                    "FAIL",
                    "required cloudflare_remediation_token is missing",
                )
            )
        else:
            checks.append(DoctorCheck("secrets.decrypt", "PASS", "required appliance secrets decrypt"))
    return checks


RuntimePaths = Paths
parse_runtime_config = parse_config
load_runtime_config = load_config
DATA_DIR = STATE / "data"
VAULTWARDEN_LOG_DIR = host_logs.VAULTWARDEN.parent
CADDY_DATA_DIR = STATE / "caddy/data"
CADDY_CONFIG_DIR = STATE / "caddy/config"
CADDY_LOG_DIR = host_logs.CADDY.parent
RUNTIME_ROOT = RUN
RUNTIME_TRANSIENT_DIR = TRANSIENT
STATE_ROOT = STATE
CONFIG_PATH = CONFIG
