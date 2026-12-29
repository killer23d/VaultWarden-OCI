"""Dedicated production-storage ownership for first-run setup and runtime gates."""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

STATE_ROOT = Path("/var/lib/vaultwarden-oci")
HOST_IDENTITY_FILE = Path("/etc/vaultwarden-oci/storage-identity.json")
VOLUME_MARKER = STATE_ROOT / ".vaultwarden-oci-volume.json"
IDENTITY_FILE = HOST_IDENTITY_FILE
DOCKER_DROPIN = Path("/etc/systemd/system/docker.service.d/10-vaultwarden-oci-storage.conf")
FSTAB = Path("/etc/fstab")
SYS_BLOCK = Path("/sys/class/block")
SYS_ISCSI = Path("/sys/class/iscsi_session")
CURRENT_STORAGE = Path("/opt/vaultwarden-oci/current/vaultwarden_oci/storage.py")
MOUNT_UNIT = r"var-lib-vaultwarden\x2doci.mount"
_ISCSI_SERVICE = "open-iscsi.service"
_ISCSI_ACTION = "Check the authorized Ubuntu iSCSI session and automatic login configuration; never format replacement storage."
_SESSION = re.compile(r"session([0-9]+)\Z")
_ALLOWED_FS = {"ext4", "xfs"}
_UUID = re.compile(r"^[A-Fa-f0-9-]{4,128}$")


class StorageError(RuntimeError):
    def __init__(self, message: str, *, predicate: str | None = None):
        super().__init__(message)
        self.predicate = predicate


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    returncode: int | None
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass(frozen=True)
class StorageIdentity:
    uuid: str
    fs_type: str
    source: str
    mount: str = str(STATE_ROOT)
    transport: str = "local"

    def as_dict(self) -> dict[str, object]:
        return {"schema_version": 1, "uuid": self.uuid, "fs_type": self.fs_type, "source": self.source, "mount": self.mount, "transport": self.transport}


@dataclass(frozen=True)
class StorageSelection:
    """Process-local proof of the exact block device selected before setup."""
    device: str
    resolved: str
    transport: str
    session: str | None
    disk_sequence: int


Runner = Callable[[Sequence[str]], CommandResult]


