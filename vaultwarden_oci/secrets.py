"""SOPS/Age custody and volatile secret materialization."""
from __future__ import annotations

import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import admin, durability
from .cli import CommandResult, GLOBAL_LOCK_PATH, mutation_lock, run_command

ETC = Path("/etc/vaultwarden-oci")
ENCRYPTED = ETC / "secrets.sops.yaml"
AGE_KEY = ETC / "age-key.txt"
AGE_BINARY = Path("/usr/local/bin/age")
AGE_KEYGEN_BINARY = Path("/usr/local/bin/age-keygen")
AGE_INSPECT_BINARY = Path("/usr/local/bin/age-inspect")
SOPS_BINARY = Path("/usr/local/bin/sops")
RUN = Path("/run/vaultwarden-oci/secrets")
REQUIRED = ("cloudflare_dns_token", "smtp_username", "smtp_password")
OPTIONAL = ("vaultwarden_admin_token",)
# Used in memory to render volatile component configuration or perform host-side
# operations; never materialized into the Vaultwarden/Caddy secret mounts.
TRANSIENT_ONLY = ("cloudflare_remediation_token", "email_api_token", "admin_basic_auth_password")
DERIVED = ("admin_basic_auth_hash",)
_LEGACY_DNS_KEY = "cloudflare_api_token"
# Hybrid Age recipients are Bech32 (not Bech32m) strings with HRP "age1pq".
# This checks the complete public-recipient envelope; upstream Age is required
# by every consequential mutation owner to parse the actual key material.
_BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_BECH32_GENERATORS = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
_HYBRID_PREFIX = "age1pq1"
_HYBRID_RECIPIENT_LENGTH = 1959
_HYBRID_DATA_GROUPS = 1946
_HYBRID_PAYLOAD_BYTES = 1216
# Keep this validation aligned with pinned caddy-dns/cloudflare v0.2.4. The
# plugin includes a rejected token in its provisioning error, so malformed
# values must be rejected here before Caddy can log them.
_CLOUDFLARE_LEGACY_TOKEN = re.compile(r"^[A-Za-z0-9_-]{35,50}$")
_CLOUDFLARE_NEW_TOKEN = re.compile(r"^cf(?:ut|at)_[A-Za-z0-9_-]{32,256}$")


class SecretsError(RuntimeError):
    pass


@dataclass(frozen=True)
class SecretPaths:
    encrypted: Path = ENCRYPTED
    age_key: Path = AGE_KEY
    root: Path = RUN
    vaultwarden: Path = RUN / "vaultwarden"
    caddy: Path = RUN / "caddy"

    def file(self, key: str) -> Path:
        return (self.caddy if key in {"cloudflare_dns_token", "admin_basic_auth_hash"} else self.vaultwarden) / key


Runner = Callable[..., CommandResult]


def require_crypto_tool(path: Path) -> None:
    """Fail closed on an unreviewed installed crypto executable."""
    from . import setup, update_versions
    try:
        arch = update_versions.architecture_name()
        expected = {
            AGE_BINARY: setup.AGE_ASSETS[arch]["age"],
            AGE_KEYGEN_BINARY: setup.AGE_ASSETS[arch]["age-keygen"],
            AGE_INSPECT_BINARY: setup.AGE_ASSETS[arch]["age-inspect"],
            SOPS_BINARY: setup.SOPS_SHA256[arch],
        }[path]
    except (KeyError, update_versions.UpdateError) as exc:
        raise SecretsError("unsupported recovery crypto executable or architecture") from exc
    if not setup._verified_binary(path, expected):
        raise SecretsError("reviewed recovery crypto executable is missing or its hash/ownership/mode differs")


def run_crypto(argv: Sequence[str], *, runner: Runner = run_command, env=None) -> CommandResult:
    """Use the installed tool authority; injected fixture runners execute no host binary."""
    if runner is run_command:
        try:
            require_crypto_tool(Path(argv[0]))
        except SecretsError:
            return CommandResult(tuple(argv), "unverified_crypto_tool", None, "", "")
        if env is None:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SOPS_", "AGE_"))}
    return runner(argv, **({"env": env} if env is not None else {}))


