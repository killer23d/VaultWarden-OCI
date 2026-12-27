#!/usr/bin/env python3
"""VaultWarden-OCI operator CLI and shared subprocess/lock primitives."""
from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import platform
import re
import stat
import subprocess
import sys
import threading
import time
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass
from os import geteuid as _lock_euid
from pathlib import Path
from typing import Iterator, Mapping, Sequence

PROGRAM_NAME = "vwctl"
DEFAULT_CONFIG_PATH = Path("/etc/vaultwarden-oci/config.toml")
DEFAULT_VERSIONS_PATH = Path(__file__).resolve().parent.parent / "versions.toml"
OS_RELEASE_PATH = Path("/etc/os-release")
GLOBAL_LOCK_PATH = Path("/run/vaultwarden-oci/lock")
DOCTOR_STATUSES = ("PASS", "WARN", "FAIL", "SKIP")
DOCTOR_CHECK_IDS = (
    "host.os",
    "host.architecture",
    "config.toml",
    "versions.toml",
    "runtime.docker",
    "runtime.compose",
    "runtime.paths",
    "secrets.custody",
    "secrets.decrypt",
    "notification.catalog",
    "notification.provider",
    "notification.api_secret",
    "notification.smtp_fallback",
    "notification.last_delivery",
    "edge.caddy.trusted_proxy",
    "edge.admin.protection",
    "edge.caddy.health",
    "edge.cloudflare.cidrs",
    "edge.cloudflare.iptables",
    "crowdsec.engine",
    "crowdsec.hub",
    "crowdsec.firewall",
    "crowdsec.cloudflare",
    "recovery.local",
    "recovery.offsite",
    "recovery.rclone",
)
_ARCH = {"amd64": "amd64", "x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}
SUPPORTED_UBUNTU_RELEASES = {"24.04": "noble", "26.04": "resolute"}
_EVENT = re.compile(r"^[A-Za-z0-9_.@:-]{1,160}$")


class ConfigError(ValueError):
    pass


class VersionsError(ValueError):
    pass


class UnsupportedArchitecture(ValueError):
    pass


class UnsupportedHost(ValueError):
    pass


class LockBusyError(RuntimeError):
    pass


# Only an explicitly opted-in outer owner can share its acquired flock with
# nested owners in this same process/thread. Interactive locks remain exclusive
# even against another operation in the same Python process.
_MUTATION_LOCKS: dict[tuple[int, int, str], tuple[int, bool]] = {}


def _close_inherited_locks() -> None:
    # Closing a fork child's copy does not unlock the parent's open-file
    # description. Never issue LOCK_UN here, and never let a child inherit the
    # in-memory permission to bypass flock.
    for fd in {entry[0] for entry in _MUTATION_LOCKS.values()}:
        try:
            os.close(fd)
        except OSError:
            pass
    _MUTATION_LOCKS.clear()


os.register_at_fork(after_in_child=_close_inherited_locks)


@dataclass(frozen=True)
class VersionsManifest:
    schema_version: int
    version: str
    vaultwarden: str = ""
    caddy: str = ""
    caddy_dns_cloudflare: str = ""
    caddy_cloudflare_ip: str = ""
    caddy_combine_ip_ranges: str = ""
    caddy_ratelimit: str = ""
    caddy_module_replacements: tuple[tuple[str, str], ...] = ()
    caddy_alpine_packages: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    kind: str
    returncode: int | None
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.kind == "success"


@dataclass(frozen=True)
class DoctorCheck:
    check_id: str
    status: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"id": self.check_id, "status": self.status, "message": self.message}


@dataclass(frozen=True)
class _NotificationDoctorConfig:
    notification_provider: str
    notification_options: tuple[tuple[object, object], ...]


def _toml(path: Path, label: str) -> dict[str, object]:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"cannot load {label} {path}: {exc}") from exc


def validate_config(path: Path) -> dict[str, object]:
    try:
        data = _toml(path, "config")
        from .runtime import parse_config
        parse_config(data)
        return data
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


def _notification_doctor_config(path: Path) -> _NotificationDoctorConfig | None:
    """Retain non-secret provider/options state even when full config parsing fails."""
    try:
        data = _toml(path, "config")
    except ValueError:
        return None
    raw = data.get("notifications")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return _NotificationDoctorConfig("__invalid_notifications_table__", ())
    provider = raw.get("provider")
    if (
        not isinstance(provider, str)
        or not provider
        or provider.strip() != provider
        or any(char in provider for char in "\0\r\n")
    ):
        provider = "__invalid_notification_provider__"
    options_raw = raw.get("options", {})
    if isinstance(options_raw, dict):
        options = tuple(options_raw.items())
    else:
        options = (("__invalid_options__", options_raw),)
    return _NotificationDoctorConfig(provider, options)


