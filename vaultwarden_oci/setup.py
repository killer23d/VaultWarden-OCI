"""Supported blank-VM first-run setup orchestration."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets as pysecrets
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.parse
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import cli, durability, host_packages, install, operator_settings, secrets as secret_owner, sevenzip_secure, storage
from .update_versions import RESOLVED_STATE, UpdateError, frozen_versions_toml, record_frozen, resolve_latest, resolve_pinned

SOPS_VERSION = "3.13.3"
SOPS_URL = "https://github.com/getsops/sops/releases/download/v{version}/sops-v{version}.linux.{arch}"
SOPS_SHA256 = {
    "amd64": "e5bec3346a873ae91d871550f3e698c1aad962aff462a080e40f25fde17fef6b",
    "arm64": "53b0abacd38ef1b12a66d6c100956691b9cefce018d91f81e73ddf7438b94d77",
}
AGE_VERSION = "1.4.0"
AGE_URL = "https://github.com/FiloSottile/age/releases/download/v{version}/age-v{version}-linux-{arch}.tar.gz"
AGE_ASSETS = {
    "amd64": {
        "archive": "63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd",
        "age": "6626cb0c408c915ed7a0142e07a372407b7026acc851ae9850bdfed17f5707af",
        "age-keygen": "bcc001aa922dd062ebc8a83385abac101737e3cab7e7efc316097c374fabb7e3",
        "age-inspect": "8335bc01e1aafbcb18d58d6e83ba0ba261fa2aad891736e5a07627fb694c486f",
    },
    "arm64": {
        "archive": "2d6f8a8c3eb30f365103993601a71fce71e57eeccf6a4c43c42192f899eab436",
        "age": "e4421cf4609c8a83ed592883e4db33e52749652dd112278acadd86af89cbebec",
        "age-keygen": "d39bd4691bbde42d45650bde691c672ee01fae0462fe719a6ed223441622a523",
        "age-inspect": "232988af0a352354d7255e634f395864318b83f2efe181c725b3a3a8eef6f55a",
    },
}
SEVENZIP_VERSION = "26.06"
# Official ip7z release asset SHA-256 and the exact 7zz member SHA-256.
SEVENZIP_ASSETS = {
    "amd64": ("7z2606-linux-x64.tar.xz", "2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e", "f94066e93f9a807547a3bff1021b3ec79d5ea4f57dfead018e9698182ad283b5"),
    "arm64": ("7z2606-linux-arm64.tar.xz", "edcc408aacce77da5223728f2eceb5e9f6dc713b8a9df934ad21e2a7f7560627", "798bf71d3e2c33ae098c32965b9868e1b4ae8bfaeeba9bed06d9eabceffcd1a4"),
}
DOCKER_KEY = "https://download.docker.com/linux/ubuntu/gpg"
DOCKER_SOURCE = Path("/etc/apt/sources.list.d/docker.sources")
DOCKER_KEYRING = Path("/etc/apt/keyrings/docker.asc")
CONFIG = Path("/etc/vaultwarden-oci/config.toml")
AGE_KEY = Path("/etc/vaultwarden-oci/age-key.txt")
ENCRYPTED = Path("/etc/vaultwarden-oci/secrets.sops.yaml")
# Written once first-run credentials exist; afterwards nothing may be regenerated.
CREDENTIALS_ESTABLISHED = Path("/etc/vaultwarden-oci/credentials-established")
SETUP_LOCK_PATH = cli.GLOBAL_LOCK_PATH
CUSTODY_UID = 0
_EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")


class SetupError(RuntimeError):
    pass


class UI:
    def __init__(self, *, color: bool): self.color = color
    def _line(self, label: str, text: str, code: str, *, file=None) -> None:
        prefix = f"\033[{code}m{label}\033[0m" if self.color else label
        print(f"{prefix} {text}", file=file or sys.stdout)
    def header(self, text: str) -> None: print(f"\n== {text} ==")
    def ok(self, text: str, *, file=None) -> None: self._line("PASS", text, "32", file=file)
    def warn(self, text: str, *, file=None) -> None: self._line("WARN", text, "33", file=file)
    def info(self, text: str, *, file=None) -> None: self._line("INFO", text, "36", file=file)
    def action(self, text: str, *, file=None) -> None: self._line("ACTION", text, "34", file=file)
    def fail(self, text: str, *, file=None) -> None: self._line("FAIL", text, "31", file=file)


def _run(
    argv: Sequence[str], *, input_text: str | None = None, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        tuple(argv), check=False, capture_output=True, text=True, input=input_text,
        env=dict(env) if env is not None else None,
    )


def _must(
    argv: Sequence[str], label: str, *, input_text: str | None = None, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    result = _run(argv, input_text=input_text, env=env)
    if result.returncode != 0:
        # Crypto subprocess output can contain credential or identity material.
        if str(argv[0]) in {str(secret_owner.AGE_BINARY), str(secret_owner.AGE_KEYGEN_BINARY),
                           str(secret_owner.AGE_INSPECT_BINARY), str(secret_owner.SOPS_BINARY)}:
            raise SetupError(f"{label} failed (exit {result.returncode})")
        detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise SetupError(f"{label} failed: {detail}")
    return result


def _warn_host_maintenance(ui: UI) -> None:
    """Advisory only: inspect cached apt state without refreshing or upgrading."""
    ui.header("Ubuntu package maintenance")
    ui.action("Before installing, run sudo apt-get update and sudo apt-get --with-new-pkgs --no-remove upgrade; resolve failures first.")
    if Path("/var/run/reboot-required").exists():
        ui.warn("Ubuntu reports a reboot is required. Complete the planned reboot before first start.")
    try:
        result = subprocess.run(
            host_packages.upgrade_command(simulate=True, cached=True),
            check=False, capture_output=True, text=True,
            env={**os.environ, "LC_ALL": "C"}, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        ui.warn("Cached Ubuntu package preview unavailable; verify package updates manually.")
        return
    try:
        if result.returncode != 0:
            raise ValueError("APT simulation failed")
        preview = host_packages.parse_preview(result.stdout)
    except ValueError:
        ui.warn("Cached Ubuntu package preview unavailable or unsafe; verify package updates manually.")
        return
    if preview.available or preview.held:
        ui.warn(f"Cached package preview: {preview.upgraded} upgrades, {preview.added} new, {preview.held} not upgraded; review before installation.")
    else:
        ui.info("Cached package preview shows no dependency-allowing upgrades; this is not proof that Ubuntu is fully patched.")
    ui.info("Preview uses existing apt indexes only; security coverage and held updates require review. Setup does not upgrade or reboot Ubuntu.")


def _verified_binary(path: Path, expected_sha256: str) -> bool:
    try:
        info = path.lstat()
        return (stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_gid == 0
                and stat.S_IMODE(info.st_mode) == 0o755 and _sha256(path) == expected_sha256)
    except OSError:
        return False


def ensure_recovery_custody_tooling(architecture: str) -> None:
    """Ensure the reviewed Age suite is present before custody generation."""
    expected = AGE_ASSETS.get(architecture)
    if expected is None:
        raise SetupError("unsupported Age architecture")
    binaries = {
        "age": secret_owner.AGE_BINARY,
        "age-keygen": secret_owner.AGE_KEYGEN_BINARY,
        "age-inspect": secret_owner.AGE_INSPECT_BINARY,
    }
    if any(
        not _verified_binary(destination, expected[name])
        for name, destination in binaries.items()
    ):
        if os.geteuid() != 0:
            raise SetupError(
                "the reviewed Age recovery tooling is not installed; run setup as root"
            )
        # A minimal cloud image may not provide the verified-download prerequisites.
        if shutil.which("curl") is None:
            _must(["apt-get", "update"], "Age download prerequisite index refresh")
            _must(["apt-get", "install", "-y", "ca-certificates", "curl"], "Age download prerequisites")
        _install_age(architecture)
    if any(not _verified_binary(destination, expected[name]) for name, destination in binaries.items()):
        raise SetupError("installed Age suite does not match reviewed hashes, ownership or mode")
    for destination in binaries.values():
        _must([str(destination), "--version" if destination.name != "age-inspect" else "--help"],
              "Age tooling verification")


def _normalize(domain: str, url: str, email: str) -> tuple[str, str, str]:
    domain = domain.strip().lower().rstrip(".")
    if not domain or "." not in domain or any(c in domain for c in "/:@ "):
        raise SetupError("--domain must be a DNS hostname such as example.com or vault.example.com")
    parsed = urllib.parse.urlsplit(url.strip())
    if (
        parsed.scheme != "https" or parsed.username is not None or parsed.password is not None or parsed.port is not None
        or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
    ):
        raise SetupError("--url must be a simple https:// hostname URL without credentials, port, query, or fragment")
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in {domain, f"vault.{domain}"}:
        raise SetupError("--url hostname must equal --domain or vault.--domain; URL is validated, not stored as a second authority")
    # Reject invalid final hostnames before dependency, disk or custody work,
    # using the same hostname authority as the installed configuration.
    from .runtime import RuntimeConfigError, _hostname
    try:
        host = _hostname(host, "site.domain", fqdn=True)
    except RuntimeConfigError as exc:
        raise SetupError("site hostname is invalid for the installed configuration") from exc
    email = email.strip()
    if not _EMAIL.fullmatch(email) or any(c in email for c in '"\\'):
        raise SetupError("--email must be a simple RFC-style address safe for operator configuration")
    return host, f"https://{host}", email


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _config_text(host: str, email: str, offline: str) -> str:
    vaultwarden_block = operator_settings.render_toml()
    return f'''# VaultWarden-OCI operator configuration. Secret values belong only in
# /etc/vaultwarden-oci/secrets.sops.yaml; do not duplicate them in this TOML.
#
# Every appliance-supported day-2 setting is intentionally present below with
# a safe small-team default. Upstream experimental/internal settings are not a
# pass-through API: the appliance continues to own storage, proxy trust,
# database paths, logging paths, and other security-sensitive plumbing.
#
# First-run SOPS field map:
#   REQUIRED: cloudflare_dns_token       - Cloudflare DNS-01 and DNS synchronization token
#   REQUIRED: smtp_username              - authenticated SMTP login
#   REQUIRED: smtp_password              - authenticated SMTP password
#   BASELINE REQUIRED: cloudflare_remediation_token - CrowdSec Cloudflare Worker remediation
#   OPTIONAL: email_api_token            - HTTPS operational notification provider
#   GENERATED: vaultwarden_admin_token, admin_basic_auth_password
#
# Cloudflare account/zone IDs and the CrowdSec local LAPI bouncer credential are
# discovered/generated by the appliance; the operator must not copy legacy IDs/tokens here.
schema_version = 1

[site]
domain = {_toml_string(host)}
acme_email = {_toml_string(email)}

[secrets]
offline_recovery_recipient = {_toml_string(offline)}

{vaultwarden_block}
[smtp]
# This one SMTP authority is shared by Vaultwarden application mail and the
# appliance direct-SMTP test/fallback path. Credentials are stored only in SOPS
# as smtp_username and smtp_password.
# REQUIRED before first recovery-kit handoff/start: replace smtp.invalid.
host = "smtp.invalid"
# Provider SMTP port, commonly 587 for STARTTLS or 465 for implicit TLS.
port = 587
# Allowed values: "starttls" or "force_tls".
security = "starttls"
# Sender identity accepted by your SMTP provider.
from_email = {_toml_string("vaultwarden@" + host)}
from_name = "Vaultwarden"
# Network timeout in seconds (1..120).
timeout_seconds = 15
# Keep normal TLS validation enabled; change these only for deliberate lab use.
embed_images = true
accept_invalid_certs = false
accept_invalid_hostnames = false

[caddy]
# Interactive /admin pages generate multiple HTTP requests. This outer limit is
# intentionally generous enough for normal administration while Basic Auth and
# Vaultwarden's own admin-login limiter remain separate protections.
admin_rate_limit_events = 60
admin_rate_limit_window = "1m"

[backup]
# Optional scheduled offsite copy. Empty = local-only; configure with
# 'sudo vwctl recovery offsite configure' after setting up root's rclone remote.
# Retention is opt-in: 0 = keep indefinitely; positive values prune .vwrec files
# older than that many days only after a fully successful backup.
remote = ""
local_retention_days = 0
remote_retention_days = 0

# Operational HTTPS notifications remain optional because setup cannot invent a
# provider/account. Add [notifications] with `sudo vwctl config edit` only when
# needed. Provider secrets remain in SOPS as email_api_token.
'''


def _validate_config_text(text: str) -> None:
    try:
        payload = tomllib.loads(text)
        from .runtime import parse_config
        parse_config(payload)
    except (tomllib.TOMLDecodeError, ValueError) as exc:
        raise SetupError(f"generated operator configuration is invalid: {exc}") from exc


def _write_atomic(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(tmp, path); os.chmod(path, mode)
    except Exception:
        tmp.unlink(missing_ok=True); raise


def _select_storage(args: argparse.Namespace, ui: UI) -> storage.StorageSelection:
    if args.data_mount and Path(args.data_mount) != storage.STATE_ROOT:
        raise SetupError(f"--data-mount is fixed to the canonical state mount {storage.STATE_ROOT}")
    if args.data_device:
        return storage.preflight(args.data_device)
    if args.auto or not sys.stdin.isatty():
        raise SetupError("noninteractive setup requires --data-device; --auto never guesses a disk")
    rows = storage.inventory()
    if not rows:
        raise SetupError("no acceptable separate block device/filesystem was found; attach dedicated storage and re-run setup")
    ui.info("Plausible non-boot storage candidates:")
    for index, row in enumerate(rows, 1):
        size_gib = int(row["size"]) / (1024 ** 3)
        mounts = ",".join(row["mountpoints"]) or "-"; fs = row["fstype"] or "blank"
        model = f" {row['model']}" if row["model"] else ""
        print(f"  {index}) {row['path']} {size_gib:.1f} GiB {fs} mount={mounts} transport={row.get('transport', 'unknown')}{model}")
    answer = input("Select dedicated data device number (or q to quit): ").strip()
    if answer.lower() == "q": raise SetupError("storage selection cancelled; no installation changes were made")
    try:
        index = int(answer)
        if not 1 <= index <= len(rows):
            raise ValueError
        selected = rows[index - 1]["path"]
    except (ValueError, IndexError):
        raise SetupError("invalid storage selection") from None
    assert isinstance(selected, str); return storage.preflight(selected)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""): digest.update(chunk)
    return digest.hexdigest()


def _docker_source(host: install.HostInfo) -> str:
    expected_codename = cli.SUPPORTED_UBUNTU_RELEASES.get(host.version)
    if (
        host.distro != "ubuntu"
        or expected_codename != host.codename
        or host.architecture not in {"amd64", "arm64"}
    ):
        raise SetupError("Docker repository generation requires a validated supported Ubuntu host")
    return f'''Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: {expected_codename}
Components: stable
Architectures: {host.architecture}
Signed-By: /etc/apt/keyrings/docker.asc
'''


def _publish_verified_sops(
    candidate: Path,
    expected_sha256: str,
    *,
    destination: Path = secret_owner.SOPS_BINARY,
) -> None:
    """Publish a verified SOPS binary atomically within the destination filesystem.

    The initial download may be in /tmp (often tmpfs on Ubuntu 26.04), while
    /usr/local/bin is on the boot filesystem. os.replace() across those mounts
    fails with EXDEV (errno 18). Stage a second, private copy beside the final
    destination, verify it again, then use the same-filesystem atomic rename.
    Any download/copy/checksum failure leaves an existing installed binary alone.
    """
    _publish_verified_binary(candidate, expected_sha256, destination, f"SOPS {SOPS_VERSION}")


def _publish_verified_binary(candidate: Path, expected_sha256: str, destination: Path, label: str) -> None:
    if _sha256(candidate) != expected_sha256:
        raise SetupError(f"{label} SHA-256 verification failed")
    with tempfile.TemporaryDirectory(
        prefix=".vwoci-binary-", dir=str(destination.parent)
    ) as directory:
        staged = Path(directory) / destination.name
        with candidate.open("rb") as source, staged.open("wb") as target:
            shutil.copyfileobj(source, target, length=1024 * 1024)
            target.flush()
            os.fsync(target.fileno())
        if _sha256(staged) != expected_sha256:
            raise SetupError(f"{label} SHA-256 verification failed after staging")
        os.chmod(staged, 0o755)
        if os.geteuid() == 0:
            os.chown(staged, 0, 0)
        os.replace(staged, destination)
        if os.geteuid() == 0 and not _verified_binary(destination, expected_sha256):
            raise SetupError(f"{label} installed checksum, ownership or mode verification failed")


def _install_age(architecture: str) -> None:
    """Install only checksum-verified official Age 1.4 binaries."""
    expected = AGE_ASSETS.get(architecture)
    if expected is None:
        raise SetupError("unsupported Age architecture")
    url = AGE_URL.format(version=AGE_VERSION, arch=architecture)
    with tempfile.TemporaryDirectory(prefix="vwoci-age-") as directory:
        archive = Path(directory) / f"age-v{AGE_VERSION}-linux-{architecture}.tar.gz"
        _must(["curl", "-fL", url, "-o", str(archive)], f"Age {AGE_VERSION} download")
        if _sha256(archive) != expected["archive"]:
            raise SetupError(f"Age {AGE_VERSION} archive SHA-256 verification failed")
        try:
            candidates = []
            with tarfile.open(archive, "r:gz") as package:
                for name, destination in (
                    ("age", secret_owner.AGE_BINARY),
                    ("age-keygen", secret_owner.AGE_KEYGEN_BINARY),
                    ("age-inspect", secret_owner.AGE_INSPECT_BINARY),
                ):
                    members = [member for member in package.getmembers() if member.name == f"age/{name}"]
                    if len(members) != 1:
                        raise SetupError(f"Age {AGE_VERSION} archive lacks exactly one {name} member")
                    member = members[0]
                    if not member.isfile() or member.size <= 0 or member.size > 32 * 1024 * 1024:
                        raise SetupError(f"Age {AGE_VERSION} archive has an unsafe {name} member")
                    source = package.extractfile(member)
                    if source is None:
                        raise SetupError(f"Age {AGE_VERSION} archive cannot read {name}")
                    candidate = Path(directory) / name
                    with source, candidate.open("xb") as target:
                        shutil.copyfileobj(source, target)
                    if _sha256(candidate) != expected[name]:
                        raise SetupError(f"Age {AGE_VERSION} {name} SHA-256 verification failed")
                    candidates.append((candidate, expected[name], destination, f"Age {AGE_VERSION} {name}"))
            for candidate, digest, destination, label in candidates:
                _publish_verified_binary(candidate, digest, destination, label)
        except (tarfile.TarError, KeyError, OSError, EOFError) as exc:
            raise SetupError(f"verified Age {AGE_VERSION} archive extraction failed") from exc


def _install_sevenzip(architecture: str, *, destination: Path | None = None) -> None:
    """Install only the verified upstream 7zz member, never extract archive paths."""
    if architecture not in SEVENZIP_ASSETS:
        raise SetupError("unsupported 7-Zip architecture")
    asset, archive_sha, binary_sha = SEVENZIP_ASSETS[architecture]
    if destination is None:
        destination = sevenzip_secure.BINARY
    url = f"https://github.com/ip7z/7zip/releases/download/{SEVENZIP_VERSION}/{asset}"
    with tempfile.TemporaryDirectory(prefix="vwoci-7zip-") as directory:
        archive, candidate = Path(directory) / asset, Path(directory) / "7zz"
        _must(["curl", "-fL", url, "-o", str(archive)], f"7-Zip {SEVENZIP_VERSION} download")
        if _sha256(archive) != archive_sha:
            raise SetupError(f"7-Zip {SEVENZIP_VERSION} archive SHA-256 verification failed")
        try:
            with tarfile.open(archive, "r:xz") as package:
                members = [member for member in package if member.name == "7zz"]
                if len(members) != 1 or not members[0].isfile() or members[0].size > 16 * 1024 * 1024:
                    raise SetupError("7-Zip archive lacks exactly one bounded regular 7zz member")
                source = package.extractfile(members[0])
                if source is None:
                    raise SetupError("7-Zip archive member cannot be read")
                with source, candidate.open("xb") as target:
                    shutil.copyfileobj(source, target)
        except (tarfile.TarError, OSError, EOFError) as exc:
            raise SetupError("verified 7-Zip archive extraction failed") from exc
        _publish_verified_binary(candidate, binary_sha, destination, f"7-Zip {SEVENZIP_VERSION}")


def _install_dependencies(host: install.HostInfo, ui: UI) -> None:
    ui.header("Dependencies")
    _must(["apt-get", "update"], "apt package index refresh")
    _must(["apt-get", "install", "-y", "ca-certificates", "curl", "gnupg", "nano", "rclone", "util-linux", "python3-yaml"], "Ubuntu dependency installation")
    _install_age(host.architecture)
    DOCKER_KEYRING.parent.mkdir(parents=True, exist_ok=True)
    _must(["curl", "-fsSL", DOCKER_KEY, "-o", str(DOCKER_KEYRING)], "Docker repository key download")
    os.chmod(DOCKER_KEYRING, 0o644)
    _write_atomic(DOCKER_SOURCE, _docker_source(host), 0o644)
    _must(["apt-get", "update"], "Docker repository refresh")
    _must(["apt-get", "install", "-y", "docker-ce", "docker-ce-cli", "containerd.io", "docker-buildx-plugin", "docker-compose-plugin"], "Docker Engine/Compose installation")
    sops_arch = host.architecture
    url = SOPS_URL.format(version=SOPS_VERSION, arch=sops_arch)
    with tempfile.TemporaryDirectory(prefix="vwoci-sops-") as directory:
        candidate = Path(directory) / "sops"
        _must(["curl", "-fL", url, "-o", str(candidate)], f"SOPS {SOPS_VERSION} download")
        _publish_verified_sops(candidate, SOPS_SHA256[sops_arch])
    _install_sevenzip(host.architecture)
    checks = (
        (["docker", "version", "--format", "{{.Server.Version}}"], "Docker Engine"),
        (["docker", "compose", "version", "--short"], "Docker Compose"),
        ([str(secret_owner.SOPS_BINARY), "--version"], "SOPS"),
        ([str(secret_owner.AGE_BINARY), "--version"], "Age"),
        ([str(secret_owner.AGE_KEYGEN_BINARY), "--version"], "Age keygen"),
        ([str(secret_owner.AGE_INSPECT_BINARY), "--help"], "Age inspector"),
        (["nano", "--version"], "nano editor"),
        (["rclone", "version"], "rclone"), ([str(sevenzip_secure.BINARY), "--help"], "7-Zip"),
        (["/usr/bin/python3", "-I", "-c", "import yaml"], "native YAML parser"),
    )
    for command, label in checks:
        if _run(command).returncode != 0: raise SetupError(f"dependency verification failed: {label}")
    ui.ok("required dependencies verified")


def _install_release(source: Path, *, use_latest: bool) -> str:
    if not use_latest:
        frozen = resolve_pinned(source); release = install.install_layout(source)
    else:
        frozen = resolve_latest(source)
        with install._frozen_source(source, frozen_versions_toml(frozen)) as frozen_source:
            release = install.install_layout(frozen_source, require_all_architectures=False)
    record_frozen(frozen, RESOLVED_STATE); return release


def _lstat(path: Path) -> os.stat_result | None:
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def _private_regular(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and info.st_uid == CUSTODY_UID and stat.S_IMODE(info.st_mode) == 0o600


def _custody_state(path: Path) -> str:
    """Classify a credential path as absent, an empty installer placeholder, or material."""
    info = _lstat(path)
    if info is None:
        return "absent"
    if not _private_regular(info):
        raise SetupError(f"credential path must be a regular uid {CUSTODY_UID} mode 0600 file: {path}; inspect custody, do not regenerate")
    return "material" if info.st_size else "placeholder"


def _derive_operational(identity: Path) -> str:
    return secret_owner.validate_recipient(_must([str(secret_owner.AGE_KEYGEN_BINARY), "-y", str(identity)], "operational Age recipient derivation").stdout.strip())


def _ensure_age_identity() -> str:
    if _custody_state(AGE_KEY) == "material":
        return _derive_operational(AGE_KEY)
    if _custody_state(ENCRYPTED) == "material":
        raise SetupError("encrypted secrets exist without the operational identity; refusing to generate a replacement")
    # Publish only a complete, derivable identity; an interrupted keygen keeps the placeholder.
    AGE_KEY.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".vwoci-age-key-", dir=str(AGE_KEY.parent)) as directory:
        candidate = Path(directory) / "age-key.txt"
        _must([str(secret_owner.AGE_KEYGEN_BINARY), "-o", str(candidate)], "operational Age identity generation")
        os.chmod(candidate, 0o600)
        recipient = _derive_operational(candidate)
        durability.fsync_file(candidate)
        durability.replace(candidate, AGE_KEY)
    return recipient


def _config_is_current(desired: str) -> bool:
    """Return whether config already matches; refuse to overwrite operator-owned values."""
    info = _lstat(CONFIG)
    if info is None:
        return False
    if not _private_regular(info):
        raise SetupError(f"operator config must be a root-owned regular file with mode 0600: {CONFIG}")
    if not info.st_size:
        return False
    current = CONFIG.read_text(encoding="utf-8")
    if current == desired:
        _validate_config_text(current); return True
    if current == install.CONFIG_TEMPLATE:
        return False
    try: cli.validate_config(CONFIG)
    except cli.ConfigError as exc: raise SetupError(f"existing operator config is invalid: {exc}") from exc
    raise SetupError(f"existing operator config differs from requested first-run values: {CONFIG}; edit/validate it explicitly rather than overwriting")


def _ensure_config(host: str, email: str, offline: str) -> None:
    desired = _config_text(host, email, offline); _validate_config_text(desired)
    if _config_is_current(desired):
        return
    _write_atomic(CONFIG, desired); cli.validate_config(CONFIG)


def _preflight_credentials(host: str, email: str, offline: str) -> None:
    """Before storage mutation, allow resuming first-time setup but never replacing credentials."""
    key, encrypted = _custody_state(AGE_KEY), _custody_state(ENCRYPTED)
    if key == "material":
        existing = secret_owner.derive_recipient(AGE_KEY)
        if existing == offline:
            raise SetupError("operational and offline recovery Age identities must differ")
        if encrypted == "material":
            secret_owner.require_crypto_tool(secret_owner.SOPS_BINARY)
            _validate_existing_secrets(existing, offline)
            desired = _config_text(host, email, offline); _validate_config_text(desired)
            if not _config_is_current(desired):
                raise SetupError("encrypted credentials already exist but the operator config is missing or incomplete; restore the original config rather than regenerating it")
            return
    elif encrypted == "material":
        raise SetupError("encrypted secrets exist without the operational identity; refusing storage mutation")
    if _lstat(CREDENTIALS_ESTABLISHED) is not None:
        raise SetupError(
            "this appliance already established credentials, but age-key.txt or secrets.sops.yaml is now missing or empty; "
            "refusing to regenerate them. Restore the originals from your recovery kit or .vwrec recovery point"
        )
    # Incomplete first-time installation: existing operator values must match this rerun.
    desired = _config_text(host, email, offline); _validate_config_text(desired)
    _config_is_current(desired)


def _record_credentials_established() -> None:
    if _lstat(CREDENTIALS_ESTABLISHED) is None:
        durability.atomic_write(
            CREDENTIALS_ESTABLISHED,
            b"First-run credentials exist. Restore missing credential files; setup must never regenerate them.\n",
            0o600,
        )


def first_run_custody_unbound() -> bool:
    """Whether no existing config or secret can depend on a previous offline identity."""
    if _lstat(CREDENTIALS_ESTABLISHED) is not None:
        return False
    config, encrypted = _lstat(CONFIG), _lstat(ENCRYPTED)
    # The installer writes config before the secrets placeholder; a lone secrets file is not a fresh install.
    if config is None:
        return encrypted is None
    if not (_private_regular(config) and CONFIG.read_text(encoding="utf-8") == install.CONFIG_TEMPLATE):
        return False
    return encrypted is None or (_private_regular(encrypted) and encrypted.st_size == 0)


def _validate_existing_secrets(operational: str, offline: str, *, encrypted: Path | None = None) -> None:
    path = ENCRYPTED if encrypted is None else encrypted
    secret_owner.validate_hybrid_sops(path, {operational, offline})
    with secret_owner.sops_environment(AGE_KEY) as env:
        _must([str(secret_owner.SOPS_BINARY), "--decrypt", "--output", "/dev/null", str(path)], "existing encrypted secrets validation", env=env)


def _ensure_secret_start(operational: str, offline: str) -> None:
    secret_owner.validate_recipient_with_tool(offline)
    secret_owner.validate_recipient_with_tool(operational)
    if operational == offline: raise SetupError("operational and offline recovery Age identities must differ")
    if ENCRYPTED.exists() and ENCRYPTED.stat().st_size:
        _validate_existing_secrets(operational, offline); return
    admin_token = pysecrets.token_urlsafe(48)
    admin_basic_auth_password = pysecrets.token_urlsafe(32)
    plaintext = json.dumps({
        "cloudflare_dns_token": "",
        "cloudflare_remediation_token": "",
        "smtp_username": "",
        "smtp_password": "",
        "email_api_token": "",
        "vaultwarden_admin_token": admin_token,
        "admin_basic_auth_password": admin_basic_auth_password,
    }) + "\n"
    with secret_owner.sops_environment() as env:
        result = _must([str(secret_owner.SOPS_BINARY), "--encrypt", "--age", f"{operational},{offline}", "--input-type", "json", "--output-type", "yaml", "/dev/stdin"], "initial encrypted secrets creation", input_text=plaintext, env=env)
    # Verify both declared stanzas and operational decryption before publication.
    ENCRYPTED.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".vwoci-secrets-", dir=str(ENCRYPTED.parent)) as directory:
        candidate = Path(directory) / "secrets.sops.yaml"
        _write_atomic(candidate, result.stdout)
        _validate_existing_secrets(operational, offline, encrypted=candidate)
        durability.replace(candidate, ENCRYPTED)
        durability.fsync_file_and_parent(ENCRYPTED)


def _parser(*, collect_site: bool = False) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="setup.sh", description="Supported VaultWarden-OCI blank-VM setup")
    commands = parser.add_subparsers(dest="command", required=True); install_cmd = commands.add_parser("install")
    for flag in ("--domain", "--url", "--email"): install_cmd.add_argument(flag, required=not collect_site)
    install_cmd.add_argument("--data-device"); install_cmd.add_argument("--data-mount", default=str(storage.STATE_ROOT)); install_cmd.add_argument("--offline-recipient")
    install_cmd.add_argument("--accept-existing-filesystem", action="store_true"); install_cmd.add_argument("--confirm-format", action="store_true")
    install_cmd.add_argument("--auto", action="store_true"); install_cmd.add_argument("--use-latest", action="store_true"); install_cmd.add_argument("--dry-run", action="store_true")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    offline_recipient_factory: Callable[[], str] | None = None,
    defer_next_actions: bool = False,
) -> int:
    args = _parser().parse_args(argv); ui = UI(color=sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    try:
        if os.geteuid() != 0: raise SetupError("setup must run as root; use sudo ./setup.sh install ...")
        host = install.validate_host(); domain, normalized_url, email = _normalize(args.domain, args.url, args.email)
        ui.header("Host and dedicated storage preflight"); ui.ok(f"Ubuntu {host.version} {host.codename.title()} {host.architecture}; canonical URL {normalized_url}")
        selected = _select_storage(args, ui); ui.info(f"selected dedicated storage: {selected.device} ({selected.transport}) -> {storage.STATE_ROOT}")
        offline = args.offline_recipient
        generate = offline is None and offline_recipient_factory is not None and not args.dry_run
        if offline is None and not generate and not args.auto and sys.stdin.isatty():
            offline = input("Offline recovery Age recipient (public age1pq1... value; keep its private key off-host): ").strip()
        if offline is None and not generate:
            raise SetupError("an offline recovery public recipient is required; --auto cannot invent custody for an off-host private key")
        if offline is not None:
            secret_owner.validate_recipient(offline)
        if args.dry_run:
            ui.warn("dry run: no filesystem, package, config, secret, or systemd changes were made"); ui.action("re-run without --dry-run after verifying the selected dedicated device"); return 0
        # Serialize custody preflight, provisioning, install and publication
        # with the existing appliance lock. The installer already acquires this
        # same lock; its nested acquisition is deliberately allowed in-process.
        with cli.mutation_lock(SETUP_LOCK_PATH, allow_nested=True):
            if generate:
                ui.header("Offline recovery custody")
                ui.info("ensuring Age recovery tooling is available before generating custody material")
            ensure_recovery_custody_tooling(host.architecture)
            if generate:
                assert offline_recipient_factory is not None
                offline = offline_recipient_factory()
            secret_owner.validate_recipient_with_tool(offline)
            _preflight_credentials(domain, email, offline)
            _warn_host_maintenance(ui)
            identity = storage.provision(selected.device, selection=selected, acknowledge_existing=args.accept_existing_filesystem, acknowledge_format=args.confirm_format, interactive=not args.auto and sys.stdin.isatty())
            ui.ok(f"dedicated storage proven: UUID={identity.uuid} {identity.fs_type} transport={identity.transport} at {identity.mount}")
            _install_dependencies(host, ui); ui.header("Immutable application install")
            release = _install_release(Path(__file__).resolve().parents[1], use_latest=args.use_latest); ui.ok(f"installed exact immutable release at {release}")
            storage.finalize_docker_guard(identity)
            operational = _ensure_age_identity(); _ensure_config(domain, email, offline); _ensure_secret_start(operational, offline)
            _record_credentials_established(); storage.verify()
        ui.ok("operational Age identity, validated operator config, and decryptable encrypted-secrets starting point are present")
        if not defer_next_actions:
            ui.header("Next actions")
            ui.action("complete external Cloudflare/SMTP/API credentials with the supported secrets editor/config workflow")
            ui.action("run: sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml")
            ui.action("run: sudo vwctl dns update --dry-run after entering the Cloudflare DNS token")
            ui.action("run: sudo vwctl notification test --smtp after entering SMTP credentials")
            ui.action("run: sudo vwctl doctor")
            ui.action("when doctor is ready, run: sudo vwctl start")
            ui.action("after start is healthy, run: sudo vwctl dns update to publish the configured hostname")
        return 0
    except (
        SetupError,
        storage.StorageError,
        install.InstallError,
        cli.ConfigError,
        cli.LockBusyError,
        secret_owner.SecretsError,
        UpdateError,
        OSError,
        ValueError,
        RuntimeError,
    ) as exc:
        ui.fail(str(exc)); ui.action("correct the failed step above and re-run the same setup command; completed safe steps are idempotent"); return 1


if __name__ == "__main__": raise SystemExit(main())
