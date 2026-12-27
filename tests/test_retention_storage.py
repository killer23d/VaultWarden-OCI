"""RS02-A0-F01: owner-side storage admission and destructive boundaries."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import cli, recovery, storage, update_cli, update_guard
from test_recovery import FakeRunner, OFFLINE, make_paths, seed


class RetentionStorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = make_paths(Path(tmp.name))
        seed(self.paths)
        self.paths.state_file.parent.mkdir(exist_ok=True)
        self.preserve = recovery.create_recovery(OFFLINE, paths=self.paths, runner=FakeRunner())
        self.old = self.paths.backups / "recovery-20200101T000000Z-old.vwrec"
        self.old.write_bytes(b"old archive")
        self.runner = FakeRunner()
        self.identity = storage.StorageIdentity("volume-a", "ext4", "/dev/fixture")
        self.lost = False
        self.drift = False

        def verify(paths):
            # All authoritative storage probes must be inside the real lock.
            with self.assertRaises(cli.LockBusyError):
                with cli.mutation_lock(paths.lock):
                    self.fail("storage probe outside lock")
            if self.lost:
                raise recovery.RecoveryError("dedicated persistent storage cannot be verified")
            if self.drift:
                return storage.StorageIdentity("volume-b", "ext4", "/dev/other")
            return self.identity

        self.production_verify = recovery._verify_production_storage
        patcher = mock.patch.object(recovery, "_verify_production_storage", side_effect=verify)
        patcher.start()
        self.addCleanup(patcher.stop)

    def deletes(self):
        return [c for c in self.runner.calls if c[:2] == ("rclone", "deletefile")]

    def prune(self, confirm=True, runner=None):
        return recovery.prune_remote("offsite:recovery", 1, confirm=confirm,
                                     runner=runner or self.runner, paths=self.paths,
                                     lock_path=self.paths.lock)

    def retain(self, local=1, remote=1, runner=None):
        return recovery.apply_retention(local, remote="offsite:recovery", remote_days=remote,
                                        preserve=self.preserve, paths=self.paths,
                                        runner=runner or self.runner)

    def test_missing_storage_at_owner_entry_precedes_guard_and_inventory(self):
        self.lost = True
        with mock.patch.object(update_guard, "load") as guard:
            for operation in (self.prune, self.retain,
                              lambda: recovery.create_recovery(OFFLINE, paths=self.paths, runner=self.runner)):
                with self.assertRaises(recovery.RecoveryError):
                    operation()
            guard.assert_not_called()
        self.assertEqual(self.runner.calls, [])
        self.assertTrue(self.old.exists())

    def test_cli_storage_disappears_after_outer_check(self):
        real = recovery.prune_remote
        with (mock.patch.object(recovery, "_verify_production_storage", side_effect=self.production_verify),
              mock.patch.object(storage, "verify", side_effect=[self.identity, storage.StorageError("mount lost")]) as verify,
              mock.patch.object(recovery, "prune_remote", side_effect=lambda remote, keep_last, confirm:
                  real(remote, keep_last, confirm=confirm, runner=self.runner, lock_path=self.paths.lock)),
              mock.patch.object(update_guard, "load") as guard):
            rc = update_cli.main(["recovery", "prune", "--remote", "offsite:recovery", "--keep-last", "1", "--confirm"])
            self.assertEqual(rc, 1)
            self.assertEqual(verify.call_count, 2)
            guard.assert_not_called()
        self.assertEqual(self.deletes(), [])

    def test_iscsi_session_loss_during_retention_withholds_all_deletes(self):
        self.identity = storage.StorageIdentity("volume-a", "ext4", "/dev/fixture", transport="iscsi")
        def lost(*args):
            self.lost = True
            return None
        with mock.patch.object(update_guard, "load", side_effect=lost):
            with self.assertRaises(recovery.RecoveryError):
                self.prune()
        self.assertEqual(self.runner.calls, [])
        self.assertTrue(self.old.exists())

    def test_storage_loss_during_guard_read(self):
        def lost(*args):
            self.lost = True
            return None
        with mock.patch.object(update_guard, "load", side_effect=lost):
            with self.assertRaises(recovery.RecoveryError):
                self.prune()
        self.assertEqual(self.runner.calls, [])

    def test_state_directory_missing(self):
        directory = self.paths.state_file.parent
        directory.rename(directory.with_name("removed"))
        with self.assertRaises(recovery.RecoveryError):
            self.prune()
        self.assertEqual(self.runner.calls, [])

    def test_state_directory_replaced_during_enumeration(self):
        directory = self.paths.state_file.parent
        def runner(argv, **kw):
            result = self.runner(argv, **kw)
            if tuple(argv[:2]) == ("rclone", "lsjson"):
                directory.rename(directory.with_name("removed"))
                directory.mkdir()
            return result
        with self.assertRaisesRegex(recovery.RecoveryError, "identity changed"):
            self.prune(runner=runner)
        self.assertEqual(self.deletes(), [])

    def test_storage_loss_after_local_unlink_blocks_remote(self):
        real = recovery.durability.unlink
        def lose(path):
            real(path)
            self.lost = True
        with mock.patch.object(recovery.durability, "unlink", side_effect=lose):
            with self.assertRaises(recovery.RecoveryError):
                self.retain()
        self.assertFalse(self.old.exists())
        self.assertTrue(self.preserve.artifact.exists())
        self.assertEqual(self.runner.calls, [])

    def test_inaccessible_guard_blocks_both_paths(self):
        with mock.patch.object(update_guard, "load", side_effect=PermissionError("no access")):
            for operation in (self.prune, self.retain):
                with self.assertRaisesRegex(recovery.RecoveryError, "retention withheld"):
                    operation()
        self.assertTrue(self.old.exists())
        self.assertEqual(self.runner.calls, [])

    def test_explicit_loss_during_first_or_second_enumeration(self):
        for failing_list in (1, 2):
            with self.subTest(failing_list=failing_list):
                self.lost = False
                self.runner.calls.clear()
                count = 0
                def runner(argv, **kw):
                    nonlocal count
                    result = self.runner(argv, **kw)
                    if tuple(argv[:2]) == ("rclone", "lsjson"):
                        count += 1
                        if count == failing_list:
                            self.lost = True
                    return result
                with self.assertRaises(recovery.RecoveryError):
                    self.prune(runner=runner)
                self.assertEqual(self.deletes(), [])

    def test_remote_age_identity_drift_during_enumeration(self):
        def runner(argv, **kw):
            result = self.runner(argv, **kw)
            if tuple(argv[:2]) == ("rclone", "lsjson"):
                self.drift = True
            return result
        with self.assertRaisesRegex(recovery.RecoveryError, "identity changed"):
            self.retain(local=0, runner=runner)
        self.assertEqual(self.deletes(), [])

    def test_explicit_and_automatic_stop_after_first_inflight_delete(self):
        for operation in (self.prune, lambda runner: self.retain(local=0, runner=runner)):
            self.lost = False
            self.runner.calls.clear()
            def runner(argv, **kw):
                result = self.runner(argv, **kw)
                if tuple(argv[:2]) == ("rclone", "deletefile"):
                    self.lost = True
                return result
            with self.assertRaises(recovery.RecoveryError):
                operation(runner=runner)
            self.assertEqual(len(self.deletes()), 1)

    def test_local_inventory_loss_blocks_unlink_and_remote_enumeration(self):
        inventory = recovery.local_retention_inventory
        def lose(paths):
            entries = inventory(paths)
            self.lost = True
            return entries
        with mock.patch.object(recovery, "local_retention_inventory", side_effect=lose):
            with self.assertRaises(recovery.RecoveryError):
                self.retain()
        self.assertTrue(self.old.exists())
        self.assertEqual(self.runner.calls, [])

    def test_explicit_preview_and_confirm_refuse_existing_lock(self):
        with cli.mutation_lock(self.paths.lock):
            for confirm in (False, True):
                with self.assertRaises(cli.LockBusyError):
                    self.prune(confirm=confirm)
        self.assertEqual(self.runner.calls, [])

    def test_healthy_storage_preserves_normal_retention(self):
        self.assertIn(self.old.name, self.retain()[0])
        self.assertTrue(self.preserve.artifact.exists())
        self.assertFalse(self.old.exists())
        self.assertTrue(self.deletes())
        self.runner.calls.clear()
        self.assertEqual(len(self.prune().delete), 2)
        self.assertEqual(len(self.deletes()), 2)