def _pin(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or value.strip() != value or any(c.isspace() for c in value):
        raise VersionsError(f"{label} must be a non-empty exact pin")
    if value.lower() in {"latest", "stable", "main", "master", "edge"} or "*" in value:
        raise VersionsError(f"{label} must be an exact production pin")
    return value


def load_versions(path: Path = DEFAULT_VERSIONS_PATH, *, require_components: bool = False) -> VersionsManifest:
    try:
        data = _toml(path, "versions manifest")
    except ValueError as exc:
        raise VersionsError(str(exc)) from exc
    if data.get("schema_version") != 1:
        raise VersionsError("versions manifest requires schema_version = 1")
    project = data.get("vaultwarden_oci")
    components = data.get("components", {})
    if not isinstance(project, dict) or not isinstance(components, dict):
        raise VersionsError("versions manifest requires [vaultwarden_oci] and optional [components]")
    unknown = sorted(set(components) - {"vaultwarden", "caddy", "caddy_dns_cloudflare", "caddy_cloudflare_ip", "caddy_combine_ip_ranges", "caddy_ratelimit"})
    if unknown:
        raise VersionsError("unknown component pin(s): " + ", ".join(unknown))

    def component(key: str) -> str:
        value = components.get(key)
        if value is None and not require_components:
            return ""
        return _pin(value, f"components.{key}")

    # Preserve immutable historical manifests without rewriting them. A
    # nonempty replacement set must be one complete reviewed profile, never
    # a partial security correction or an arbitrary module substitution.
    patches = data.get("caddy_module_replacements", {})
    prior = {"golang.org/x/net", "github.com/klauspost/compress"}
    current = prior | {
        "github.com/go-chi/chi/v5", "github.com/smallstep/certificates",
        "go.opentelemetry.io/otel", "go.opentelemetry.io/otel/log",
        "go.opentelemetry.io/otel/metric", "go.opentelemetry.io/otel/sdk",
        "go.opentelemetry.io/otel/sdk/log", "go.opentelemetry.io/otel/sdk/metric",
        "go.opentelemetry.io/otel/trace",
    }
    if (not isinstance(patches, dict)
            or (patches and set(patches) not in (prior, current))
            or any(not isinstance(value, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", value)
                   for value in patches.values())):
        raise VersionsError("caddy_module_replacements requires a complete reviewed exact-version profile")
    alpine = data.get("caddy_alpine_packages", {})
    origins = ({"busybox", "busybox-binsh", "ssl_client"}, {"libcrypto3", "libssl3"}, {"zlib"})
    if ("caddy_alpine_packages" in data and (
            not isinstance(alpine, dict) or set(alpine) != set.union(*origins)
            or any(not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+-r[0-9]+", value)
                   for value in alpine.values())
            or any(len({alpine[name] for name in names}) != 1 for names in origins))):
        raise VersionsError("caddy_alpine_packages requires the complete reviewed Alpine runtime package profile")
    return VersionsManifest(
        1,
        _pin(project.get("version"), "vaultwarden_oci.version"),
        component("vaultwarden"),
        component("caddy"),
        component("caddy_dns_cloudflare"),
        component("caddy_cloudflare_ip"),
        component("caddy_combine_ip_ranges"),
        component("caddy_ratelimit"),
        tuple(sorted(patches.items())),
        tuple(sorted(alpine.items())),
    )


def normalize_architecture(machine: str) -> str:
    value = _ARCH.get(machine.strip().lower())
    if value is None:
        raise UnsupportedArchitecture(f"unsupported architecture {machine!r}; use amd64/x86_64 or arm64/aarch64")
    return value


def run_command(argv: Sequence[str], *, env: Mapping[str, str] | None = None, cwd: Path | None = None) -> CommandResult:
    if isinstance(argv, (str, bytes)):
        raise TypeError("argv must be a sequence of strings")
    args = tuple(argv)
    if not args or not all(isinstance(item, str) for item in args):
        raise ValueError("argv must contain at least one string")
    try:
        completed = subprocess.run(
            list(args),
            check=False,
            capture_output=True,
            text=True,
            shell=False,
            env=dict(env) if env is not None else None,
            cwd=str(cwd) if cwd else None,
        )
    except FileNotFoundError as exc:
        return CommandResult(args, "not_found", None, "", str(exc))
    return CommandResult(
        args,
        "success" if completed.returncode == 0 else "nonzero",
        completed.returncode,
        completed.stdout,
        completed.stderr,
    )


def _lock_directory_is_canonical(path: Path) -> bool:
    # Includes the relocated installer layout used by isolated acceptance.
    return path.parent.name == GLOBAL_LOCK_PATH.parent.name and path.parent.parent.name == "run"


def _validate_lock_directory(info: os.stat_result, path: Path) -> None:
    mode = stat.S_IMODE(info.st_mode)
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != _lock_euid()
            or mode & 0o022 or (_lock_directory_is_canonical(path)
                                  and (mode != 0o700 or info.st_gid != os.getegid()))):
        raise RuntimeError(f"unsafe mutation lock directory {path.parent}")


def _validate_lock_file(info: os.stat_result, path: Path) -> None:
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != _lock_euid()
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600
            or (_lock_directory_is_canonical(path) and info.st_gid != os.getegid())):
        raise RuntimeError(f"unsafe mutation lock file {path}")


def _check_lock_identity(path: Path, fd: int) -> None:
    _validate_lock_directory(path.parent.lstat(), path)
    current, held = path.lstat(), os.fstat(fd)
    _validate_lock_file(current, path)
    _validate_lock_file(held, path)
    if (current.st_dev, current.st_ino) != (held.st_dev, held.st_ino):
        raise RuntimeError("mutation lock path changed while acquiring or holding ownership")