def run(argv: Sequence[str]) -> CommandResult:
    args = tuple(str(item) for item in argv)
    try:
        completed = subprocess.run(args, check=False, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return CommandResult(args, None, "", "command unavailable or timed out")
    return CommandResult(args, completed.returncode, completed.stdout, completed.stderr)


def _required(result: CommandResult, label: str) -> str:
    if not result.ok:
        detail = result.stderr.strip() or result.stdout.strip() or "command unavailable"
        raise StorageError(f"{label} failed: {detail}")
    return result.stdout.strip()


def _real_device(value: str) -> str:
    try:
        path = Path(value).resolve(strict=True)
        if not path.is_relative_to("/dev") or not stat.S_ISBLK(path.stat().st_mode):
            raise StorageError(f"not a usable block device: {value}")
        return str(path)
    except (OSError, RuntimeError) as exc:
        if isinstance(exc, StorageError):
            raise
        raise StorageError(f"cannot resolve block device {value}; attach the expected volume and wait for Ubuntu to expose it") from exc


def root_source(*, runner: Runner = run) -> str:
    source = _required(runner(["findmnt", "-n", "-o", "SOURCE", "--target", "/"]), "root filesystem discovery")
    if not source.startswith("/dev/"): raise StorageError(f"root filesystem source is not a supported block device: {source}")
    return _real_device(source)


def _lsblk_paths(device: str, flag: str, *, runner: Runner) -> set[str]:
    output = _required(runner(["lsblk", flag, "-n", "-o", "PATH", device]), f"block lineage discovery for {device}")
    paths = {_real_device(line.strip()) for line in output.splitlines() if line.strip().startswith("/dev/")}
    if device not in paths:
        raise StorageError(f"block lineage evidence is incomplete for {device}")
    return paths


def device_family(device: str, *, runner: Runner = run) -> set[str]:
    resolved = _real_device(device)
    return {resolved} | _lsblk_paths(resolved, "-s", runner=runner) | _lsblk_paths(resolved, "-r", runner=runner)


def reject_boot_related(device: str, *, runner: Runner = run) -> None:
    family = device_family(device, runner=runner)
    boot_sources = {root_source(runner=runner)}
    for mountpoint in ("/boot", "/boot/efi"):
        result = runner(["findmnt", "-n", "-o", "SOURCE", "--mountpoint", mountpoint])
        if result.returncode == 1 and not result.stdout.strip() and not result.stderr.strip():
            continue  # No separate mounted filesystem at this exact location.
        source = _required(result, f"boot filesystem discovery for {mountpoint}")
        if not source.startswith("/dev/"):
            raise StorageError(f"cannot prove block lineage for {mountpoint}")
        boot_sources.add(_real_device(source))
    if any(family & device_family(source, runner=runner) for source in boot_sources):
        raise StorageError(f"refusing {device}: it is the boot/root device or a parent/child of a boot/root filesystem")


def _transport(device: str, *, runner: Runner) -> tuple[str, str | None]:
    """Resolve kernel block ancestry, not device names, vendor strings or portals.

    A partition's kernel path includes its parent disk; inverse lsblk also
    exposes underlying devices of supported stacked block devices.
    No iSCSI class or userspace tooling is needed for ordinary local disks.
    """
    sessions: set[str] = set()
    local_disks = False
    try:
        for path in _lsblk_paths(device, "-s", runner=runner):
            kernel = (SYS_BLOCK / Path(path).name).resolve(strict=True)
            # The class link must actually resolve into the kernel device tree.
            if not kernel.is_relative_to(SYS_BLOCK.parent.parent / "devices"):
                raise StorageError("block transport evidence is unavailable")
            found = {part for part in kernel.parts if _SESSION.fullmatch(part)}
            if found:
                for session in found:
                    session_path = (SYS_ISCSI / session).resolve(strict=True)
                    # The class object must belong to the very same session
                    # ancestor as this block device, not merely share a number.
                    ancestor = Path(*kernel.parts[:kernel.parts.index(session) + 1])
                    if not session_path.is_relative_to(ancestor):
                        raise StorageError("iSCSI session evidence does not match the selected device")
                    state = (session_path / "state").read_text(encoding="ascii").strip()
                    if state != "LOGGED_IN":
                        raise StorageError(f"iSCSI session is not logged in. {_ISCSI_ACTION}")
                    sessions.add(session)
            elif "virtual" not in kernel.parts:
                local_disks = True
    except (OSError, UnicodeError, RuntimeError) as exc:
        if isinstance(exc, StorageError):
            raise
        raise StorageError(f"block transport or iSCSI session evidence is unavailable. {_ISCSI_ACTION}") from exc
    if not sessions and not local_disks:
        raise StorageError("physical block transport evidence is unavailable")
    if len(sessions) > 1 or (sessions and local_disks):
        raise StorageError("ambiguous or mixed block transport; use one dedicated, single-path device")
    return ("iscsi", next(iter(sessions))[len("session"):]) if sessions else ("local", None)


def _disk_sequence(device: str) -> int:
    try:
        kernel = (SYS_BLOCK / Path(device).name).resolve(strict=True)
        for ancestor in (kernel, *kernel.parents):
            if not ancestor.is_relative_to(SYS_BLOCK.parent.parent / "devices"):
                break
            sequence = ancestor / "diskseq"
            if sequence.is_file():
                value = int(sequence.read_text(encoding="ascii").strip())
                if value > 0:
                    return value
                break
    except (OSError, UnicodeError, ValueError, RuntimeError):
        pass
    raise StorageError("kernel disk sequence is unavailable; cannot safely bind the selected device")


def _require_persistent_iscsi(session: str, *, runner: Runner) -> None:
    # A read-only query scoped to the exact live session. Never use -S
    # (show secrets), print raw output, or modify a node/target here.
    record = runner(["iscsiadm", "-m", "session", "-r", session, "-o", "show"])
    if not record.ok:
        raise StorageError(f"persistent iSCSI node evidence is unavailable. {_ISCSI_ACTION}")
    startup = re.findall(r"^node\.startup\s*=\s*(\S+)\s*$", record.stdout, re.MULTILINE)
    if startup != ["automatic"]:
        raise StorageError(f"the selected iSCSI node is not proven to log in automatically. {_ISCSI_ACTION}")
    enabled = runner(["systemctl", "is-enabled", _ISCSI_SERVICE])
    if not enabled.ok or enabled.stdout.strip() != "enabled":
        raise StorageError(f"Ubuntu open-iscsi.service is not enabled persistently. {_ISCSI_ACTION}")
    active = runner(["systemctl", "is-active", _ISCSI_SERVICE])
    if not active.ok or active.stdout.strip() != "active":
        raise StorageError(f"Ubuntu open-iscsi.service is not active; enable and start it before setup. {_ISCSI_ACTION}")


@dataclass(frozen=True)
class _Mount:
    mount_id: int
    parent_id: int
    device: tuple[int, int]
    root: str
    target: str
    options: frozenset[str]
    fs_type: str
    super_options: frozenset[str]


def _mount_path(value: str) -> str:
    # mountinfo encodes space, tab, newline and backslash as octal escapes.
    if re.search(r"\\(?!040|011|012|134)", value):
        raise ValueError("invalid mountinfo escape")
    path = re.sub(r"\\(040|011|012|134)", lambda m: chr(int(m[1], 8)), value)
    if (not path.startswith("/") or path.startswith("//")
            or str(Path(path)) != path or ".." in Path(path).parts):
        raise ValueError("invalid mountinfo path")
    return path


# Namespace files are bind-mountable kernel handles, not filesystem paths.
# Only the root field of an nsfs record may use this representation. The
# mount target must still be an absolute canonical path, and the row stays
# in the topology inventory (including when it overlaps dedicated storage).
_NSFS_ROOT = re.compile(r"[a-z][a-z0-9_]*:\[[1-9][0-9]*\]\Z")


def _mount_root(value: str, fs_type: str) -> str:
    if fs_type == "nsfs" and _NSFS_ROOT.fullmatch(value):
        return value
    return _mount_path(value)


def _parse_mountinfo(text: str, *, namespace: str = "fixture") -> list[_Mount]:
    """Parse all mount rows; errors identify a predicate, never raw options."""
    mounts = []
    ids: set[int] = set()

    def fail(row: int, predicate: str) -> StorageError:
        return StorageError(f"mount namespace evidence is malformed or ambiguous ({namespace}, row {row}: {predicate})",
                            predicate=f"mountinfo.{predicate}")

    # The kernel delimits records by LF and fields by ASCII space. Python's
    # generic splitlines()/split() also treat unrelated Unicode filename
    # characters as separators, which is not the mountinfo grammar.
    lines = text.removesuffix("\n").split("\n")
    if not text:
        raise fail(0, "empty_table")
    for n, line in enumerate(lines, 1):
        fields = line.split(" ")
        if len(fields) < 10 or any(not field or "\t" in field or "\x00" in field for field in fields):
            raise fail(n, "record_fields")
        try:
            divider = fields.index("-", 6)
        except ValueError:
            raise fail(n, "separator") from None
        if len(fields) != divider + 4:
            raise fail(n, "record_fields")
        if not all(re.fullmatch(r"[0-9]{1,20}", value) for value in fields[:2]):
            raise fail(n, "mount_ids")
        mount_id, parent_id = map(int, fields[:2])
        if mount_id <= 0 or parent_id <= 0:
            raise fail(n, "mount_ids")
        if mount_id in ids:
            raise fail(n, "duplicate_mount_id")
        if not re.fullmatch(r"[0-9]{1,20}:[0-9]{1,20}", fields[2]):
            raise fail(n, "device_number")
        major, minor = map(int, fields[2].split(":"))
        modes = fields[5].split(",")
        super_modes = fields[divider + 3].split(",")
        if sum(mode in {"ro", "rw"} for mode in modes) != 1 or "" in modes:
            raise fail(n, "mount_access_mode")
        if sum(mode in {"ro", "rw"} for mode in super_modes) != 1 or "" in super_modes:
            raise fail(n, "superblock_access_mode")
        fs_type = fields[divider + 1]
        try:
            root = _mount_root(fields[3], fs_type)
        except ValueError:
            raise fail(n, "filesystem_root") from None
        try:
            target = _mount_path(fields[4])
        except ValueError:
            raise fail(n, "mount_target") from None
        ids.add(mount_id)
        mounts.append(_Mount(mount_id, parent_id, (major, minor), root, target,
                             frozenset(modes), fs_type, frozenset(super_modes)))
    return mounts


def _mountinfo(pid: str) -> list[_Mount]:
    try:
        # Preserve literal filename bytes; text-mode universal newline
        # translation would misinterpret a legal carriage return in a path.
        text = Path(f"/proc/{pid}/mountinfo").read_bytes().decode("utf-8", errors="surrogateescape")
        return _parse_mountinfo(text, namespace=pid)
    except OSError as exc:
        raise StorageError(f"mount namespace evidence is unavailable ({pid}: read_table)", predicate="mountinfo.read_table") from exc


def _mount_namespace(pid: str) -> tuple[int, int]:
    try:
        info = os.stat(f"/proc/{pid}/ns/mnt")
        return info.st_dev, info.st_ino
    except OSError as exc:
        raise StorageError("mount namespace identity is unavailable", predicate="mountinfo.namespace_identity") from exc


def _block_number(device: str) -> tuple[int, int]:
    info = os.stat(device)
    if not stat.S_ISBLK(info.st_mode):
        raise StorageError("selected device is no longer a block device", predicate="block_identity")
    return os.major(info.st_rdev), os.minor(info.st_rdev)


def _verify_mount_topology(device: str, targets: set[str], *, runtime: bool) -> None:
    """Check the host mount and the actual namespace, not lsblk path prefixes.

    Only the existing writable state directory can be a namespace-local
    self-bind. Setup/adoption never permits aliases. The host filesystem
    must remain fully mounted, exclusive and writable in all cases.
    """
    root = str(STATE_ROOT)
    alias = str(STATE_ROOT / "state")
    number = _block_number(device)
    host_namespace = _mount_namespace("1")
    local_namespace = _mount_namespace("self")
    host = _mountinfo("1")
    local = _mountinfo("self")

    def relevant(rows: list[_Mount]) -> list[_Mount]:
        # Include foreign-device mounts under the volume as well as every
        # occurrence of the selected block device anywhere in the namespace.
        return [m for m in rows if m.device == number or
                Path(m.target).is_relative_to(STATE_ROOT)]

    def require(condition: bool, message: str, predicate: str) -> None:
        if not condition:
            raise StorageError(f"{message} ({predicate})", predicate=f"topology.{predicate}")

    def primary(rows: list[_Mount], namespace: str) -> _Mount:
        candidates = [m for m in rows if m.target == root]
        require(len(candidates) == 1, "dedicated state mount is absent or ambiguous", f"{namespace}.primary_count")
        mount, = candidates
        for condition, predicate in (
            (mount.device == number, "primary_device"),
            (mount.root == "/", "primary_root"),
            (mount.fs_type in _ALLOWED_FS, "primary_filesystem"),
            ("rw" in mount.super_options, "primary_superblock_writable"),
        ):
            require(condition, "dedicated state mount is not the full writable selected filesystem",
                    f"{namespace}.{predicate}")
        return mount

    host_rows, local_rows = relevant(host), relevant(local)
    host_root = primary(host_rows, "host")
    local_root = primary(local_rows, "self")
    require(host_rows == [host_root], "dedicated storage has unauthorized host mounts or is read-only", "host.exclusive")
    require("rw" in host_root.options, "dedicated storage has unauthorized host mounts or is read-only", "host.mount_writable")
    require(local_root.fs_type == host_root.fs_type, "selected device mount inspection disagrees with namespace evidence", "self.filesystem")
    require(targets == {m.target for m in local_rows}, "selected device mount inspection disagrees with namespace evidence", "self.lsblk_targets")
    if local_rows == [local_root] and "rw" in local_root.options:
        return

    # ProtectSystem=strict plus ReadWritePaths=<volume>/state can remount the
    # primary mount read-only in the service namespace and self-bind its
    # state directory writable. Require the exact kernel mount parent, fs
    # root, device, type and access mode; no foreign or stacked mount.
    for condition, predicate in (
        (runtime, "runtime_only"),
        (host_namespace != local_namespace, "distinct_namespace"),
        (len(local_rows) == 2, "mount_count"),
    ):
        require(condition, "dedicated storage has unauthorized namespace mounts or is read-only", predicate)
    child, = [m for m in local_rows if m is not local_root]
    for condition, predicate in (
        (child.target == alias, "alias.target"),
        (child.root == "/state", "alias.root"),
        (child.parent_id == local_root.mount_id, "alias.parent"),
        (child.device == number, "alias.device"),
        (child.fs_type == local_root.fs_type, "alias.filesystem"),
        ("rw" in child.options, "alias.mount_writable"),
        ("rw" in child.super_options, "alias.superblock_writable"),
    ):
        require(condition, "dedicated storage has an unauthorized namespace alias", predicate)
    # Do not trust an alias over a symlink or different directory. Compare
    # actual inode identity against the host view of that directory.
    require(not Path(alias).is_symlink() and Path(alias).is_dir(),
            "namespace alias does not preserve the host state directory identity", "alias.directory")
    require(os.path.samestat(os.stat(alias), os.stat("/proc/1/root" + alias)),
            "namespace alias does not preserve the host state directory identity", "alias.inode")


def _verify_unmounted(device: str) -> None:
    """Corroborate an empty lsblk inventory in host and caller namespaces."""
    try:
        number = _block_number(device)
        host, local = _mountinfo("1"), _mountinfo("self")
    except (OSError, StorageError) as exc:
        raise StorageError("unmounted device namespace evidence is unavailable or malformed",
                           predicate="unmounted_namespace_evidence") from exc
    if any(mount.device == number for mount in (*host, *local)):
        raise StorageError("selected device has a mount that contradicts lsblk",
                           predicate="unmounted_namespace_conflict")


def _selected_device(device: str, *, runner: Runner, runtime: bool = False, require_mount: bool = False) -> tuple[str, str, str | None]:
    def refuse(predicate: str) -> StorageError:
        return StorageError("selected device is ambiguous, read-only, has child devices or is mounted elsewhere"
                            f" ({predicate})", predicate=predicate)

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate lsblk JSON field")
            result[key] = value
        return result

    try:
        resolved = _real_device(device)
    except StorageError as exc:
        raise StorageError(str(exc), predicate="alias_resolution") from exc
    try:
        reject_boot_related(resolved, runner=runner)
    except StorageError as exc:
        raise StorageError(str(exc), predicate="boot_lineage") from exc
    try:
        raw = _required(runner(["lsblk", "-J", "-p", "--tree", "-o", "PATH,TYPE,RO,MOUNTPOINTS", resolved]),
                        "selected block-device inspection")
    except StorageError as exc:
        raise StorageError(str(exc), predicate="lsblk_command") from exc
    try:
        rows = json.loads(raw, object_pairs_hook=unique_object)["blockdevices"]
    except (KeyError, TypeError, ValueError):
        raise refuse("lsblk_schema") from None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise refuse("selected_row_count")
    row = rows[0]
    try:
        if not isinstance(row.get("path"), str) or _real_device(row["path"]) != resolved:
            raise refuse("selected_path")
    except (StorageError, OSError, ValueError, TypeError) as exc:
        raise refuse("selected_path") from exc
    if row.get("type") not in ("disk", "part", "lvm", "crypt"):
        raise refuse("selected_type")
    if row.get("ro") is not False:
        raise refuse("selected_read_only")
    if "children" in row and row["children"] != []:
        raise refuse("selected_children")
    mounts = row.get("mountpoints")
    if not isinstance(mounts, list):
        raise refuse("mountpoints_schema")
    # Ubuntu util-linux has emitted both [null] and [] for no mountpoints.
    # Only those exact representations are eligible for unmounted admission.
    # Missing/null fields, empty strings, mixed lists and duplicate targets
    # are not evidence of an unmounted device.
    unmounted = mounts == [] or mounts == [None]
    if not unmounted:
        if (not all(isinstance(mount, str) and mount for mount in mounts)
                or len(set(mounts)) != len(mounts) or str(STATE_ROOT) not in mounts):
            raise refuse("mountpoints_targets")
        try:
            _verify_mount_topology(resolved, set(mounts), runtime=runtime)
        except (OSError, StorageError) as exc:
            message = str(exc) if isinstance(exc, StorageError) else "selected device mount evidence became unavailable"
            raise StorageError(message, predicate=getattr(exc, "predicate", None) or "mounted_topology") from exc
    elif runtime or require_mount:
        raise StorageError("dedicated state mount is absent from selected device inspection", predicate="required_mount_absent")
    else:
        _verify_unmounted(resolved)
    try:
        transport, session = _transport(resolved, runner=runner)
    except StorageError as exc:
        raise StorageError(str(exc), predicate="transport") from exc
    return resolved, transport, session


def preflight(device: str, *, runner: Runner = run) -> StorageSelection:
    """Read-only admission; connection and persistent login are Ubuntu-owned."""
    resolved, transport, session = _selected_device(device, runner=runner)
    try:
        epoch = _disk_sequence(resolved)
    except StorageError as exc:
        raise StorageError(str(exc), predicate="disk_sequence") from exc
    if session is not None:
        try:
            _require_persistent_iscsi(session, runner=runner)
        except StorageError as exc:
            raise StorageError(str(exc), predicate="iscsi_persistence") from exc
    return StorageSelection(device, resolved, transport, session, epoch)


def _check_selection(selection: StorageSelection, device: str,
                     observed: tuple[str, str, str | None]) -> None:
    if (device != selection.device
            or observed != (selection.resolved, selection.transport, selection.session)
            or _disk_sequence(selection.resolved) != selection.disk_sequence):
        raise StorageError("selected block device changed after setup preflight; review the attachment and re-run setup")


def inventory(*, runner: Runner = run) -> list[dict[str, object]]:
    raw = _required(runner(["lsblk", "-J", "-b", "-p", "-o", "PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID,MODEL"]), "block-device inventory")
    try: payload = json.loads(raw)
    except json.JSONDecodeError as exc: raise StorageError("lsblk returned invalid JSON") from exc
    rows: list[dict[str, object]] = []
    def visit(node: Mapping[str, object]) -> None:
        path, kind = node.get("path"), node.get("type")
        if isinstance(path, str) and kind in {"disk", "part", "lvm", "crypt"}:
            try: _, transport, _ = _selected_device(path, runner=runner)
            except StorageError: pass
            else:
                rows.append({"path": path, "type": kind, "size": int(node.get("size") or 0), "fstype": str(node.get("fstype") or ""), "mountpoints": tuple(m for m in (node.get("mountpoints") or []) if isinstance(m, str) and m), "uuid": str(node.get("uuid") or ""), "model": str(node.get("model") or "").strip(), "transport": transport})
        for child in node.get("children") or []:
            if isinstance(child, dict): visit(child)
    for item in payload.get("blockdevices") or []:
        if isinstance(item, dict): visit(item)
    return rows


def _blkid(device: str, field: str, *, runner: Runner) -> str:
    result = runner(["blkid", "-p", "-o", "value", "-s", field, device])
    if result.ok:
        return result.stdout.strip()
    if result.returncode == 2 and not result.stdout.strip() and not result.stderr.strip():
        return ""
    raise StorageError("cannot prove selected filesystem signatures or identity; do not format")


def _mounted_source(target: Path, *, runner: Runner) -> str:
    return _required(runner(["findmnt", "-n", "-o", "SOURCE", "--mountpoint", str(target)]), f"mount discovery for {target}")


def _unique_uuid(device: str, uuid: str, *, runner: Runner) -> None:
    # lsblk uses the kernel/udev inventory; the selected UUID is independently
    # probed directly on the block device. Missing or duplicate evidence fails.
    output = _required(runner(["lsblk", "-r", "-n", "-p", "-o", "PATH,UUID"]),
                       "filesystem UUID inventory")
    matching = set()
    for line in output.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1].lower() == uuid.lower():
            matching.add(_real_device(fields[0]))
    if matching != {device}:
        raise StorageError("expected filesystem UUID is absent or ambiguous in the block-device inventory; check attachments")