def validate_recipient(value: str) -> str:
    """Validate the canonical hybrid ML-KEM-768 + X25519 public recipient.

    This is strict Bech32 envelope validation, not a replacement for upstream
    Age parsing. Mutation owners additionally call validate_recipient_with_tool.
    Rejected input is never echoed because it may be private identity material.
    """
    error = (
        "offline recovery recipient must be a valid canonical Age "
        "ML-KEM-768 + X25519 hybrid public recipient"
    )
    if (
        not isinstance(value, str)
        or len(value) != _HYBRID_RECIPIENT_LENGTH
        or not value.startswith(_HYBRID_PREFIX)
    ):
        raise SecretsError(error)
    try:
        groups = [_BECH32_ALPHABET.index(char) for char in value[len("age1pq1"):]]
    except ValueError:
        raise SecretsError(error) from None

    checksum = 1
    hrp = "age1pq"
    for group in [*(ord(c) >> 5 for c in hrp), 0, *(ord(c) & 31 for c in hrp), *groups]:
        top = checksum >> 25
        checksum = ((checksum & 0x1FFFFFF) << 5) ^ group
        for bit, generator in enumerate(_BECH32_GENERATORS):
            if (top >> bit) & 1:
                checksum ^= generator
    data = groups[:-6]
    if (
        checksum != 1
        or len(data) != _HYBRID_DATA_GROUPS
        or data[-1] & 1
        or len(data) * 5 // 8 != _HYBRID_PAYLOAD_BYTES
    ):
        raise SecretsError(error)
    return value


def validate_recipient_with_tool(
    value: str,
    *,
    runner: Runner = run_command,
) -> str:
    """Require upstream Age to parse and encrypt to a hybrid public recipient."""
    validate_recipient(value)
    with tempfile.TemporaryDirectory(prefix="vwoci-age-recipient-") as directory:
        source, encrypted = Path(directory) / "fixture", Path(directory) / "fixture.age"
        source.write_bytes(b"hybrid-recipient-validation\n")
        os.chmod(source, 0o600)
        result = run_crypto([
            str(AGE_BINARY),
            "--encrypt",
            "--recipient",
            value,
            "--output",
            str(encrypted),
            str(source),
        ], runner=runner)
        if not result.ok or not encrypted.is_file() or encrypted.stat().st_size == 0:
            raise SecretsError(
                "upstream Age rejected the hybrid recovery recipient; "
                "recheck the exact public recipient"
            )
        inspect_hybrid_ciphertext(encrypted, runner=runner)
    return value


def validate_cloudflare_token(value: str) -> str:
    """Reject values that the pinned Caddy Cloudflare module would echo on error."""
    if not (_CLOUDFLARE_NEW_TOKEN.fullmatch(value) or _CLOUDFLARE_LEGACY_TOKEN.fullmatch(value)):
        raise SecretsError(
            "decrypted Cloudflare token does not match the supported Cloudflare provider token format"
        )
    return value


def admin_enabled(values: Mapping[str, str]) -> bool:
    token = bool(values.get("vaultwarden_admin_token"))
    password = bool(values.get("admin_basic_auth_password"))
    if token != password:
        raise SecretsError(
            "Vaultwarden admin protection requires both vaultwarden_admin_token and admin_basic_auth_password in SOPS"
        )
    return token