def _open_mutation_lock(path: Path) -> int:
    """Provision only the immediate volatile directory; never replace an inode.

    The canonical /run anchor must already be trusted. Directory-relative
    opens avoid following an attacker-controlled final directory or lock
    symlink, and existing unsafe objects are refused, not repaired.
    """
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = None
    try:
        anchor = os.open(path.parent.parent, directory_flags)
        try:
            if _lock_directory_is_canonical(path):
                info = os.fstat(anchor)
                if info.st_uid != _lock_euid() or stat.S_IMODE(info.st_mode) & 0o022:
                    raise RuntimeError(f"unsafe mutation lock anchor {path.parent.parent}")
            try:
                os.mkdir(path.parent.name, 0o700, dir_fd=anchor)
            except FileExistsError:
                pass
            directory = os.open(path.parent.name, directory_flags, dir_fd=anchor)
            try:
                _validate_lock_directory(os.fstat(directory), path)
                flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
                try:
                    fd = os.open(path.name, flags | os.O_CREAT | os.O_EXCL, 0o600,
                                 dir_fd=directory)
                except FileExistsError:
                    _validate_lock_file(os.stat(path.name, dir_fd=directory,
                                                follow_symlinks=False), path)
                    fd = os.open(path.name, flags, dir_fd=directory)
                _check_lock_identity(path, fd)
                return fd
            finally:
                os.close(directory)
        finally:
            os.close(anchor)
    except BaseException as exc:
        if fd is not None:
            os.close(fd)
        if isinstance(exc, OSError):
            raise RuntimeError(f"cannot open mutation lock {path}: {exc}") from exc
        raise


def ensure_mutation_lock_path(path: Path = GLOBAL_LOCK_PATH) -> Path:
    """Installer/update preflight uses the same lock provisioning authority."""
    fd = _open_mutation_lock(path.absolute())
    os.close(fd)
    return path


@contextmanager
def mutation_lock(
    path: Path = GLOBAL_LOCK_PATH, *, wait_seconds: float = 0, allow_nested: bool = False,
) -> Iterator[None]:
    """Acquire the existing exclusive lock; normal interactive calls never wait.

    The bounded wait is selected only by the scheduled owner. Waiting occurs
    before it reads policy or starts a mutation, not by retrying a partially
    executed operation. Scheduled orchestration explicitly opts into nested
    reuse when taking the outer lock; normal callers retain strict exclusion.
    """
    path = path.absolute()
    if not math.isfinite(wait_seconds) or wait_seconds < 0:
        raise ValueError("mutation lock wait must be a finite non-negative number")
    owner = (os.getpid(), threading.get_ident(), str(path.absolute()))
    inherited = _MUTATION_LOCKS.get(owner)
    if inherited is not None:
        fd, nested_allowed = inherited
        if not nested_allowed:
            raise LockBusyError(f"another mutating vwctl operation holds {path}")
        _check_lock_identity(path, fd)
        yield
        return
    fd = _open_mutation_lock(path)
    acquired = False
    try:
        deadline = time.monotonic() + wait_seconds
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                _check_lock_identity(path, fd)
                _MUTATION_LOCKS[owner] = (fd, allow_nested)
                break
            except BlockingIOError as exc:
                if not wait_seconds:
                    raise LockBusyError(f"another mutating vwctl operation holds {path}") from exc
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LockBusyError(
                        f"timed out after {wait_seconds:g}s waiting for mutation lock {path}; "
                        "the scheduled operation was not started"
                    ) from exc
                time.sleep(min(0.1, remaining))
        yield
    finally:
        if os.getpid() == owner[0]:
            if acquired:
                _MUTATION_LOCKS.pop(owner, None)
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)


def read_os_release(path: Path = OS_RELEASE_PATH) -> dict[str, str]:
    values: dict[str, str] = {}
    with path.open("r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key] = value.strip().strip("\"'")
    return values


def validate_supported_ubuntu_release(values: Mapping[str, str]) -> tuple[str, str]:
    distro = values.get("ID", "").strip().lower()
    version = values.get("VERSION_ID", "").strip()
    expected_codename = SUPPORTED_UBUNTU_RELEASES.get(version)
    supported = ", ".join(
        f"Ubuntu {release} LTS ({codename})"
        for release, codename in SUPPORTED_UBUNTU_RELEASES.items()
    )
    if distro != "ubuntu" or expected_codename is None:
        raise UnsupportedHost(
            f"unsupported host {distro or 'unknown'} {version or 'unknown'}; supported hosts are {supported}"
        )

    codenames = [
        value.strip().lower()
        for value in (values.get("VERSION_CODENAME", ""), values.get("UBUNTU_CODENAME", ""))
        if value.strip()
    ]
    if not codenames:
        raise UnsupportedHost(
            f"unsupported Ubuntu {version} release metadata; codename {expected_codename!r} is required"
        )
    if any(codename != expected_codename for codename in codenames):
        observed = ", ".join(dict.fromkeys(codenames))
        raise UnsupportedHost(
            f"unsupported Ubuntu release metadata; {version} requires codename {expected_codename!r}, got {observed!r}"
        )
    return version, expected_codename