def _atomic_write(path: Path, text: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle: handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(tmp, path); os.chmod(path, mode)
    except Exception: tmp.unlink(missing_ok=True); raise


def _identity_from_mount(*, runner: Runner, runtime: bool = False) -> StorageIdentity:
    if STATE_ROOT.is_symlink() or not STATE_ROOT.is_mount():
        raise StorageError(f"required dedicated state mount is absent: {STATE_ROOT}; reconnect the expected data volume and mount it by UUID")
    source = _mounted_source(STATE_ROOT, runner=runner)
    if not source.startswith("/dev/"):
        raise StorageError(f"state mount source is not a supported block device: {source}")
    resolved, transport, _ = _selected_device(source, runner=runner, runtime=runtime, require_mount=True)
    fs_type, uuid = _blkid(resolved, "TYPE", runner=runner), _blkid(resolved, "UUID", runner=runner)
    if fs_type not in _ALLOWED_FS: raise StorageError(f"state filesystem must be ext4 or xfs, got {fs_type or 'unknown'}")
    if not _UUID.fullmatch(uuid): raise StorageError("state filesystem has no stable UUID")
    _unique_uuid(resolved, uuid, runner=runner)
    if os.stat(STATE_ROOT).st_dev == os.stat("/").st_dev:
        raise StorageError("production state resolves to the boot/root filesystem")
    if os.stat(STATE_ROOT).st_dev != os.stat(resolved).st_rdev:
        raise StorageError("mounted filesystem device does not match the selected block device")
    return StorageIdentity(uuid=uuid, fs_type=fs_type, source=resolved, transport=transport)


def _load_identity(path: Path, label: str) -> StorageIdentity:
    try:
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode): raise StorageError(f"{label} is not a regular file: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
    except StorageError: raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc: raise StorageError(f"cannot read {label} {path}: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1: raise StorageError(f"{label} has an unsupported schema")
    try: identity = StorageIdentity(uuid=str(payload["uuid"]), fs_type=str(payload["fs_type"]), source=str(payload["source"]), mount=str(payload["mount"]), transport=str(payload.get("transport", "local")))
    except KeyError as exc: raise StorageError(f"{label} is incomplete") from exc
    if identity.mount != str(STATE_ROOT) or identity.fs_type not in _ALLOWED_FS or not _UUID.fullmatch(identity.uuid) or identity.transport not in {"local", "iscsi"}: raise StorageError(f"{label} is invalid")
    return identity


def load_identity(path: Path = HOST_IDENTITY_FILE) -> StorageIdentity: return _load_identity(path, "host storage identity")
def load_volume_marker(path: Path = VOLUME_MARKER) -> StorageIdentity: return _load_identity(path, "volume ownership marker")
def _same_identity(left: StorageIdentity, right: StorageIdentity) -> bool: return (left.uuid, left.fs_type, left.mount) == (right.uuid, right.fs_type, right.mount)


def verify(*, runner: Runner = run, require_marker: bool = True) -> StorageIdentity:
    try:
        actual = _identity_from_mount(runner=runner, runtime=True)
    except OSError as exc:
        raise StorageError("state mount or block-device evidence became unavailable; reconnect the expected data volume and verify its mount") from exc
    expected = load_identity()
    if not _same_identity(actual, expected): raise StorageError(f"wrong filesystem mounted at {STATE_ROOT}: expected UUID={expected.uuid} {expected.fs_type}, got UUID={actual.uuid} {actual.fs_type}")
    if actual.transport != expected.transport:
        raise StorageError("mounted block transport differs from the host storage identity; review the attachment and mount ordering")
    if require_marker:
        marker = load_volume_marker()
        if not _same_identity(marker, expected): raise StorageError("mounted filesystem ownership marker does not match the host-side expected identity")
    return actual


def _write_identity(path: Path, identity: StorageIdentity, label: str) -> None:
    if path.exists() or path.is_symlink():
        existing = _load_identity(path, label)
        if not _same_identity(existing, identity): raise StorageError(f"existing {label} belongs to a different filesystem; refusing silent replacement")
        return
    _atomic_write(path, json.dumps(identity.as_dict(), indent=2, sort_keys=True) + "\n", 0o600)


def write_identity(identity: StorageIdentity, path: Path = HOST_IDENTITY_FILE) -> None: _write_identity(path, identity, "host storage identity")
def write_volume_marker(identity: StorageIdentity, path: Path = VOLUME_MARKER) -> None: _write_identity(path, identity, "volume ownership marker")

def _fstab_line(identity: StorageIdentity) -> str:
    options = "noatime,nofail,x-systemd.rw-only,x-systemd.device-bound"
    if identity.transport == "iscsi":
        options += ",x-systemd.device-timeout=120s,_netdev,x-systemd.requires=open-iscsi.service"
    else:
        options += ",x-systemd.device-timeout=30s"
    return f"UUID={identity.uuid}\t{STATE_ROOT}\t{identity.fs_type}\t{options}\t0\t2"


def _fstab_update(identity: StorageIdentity | None, text: str) -> str:
    kept = []
    found = False
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 2 and not line.lstrip().startswith("#"):
            if identity and fields[0].lower() == f"UUID={identity.uuid}".lower() and fields[1] != str(STATE_ROOT):
                raise StorageError("selected UUID is configured for another mount in fstab; resolve the conflict explicitly")
            if fields[1] == str(STATE_ROOT):
                if (found or identity is None or fields[0].lower() != f"UUID={identity.uuid}".lower()
                        or fields[2:3] != [identity.fs_type]):
                    raise StorageError("conflicting dedicated mount in fstab; resolve the conflict explicitly")
                found = True
                continue
        kept.append(line)
    if identity is not None:
        kept.append(_fstab_line(identity))
    return "\n".join(kept) + "\n"


def _fstab_preflight(identity: StorageIdentity | None, *, path: Path = FSTAB) -> None:
    _fstab_update(identity, path.read_text(encoding="utf-8") if path.exists() else "")


def ensure_fstab(identity: StorageIdentity, *, path: Path = FSTAB) -> None:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    new = _fstab_update(identity, text)
    if new != text:
        _atomic_write(path, new, 0o644)


def ensure_docker_guard(identity: StorageIdentity, *, path: Path = DOCKER_DROPIN,
                        installed: bool = False) -> None:
    # Docker may restart the private Vaultwarden container itself. Bind it to
    # the mount. Before the first package installation no appliance containers
    # exist; after release installation, use the same complete identity gate
    # before every Docker start, including daemon restarts.
    text = ("[Unit]\n" + f"RequiresMountsFor={STATE_ROOT}\n"
            + f"ConditionPathIsMountPoint={STATE_ROOT}\n"
            + f"BindsTo={MOUNT_UNIT}\nAfter={MOUNT_UNIT}\n[Service]\n"
            + f"ExecStartPre=/usr/bin/findmnt -n --mountpoint {STATE_ROOT} --source UUID={identity.uuid} --types {identity.fs_type} --options rw\n")
    if installed or CURRENT_STORAGE.is_file():
        text += f"ExecStartPre=/usr/bin/python3 -B -I {CURRENT_STORAGE}\n"
    _atomic_write(path, text, 0o644)


def finalize_docker_guard(identity: StorageIdentity, *, runner: Runner = run) -> None:
    if not CURRENT_STORAGE.is_file():
        raise StorageError("installed storage verification owner is missing")
    ensure_docker_guard(identity, installed=True)
    if not runner(["systemctl", "daemon-reload"]).ok:
        raise StorageError("systemctl daemon-reload failed after finalizing the Docker storage guard")


def _confirm(prompt: str, *, acknowledgement: bool, interactive: bool) -> None:
    if acknowledgement: return
    if not interactive: raise StorageError(prompt)
    if input(prompt + " Type YES to continue: ") != "YES": raise StorageError("storage confirmation was not received")


def _signature_types(device: str, *, runner: Runner) -> set[str]:
    # Listing mode is read-only and already reports all visible signatures.
    # Do not add --all here: util-linux treats it as the erase selector and
    # rejects it when combined with --output on the supported Ubuntu LTS releases.
    result = runner(["wipefs", "--noheadings", "--output", "TYPE", device])
    if not result.ok:
        detail = result.stderr.strip() or result.stdout.strip() or "command unavailable"
        raise StorageError(f"cannot prove selected-device signatures because wipefs failed: {detail}")
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def _selected_identity(resolved: str, fs_type: str, *, runner: Runner, transport: str = "local") -> StorageIdentity:
    uuid = _blkid(resolved, "UUID", runner=runner)
    if not _UUID.fullmatch(uuid): raise StorageError("selected filesystem has no stable UUID")
    _unique_uuid(resolved, uuid, runner=runner)
    return StorageIdentity(uuid=uuid, fs_type=fs_type, source=resolved, transport=transport)


def _proven_prior_setup(identity: StorageIdentity) -> bool:
    """True only when both independent host identity and mounted-volume marker prove this filesystem."""
    try:
        expected, marker = load_identity(), load_volume_marker()
    except StorageError:
        return False
    return _same_identity(identity, expected) and _same_identity(identity, marker)


def _require_empty_unmounted_state() -> None:
    """Never conceal root-filesystem state, including after an operator prompt."""
    if STATE_ROOT.is_symlink():
        raise StorageError("dedicated state mountpoint must not be a symlink")
    if STATE_ROOT.is_mount():
        raise StorageError("dedicated state mounted unexpectedly; review storage before provisioning")
    if STATE_ROOT.exists() and (not STATE_ROOT.is_dir() or any(STATE_ROOT.iterdir())):
        raise StorageError("unmounted state directory is not empty or is unsafe; do not hide root-filesystem data")


def provision(device: str, *, acknowledge_existing: bool = False, acknowledge_format: bool = False,
              interactive: bool = False, selection: StorageSelection | None = None,
              runner: Runner = run) -> StorageIdentity:
    resolved, transport, session = _selected_device(device, runner=runner)
    if selection is not None:
        _check_selection(selection, device, (resolved, transport, session))
    if session is not None:
        _require_persistent_iscsi(session, runner=runner)

    # If a host already has an identity, a missing or blank replacement is
    # never a first-run format opportunity. Check before any destructive act.
    expected = load_identity() if HOST_IDENTITY_FILE.exists() or HOST_IDENTITY_FILE.is_symlink() else None
    if STATE_ROOT.is_symlink():
        raise StorageError("dedicated state mountpoint must not be a symlink")
    mounted = _identity_from_mount(runner=runner) if STATE_ROOT.is_mount() else None
    if not mounted:
        _require_empty_unmounted_state()
    fs_type = _blkid(resolved, "TYPE", runner=runner)
    if fs_type:
        if fs_type not in _ALLOWED_FS:
            raise StorageError(f"unknown/unsupported filesystem {fs_type!r}; only ext4/xfs may be adopted")
        signatures = _signature_types(resolved, runner=runner)
        if signatures != {fs_type}:
            raise StorageError("selected existing filesystem has mixed/unknown or unproven signatures")
        selected = _selected_identity(resolved, fs_type, runner=runner, transport=transport)
        if mounted and not _same_identity(mounted, selected):
            raise StorageError(f"{STATE_ROOT} is already mounted from another UUID; refusing to rewrite persistent mount state")
        if expected and (not _same_identity(expected, selected) or expected.transport != transport):
            raise StorageError("selected device does not match the existing host storage identity; refusing replacement")
        _fstab_preflight(selected)
        prior_setup = acknowledge_format and mounted and _proven_prior_setup(selected)
        # A recorded identity is not by itself volume ownership proof.
        # A remount must prove the marker before any persistent writes below.
        if not prior_setup and not (expected and acknowledge_format):
            _confirm(f"Existing {fs_type} filesystem detected on {device}; adoption requires explicit acknowledgement.",
                     acknowledgement=acknowledge_existing, interactive=interactive)
    else:
        if expected or mounted:
            raise StorageError("existing host storage identity or mount is present; refusing to format a blank replacement")
        _fstab_preflight(None)
        signatures = _signature_types(resolved, runner=runner)
        if signatures:
            raise StorageError("selected device has unknown data signatures; refusing automatic formatting")
        epoch = _disk_sequence(resolved)
        if selection is not None and epoch != selection.disk_sequence:
            raise StorageError("selected block device changed after setup preflight; refusing formatting")
        _confirm(f"Blank device {device} will be formatted as ext4; destructive acknowledgement is required.",
                 acknowledgement=acknowledge_format, interactive=interactive)
        # Recheck the same alias, lineage, session and blank signatures after
        # the confirmation, immediately before invoking the formatter.
        if (_selected_device(device, runner=runner) != (resolved, transport, session)
                or _disk_sequence(resolved) != epoch
                or STATE_ROOT.is_mount() or HOST_IDENTITY_FILE.exists() or HOST_IDENTITY_FILE.is_symlink()):
            raise StorageError("selected block device or host storage changed during confirmation; refusing formatting")
        _fstab_preflight(None)
        if session is not None:
            _require_persistent_iscsi(session, runner=runner)
        if _blkid(resolved, "TYPE", runner=runner) or _signature_types(resolved, runner=runner):
            raise StorageError("selected device signatures changed during confirmation; refusing formatting")
        _require_empty_unmounted_state()
        if not runner(["mkfs.ext4", "-L", "vwoci-data", resolved]).ok:
            raise StorageError("mkfs.ext4 failed")
        if not runner(["udevadm", "settle", "--timeout=10"]).ok:
            raise StorageError("device evidence did not settle after formatting; inspect the filesystem before rerunning")
        fs_type = "ext4"
        selected = _selected_identity(resolved, fs_type, runner=runner, transport=transport)

    if selection is not None:
        _check_selection(selection, device, _selected_device(device, runner=runner))
    STATE_ROOT.mkdir(parents=True, exist_ok=True)
    if not mounted:
        if _selected_device(device, runner=runner) != (resolved, transport, session):
            raise StorageError("selected block device changed before mounting")
        if (_blkid(resolved, "TYPE", runner=runner) != selected.fs_type
                or _blkid(resolved, "UUID", runner=runner) != selected.uuid):
            raise StorageError("selected filesystem identity changed before mounting")
        _unique_uuid(resolved, selected.uuid, runner=runner)
        _require_empty_unmounted_state()
        if not runner(["mount", "-o", "rw", resolved, str(STATE_ROOT)]).ok:
            raise StorageError("failed to mount selected filesystem; check authorized storage connectivity")
    actual = _identity_from_mount(runner=runner)
    if not _same_identity(actual, selected) or actual.transport != transport or actual.source != resolved:
        raise StorageError("mounted filesystem does not match the selected device")
    if expected:
        if not _same_identity(load_volume_marker(), expected):
            raise StorageError("mounted volume ownership marker does not match existing host storage identity")
    # Existing marker conflicts fail before host identity or fstab changes.
    if VOLUME_MARKER.exists() or VOLUME_MARKER.is_symlink():
        if not _same_identity(load_volume_marker(), actual):
            raise StorageError("mounted volume ownership marker does not match selected filesystem")
    ensure_fstab(actual)
    write_volume_marker(actual)
    write_identity(actual)
    ensure_docker_guard(actual)
    if not runner(["systemctl", "daemon-reload"]).ok:
        raise StorageError("systemctl daemon-reload failed after installing the Docker mount guard")
    return verify(runner=runner)


if __name__ == "__main__":
    try:
        verify()
    except (StorageError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
