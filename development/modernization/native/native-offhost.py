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


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "identity", "tools", "volatile-root", "receipt"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--candidate", required=True)
    args = p.parse_args()
    try:
        check(platform.system() == "Linux" and sys.flags.isolated and os.geteuid() != 0)
        check(re.fullmatch(r"[0-9a-f]{40}", args.candidate))
        # Independently verify the checkout and all tracked content before imports.
        prefix = ["git", "--no-optional-locks", "-C", str(ROOT)]
        check(subprocess.check_output([*prefix,"rev-parse","HEAD"]).decode().strip() == args.candidate)
        check(not subprocess.check_output([*prefix,"status","--porcelain","--untracked-files=all"]))
        for row in filter(None, subprocess.check_output([*prefix,"ls-tree","-r","-z",args.candidate]).split(b"\0")):
            fields, name = row.split(b"\t", 1)
            mode, kind, sha = fields.decode().split()
            file = ROOT / name.decode()
            check(kind == "blob" and not file.is_symlink() and file.is_file())
            content = file.read_bytes()
            check(hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest() == sha)
        check(not list((ROOT / "vaultwarden_oci").rglob("__pycache__")))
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
        lines = [line.strip() for line in identity.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
        check(len(lines) == 1 and lines[0].startswith("AGE-SECRET-KEY-PQ-1"))
        del lines
        check(args.archive.is_file() and not args.archive.is_symlink() and digest(args.archive) == args.archive_sha256)
        check(args.volatile_root.is_dir() and not args.volatile_root.is_symlink())
        fmt = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target", str(args.volatile_root)], text=True).strip()
        check(fmt in {"tmpfs", "ramfs"})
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
                return cli.CommandResult(tuple(argv), "success" if completed.returncode == 0 else "nonzero",
                                         completed.returncode, completed.stdout, "")
            environment = env
            staging = scratch / "staging"
            staging.mkdir(mode=0o700)
            manifest = recovery._decrypt_and_validate(args.archive.resolve(), identity, staging, runner=runner)
            _, offline = recovery._validate_offline_sops(staging / "payload", identity, runner=runner)
            database = staging / "payload/data/db.sqlite3"
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            result = {"verdict": "PASS_SCOPED", "candidate": args.candidate, "archive_sha256": args.archive_sha256,
                      "manifest_file_count": len(manifest["files"]), "hybrid_archive": "PASS", "offline_sops": "PASS",
                      "sqlite_integrity": "PASS", "offline_recipient_sha256": hashlib.sha256(offline.encode()).hexdigest(),
                      "operational_identity_supplied": False, "scope": "only designated offline identity supplied; populated client restore is separate"}
        check(not scratch.exists() and digest(args.archive) == args.archive_sha256)
        with args.receipt.open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2, sort_keys=True); out.write("\n")
        print("PSM_OFFHOST=PASS_SCOPED")
        print("RECEIPT_SHA256=" + digest(args.receipt))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, ImportError, subprocess.SubprocessError, sqlite3.Error):
        print("PSM_OFFHOST=HOLD (details withheld; preserve original encrypted evidence)", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
