"""Recovery safety regressions: real filesystem/lock state, fake external services."""
import hashlib
import multiprocessing
import os
import signal
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from vaultwarden_oci import cli, durability, offsite, recovery, restore_transaction, runtime, update_guard
from test_recovery import FakeRunner, OFFLINE, make_paths, seed


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configure_guard(paths):
    stamp = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y%m%dT%H%M%SZ")
    old = recovery.create_recovery(OFFLINE, paths=paths, runner=FakeRunner())
    bound = paths.backups / f"recovery-{stamp}-guarded.vwrec"
    old.artifact.rename(bound)
    unrelated = paths.backups / f"recovery-{stamp}-unrelated.vwrec"
    unrelated.write_bytes(bound.read_bytes())
    guard = paths.state_file.parent / update_guard.RECOVERY_REQUIRED_STATE.name
    update_guard.engage(candidate_release="0.1.0-rc.28", previous_release="0.1.0-rc.27",
                        recovery_artifact=str(bound), recovery_sha256=digest(bound), path=guard)
    return bound, unrelated, guard


class RetentionGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = make_paths(Path(tmp.name))
        seed(self.paths)
        self.bound, self.unrelated, self.guard = configure_guard(self.paths)
        self.new = recovery.create_recovery(OFFLINE, paths=self.paths, runner=FakeRunner())

    def test_actual_explicit_backup_retains_guard_prunes_unrelated(self):
        paths = self.paths
        paths.config.write_text(paths.config.read_text() + "\n[backup]\nlocal_retention_days=1\nremote_retention_days=0\n")
        before = digest(self.guard)
        create, retain, load = recovery.create_recovery, recovery.apply_retention, runtime.load_config
        with (
            mock.patch.object(runtime, "load_config", side_effect=lambda path=paths.config: load(paths.config)),
            mock.patch.object(recovery, "create_recovery", side_effect=lambda recipient, **kw: create(recipient, paths=paths, runner=FakeRunner(), **kw)),
            mock.patch.object(recovery, "apply_retention", side_effect=lambda *a, **kw: retain(*a, paths=paths, **kw)),
        ):
            self.assertEqual(offsite.backup(), 0)
        self.assertTrue(self.bound.exists())
        self.assertEqual(before, digest(self.guard))
        self.assertFalse(self.unrelated.exists())

    def test_age_remote_and_explicit_keep_last_preserve_guard_even_case_variant(self):
        runner = FakeRunner()
        runner.remote_entries = [
            {"Name": self.bound.name.upper().replace("RECOVERY-", "recovery-").replace(".VWREC", ".vwrec")},
            {"Name": self.bound.name},
            {"Name": self.unrelated.name},
            {"Name": self.new.artifact.name},
        ]
        local, remote = recovery.apply_retention(1, remote="offsite:recovery", remote_days=1,
                                                  preserve=self.new, paths=self.paths, runner=runner)
        self.assertEqual(local, (self.unrelated.name,))
        self.assertEqual(remote, (self.unrelated.name,))
        self.assertTrue(self.bound.exists())
        runner.calls.clear()
        plan = recovery.prune_remote("offsite:recovery", 1, confirm=True, runner=runner,
                                     paths=self.paths, lock_path=self.paths.lock)
        self.assertIn(self.bound.name, plan.keep)
        self.assertNotIn(self.bound.name, plan.delete)
        self.assertFalse(any(c[-1].casefold().endswith(self.bound.name.casefold())
                             for c in runner.calls if c[:2] == ("rclone", "deletefile")))

    def test_zero_retention_keeps_all_points(self):
        self.assertEqual(recovery.apply_retention(0, remote=None, remote_days=0,
                         preserve=self.new, paths=self.paths), ((), ()))
        self.assertTrue(self.bound.exists())
        self.assertTrue(self.unrelated.exists())

    def test_invalid_guard_missing_or_altered_archive_prevents_any_deletion(self):
        original_guard = self.guard.read_bytes()
        original_archive = self.bound.read_bytes()
        for condition in ("malformed", "missing", "altered", "symlink"):
            with self.subTest(condition=condition):
                self.guard.write_bytes(original_guard)
                self.bound.write_bytes(original_archive)
                if condition == "malformed":
                    self.guard.write_bytes(b"{")
                elif condition == "missing":
                    self.bound.unlink()
                elif condition == "altered":
                    self.bound.write_bytes(b"changed")
                else:
                    self.bound.unlink()
                    self.bound.symlink_to(self.unrelated)
                runner = FakeRunner()
                with self.assertRaisesRegex(recovery.RecoveryError, "retention withheld"):
                    recovery.apply_retention(1, remote="offsite:recovery", remote_days=1,
                                             preserve=self.new, paths=self.paths, runner=runner)
                self.assertTrue(self.unrelated.exists())
                self.assertFalse(any(c[:2] == ("rclone", "deletefile") for c in runner.calls))
                if self.bound.is_symlink():
                    self.bound.unlink()

    def test_uninspectable_ordinary_restore_state_blocks_retention(self):
        journal = recovery._restore_journal(self.paths)
        original = Path.lstat

        def denied(path, *args, **kwargs):
            if path == journal:
                raise PermissionError("fixture private state cannot be inspected")
            return original(path, *args, **kwargs)

        runner = FakeRunner()
        with mock.patch.object(Path, "lstat", denied):
            self.assertTrue(restore_transaction.pending(journal))
            self.assertEqual(restore_transaction.status_snapshot(journal)["state"], "unknown")
            with self.assertRaises(restore_transaction.RestoreTransactionError):
                restore_transaction.require_clear(journal)
            with self.assertRaisesRegex(recovery.RecoveryError, "restore transaction"):
                recovery.apply_retention(1, remote="offsite:recovery", remote_days=1,
                                         preserve=self.new, paths=self.paths, runner=runner)
        self.assertTrue(self.bound.exists())
        self.assertTrue(self.unrelated.exists())
        self.assertEqual(runner.calls, [])

    def test_guard_engaged_after_snapshot_and_before_retention(self):
        update_guard.clear(self.guard)
        new = recovery.create_recovery(OFFLINE, paths=self.paths, runner=FakeRunner())
        update_guard.engage(candidate_release="0.1.0-rc.28", previous_release="0.1.0-rc.27",
                            recovery_artifact=str(self.bound), recovery_sha256=digest(self.bound), path=self.guard)
        recovery.apply_retention(1, remote=None, remote_days=0, preserve=new, paths=self.paths)
        self.assertTrue(self.bound.exists())
        self.assertFalse(self.unrelated.exists())

    def test_retention_cannot_enter_while_update_owns_lock(self):
        with cli.mutation_lock(self.paths.lock):
            with self.assertRaises(cli.LockBusyError):
                recovery.apply_retention(1, remote=None, remote_days=0, preserve=self.new, paths=self.paths)
        self.assertTrue(self.bound.exists())
        self.assertTrue(self.unrelated.exists())


