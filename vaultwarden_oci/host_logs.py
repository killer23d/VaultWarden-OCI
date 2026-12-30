"""Host-owned security telemetry, deliberately independent of vault storage."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from . import storage

ROOT = Path("/var/log/vaultwarden-oci")
CADDY = ROOT / "caddy" / "access.log"
VAULTWARDEN = ROOT / "vaultwarden" / "vaultwarden.log"


class HostLogError(RuntimeError):
    """An unsafe host log path must never be repaired or followed."""


_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _check_dir(fd: int, uid: int, gid: int, *, private: bool,
               forbidden_device: int | None = None) -> None:
    info = os.fstat(fd)
    mode = stat.S_IMODE(info.st_mode)
    if (info.st_uid != uid or (private and info.st_gid != gid)
            or (mode != 0o700 if private else bool(mode & 0o022))
            or info.st_dev == forbidden_device):
        raise HostLogError("unsafe or dedicated-device host security-log directory")


def _child_dir(parent: int, name: str, uid: int, gid: int,
               forbidden_device: int | None) -> int:
    created = False
    try:
        os.mkdir(name, 0o700, dir_fd=parent)
        created = True
    except FileExistsError:
        pass
    fd = os.open(name, _DIR_FLAGS, dir_fd=parent)
    try:
        # Only a newly created directory is initialized. Never repair an
        # existing unexpected owner/mode or follow a symlink/bind alias.
        if os.fstat(fd).st_dev == forbidden_device:
            raise HostLogError("host security-log directory aliases dedicated storage")
        if created:
            os.fchown(fd, uid, gid)
            os.fchmod(fd, 0o700)
        _check_dir(fd, uid, gid, private=True, forbidden_device=forbidden_device)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _root_fd(root: Path, *, uid: int, gid: int, forbidden_device: int | None) -> int:
    parent = os.open(root.parent, _DIR_FLAGS)
    try:
        _check_dir(parent, uid, gid, private=False, forbidden_device=forbidden_device)
        return _child_dir(parent, root.name, uid, gid, forbidden_device)
    finally:
        os.close(parent)


def prepare_root(root: Path = ROOT, *, uid: int = 0, gid: int = 0,
                 forbidden_device: int | None = None) -> None:
    """Provision only the explicit host logging anchor."""
    try:
        fd = _root_fd(root, uid=uid, gid=gid, forbidden_device=forbidden_device)
        os.close(fd)
    except OSError as exc:
        raise HostLogError("cannot provision host security-log root") from exc


def _log_file(parent: int, name: str, uid: int, gid: int,
              forbidden_device: int | None) -> None:
    flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
    created = False
    try:
        fd = os.open(name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
        created = True
    except FileExistsError:
        # Validate the existing inode before opening it for append.
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or (before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode)) != (uid, gid, 0o600)
                or before.st_dev == forbidden_device):
            raise HostLogError("unsafe existing host security-log file")
        fd = os.open(name, flags, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_dev == forbidden_device):
            raise HostLogError("unsafe host security-log inode")
        if not created and (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino):
            raise HostLogError("host security-log file changed during admission")
        if created:
            os.fchown(fd, uid, gid)
            os.fchmod(fd, 0o600)
        info = os.fstat(fd)
        if (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (uid, gid, 0o600):
            raise HostLogError("unsafe host security-log custody")
    finally:
        os.close(fd)


def prepare(*, vaultwarden_uid: int, vaultwarden_gid: int,
            caddy_uid: int, caddy_gid: int, root: Path = ROOT,
            uid: int = 0, gid: int = 0, forbidden_device: int | None = None) -> None:
    """Prepare exact private paths, even before the first web container runs."""
    try:
        fd = _root_fd(root, uid=uid, gid=gid, forbidden_device=forbidden_device)
        try:
            for service, filename, owner, group in (
                ("vaultwarden", VAULTWARDEN.name, vaultwarden_uid, vaultwarden_gid),
                ("caddy", CADDY.name, caddy_uid, caddy_gid),
            ):
                child = _child_dir(fd, service, owner, group, forbidden_device)
                try:
                    _log_file(child, filename, owner, group, forbidden_device)
                finally:
                    os.close(child)
        finally:
            os.close(fd)
    except OSError as exc:
        raise HostLogError("cannot prepare host security logs") from exc


def dedicated_device() -> int:
    """Call only after storage admission; no fallback to the boot filesystem."""
    return storage.STATE_ROOT.stat().st_dev


def healthy(*, vaultwarden_uid: int, vaultwarden_gid: int,
            caddy_uid: int, caddy_gid: int, root: Path = ROOT,
            uid: int = 0, gid: int = 0, forbidden_device: int | None = None) -> bool:
    """Observe the exact host log custody without creating or changing paths."""
    try:
        parent = os.open(root.parent, _DIR_FLAGS)
        try:
            _check_dir(parent, uid, gid, private=False, forbidden_device=forbidden_device)
            fd = os.open(root.name, _DIR_FLAGS, dir_fd=parent)
            try:
                _check_dir(fd, uid, gid, private=True, forbidden_device=forbidden_device)
                for service, filename, owner, group in (
                    ("vaultwarden", VAULTWARDEN.name, vaultwarden_uid, vaultwarden_gid),
                    ("caddy", CADDY.name, caddy_uid, caddy_gid),
                ):
                    child = os.open(service, _DIR_FLAGS, dir_fd=fd)
                    try:
                        _check_dir(child, owner, group, private=True, forbidden_device=forbidden_device)
                        info = os.stat(filename, dir_fd=child, follow_symlinks=False)
                        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                                or info.st_dev == forbidden_device
                                or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (owner, group, 0o600)):
                            return False
                    finally:
                        os.close(child)
            finally:
                os.close(fd)
        finally:
            os.close(parent)
    except (OSError, HostLogError):
        return False
    return True
