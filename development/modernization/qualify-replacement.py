#!/usr/bin/env python3
"""Engineering-only exact prior-archive -> current restore fixtures. No live host or crypto."""
from __future__ import annotations

import argparse
import hashlib
import multiprocessing
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
# This program intentionally exercises the real recovery transaction with the
# repository's synthetic external-command fixtures, never default host paths.
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from vaultwarden_oci import recovery, secrets
from test_recovery import FakeRunner, OFFLINE, NEW_OPERATIONAL, OPERATIONAL, make_paths, seed
from test_restore_safety import abrupt_child


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def expect_failure(fn, phrase):
    try:
        fn()
    except recovery.RecoveryError as exc:
        if phrase not in str(exc):
            raise
    else:
        raise AssertionError("unexpected recovery success")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior-commit", required=True)
    p.add_argument("--prior-tree", required=True)
    args = p.parse_args()
    if git("rev-parse", args.prior_commit + "^{commit}") != args.prior_commit or git(
        "rev-parse", args.prior_commit + "^{tree}") != args.prior_tree:
        raise SystemExit("prior Git identity differs")
    with tempfile.TemporaryDirectory(prefix="vwoci-cross-candidate-") as tmp:
        base = Path(tmp)
        source = base / "prior-source"
        source.mkdir()
        # Exact Git object, isolated old interpreter and old test helper.
        archive = subprocess.check_output(["git", "-C", str(ROOT), "archive", args.prior_commit])
        import io
        import tarfile
        with tarfile.open(fileobj=io.BytesIO(archive)) as package:
            package.extractall(source, filter="data")
        old = base / "old-state"
        old.mkdir()
        program = """
import sys
from pathlib import Path
from test_recovery import FakeRunner, OFFLINE, make_paths, seed
from vaultwarden_oci import recovery
paths=make_paths(Path(sys.argv[1]))
seed(paths)
print(recovery.create_recovery(OFFLINE, paths=paths, runner=FakeRunner()).artifact)
"""
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(source), str(source / "tests"))),
                   PYTHONDONTWRITEBYTECODE="1")
        path = Path(subprocess.check_output([sys.executable, "-B", "-c", program, str(old)],
                                           cwd=source, env=env, text=True, timeout=30).strip())
        assert path.is_relative_to(old) and path.is_file()
        original = digest(path)
        old_paths = make_paths(old)
        old_bytes = {p: digest(p) for p in old.rglob("*") if p.is_file()}
        identity = base / "offline.age"
        identity.write_text("GOOD")
        identity.chmod(0o600)
        wrong = base / "wrong.age"
        wrong.write_text("WRONG")

        def destination(name):
            root = base / name
            root.mkdir()
            paths = make_paths(root)
            seed(paths)
            paths.config.write_text(paths.config.read_text() + "\n# destination baseline\n")
            (paths.data / "attachments/a.txt").write_text("destination baseline")
            paths.operational_age_key.write_text("")
            return paths

        def intact(paths):
            assert "# destination baseline" in paths.config.read_text()
            assert (paths.data / "attachments/a.txt").read_text() == "destination baseline"
            assert paths.operational_age_key.read_text() == ""
            assert not recovery._restore_journal(paths).exists()

        # Fresh setup creates paths; restore rekeys only destination custody.
        target = destination("success")
        runner = FakeRunner()
        recovery.restore_recovery(path, identity, paths=target, runner=runner)
        with sqlite3.connect(target.data / "db.sqlite3") as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("select name from items").fetchall() == [("before-backup",)]
        assert (target.data / "attachments/a.txt").read_text() == "attachment-before"
        assert (target.caddy_data / "cert-state").read_text() == "cert"
        assert target.operational_age_key.read_text() == "NEW-OPS"
        assert secrets.encrypted_recipients(target.encrypted_secrets) == {OFFLINE, NEW_OPERATIONAL}
        assert OPERATIONAL not in secrets.encrypted_recipients(target.encrypted_secrets)
        assert target.config.read_bytes() == old_paths.config.read_bytes()
        print("OLD_ARCHIVE_NEW_RESTORE=PASS (synthetic external tools)")

        target = destination("wrong-key")
        expect_failure(lambda: recovery.restore_recovery(path, wrong, paths=target, runner=FakeRunner()), "Age")
        intact(target)
        print("WRONG_OFFLINE_IDENTITY=REFUSED")

        target = destination("capacity")
        with mock.patch.object(recovery.shutil, "disk_usage", return_value=mock.Mock(free=0)):
            expect_failure(lambda: recovery.restore_recovery(path, identity, paths=target, runner=FakeRunner()), "insufficient free space")
        intact(target)
        print("INSUFFICIENT_DESTINATION_SPACE=REFUSED")
        target = destination("unsafe")
        original_config = target.config.read_bytes()
        target.config.unlink()
        outside = base / "outside"
        outside.write_bytes(original_config)
        target.config.symlink_to(outside)
        expect_failure(lambda: recovery.restore_recovery(path, identity, paths=target, runner=FakeRunner()), "regular file")
        assert outside.read_bytes() == original_config and target.config.is_symlink()
        print("UNSAFE_TARGET=REFUSED")

        # Real rename/kill/reconciliation using the original candidate archive.
        for when in ("before", "after"):
            target = destination("interrupted-" + when)
            child = multiprocessing.get_context("fork").Process(
                target=abrupt_child, args=(target, path, identity, 5, when))
            child.start()
            child.join(15)
            if child.is_alive():
                child.kill()
                child.join()
                raise AssertionError("fixture timed out")
            assert child.exitcode == -signal.SIGKILL
            assert recovery._restore_journal(target).is_file()
            assert recovery.reconcile_restore(paths=target, runner=FakeRunner()) == "rolled_back"
            intact(target)
        print("INTERRUPTED_PARTIAL_PROMOTION_ROLLBACK=PASS")
        assert original == digest(path)
        assert old_bytes == {p: digest(p) for p in old.rglob("*") if p.is_file()}
        print("ORIGINAL_FIXTURE_UNCHANGED=PASS")
    print("EXACT_PRIOR_TREE=" + args.prior_tree)
    print("REPLACEMENT_FIXTURE=PASS_SCOPED")
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("do not run qualification with assertions disabled")
    raise SystemExit(main())