def make_restore_fixture(root):
    paths = make_paths(root)
    seed(paths)
    artifact = recovery.create_recovery(OFFLINE, paths=paths, runner=FakeRunner()).artifact
    identity = root / "offline.age"
    identity.write_text("GOOD")
    paths.config.write_text(paths.config.read_text() + "\n# original generation\n")
    (paths.data / "attachments/a.txt").write_text("original attachment")
    # force operational key replacement as well: every ordinary target participates
    paths.operational_age_key.write_text("")
    return paths, artifact, identity


def abrupt_child(paths, artifact, identity, boundary, when):
    real = os.replace
    count = 0
    def interrupted(source, destination):
        nonlocal count
        source, destination = Path(source), Path(destination)
        if (destination in recovery._restore_targets(paths) and ".restore-" in source.name) or (source in recovery._restore_targets(paths) and ".rollback-" in destination.name):
            count += 1
            if count == boundary and when == "before":
                os.kill(os.getpid(), signal.SIGKILL)
            result = real(source, destination)
            if count == boundary and when == "after":
                os.kill(os.getpid(), signal.SIGKILL)
            return result
        return real(source, destination)
    with mock.patch.object(os, "replace", side_effect=interrupted):
        recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())


@unittest.skipUnless(os.name == "posix", "POSIX filesystem/kill regression")
class RestoreTransactionTests(unittest.TestCase):
    def assert_original(self, paths):
        self.assertIn("# original generation", paths.config.read_text())
        self.assertEqual((paths.data / "attachments/a.txt").read_text(), "original attachment")
        self.assertEqual(paths.operational_age_key.read_text(), "")
        self.assertFalse(recovery._restore_journal(paths).exists())

    def test_sigkill_before_and_after_every_target_rename_reconciles(self):
        for boundary in range(1, 13):
            for when in ("before", "after"):
                with self.subTest(boundary=boundary, when=when), tempfile.TemporaryDirectory() as directory:
                    paths, artifact, identity = make_restore_fixture(Path(directory))
                    process = multiprocessing.get_context("fork").Process(
                        target=abrupt_child, args=(paths, artifact, identity, boundary, when))
                    process.start()
                    process.join(10)
                    if process.is_alive():
                        process.kill()
                        process.join()
                    self.assertEqual(process.exitcode, -signal.SIGKILL)
                    self.assertTrue(recovery._restore_journal(paths).exists())
                    runner = FakeRunner()
                    runtime_paths = runtime.Paths(config=paths.config, data=paths.data,
                        caddy_data=paths.caddy_data, caddy_config=paths.caddy_config, lock=paths.lock)
                    with self.assertRaisesRegex(runtime.RuntimeOperationError, "restore transaction"):
                        runtime.lifecycle("start", paths=runtime_paths, runner=runner)
                    self.assertEqual(runner.calls, [])
                    with self.assertRaisesRegex(recovery.RecoveryError, "restore transaction"):
                        recovery.create_recovery(OFFLINE, paths=paths, runner=runner)
                    self.assertEqual(recovery.reconcile_restore(paths=paths, runner=runner), "rolled_back")
                    self.assert_original(paths)
                    self.assertEqual(recovery.reconcile_restore(paths=paths, runner=runner), "absent")

    def test_keyboard_interrupt_and_post_rename_failure_reconcile(self):
        for when in ("before", "after"):
            with self.subTest(when=when), tempfile.TemporaryDirectory() as directory:
                paths, artifact, identity = make_restore_fixture(Path(directory))
                real = durability.replace
                def interrupt(source, destination):
                    if source == paths.data:
                        if when == "after":
                            real(source, destination)
                        raise KeyboardInterrupt
                    return real(source, destination)
                with mock.patch.object(durability, "replace", side_effect=interrupt):
                    with self.assertRaisesRegex(recovery.RecoveryError, "rolled_back"):
                        recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())
                self.assert_original(paths)

    def test_rollback_failure_retains_journal_and_staged_objects_then_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            paths, artifact, identity = make_restore_fixture(Path(directory))
            real = durability.replace
            def fail(source, destination):
                if source == paths.data or (destination == paths.config and ".rollback-" in source.name):
                    raise OSError("injected")
                return real(source, destination)
            with mock.patch.object(durability, "replace", side_effect=fail):
                with self.assertRaisesRegex(recovery.RecoveryError, "incomplete"):
                    recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())
            journal = recovery._restore_journal(paths)
            self.assertTrue(journal.exists())
            self.assertEqual(recovery.doctor_checks(paths, runner=FakeRunner())[0].status, "FAIL")
            self.assertEqual(recovery.reconcile_restore(paths=paths, runner=FakeRunner()), "rolled_back")
            self.assert_original(paths)

    def test_commit_record_interrupted_before_and_after_publication(self):
        for when in ("before", "after"):
            with self.subTest(when=when), tempfile.TemporaryDirectory() as directory:
                import json
                paths, artifact, identity = make_restore_fixture(Path(directory))
                journal = recovery._restore_journal(paths)
                real = os.replace
                def interrupt(source, destination):
                    source, destination = Path(source), Path(destination)
                    if destination == journal and json.loads(source.read_bytes())["phase"] == "committed":
                        if when == "after":
                            real(source, destination)
                        raise KeyboardInterrupt
                    return real(source, destination)
                with mock.patch.object(os, "replace", side_effect=interrupt):
                    with self.assertRaisesRegex(recovery.RecoveryError, "reconciliation outcome"):
                        recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())
                self.assertFalse(journal.exists())
                if when == "before":
                    self.assert_original(paths)
                else:
                    self.assertEqual((paths.data / "attachments/a.txt").read_text(), "attachment-before")

    def test_commit_cleanup_failure_holds_and_retry_finishes_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            paths, artifact, identity = make_restore_fixture(Path(directory))
            real = durability.remove
            def fail(path, **kwargs):
                if ".rollback-" in path.name:
                    raise OSError("injected cleanup failure")
                return real(path, **kwargs)
            with mock.patch.object(durability, "remove", side_effect=fail):
                with self.assertRaisesRegex(recovery.RecoveryError, "incomplete"):
                    recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())
            self.assertTrue(recovery._restore_journal(paths).exists())
            self.assertEqual(recovery.reconcile_restore(paths=paths, runner=FakeRunner()), "committed")
            self.assertNotIn("# original generation", paths.config.read_text())
            self.assertEqual((paths.data / "attachments/a.txt").read_text(), "attachment-before")
            self.assertFalse(recovery._restore_journal(paths).exists())

    def test_malformed_journal_blocks_start_and_reconciliation_preserves_it(self):
        with tempfile.TemporaryDirectory() as directory:
            paths, _, _ = make_restore_fixture(Path(directory))
            journal = recovery._restore_journal(paths)
            journal.write_bytes(b"malformed")
            journal.chmod(0o600)
            with self.assertRaises(recovery.RecoveryError):
                recovery.reconcile_restore(paths=paths, runner=FakeRunner())
            self.assertEqual(journal.read_bytes(), b"malformed")
            self.assertIn("# original generation", paths.config.read_text())

    def test_successful_populated_restore_no_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            paths, artifact, identity = make_restore_fixture(Path(directory))
            recovery.restore_recovery(artifact, identity, paths=paths, runner=FakeRunner())
            self.assertEqual((paths.data / "attachments/a.txt").read_text(), "attachment-before")
            self.assertEqual(paths.operational_age_key.read_text(), "NEW-OPS")
            self.assertFalse(recovery._restore_journal(paths).exists())