def doctor_checks(
    *,
    config_path: Path = DEFAULT_CONFIG_PATH,
    versions_path: Path = DEFAULT_VERSIONS_PATH,
    os_release_path: Path = OS_RELEASE_PATH,
    machine: str | None = None,
    persistent_state_verified: bool = True,
) -> list[DoctorCheck]:
    try:
        release = read_os_release(os_release_path)
        version, codename = validate_supported_ubuntu_release(release)
        os_check = DoctorCheck(
            "host.os",
            "PASS",
            f"supported Ubuntu {version} LTS ({codename})",
        )
    except (OSError, UnsupportedHost) as exc:
        os_check = DoctorCheck("host.os", "FAIL", str(exc))
    try:
        arch = normalize_architecture(machine if machine is not None else platform.machine())
        arch_check = DoctorCheck("host.architecture", "PASS", f"supported architecture {arch}")
    except UnsupportedArchitecture as exc:
        arch_check = DoctorCheck("host.architecture", "FAIL", str(exc))
    # pathlib.exists() has different OSError behaviour across supported
    # Python versions. Only proven absence is WARN; unreadable state is FAIL.
    try:
        config_path.stat()
    except FileNotFoundError:
        config_check = DoctorCheck("config.toml", "WARN", f"operator config is not present: {config_path}")
    except OSError:
        config_check = DoctorCheck("config.toml", "FAIL", "operator config cannot be inspected; run sudo vwctl doctor")
    else:
        try:
            validate_config(config_path)
            config_check = DoctorCheck("config.toml", "PASS", "config TOML is valid")
        except ConfigError as exc:
            config_check = DoctorCheck("config.toml", "FAIL", str(exc))
    try:
        manifest = load_versions(versions_path, require_components=True)
        versions_check = DoctorCheck("versions.toml", "PASS", f"exact runtime pins configured for {manifest.version}")
    except VersionsError as exc:
        versions_check = DoctorCheck("versions.toml", "FAIL", str(exc))
    from . import edge, notification, recovery, runtime, secrets

    notification_config = _notification_doctor_config(config_path)
    config = None
    secret_values = None
    try:
        config = runtime.load_config(config_path)
    except runtime.RuntimeConfigError:
        pass
    else:
        try:
            secret_paths = runtime.Paths(config=config_path).secret_paths()
            secrets.validate_custody(config.offline_recovery_recipient, paths=secret_paths)
            secret_values = secrets.decrypt(paths=secret_paths)
        except secrets.SecretsError:
            pass

    notification_checks = notification.doctor_checks(
        config=config if config is not None else notification_config,
        secret_values=secret_values,
        **({} if persistent_state_verified else {"state_verified": False}),
    )
    if config is None and notification_config is not None:
        provider_check = next(
            (check for check in notification_checks if check.check_id == "notification.provider"),
            None,
        )
        if provider_check is not None and provider_check.status == "FAIL":
            notification_checks = [
                DoctorCheck(check.check_id, "SKIP", "valid provider configuration is required")
                if check.check_id in {"notification.api_secret", "notification.smtp_fallback"}
                else check
                for check in notification_checks
            ]

    return [
        os_check,
        arch_check,
        config_check,
        versions_check,
        *runtime.doctor_checks(config_path=config_path, paths=runtime.Paths(config=config_path)),
        *notification_checks,
        *edge.doctor_checks(**({} if persistent_state_verified else {"state_verified": False})),
        *recovery.doctor_checks(**({} if persistent_state_verified else {"state_verified": False})),
    ]


def doctor_overall(checks: Sequence[DoctorCheck]) -> str:
    statuses = {check.status for check in checks}
    return "FAIL" if "FAIL" in statuses else "WARN" if "WARN" in statuses else "SKIP" if statuses and statuses <= {"SKIP"} else "PASS"