def derive_admin_basic_auth_hash(password: str, caddy_image: str) -> str:
    """Hash via exact-pinned Caddy; plaintext crosses stdin only, never argv/env/files."""
    try:
        completed = subprocess.run(
            ["docker", "run", "--rm", "-i", "--entrypoint", "caddy", caddy_image, "hash-password", "--algorithm", "bcrypt"],
            input=password + "\n",
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise SecretsError("cannot derive Caddy Basic Auth hash") from exc
    if completed.returncode != 0:
        raise SecretsError("Caddy Basic Auth hash derivation failed")
    value = completed.stdout.strip()
    if not value.startswith("$2") or any(char in value for char in "\0\r\n"):
        raise SecretsError("Caddy Basic Auth hash derivation returned an invalid hash")
    return value


def _secure_file(path: Path, uid: int) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise SecretsError(f"cannot inspect required secret file {path}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise SecretsError(f"required secret path is not a regular file: {path}")
    if info.st_uid != uid or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size == 0:
        raise SecretsError(f"required secret file must be uid {uid}, mode 0600, and non-empty: {path}")


def _dir(path: Path, uid: int, gid: int, mode: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    os.chown(path, uid, gid)
    os.chmod(path, mode)
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise SecretsError(f"runtime secret path is not a directory: {path}")
    if (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (uid, gid, mode):
        raise SecretsError(f"incompatible ownership/mode at runtime secret path: {path}")


def ensure_runtime(
    paths: SecretPaths,
    *,
    uid: int = 0,
    gid: int = 0,
    vaultwarden_gid: int = 65532,
    caddy_gid: int = 65533,
) -> None:
    _dir(paths.root, uid, gid, 0o700)
    _dir(paths.vaultwarden, uid, vaultwarden_gid, 0o750)
    _dir(paths.caddy, uid, caddy_gid, 0o750)


def _age_metadata(path: Path) -> list[dict[str, object]]:
    """Parse only authoritative SOPS Age metadata using Ubuntu PyYAML.

    Reject aliases, duplicate mapping keys, duplicate recipients and multiple
    documents; never infer custody from application data or reserialize the
    encrypted document.
    """
    try:
        import yaml
    except ImportError as exc:
        raise SecretsError("structured SOPS metadata parser is unavailable") from exc

    class MetadataLoader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent) or getattr(self.peek_event(), "anchor", None) is not None:
                raise yaml.YAMLError("aliases are not supported")
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            result = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key in result:
                    raise yaml.YAMLError("ambiguous mapping key")
                result[key] = self.construct_object(value_node, deep=deep)
            return result

    try:
        text = path.read_text(encoding="utf-8")
        payload = yaml.load(text, Loader=MetadataLoader)
    except (OSError, UnicodeError, yaml.YAMLError, ValueError, RecursionError) as exc:
        raise SecretsError("cannot inspect encrypted SOPS recipient metadata") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("sops"), dict):
        raise SecretsError("encrypted document has no supported SOPS metadata")
    if _LEGACY_DNS_KEY in payload and "cloudflare_dns_token" in payload:
        raise SecretsError("ambiguous Cloudflare DNS secret keys; retain only cloudflare_dns_token")
    metadata = payload["sops"]
    ordinary = {"age", "lastmodified", "mac", "version", "unencrypted_suffix",
                "encrypted_suffix", "unencrypted_regex", "encrypted_regex",
                "unencrypted_comment_regex", "encrypted_comment_regex", "mac_only_encrypted"}
    alternate = {"kms", "gcp_kms", "hckms", "azure_kv", "hc_vault", "pgp", "key_groups",
                 "shamir_threshold"}
    if set(metadata) - ordinary - alternate:
        raise SecretsError("unsupported SOPS metadata field")
    for name in alternate:
        if name in metadata and metadata[name] not in (None, [], 0):
            raise SecretsError("alternative SOPS key providers or groups are not permitted")
    age = metadata.get("age")
    if not isinstance(age, list) or not age:
        raise SecretsError("encrypted document has no supported SOPS Age recipient list")
    found: list[dict[str, object]] = []
    recipients: set[str] = set()
    for item in age:
        if (not isinstance(item, dict) or set(item) - {"recipient", "enc"}
                or not isinstance(item.get("recipient"), str)):
            raise SecretsError("invalid SOPS Age recipient metadata")
        recipient = validate_recipient(item["recipient"])
        if recipient in recipients:
            raise SecretsError("duplicate SOPS Age recipient metadata")
        recipients.add(recipient)
        found.append(item)
    return found


def _recipients(path: Path) -> set[str]:
    return {str(item["recipient"]) for item in _age_metadata(path)}


def encrypted_recipients(path: Path) -> set[str]:
    """Return the Age recipients recorded in one SOPS encrypted document."""
    recipients = _recipients(path)
    for recipient in recipients:
        validate_recipient(recipient)
    return recipients


def validate_hybrid_sops(
    path: Path,
    expected: set[str],
    *,
    runner: Runner = run_command,
) -> set[str]:
    """Require exactly the intended hybrid recipients and inspect each stanza."""
    entries = _age_metadata(path)
    actual = {str(item["recipient"]) for item in entries}
    if actual != expected or len(entries) != 2:
        raise SecretsError(
            "encrypted document must have exactly the distinct operational "
            "and offline recovery recipient (both native hybrid Age)"
        )
    with tempfile.TemporaryDirectory(prefix="vwoci-sops-age-") as directory:
        for index, item in enumerate(entries):
            ciphertext = item.get("enc")
            if not isinstance(ciphertext, str) or not ciphertext.strip():
                raise SecretsError("SOPS Age metadata lacks the encrypted data-key stanza")
            armored = Path(directory) / f"recipient-{index}.age"
            armored.write_text(ciphertext, encoding="utf-8")
            os.chmod(armored, 0o600)
            inspect_hybrid_ciphertext(armored, runner=runner)
    return actual


def inspect_hybrid_ciphertext(path: Path, *, runner: Runner = run_command) -> None:
    """Require the pinned inspector to report exactly one native hybrid stanza."""
    result = run_crypto([str(AGE_INSPECT_BINARY), "--json", str(path)], runner=runner)
    if not result.ok:
        raise _failure("inspecting Age hybrid ciphertext", result)
    try:
        observed = json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError):
        raise SecretsError("Age inspector returned invalid ciphertext evidence") from None
    if (
        not isinstance(observed, dict)
        or observed.get("postquantum") != "yes"
        or observed.get("stanza_types") != ["mlkem768x25519"]
        or observed.get("version") != "age-encryption.org/v1"
    ):
        raise SecretsError("encrypted data is not single-recipient native hybrid Age ciphertext")


@contextmanager
def sops_environment(identity: Path | None = None, *, editor: bool = False):
    """Disable ambient Age/SOPS configuration and default identity discovery.

    Upstream SOPS loads *all* configured identity sources, including HOME SSH
    keys and the default XDG Age identity file, even with SOPS_AGE_KEY_FILE.
    The private empty directory also prevents ambient .sops.yaml discovery.
    """
    original = os.environ.copy()
    with tempfile.TemporaryDirectory(prefix="vwoci-sops-env-") as directory:
        config = Path(directory) / "config.yaml"
        config.write_text("{}\n", encoding="utf-8")
        env = {key: value for key, value in original.items()
               if not key.startswith(("SOPS_", "AGE_"))}
        env.update(HOME=directory, XDG_CONFIG_HOME=directory, TMPDIR=directory, SOPS_CONFIG=str(config))
        if identity is not None:
            env["SOPS_AGE_KEY_FILE"] = str(identity)
        if editor:
            for name in ("SOPS_EDITOR", "VISUAL", "EDITOR"):
                if name in original:
                    env[name] = original[name]
            env = _sops_editor_environment(env)
        yield env


def _failure(label: str, result: CommandResult) -> SecretsError:
    detail = result.kind if result.returncode is None else f"exit {result.returncode}"
    return SecretsError(f"{label} failed ({detail})")


def derive_recipient(identity: Path, *, runner: Runner = run_command) -> str:
    """Derive and validate the public Age recipient for an identity file."""
    result = run_crypto([str(AGE_KEYGEN_BINARY), "-y", str(identity)], runner=runner)
    if not result.ok:
        raise _failure("deriving Age recipient", result)
    recipient = result.stdout.strip()
    validate_recipient(recipient)
    return recipient


def validate_custody(
    offline: str,
    *,
    paths: SecretPaths = SecretPaths(),
    runner: Runner = run_command,
    uid: int = 0,
) -> None:
    validate_recipient(offline)
    _secure_file(paths.age_key, uid)
    _secure_file(paths.encrypted, uid)
    operational = derive_recipient(paths.age_key, runner=runner)
    if operational == offline:
        raise SecretsError("operational and offline recovery recipients must differ")
    validate_hybrid_sops(paths.encrypted, {operational, offline}, runner=runner)


def _value(key: str, value: object) -> str:
    if not isinstance(value, str) or not value or any(c in value for c in "\0\r\n"):
        raise SecretsError(f"decrypted secret {key} must be a non-empty single-line string")
    if key in {"cloudflare_dns_token", "cloudflare_remediation_token"}:
        validate_cloudflare_token(value)
    return value


def decrypt(*, paths: SecretPaths = SecretPaths(), runner: Runner = run_command) -> dict[str, str]:
    with sops_environment(paths.age_key) as env:
        result = run_crypto([str(SOPS_BINARY), "--decrypt", "--output-type", "json", str(paths.encrypted)], runner=runner, env=env)
    if not result.ok:
        raise _failure("SOPS decryption", result)
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise SecretsError("SOPS decryption returned ambiguous credential keys")
            result[key] = value
        return result

    try:
        payload = json.loads(result.stdout, object_pairs_hook=unique_pairs)
    except json.JSONDecodeError:
        raise SecretsError("SOPS decryption did not return a JSON object") from None
    if not isinstance(payload, dict):
        raise SecretsError("SOPS decryption did not return a JSON object")
    if _LEGACY_DNS_KEY in payload:
        if "cloudflare_dns_token" in payload:
            raise SecretsError("ambiguous Cloudflare DNS secret keys; retain only cloudflare_dns_token")
        raise SecretsError("development secret uses cloudflare_api_token; rename it to cloudflare_dns_token using vwctl secrets edit")
    values = {key: _value(key, payload.get(key)) for key in REQUIRED}
    for key in OPTIONAL + TRANSIENT_ONLY:
        if payload.get(key) not in (None, ""):
            values[key] = _value(key, payload[key])
    return values


def load(
    offline: str,
    *,
    paths: SecretPaths = SecretPaths(),
    runner: Runner = run_command,
    uid: int = 0,
) -> dict[str, str]:
    validate_custody(offline, paths=paths, runner=runner, uid=uid)
    return decrypt(paths=paths, runner=runner)


def validate_encrypted(
    offline: str,
    *,
    paths: SecretPaths = SecretPaths(),
    runner: Runner = run_command,
    uid: int = 0,
) -> dict[str, str]:
    """Validate the complete SOPS/Age authority and admin-pairing invariant."""
    values = load(offline, paths=paths, runner=runner, uid=uid)
    if admin_enabled(values):
        try:
            admin.validate_vaultwarden_admin_source(values["vaultwarden_admin_token"])
        except admin.AdminCredentialError as exc:
            raise SecretsError(str(exc)) from exc
    return values


def _quoted_credential_yaml(text: str) -> str:
    """Quote only known plaintext scalar values; never serialize SOPS metadata.

    SOPS owns the decrypted edit file and all encryption/decryption. Reject
    aliases, duplicate keys, non-string values and unsupported document shape
    without returning parser errors (which may include credentials).
    """
    try:
        import yaml
        from yaml.nodes import MappingNode, ScalarNode

        if any(isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None)
               for event in yaml.parse(text)):
            raise ValueError("aliases are unsupported")
        tree = yaml.compose(text, Loader=yaml.SafeLoader)
        if not isinstance(tree, MappingNode) or tree.flow_style:
            raise ValueError("expected a block mapping")
        allowed = {*REQUIRED, *OPTIONAL, *TRANSIENT_ONLY, _LEGACY_DNS_KEY}
        keys = set()
        replacements = []
        for key, value in tree.value:
            if (not isinstance(key, ScalarNode) or key.tag != "tag:yaml.org,2002:str"
                    or key.value not in allowed or key.value in keys
                    or not isinstance(value, ScalarNode) or value.tag != "tag:yaml.org,2002:str"
                    or any(char in value.value for char in "\0\r\n")):
                raise ValueError("unsupported credential field")
            keys.add(key.value)
            # PyYAML's double-quoted emitter handles Unicode and YAML escapes.
            quoted = yaml.safe_dump(value.value, default_style='"', allow_unicode=False, width=2**31-1).rstrip("\n")
            replacements.append((value.start_mark.index, value.end_mark.index, quoted))
        if _LEGACY_DNS_KEY in keys and "cloudflare_dns_token" in keys:
            raise ValueError("ambiguous DNS credentials")
        for start, end, replacement in reversed(replacements):
            text = text[:start] + replacement + text[end:]
        return text
    except Exception:
        # Neither parser diagnostics nor the submitted text may reach logs.
        raise SecretsError("invalid or ambiguous plaintext credential document; use unique, double-quoted credential strings") from None


