"""Volatile lock provisioning and recovery admission regressions (no live state)."""
import multiprocessing
import os
import signal
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vaultwarden_oci import cli, durability, install, recovery, restore_transaction, runtime
from test_recovery import FakeRunner
from test_restore_safety import make_restore_fixture


def contend(path, ready, release, result):
    ready.wait(5)
    try:
        with cli.mutation_lock(path):
            result.put(("acquired", path.stat().st_ino))
            release.wait(5)
    except cli.LockBusyError:
        result.put(("busy", path.stat().st_ino))


class MutationLockLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "run").mkdir()
        self.path = self.root / "run/vaultwarden-oci/lock"

    def test_missing_parent_and_all_canonical_locks(self):
        for name in ("automation.lock", "alerts.lock", "lock"):
            path = self.path.with_name(name)
            with cli.mutation_lock(path):
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
                inode = path.stat().st_ino
            with cli.mutation_lock(path):
                self.assertEqual(path.stat().st_ino, inode)
        self.assertEqual(install.ensure_lock_path(install.Layout(self.root)), self.path)

    def test_reject_unsafe_parent_without_repair(self):
        self.path.parent.mkdir(mode=0o777)
        self.path.parent.chmod(0o777)
        with self.assertRaisesRegex(RuntimeError, "unsafe mutation lock directory"):
            with cli.mutation_lock(self.path):
                self.fail("unsafe parent admitted")
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o777)
        self.assertFalse(self.path.exists())

    def test_reject_parent_symlink(self):
        target = self.root / "other"
        target.mkdir(mode=0o700)
        self.path.parent.symlink_to(target, target_is_directory=True)
        with self.assertRaises(RuntimeError):
            with cli.mutation_lock(self.path):
                self.fail("symlink admitted")
        self.assertFalse((target / "lock").exists())

    def test_reject_unsafe_anchor(self):
        self.path.parent.parent.chmod(0o777)
        with self.assertRaisesRegex(RuntimeError, "unsafe mutation lock anchor"):
            cli.ensure_mutation_lock_path(self.path)
        self.assertFalse(self.path.parent.exists())

    def test_reject_symlink_fifo_hardlink_and_unsafe_mode(self):
        self.path.parent.mkdir(mode=0o700)
        target = self.root / "target"
        target.write_text("preserve")
        target.chmod(0o600)
        for kind in ("symlink", "fifo", "hardlink", "mode"):
            with self.subTest(kind=kind):
                if kind == "symlink":
                    self.path.symlink_to(target)
                elif kind == "fifo":
                    os.mkfifo(self.path, 0o600)
                elif kind == "hardlink":
                    self.path.hardlink_to(target)
                else:
                    self.path.touch(mode=0o666)
                    self.path.chmod(0o666)
                with self.assertRaises(RuntimeError):
                    cli.ensure_mutation_lock_path(self.path)
                self.path.unlink()
                self.assertEqual(target.read_text(), "preserve")

    def test_reject_foreign_owner_before_mutation(self):
        self.path.parent.mkdir(mode=0o700)
        with patch.object(cli, "_lock_euid", return_value=os.geteuid() + 1):
            with self.assertRaisesRegex(RuntimeError, "unsafe mutation lock anchor"):
                cli.ensure_mutation_lock_path(self.path)
        self.assertFalse(self.path.exists())

    def test_first_use_race_single_inode(self):
        ctx = multiprocessing.get_context("fork")
        ready, release, result = ctx.Event(), ctx.Event(), ctx.Queue()
        children = [ctx.Process(target=contend, args=(self.path, ready, release, result))
                    for _ in range(2)]
        for child in children:
            child.start()
        try:
            ready.set()
            outcomes = [result.get(timeout=10) for _ in children]
            self.assertEqual(sorted(x[0] for x in outcomes), ["acquired", "busy"])
            self.assertEqual(len({x[1] for x in outcomes}), 1)
        finally:
            release.set()
            for child in children:
                child.join(10)
                if child.is_alive():
                    child.kill()
                    child.join()

    def test_nested_revalidates_identity_and_refuses_replacement(self):
        with cli.mutation_lock(self.path, allow_nested=True):
            with cli.mutation_lock(self.path):
                pass
            self.path.rename(self.path.with_name("old"))
            self.path.touch(mode=0o600)
            with self.assertRaisesRegex(RuntimeError, "lock path changed"):
                with cli.mutation_lock(self.path):
                    self.fail("replacement admitted")

    def test_actual_sigkill_then_volatile_loss_and_reconcile(self):
        paths, archive, identity = make_restore_fixture(self.root / "fixture")
        original = paths.config.read_bytes()
        real = durability.replace
        child = os.fork()
        if child == 0:
            def kill_after(source, target):
                real(source, target)
                if target == paths.config and ".restore-" in source.name:
                    os.kill(os.getpid(), signal.SIGKILL)
            try:
                with patch.object(durability, "replace", side_effect=kill_after):
                    recovery.restore_recovery(archive, identity, paths=paths, runner=FakeRunner())
            finally:
                os._exit(91)
        _, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFSIGNALED(status))
        self.assertEqual(os.WTERMSIG(status), signal.SIGKILL)
        journal = recovery._restore_journal(paths)
        self.assertTrue(restore_transaction.pending(journal))
        paths.lock.unlink()
        paths.lock.parent.rmdir()
        runner = FakeRunner()
        rpaths = runtime.Paths(config=paths.config, data=paths.data,
                               caddy_data=paths.caddy_data, caddy_config=paths.caddy_config, lock=paths.lock)
        with self.assertRaisesRegex(runtime.RuntimeOperationError, "restore transaction"):
            runtime.lifecycle("start", paths=rpaths, runner=runner)
        self.assertEqual(runner.calls, [])
        # Reconcile must itself bootstrap when no runtime service has run.
        paths.lock.unlink()
        paths.lock.parent.rmdir()
        self.assertEqual(recovery.reconcile_restore(paths=paths, runner=runner), "rolled_back")
        self.assertEqual(paths.config.read_bytes(), original)
        self.assertFalse(journal.exists())
        self.assertEqual(recovery.reconcile_restore(paths=paths, runner=runner), "absent")