def doctor_payload(checks: Sequence[DoctorCheck]) -> dict[str, object]:
    return {"schema_version": 1, "overall": doctor_overall(checks), "checks": [check.as_dict() for check in checks]}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PROGRAM_NAME, description="VaultWarden-OCI operator CLI")
    parser.add_argument("--version", action="store_true")
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("menu", help="open the interactive administrator console")
    guide = commands.add_parser("guide", help="choose an available guided operation")
    guide.add_argument(
        "workflow", nargs="?", choices=("restore", "offsite", "recovery-kit", "setup", "backup", "verify", "retention", "security", "automation", "notifications", "update", "update-recovery", "host-maintenance", "reboot", "troubleshoot"),
        help="guide troubleshooting, setup, recovery, security, automation, updates or host maintenance",
    )

    config = commands.add_parser("config", help="validate or safely edit operator configuration")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    validate = config_commands.add_parser("validate")
    validate.add_argument("--file", required=True, type=Path)
    config_commands.add_parser("locations", help="view managed file locations without reading credentials")
    config_commands.add_parser("edit", help="edit the installed config and commit only a valid candidate")

    commands.add_parser("versions")
    for action in ("start", "stop", "restart"):
        commands.add_parser(action)
    status = commands.add_parser("status")
    status.add_argument("--json", action="store_true", help="stable structured appliance status")

    readiness = commands.add_parser("readiness", help="read-only local deployment foundations and evidence limits")
    readiness.add_argument("--json", action="store_true")
    commands.add_parser("handover", help="read-only sanitized administrator handover and evidence limits")

    logs = commands.add_parser("logs")
    logs.add_argument("service", nargs="?", choices=("vaultwarden", "caddy"))
    logs.add_argument("--tail", type=int, default=200)
    doctor = commands.add_parser("doctor")
    doctor.add_argument("--json", action="store_true")
    diagnose = commands.add_parser(
        "diagnose", help="read-only Quick, Complete or subsystem operator diagnostics"
    )
    diagnose.add_argument("--mode", choices=("quick", "complete"))
    diagnose.add_argument(
        "--subsystem",
        choices=("website", "application", "storage", "backup", "email", "automation", "update"),
    )
    diagnose.add_argument("--json", action="store_true", help="stable structured diagnostic report")
    diagnostic_output = diagnose.add_mutually_exclusive_group()
    diagnostic_output.add_argument("--output", type=Path, help="create one protected sanitized text report")
    diagnostic_output.add_argument(
        "--support-bundle", action="store_true",
        help="create the existing bounded sanitized support bundle instead",
    )

    backup = commands.add_parser("backup", help="create and verify one encrypted .vwrec recovery point")
    backup.add_argument("--remote", help="override configured rclone REMOTE:folder for this backup only")
    restore = commands.add_parser("restore", help="restore one encrypted .vwrec recovery point")
    source = restore.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="local .vwrec recovery artifact")
    source.add_argument("--from-remote", help="rclone REMOTE:path/to/file.vwrec")
    restore.add_argument("--identity", required=True, type=Path, help="offline Age private identity file")
    restore.add_argument("--start", action="store_true", help="start and health-gate services after promotion")
    recovery_cmd = commands.add_parser("recovery", help="explicit recovery retention operations")
    recovery_commands = recovery_cmd.add_subparsers(dest="recovery_command", required=True)
    prune = recovery_commands.add_parser("prune", help="plan or execute explicit remote recovery pruning")
    prune.add_argument("--remote", required=True, help="rclone REMOTE:path containing recovery points")
    prune.add_argument("--keep-last", required=True, type=int)
    prune.add_argument("--confirm", action="store_true", help="execute the displayed deletion decision")

    edge_cmd = commands.add_parser("edge", help="Cloudflare origin edge policy")
    edge_commands = edge_cmd.add_subparsers(dest="edge_command", required=True)
    edge_commands.add_parser("refresh", help="refresh validated Cloudflare CIDRs and apply origin policy")

    dns_cmd = commands.add_parser("dns", help="inspect or synchronize the configured Cloudflare DNS record")
    dns_commands = dns_cmd.add_subparsers(dest="dns_command", required=True)
    dns_commands.add_parser("status", help="show current public IPv4 and Cloudflare A-record state")
    dns_update = dns_commands.add_parser("update", help="synchronize the existing proxied A record to this host")
    dns_update.add_argument("--dry-run", action="store_true", help="report whether the A record would change without mutation")
    dns_update.add_argument("--timer", action="store_true", help=argparse.SUPPRESS)

    crowdsec = commands.add_parser("crowdsec", help="CrowdSec Security Engine and Cloudflare remediation")
    crowdsec_commands = crowdsec.add_subparsers(dest="crowdsec_command", required=True)
    crowdsec_commands.add_parser("setup", help="install/configure the supported CrowdSec path")
    remediation = crowdsec_commands.add_parser("remediation-start", help="explicitly start one Cloudflare remediation invocation")
    remediation.add_argument(
        "--auto-fail-open", action="store_true",
        help="experimental opt-in: set and independently verify Cloudflare Route Fail Open using an undocumented API field",
    )
    crowdsec_commands.add_parser(
        "ensure-fail-open",
        help="experimental opt-in: set/read back exact current bouncer Route Fail Open without restarting the Worker",
    )
    crowdsec_commands.add_parser(
        "remediation-stop",
        help="explicitly stop Worker and verify Cloudflare cleanup before normalizing upstream SIGTERM exit",
    )
    crowdsec_commands.add_parser("boot-reconcile", help=argparse.SUPPRESS)
    for action in ("boot-enable", "boot-disable"):
        boot = crowdsec_commands.add_parser(action, help="explicitly opt into or disable future one-shot Worker boot reconciliation")
        boot.add_argument("--yes", action="store_true", help="confirm future boot behavior; never starts or stops the current Worker")
    crowdsec_commands.add_parser("confirm-fail-open", help="operator-confirm the current Worker Route is set to Fail Open")
    crowdsec_commands.add_parser("status", help="show CrowdSec engine and Cloudflare remediation health")
    crowdsec_commands.add_parser("decisions", help="list active CrowdSec decisions")
    unban = crowdsec_commands.add_parser("unban", help="remove CrowdSec decisions for one IP")
    unban.add_argument("ip")
    crowdsec_commands.add_parser("prepare-remediation", help=argparse.SUPPRESS)
    crowdsec_commands.add_parser("consume-start-token", help=argparse.SUPPRESS)

    secrets_cmd = commands.add_parser("secrets", help="validate or safely edit the encrypted SOPS authority")
    secrets_commands = secrets_cmd.add_subparsers(dest="secrets_command", required=True)
    secrets_commands.add_parser("validate")
    secrets_commands.add_parser("edit")

    notification_cmd = commands.add_parser("notification", help="test supported operational email routes")
    notification_commands = notification_cmd.add_subparsers(dest="notification_command", required=True)
    notification_test = notification_commands.add_parser("test")
    notification_test.add_argument("--smtp", action="store_true", help="test direct authenticated SMTP only")
    notification_test.add_argument("--expected-config-sha256", help=argparse.SUPPRESS)

    timers = commands.add_parser("timers", help="show required systemd timer and triggered-service health")
    timers.add_argument("--json", action="store_true")
    automation = commands.add_parser("automation", help="explicitly activate or suspend existing systemd schedules")
    automation_commands = automation.add_subparsers(dest="automation_command", required=True)
    automation_status = automation_commands.add_parser("status", help="read target, timer and service execution evidence")
    automation_status.add_argument("--json", action="store_true")
    for action in ("enable", "suspend"):
        change = automation_commands.add_parser(action)
        change.add_argument("--yes", action="store_true", help="confirm the scheduling change after reviewing its impact")
        if action == "enable":
            change.add_argument("--expected-config-sha256", help=argparse.SUPPRESS)
    bundle = commands.add_parser("support-bundle", help="create bounded sanitized support diagnostics")
    bundle.add_argument("--output", type=Path)

    notify = commands.add_parser("notify", help=argparse.SUPPRESS)
    notify.add_argument("--event", required=True)
    return parser