def _run_plaintext_editor(path: Path, command: Sequence[str]) -> int:
    """SOPS_EDITOR callback, operating only on SOPS's private plaintext file."""
    try:
        _secure_file(path, os.geteuid())
        original = _quoted_credential_yaml(path.read_text(encoding="utf-8"))
        path.write_text(original, encoding="utf-8")
        if subprocess.run([*command, str(path)], check=False).returncode:
            return 1
        _secure_file(path, os.geteuid())
        edited = _quoted_credential_yaml(path.read_text(encoding="utf-8"))
        # Formatting alone must not turn a cancelled edit into a committed edit.
        if edited == original:
            return 1
        path.write_text(edited, encoding="utf-8")
        return 0
    except (SecretsError, OSError, UnicodeError):
        print("FAIL: plaintext credential edit rejected; original encrypted document unchanged", file=sys.stderr)
        return 1


def _sops_editor_environment(env: dict[str, str]) -> dict[str, str]:
    raw = env.get("SOPS_EDITOR") or env.get("VISUAL") or env.get("EDITOR") or "nano"
    try:
        command = shlex.split(raw)
    except ValueError:
        raise SecretsError("invalid credential editor command") from None
    if not command or any(char in raw for char in "\0\r\n"):
        raise SecretsError("invalid credential editor command")
    # Isolated interpreter imports only the selected immutable implementation.
    code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
            "from vaultwarden_oci.secrets import _run_plaintext_editor; "
            "sys.exit(_run_plaintext_editor(Path(sys.argv[-1]), sys.argv[2:-1]))")
    env["SOPS_EDITOR"] = shlex.join([
        sys.executable, "-I", "-B", "-c", code, str(Path(__file__).resolve().parent.parent), *command
    ])
    return env


