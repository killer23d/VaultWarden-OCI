#!/usr/bin/env python3
"""Independently decrypt a selected test recovery point on a trusted Linux workstation.

Only the specified offline identity is passed to Age/SOPS. The recovery owner
validates its own archive/manifest and SOPS boundaries. No plaintext receipt,
provider credential, operational identity, or raw subprocess output is retained.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import os
import pathlib
import platform
import re
import resource
import runpy
import tarfile
import sqlite3
import stat
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(ok):
    if not ok:
        raise RuntimeError("off-host input or qualification failed")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# Recovery owner emits an uncompressed PAX tar. Bound both the decrypted tar
# and worst-case tmpfs allocation before invoking Age. A tar member consumes
# at least one 512-byte header; allow one allocation block plus one directory
# allocation block per possible header, alongside the tar and payload bytes.
# The reserve covers filesystem metadata and the small SQLite/config checks.
RESERVE = 8 * 1024 * 1024


def staging_budget(archive_size, block_size):
    check(type(archive_size) is int and archive_size > 0 and block_size >= 512)
    headers = archive_size // 512 + 1
    return 2 * archive_size + 2 * headers * block_size + RESERVE, 2 * headers + 32


def volatile_preflight(root, archive_size):
    check(root.is_dir() and not root.is_symlink())
    result = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target", str(root)], text=True).split()
    # Multiple matching records are possible in a container mount namespace;
    # every reported type must agree and be RAM-backed.
    check(len(set(result)) == 1 and result[0] in {"tmpfs", "ramfs"})
    swaps = pathlib.Path("/proc/swaps").read_text().splitlines()
    check(bool(swaps) and len(swaps) == 1)
    fs = os.statvfs(root)
    required, inodes = staging_budget(archive_size, max(fs.f_frsize, fs.f_bsize))
    available = fs.f_bavail * fs.f_frsize
    print(f"STAGING_REQUIRED_BYTES={required}\nSTAGING_AVAILABLE_BYTES={available}\nSTAGING_REQUIRED_INODES={inodes}")
    check(available >= required and fs.f_favail >= inodes)
    return required


def validate_plain_tar(tar_path, archive_size):
    # No compressed or sparse tar expansion, duplicate names or oversized
    # members before the production recovery owner's extraction is called.
    check(tar_path.is_file() and 0 < tar_path.stat().st_size <= archive_size)
    count, size, names = 0, 0, set()
    with tarfile.open(tar_path, "r:") as tar:
        for member in tar:
            count += 1
            size += member.size
            check(count <= archive_size // 512 + 1 and size <= archive_size
                  and 0 <= member.size <= archive_size and member.name not in names and not member.issparse()
                  and (member.isdir() or member.isreg()))
            names.add(member.name)
    check(count > 0)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "identity", "tools", "volatile-root", "receipt", "artifact"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--artifact-sha256", required=True)
    p.add_argument("--approval-sha256", required=True)
    p.add_argument("--begin-manifest-sha256", required=True)
    p.add_argument("--source-role", required=True, choices=("P", "I", "RI"))
    p.add_argument("--custody", required=True, choices=("trusted-workstation", "managed-disposable-session"))
    p.add_argument("--single-slot-approval", type=pathlib.Path)
    args = p.parse_args()
    try:
        check(platform.system() == "Linux" and sys.flags.isolated and os.geteuid() != 0)
        check(all(re.fullmatch(r"[0-9a-f]{64}", value) for value in
                  (args.approval_sha256, args.begin_manifest_sha256, args.archive_sha256)))
        # Disable core dumps before touching a private identity or plaintext.
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        checkpoint = runpy.run_path(str(HERE / "native-checkpoint.py"))
        checkpoint["source_guard"](args.candidate, args.tree, args.artifact, args.artifact_sha256)
        custody_identity = {}
        if args.single_slot_approval:
            check(args.custody == "managed-disposable-session")
            single = runpy.run_path(str(HERE / "native-single-slot.py"))
            scope = {"candidate": args.candidate, "tree": args.tree, "artifact_sha256": args.artifact_sha256}
            approval = single["validate_approval"](checkpoint["read_json"](args.single_slot_approval, args.approval_sha256), scope)
            custody_identity = single["verify_custody"](approval)
        else:
            check(args.source_role != "RI")
        sys.path.insert(0, str(ROOT))
        from vaultwarden_oci import cli, recovery, secrets, setup, update_versions
        arch = update_versions.architecture_name()
        binary = {}
        for name, logical in (("age", secrets.AGE_BINARY), ("age-keygen", secrets.AGE_KEYGEN_BINARY),
                              ("age-inspect", secrets.AGE_INSPECT_BINARY), ("sops", secrets.SOPS_BINARY)):
            path = args.tools.resolve() / name
            expected = setup.SOPS_SHA256[arch] if name == "sops" else setup.AGE_ASSETS[arch][name]
            check(path.is_file() and not path.is_symlink() and digest(path) == expected and os.access(path, os.X_OK))
            binary[str(logical)] = str(path)
        identity = args.identity.absolute()
        info = identity.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600)
        if args.custody == "managed-disposable-session":
            check(identity.resolve().is_relative_to(args.volatile_root.resolve()))
            parent = identity.parent.lstat()
            check(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid()
                  and stat.S_IMODE(parent.st_mode) == 0o700)
            identity_fs = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target",
                                                   str(identity)], text=True).split()
            check(len(set(identity_fs)) == 1 and identity_fs[0] in {"tmpfs", "ramfs"})
        lines = [line.strip() for line in identity.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
        check(len(lines) == 1 and lines[0].startswith("AGE-SECRET-KEY-PQ-1"))
        del lines
        check(args.archive.is_file() and not args.archive.is_symlink() and digest(args.archive) == args.archive_sha256)
        archive_size = args.archive.stat().st_size
        required = volatile_preflight(args.volatile_root, archive_size)
        with tempfile.TemporaryDirectory(prefix="vwoci-offhost-", dir=args.volatile_root) as directory:
            scratch = pathlib.Path(directory)
            home = scratch / "empty-home"
            home.mkdir(mode=0o700)
            config = home / "config.yaml"
            config.write_text("{}\n")
            env = {"HOME": str(home), "XDG_CONFIG_HOME": str(home), "TMPDIR": str(scratch),
                   "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "SOPS_CONFIG": str(config)}
            def runner(argv, *, env=None):
                # Ignore ambient/user-provided config. Only explicit offline identity
                # is selected for the SOPS subprocess. Age has an explicit -i.
                clean = dict(environment)
                if argv[0] == str(secrets.SOPS_BINARY):
                    clean["SOPS_AGE_KEY_FILE"] = str(identity)
                completed = subprocess.run([binary[argv[0]], *argv[1:]], env=clean, text=True, cwd=home,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                           timeout=300, check=False)
                if completed.returncode == 0 and argv[0] == str(secrets.AGE_BINARY) and "--decrypt" in argv and "--output" in argv:
                    validate_plain_tar(pathlib.Path(argv[argv.index("--output") + 1]), archive_size)
                return cli.CommandResult(tuple(argv), "success" if completed.returncode == 0 else "nonzero",
                                         completed.returncode, completed.stdout, "")
            environment = env
            staging = scratch / "staging"
            staging.mkdir(mode=0o700)
            manifest = recovery._decrypt_and_validate(args.archive.resolve(), identity, staging, runner=runner)
            _, offline = recovery._validate_offline_sops(staging / "payload", identity, runner=runner)
            database = staging / "payload/data/db.sqlite3"
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("PRAGMA temp_store=MEMORY")
                check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            result = {**custody_identity, "verdict": "PASS_SCOPED", "candidate": args.candidate, "tree": args.tree,
                      "artifact_sha256": args.artifact_sha256, "approval_sha256": args.approval_sha256,
                      "begin_manifest_sha256": args.begin_manifest_sha256, "source_role": args.source_role,
                      "archive_sha256": args.archive_sha256, "custody": args.custody,
                      "staging_required_bytes": required, "volatile_staging_and_swap_guard": "PASS",
                      "manifest_file_count": len(manifest["files"]), "hybrid_archive": "PASS", "offline_sops": "PASS",
                      "sqlite_integrity": "PASS", "offline_recipient_sha256": hashlib.sha256(offline.encode()).hexdigest(),
                      "operational_identity_supplied": False, "scope": "only designated offline identity supplied; populated client restore is separate"}
        check(not scratch.exists() and digest(args.archive) == args.archive_sha256)
        with args.receipt.open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2, sort_keys=True); out.write("\n")
        print("PSM_OFFHOST=PASS_SCOPED")
        print("RECEIPT_SHA256=" + digest(args.receipt))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, ImportError, subprocess.SubprocessError, sqlite3.Error, tarfile.TarError):
        print("PSM_OFFHOST=HOLD (details withheld; preserve original encrypted evidence)", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