def _versions() -> int:
    try:
        v = load_versions(require_components=True)
    except VersionsError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(
        f"vaultwarden-oci {v.version}; vaultwarden {v.vaultwarden}; "
        f"caddy {v.caddy}; caddy-dns/cloudflare {v.caddy_dns_cloudflare}; "
        f"trusted-proxy {v.caddy_cloudflare_ip}; combine-ip-ranges {v.caddy_combine_ip_ranges}; "
        f"rate-limit {v.caddy_ratelimit}"
    )
    for module, version in v.caddy_module_replacements:
        print(f"Caddy build security pin: {module} {version}")
    for name, version in v.caddy_alpine_packages:
        print(f"Caddy Alpine runtime security pin: {name} {version}")
    return 0


def _notification_test(*, smtp_only: bool, expected_identity: str | None = None) -> int:
    if expected_identity is None:
        return _send_notification_test(smtp_only=smtp_only)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_identity):
        print("FAIL: notification consent identity is invalid; no test sent", file=sys.stderr)
        return 2
    from . import automation

    try:
        # Configuration/SOPS editors use the same lock. Keep the reviewed
        # recipient, provider and credentials stable through exactly one send;
        # all human consent and mailbox prompts remain outside this owner.
        with mutation_lock():
            if automation.configuration_identity() != expected_identity:
                print("HOLD: notification configuration changed since consent; no test sent", file=sys.stderr)
                return 2
            return _send_notification_test(smtp_only=smtp_only)
    except (LockBusyError, OSError) as exc:
        print(f"FAIL: notification consent could not be verified: {exc}", file=sys.stderr)
        return 1