def edit_encrypted(
    offline: str,
    *,
    paths: SecretPaths = SecretPaths(),
    editor: Sequence[str] = (str(SOPS_BINARY),),
    lock_path: Path = GLOBAL_LOCK_PATH,
    runner: Runner = run_command,
) -> None:
    """Edit the encrypted SOPS authority and commit only a fully validated candidate."""
    if paths == SecretPaths() and os.geteuid() != 0:
        raise SecretsError("vwctl secrets edit must run as root")
    if not editor or any(not isinstance(item, str) or not item or "\x00" in item for item in editor):
        raise SecretsError("SOPS editor command is invalid")
    original = paths.encrypted
    with mutation_lock(lock_path):
        from . import restore_transaction
        if paths == SecretPaths() and restore_transaction.pending():
            raise SecretsError("ordinary restore transaction unresolved; reconcile before editing secrets")
        if original.is_symlink() or not original.is_file():
            raise SecretsError(f"encrypted secrets are not a regular file: {original}")
        _secure_file(original, os.geteuid())
        original_recipients = encrypted_recipients(original)
        validate_custody(offline, paths=paths, uid=os.geteuid(), runner=runner)
        descriptor, name = tempfile.mkstemp(
            prefix=".secrets-edit-",
            suffix=".sops.yaml",
            dir=str(original.parent),
        )
        os.close(descriptor)
        candidate = Path(name)
        candidate_paths = SecretPaths(
            encrypted=candidate,
            age_key=paths.age_key,
            root=paths.root,
            vaultwarden=paths.vaultwarden,
            caddy=paths.caddy,
        )
        try:
            candidate.write_bytes(original.read_bytes())
            os.chmod(candidate, 0o600)
            if runner is run_command:
                require_crypto_tool(SOPS_BINARY)
            with sops_environment(paths.age_key, editor=True) as env:
                if paths == SecretPaths():
                    # SOPS creates a private mode-0600 edit file in volatile storage.
                    env["TMPDIR"] = "/run"
                completed = subprocess.run([*editor, str(candidate)], check=False, env=env)
            if completed.returncode != 0:
                raise SecretsError(
                    f"SOPS editor exited with status {completed.returncode}; original secrets were not changed"
                )
            validate_encrypted(offline, paths=candidate_paths, uid=os.geteuid(), runner=runner)
            if encrypted_recipients(candidate) != original_recipients:
                raise SecretsError("SOPS edit changed recovery recipients; original secrets were not changed")
            durability.fsync_file(candidate)
            durability.replace(candidate, original)
            os.chmod(original, 0o600)
            durability.fsync_file_and_parent(original)
        finally:
            candidate.unlink(missing_ok=True)