def _send_notification_test(*, smtp_only: bool) -> int:
    from . import notification, runtime, secrets

    try:
        config = runtime.load_config()
        values = secrets.load(config.offline_recovery_recipient)
        recipient = config.notification_to_email or config.acme_email
        subject = "[VaultWarden-OCI] notification test"
        text = "VaultWarden-OCI day-2 notification test.\n"
        if not smtp_only:
            result = notification.deliver(
                event_id="operator-test",
                config=config,
                secrets=values,
                subject=subject,
                text=text,
            )
            print(f"{'PASS' if result.outcome == 'success' else 'FAIL'}: route={result.transport} category={result.category}")
            return 0 if result.outcome == "success" else 1
        context = notification.message_context(
            from_email=config.smtp_from_email,
            from_name=config.smtp_from_name,
            to_email=recipient,
            subject=subject + " (direct SMTP)",
            text=text,
        )
        result = notification.send_smtp(config=config, secrets=values, context=context)
        print(f"{'PASS' if result.ok else 'FAIL'}: direct SMTP category={result.category} reason={result.reason}")
        return 0 if result.ok else 1
    except (runtime.RuntimeConfigError, secrets.SecretsError, notification.NotificationError, OSError) as exc:
        print(f"FAIL: notification test failed: {exc}", file=sys.stderr)
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.version:
        try:
            print(f"{PROGRAM_NAME} {load_versions().version}")
            return 0
        except VersionsError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command is None:
        _parser().print_help()
        return 0
    if args.command in {"menu", "guide"}:
        from . import dashboard

        if args.command == "menu":
            return dashboard.main([])
        return dashboard.guide([] if args.workflow is None else [args.workflow])
    if args.command == "config":
        from . import runtime
        try:
            if args.config_command == "locations":
                return runtime.managed_file_locations()
            if args.config_command == "edit":
                runtime.edit_config()
                print("PASS: validated config committed")
                print("ACTION: run 'vwctl doctor' and restart when ready to apply runtime changes")
            else:
                validate_config(args.file)
                print(f"PASS: valid config TOML: {args.file}")
            return 0
        except (ConfigError, runtime.RuntimeConfigError, LockBusyError, RuntimeError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "secrets":
        from . import runtime, secrets
        try:
            config = runtime.load_config()
            paths = runtime.Paths().secret_paths()
            if args.secrets_command == "edit":
                secrets.edit_encrypted(config.offline_recovery_recipient, paths=paths)
                print("PASS: validated encrypted SOPS document committed")
                print("ACTION: run 'vwctl doctor' and restart when ready to apply runtime changes")
            else:
                secrets.validate_encrypted(config.offline_recovery_recipient, paths=paths)
                print("PASS: SOPS custody, decryption, required values, and admin-protection pairing are valid")
            return 0
        except (runtime.RuntimeConfigError, secrets.SecretsError, LockBusyError, RuntimeError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "versions":
        return _versions()
    if args.command in {"start", "stop", "restart"}:
        from . import runtime, secrets
        try:
            runtime.lifecycle(args.command)
            print(f"PASS: {args.command} completed")
            return 0
        except (
            runtime.RuntimeConfigError,
            runtime.RuntimeOperationError,
            secrets.SecretsError,
            LockBusyError,
            VersionsError,
        ) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "status":
        if args.json:
            from . import operations
            return operations.status_command()
        from . import edge, notification, recovery, runtime, storage
        overall, rows = runtime.status()
        for row in rows:
            print(f"{row['service']}: {row['state']} (health={row['health']})")
        try:
            storage.verify()
        except (storage.StorageError, OSError):
            # Preserve the legacy health-service boundary for a verified mount,
            # but never consume apparent success from the boot filesystem.
            print("storage.dedicated: FAIL (dedicated storage is not verified)")
            for kind in ("local", "offsite"):
                print(f"recovery-{kind}: unknown (verified_at=-)")
            notification_row = {"state": "unknown", "transport": "-", "detail": "dedicated storage is not verified"}
            edge_checks = edge.doctor_checks(state_verified=False)
            overall = "degraded" if overall in {"running", "stopped"} else overall
        else:
            for row in recovery.status_rows():
                print(f"recovery-{row['kind']}: {row['state']} (verified_at={row['verified_at']})")
            notification_row = notification.status_row()
            edge_checks = edge.doctor_checks()
        for check in edge_checks:
            print(f"{check.check_id}: {check.status} ({check.message})")
        print(
            f"notification: {notification_row['state']} "
            f"(transport={notification_row['transport']}, detail={notification_row['detail']})"
        )
        if notification_row["state"] == "failure" and overall in {"running", "stopped"}:
            overall = "degraded"
        if any(check.status == "FAIL" for check in edge_checks) and overall in {"running", "stopped"}:
            overall = "degraded"
        print(f"Overall: {overall}")
        return 0 if overall in {"running", "stopped"} else 1
    if args.command == "readiness":
        from . import operations
        return operations.readiness_command(machine=args.json)
    if args.command == "handover":
        from . import handover
        return handover.command()
    if args.command == "timers":
        from . import operations
        return operations.timers_command(machine=args.json)
    if args.command == "automation":
        from . import automation, operations
        if args.automation_command == "status":
            return operations.automation_command(machine=args.json)
        if not args.yes:
            print("HOLD: use vwctl guide automation to review impact, or explicitly confirm with --yes. No change requested.")
            return 2
        try:
            if args.automation_command == "enable":
                automation.enable(expected_identity=args.expected_config_sha256)
            else:
                automation.suspend()
            return 0
        except (EOFError, KeyboardInterrupt):
            print("HOLD: interrupted; inspect target, timers and jobs. Completed changes may remain applied.")
            return 2
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            print(f"FAIL: automation state not established: {exc}", file=sys.stderr)
            return 1
    if args.command == "support-bundle":
        from . import operations
        try:
            operations.support_bundle(args.output)
            return 0
        except (operations.OperationsError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "notification":
        return _notification_test(smtp_only=args.smtp, expected_identity=args.expected_config_sha256)
    if args.command == "logs":
        if not 1 <= args.tail <= 10000:
            print("FAIL: --tail must be between 1 and 10000", file=sys.stderr)
            return 2
        from . import runtime
        code, results = runtime.logs(args.service, tail=args.tail)
        for name, result in results:
            print(f"== {name} ==")
            if result.stdout:
                print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
            if result.stderr:
                print(result.stderr, file=sys.stderr, end="" if result.stderr.endswith("\n") else "\n")
        return code
    if args.command == "backup":
        from . import offsite, recovery, runtime
        try:
            return offsite.backup(override=args.remote)
        except (offsite.OffsiteError, recovery.RecoveryError, runtime.RuntimeConfigError, LockBusyError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "restore":
        from . import recovery
        try:
            if args.file is not None:
                manifest = recovery.restore_recovery(args.file, args.identity, start=args.start)
            else:
                manifest = recovery.restore_from_remote(args.from_remote, args.identity, start=args.start)
            print(f"PASS: restored .vwrec recovery created {manifest['created_at']}")
            if not args.start:
                print("ACTION: services remain stopped; run 'vwctl start' when you are ready to bring the restored service online")
            return 0
        except (recovery.RecoveryError, LockBusyError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "recovery":
        from . import recovery
        try:
            if args.recovery_command == "prune":
                decision = recovery.prune_remote(
                    args.remote,
                    args.keep_last,
                    confirm=args.confirm,
                )
                print("Keep:")
                for name in decision.keep:
                    print(f"  {name}")
                print("Delete:")
                for name in decision.delete:
                    print(f"  {name}")
                if decision.delete and not args.confirm:
                    print("PLAN ONLY: pass --confirm to execute these explicit deletions")
                elif args.confirm:
                    print("PASS: explicit remote pruning completed")
                return 0
        except (recovery.RecoveryError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "edge":
        from . import edge
        try:
            if args.edge_command == "refresh":
                with mutation_lock():
                    policy = edge.refresh_origin_policy()
                print(
                    f"PASS: Cloudflare edge policy source={policy.source} "
                    f"ipv4={len(policy.ipv4)} ipv6={len(policy.ipv6)}"
                )
                return 0
        except (edge.EdgeError, LockBusyError, OSError, RuntimeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "dns":
        from . import dns_publication, runtime, secrets
        try:
            if args.dns_command == "status":
                state = dns_publication.status()
                print(
                    f"dns: domain={state.domain} public_ipv4={state.public_ipv4} "
                    f"record_ipv4={state.record_ipv4} proxied={'true' if state.proxied else 'false'} "
                    f"in_sync={'true' if state.in_sync else 'false'}"
                )
                return 0 if state.in_sync else 1
            if getattr(args, "timer", False):
                timer_result = dns_publication.update_for_timer()
                if timer_result.update is None:
                    print(
                        "WARN: transient DNS synchronization failure "
                        f"{timer_result.consecutive_transient_failures}/"
                        f"{dns_publication._TRANSIENT_FAILURE_THRESHOLD}; "
                        f"OnFailure notification deferred: {timer_result.transient_error}"
                    )
                    return 0
                result = timer_result.update
            else:
                result = dns_publication.update(dry_run=args.dry_run)
            before = result.before
            if not result.changed:
                print(
                    f"PASS: DNS already current: {before.domain} -> {before.public_ipv4} "
                    "(proxied=true)"
                )
            elif not result.applied:
                print(
                    f"PLAN: DNS update required: {before.domain} "
                    f"{before.record_ipv4} -> {before.public_ipv4} (proxied=true)"
                )
            else:
                print(
                    f"PASS: DNS updated and verified: {result.after.domain} "
                    f"{before.record_ipv4} -> {result.after.record_ipv4} (proxied=true)"
                )
            return 0
        except LockBusyError as exc:
            if getattr(args, "timer", False):
                print(f"SKIP: DNS synchronization deferred because another vwctl mutation owns the lock: {exc}")
                return 0
            print(f"FAIL: DNS operation failed: {exc}", file=sys.stderr)
            return 1
        except (
            dns_publication.DNSError,
            runtime.RuntimeConfigError,
            secrets.SecretsError,
            RuntimeError,
            OSError,
        ) as exc:
            print(f"FAIL: DNS operation failed: {exc}", file=sys.stderr)
            return 1
    if args.command == "crowdsec":
        from . import edge, secrets
        try:
            if args.crowdsec_command == "setup":
                edge.setup_crowdsec()
                print("PASS: CrowdSec Security Engine and Cloudflare remediation boundary configured")
                print("ACTION: run 'vwctl crowdsec remediation-start' to create one explicit Worker Route invocation")
                return 0
            if args.crowdsec_command == "remediation-start":
                edge.start_remediation()
                print("PASS: CrowdSec Cloudflare remediation started for one explicit service invocation")
                if args.auto_fail_open:
                    from . import cloudflare_route_mode

                    proof = cloudflare_route_mode.ensure_fail_open()
                    print(
                        "PASS: Cloudflare Route Fail Open verified by independent API readback "
                        f"for current invocation; route={proof.route_id[:8]}; "
                        f"updated={'yes' if proof.changed else 'no'}"
                    )
                else:
                    print("ACTION: set current bouncer-created Worker Route to Fail Open in Cloudflare and run 'vwctl crowdsec confirm-fail-open', or use the opt-in 'vwctl crowdsec ensure-fail-open'")
                return 0
            if args.crowdsec_command == "ensure-fail-open":
                from . import cloudflare_route_mode

                proof = cloudflare_route_mode.ensure_fail_open()
                print(
                    "PASS: Cloudflare Route Fail Open verified by independent API readback "
                    f"for current invocation; route={proof.route_id[:8]}; "
                    f"updated={'yes' if proof.changed else 'no'}"
                )
                return 0
            if args.crowdsec_command == "remediation-stop":
                from . import crowdsec_stop

                result = crowdsec_stop.stop()
                print(
                    "PASS: controlled Worker stop, process absent, Cloudflare Route cleanup verified; "
                    f"upstream_exit={result.original_exit_status}; "
                    f"failed_state_normalized={'yes' if result.normalized else 'no'}"
                )
                return 0
            if args.crowdsec_command == "boot-reconcile":
                from . import crowdsec_boot

                result = crowdsec_boot.reconcile()
                print(
                    "PASS: boot-scoped CrowdSec Worker and Cloudflare Route verified; "
                    f"invocation={result.invocation_id}; "
                    f"started={'yes' if result.started else 'no'}; "
                    f"updated={'yes' if result.cloudflare_route_updated else 'no'}"
                )
                return 0
            if args.crowdsec_command in {"boot-enable", "boot-disable"}:
                from . import crowdsec_boot

                if not args.yes:
                    print("HOLD: review vwctl guide security or explicitly confirm future boot behavior with --yes. No change requested.")
                    return 2
                result = crowdsec_boot.configure(enabled=args.crowdsec_command == "boot-enable")
                print(f"PASS: optional future Worker boot reconciliation {'enabled' if result.enabled else 'disabled'}; current Worker was not restarted or stopped.")
                return 0
            if args.crowdsec_command == "confirm-fail-open":
                edge.confirm_fail_open()
                print("PASS: operator Fail Open confirmation recorded for the current CrowdSec Cloudflare invocation")
                return 0
            if args.crowdsec_command == "prepare-remediation":
                edge.prepare_remediation(config_path=DEFAULT_CONFIG_PATH)
                return 0
            if args.crowdsec_command == "consume-start-token":
                edge.consume_remediation_start_token()
                return 0
            if args.crowdsec_command == "status":
                checks = edge.doctor_checks()
                for check in checks:
                    if check.check_id.startswith("crowdsec."):
                        print(f"[{check.status}] {check.check_id}: {check.message}")
                return 1 if any(c.status == "FAIL" and c.check_id.startswith("crowdsec.") for c in checks) else 0
            if args.crowdsec_command == "decisions":
                result = edge.crowdsec_decisions()
                if result.stdout:
                    print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
                if result.stderr:
                    print(result.stderr, file=sys.stderr, end="" if result.stderr.endswith("\n") else "\n")
                return 0 if result.ok else 1
            if args.crowdsec_command == "unban":
                address = edge.crowdsec_unban(args.ip)
                print(f"PASS: removed CrowdSec decisions for {address}")
                return 0
        except (edge.EdgeError, secrets.SecretsError, ConfigError, LockBusyError, RuntimeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    if args.command == "notify":
        from . import alerts

        return alerts.notify(args.event)
    if args.command == "doctor":
        checks = doctor_checks()
        payload = doctor_payload(checks)
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            for check in checks:
                print(f"[{check.status}] {check.check_id}: {check.message}")
            print(f"Overall: {payload['overall']}")
        return 1 if payload["overall"] == "FAIL" else 0
    if args.command == "diagnose":
        from . import diagnostics

        return diagnostics.command(
            mode=args.mode,
            subsystem=args.subsystem,
            machine=args.json,
            output=args.output,
            support_bundle=args.support_bundle,
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