def _write(path: Path, value: str, uid: int, gid: int) -> None:
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    if path.is_symlink():
        raise SecretsError(f"refusing to replace symlink: {path}")
    try:
        fd = os.open(
            tmp,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o440,
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.chown(tmp, uid, gid)
        os.chmod(tmp, 0o440)
        os.replace(tmp, path)
        os.chown(path, uid, gid)
        os.chmod(path, 0o440)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def materialize(
    values: Mapping[str, str],
    *,
    derived: Mapping[str, str] | None = None,
    paths: SecretPaths = SecretPaths(),
    uid: int = 0,
    gid: int = 0,
    vaultwarden_gid: int = 65532,
    caddy_gid: int = 65533,
) -> None:
    ensure_runtime(
        paths,
        uid=uid,
        gid=gid,
        vaultwarden_gid=vaultwarden_gid,
        caddy_gid=caddy_gid,
    )
    enabled = admin_enabled(values)
    derived_values = dict(derived or {})
    if enabled and not derived_values.get("admin_basic_auth_hash"):
        raise SecretsError("admin protection requires a derived Caddy Basic Auth hash")
    if not enabled and derived_values.get("admin_basic_auth_hash"):
        raise SecretsError("refusing an outer admin hash while Vaultwarden admin is disabled")
    unknown_derived = sorted(set(derived_values) - set(DERIVED))
    if unknown_derived:
        raise SecretsError("unknown derived secret key(s): " + ", ".join(unknown_derived))
    missing = sorted(set(REQUIRED) - set(values))
    if missing:
        raise SecretsError("missing required secret key(s): " + ", ".join(missing))
    written: list[Path] = []
    try:
        for key in REQUIRED + OPTIONAL:
            path = paths.file(key)
            if key not in values:
                path.unlink(missing_ok=True)
                continue
            secret_gid = caddy_gid if key == "cloudflare_dns_token" else vaultwarden_gid
            _write(path, _value(key, values[key]), uid, secret_gid)
            written.append(path)
        for key in DERIVED:
            path = paths.file(key)
            if key not in derived_values:
                path.unlink(missing_ok=True)
                continue
            _write(path, _value(key, derived_values[key]), uid, caddy_gid)
            written.append(path)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise


def cleanup(paths: SecretPaths = SecretPaths()) -> None:
    errors = []
    for key in REQUIRED + OPTIONAL + DERIVED:
        path = paths.file(key)
        try:
            if path.is_symlink() or path.exists():
                path.unlink()
        except OSError as exc:
            errors.append(f"{path}: {exc}")
    if errors:
        raise SecretsError("failed to remove volatile secrets: " + "; ".join(errors))
