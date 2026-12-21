from __future__ import annotations

import copy
import fcntl
import io
import tempfile
import threading
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from fixture_recovery_state import journal_probe
from vaultwarden_oci import automation, cli, operations, update_cli


def readiness():
    names = (*operations._REQUIRED_FOUNDATIONS, "diagnostics.overall", "runtime.running",
             "update.guard", "recovery.local_receipt", "https.loopback", *automation.AUTOMATION_CHECKS)
    return {"required": [{"id": name, "status": "FAIL" if name in automation.AUTOMATION_CHECKS else "PASS"}
                         for name in names]}


class AutomationControlsTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.lock = self.root / "lock"
        self.lock.touch(mode=0o600)
        self.control_lock = self.root / "automation.lock"
        self.control_lock.touch(mode=0o600)
        original_lock = cli.mutation_lock
        self.stack.enter_context(mock.patch.object(
            cli, "mutation_lock",
            side_effect=lambda path=cli.GLOBAL_LOCK_PATH, **kwargs: original_lock(
                self.control_lock if path == automation.CONTROL_LOCK else self.lock, **kwargs,
            ),
        ))
        self.stack.enter_context(mock.patch.object(automation.os, "geteuid", return_value=0))
        self.stack.enter_context(mock.patch.object(automation.storage, "verify"))
        self.guard = self.stack.enter_context(mock.patch.object(automation.update_guard, "load", return_value=None))
        self.journal = self.root / "restore-transaction.json"
        self.stack.enter_context(journal_probe(self.journal))
        self.identity = self.stack.enter_context(mock.patch.object(automation, "configuration_identity", return_value="reviewed"))
        self.stack.enter_context(mock.patch.object(automation.runtime, "load_config"))
        self.ready = self.stack.enter_context(mock.patch.object(operations, "readiness_payload", return_value=readiness()))
        self.dns = self.stack.enter_context(mock.patch.object(automation.dns_publication, "status", return_value=SimpleNamespace(in_sync=True)))
        names = (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS, *operations._REQUIRED_JOBS, automation.BOOT_SERVICE)
        self.rows = {name: {"load_state": "loaded", "active_state": "inactive", "enabled": "disabled", "result": "success"}
                     for name in names}
        self.stack.enter_context(mock.patch.object(operations, "_systemd_properties", side_effect=lambda name, **kwargs: dict(self.rows[name])))
        self.commands = []
        self.controller = self.stack.enter_context(mock.patch.object(automation, "_systemctl", side_effect=self.systemctl))
        self.stack.enter_context(redirect_stdout(io.StringIO()))

    def locked(self, path=None):
        with (path or self.lock).open("r+") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(handle, fcntl.LOCK_UN)
            return False

    def systemctl(self, *args, **kwargs):
        self.commands.append(args)
        self.assertTrue(self.locked(self.control_lock), "control transactions must stay serialized")
        units = [name for name in args[1:] if name in self.rows]
        if args[0] == "enable":
            self.assertTrue(self.locked())
            for name in units:
                self.rows[name]["enabled"] = "enabled"
        elif args[0] == "start":
            self.assertFalse(self.locked(), "waiting for lifecycle while retaining its lock deadlocks")
            for name in units:
                self.rows[name]["active_state"] = "active"
        elif args[0] == "disable":
            self.assertFalse(self.locked(), "suspension must allow active job owners to finish")
            for name in units:
                self.rows[name]["enabled"] = "disabled"
                if "--now" in args:
                    self.rows[name]["active_state"] = "inactive"
        return ""

    def test_activation_reuses_foundations_without_requiring_prior_execution(self):
        before = copy.deepcopy(self.ready.return_value)
        automation.enable(expected_identity="reviewed")
        self.assertEqual(before, self.ready.return_value)
        self.assertEqual(self.commands[0], ("enable", operations.AUTOMATION_TARGET))
        self.assertEqual(set(self.commands[1][1:]), {operations.AUTOMATION_TARGET, *operations.TIMER_UNITS})
        self.assertFalse(any("reset-failed" in cmd or automation.BOOT_SERVICE in cmd for cmd in self.commands))

    def test_masked_timer_and_missing_unit_are_refused_before_changes(self):
        for key, value in (("enabled", "masked"), ("load_state", "not-found")):
            with self.subTest(key=key):
                original = dict(self.rows[operations.TIMER_UNITS[0]])
                self.rows[operations.TIMER_UNITS[0]][key] = value
                with self.assertRaises(automation.AutomationError):
                    automation.enable()
                self.assertEqual(self.commands, [])
                self.rows[operations.TIMER_UNITS[0]] = original

    def test_config_drift_and_dns_origin_mismatch_never_activate(self):
        with self.assertRaises(automation.AutomationError):
            automation.enable(expected_identity="different")
        self.assertEqual(self.commands, [])
        self.dns.return_value.in_sync = False
        with self.assertRaises(automation.AutomationError):
            automation.enable()
        self.assertEqual(self.commands, [])

    def test_ordinary_restore_state_inhibits_activation_before_commands(self):
        for contents in ("{", '{"phase":"promoting"}'):
            with self.subTest(contents=contents):
                self.journal.write_text(contents)
                with self.assertRaisesRegex(automation.AutomationError, "Complete recorded update recovery"):
                    automation.enable()
                self.assertEqual(self.commands, [])
                self.journal.unlink()
        lstat = Path.lstat

        def denied(path, *args, **kwargs):
            if path == self.journal:
                raise PermissionError("fixture journal directory cannot be inspected")
            return lstat(path, *args, **kwargs)

        with mock.patch.object(Path, "lstat", denied):
            with self.assertRaisesRegex(automation.AutomationError, "Complete recorded update recovery"):
                automation.enable()
        self.assertEqual(self.commands, [])

    def test_recovery_guard_rechecked_after_unlock_before_start(self):
        self.guard.side_effect = [None, {"recovery": "required"}]
        with self.assertRaises(automation.AutomationError):
            automation.enable()
        self.assertEqual(self.commands, [("enable", operations.AUTOMATION_TARGET)])

    def test_concurrent_controls_cannot_resume_after_suspension_claims_isolation(self):
        for active, other, boundary in ((automation.enable, automation.suspend, "start"),
                                         (automation.suspend, automation.enable, "disable")):
            with self.subTest(active=active.__name__):
                reached = threading.Event()
                complete = threading.Event()
                errors = []

                def systemctl(*args, **kwargs):
                    if args[0] == boundary and not reached.is_set():
                        reached.set()
                        if not complete.wait(timeout=3):
                            raise AssertionError("control test timed out")
                    return self.systemctl(*args, **kwargs)

                def run():
                    try:
                        active()
                    except BaseException as exc:
                        errors.append(exc)

                self.controller.side_effect = systemctl
                thread = threading.Thread(target=run)
                thread.start()
                try:
                    self.assertTrue(reached.wait(timeout=2))
                    before = list(self.commands)
                    with self.assertRaises(cli.LockBusyError):
                        other()
                    self.assertEqual(self.commands, before, "conflicting control changed systemd state")
                finally:
                    complete.set()
                    thread.join(timeout=3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(errors, [])
                # Once the first control is complete, isolation can be
                # established with no old enable transaction left to resume.
                self.controller.side_effect = self.systemctl
                automation.suspend(wait_seconds=0)
                for name in (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS):
                    self.assertEqual(self.rows[name]["active_state"], "inactive")
                    self.assertEqual(self.rows[name]["enabled"], "disabled")

    def test_incomplete_readiness_and_real_security_failure_block_enable(self):
        for problem in ("missing", "edge.cloudflare.iptables", "https.loopback"):
            value = readiness()
            if problem == "missing":
                value["required"].pop(0)
            else:
                next(row for row in value["required"] if row["id"] == problem)["status"] = "FAIL"
            self.ready.return_value = value
            with self.assertRaises(automation.AutomationError):
                automation.enable()
            self.assertEqual(self.commands, [])

    def test_suspend_disables_independent_timer_and_future_boot_without_stopping_workers(self):
        for name in (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS, automation.BOOT_SERVICE):
            self.rows[name]["enabled"] = "enabled"
        automation.suspend(wait_seconds=0)
        stopped = set(self.commands[0][2:])
        self.assertEqual(stopped, {operations.AUTOMATION_TARGET, *operations.TIMER_UNITS})
        self.assertNotIn(automation.BOOT_SERVICE, stopped)
        self.assertFalse(any(cmd[0] in {"stop", "reset-failed", "kill"} for cmd in self.commands))

    def test_inflight_backup_timeout_preserves_running_job_and_reports_incomplete(self):
        unit = "vaultwarden-oci-backup.service"
        self.rows[unit]["active_state"] = "active"
        with self.assertRaisesRegex(automation.AutomationError, "in-flight"):
            automation.suspend(wait_seconds=0)
        self.assertEqual(self.rows[unit]["active_state"], "active")
        self.assertEqual(self.rows[operations.AUTOMATION_TARGET]["enabled"], "disabled")
        self.assertFalse(any(unit in cmd for cmd in self.commands))

    def test_queued_dns_or_lifecycle_work_is_not_quiescent(self):
        self.controller.side_effect = lambda *args, **kwargs: "12 vaultwarden-oci-dns.service start waiting\n" if args[0] == "list-jobs" else self.systemctl(*args, **kwargs)
        with self.assertRaisesRegex(automation.AutomationError, "in-flight"):
            automation.suspend(wait_seconds=0)

    def test_failed_execution_remains_visible_after_suspension(self):
        self.rows["vaultwarden-oci-maintenance.service"].update(active_state="failed", result="exit-code")
        with self.assertRaisesRegex(automation.AutomationError, "failed execution"):
            automation.suspend(wait_seconds=0)
        self.assertFalse(any("reset-failed" in cmd for cmd in self.commands))

    def test_inventory_reads_obey_one_overall_observation_deadline(self):
        with mock.patch.object(automation.time, "monotonic", side_effect=[10, 11, 14]), \
                mock.patch.object(operations, "_systemd_properties", return_value={"load_state": "loaded"}) as read:
            with self.assertRaisesRegex(automation.AutomationError, "observation expired"):
                automation._units(deadline=13)
        self.assertEqual([call.kwargs["timeout_seconds"] for call in read.call_args_list], [3, 2])

    def test_read_only_and_unconfirmed_commands_never_mutate(self):
        with mock.patch.object(operations, "automation_command", return_value=1) as status:
            self.assertEqual(update_cli.main(["automation", "status", "--json"]), 1)
            status.assert_called_once_with(machine=True)
        for args in (["automation", "enable"], ["automation", "suspend"], ["crowdsec", "boot-disable"]):
            self.assertEqual(update_cli.main(args), 2)
        self.assertEqual(self.commands, [])

    def test_guide_cancel_invalid_eof_and_interrupt_do_not_change_schedules(self):
        for answer in ("", "invalid", EOFError(), KeyboardInterrupt()):
            run = mock.Mock(return_value=SimpleNamespace(returncode=0))
            with mock.patch("builtins.input", side_effect=[answer] if isinstance(answer, str) else answer):
                self.assertEqual(automation.guide(run=run, ensure_selected=mock.Mock()), 2)
            self.assertEqual(run.call_args_list, [mock.call(["automation", "status"])])

    def test_guide_binds_exact_config_and_explicit_enable(self):
        run = mock.Mock(return_value=SimpleNamespace(returncode=0))
        with mock.patch("builtins.input", side_effect=["2", "ENABLE"]):
            self.assertEqual(automation.guide(run=run, ensure_selected=mock.Mock()), 0)
        self.assertEqual(run.call_args_list[-1], mock.call(["automation", "enable", "--yes", "--expected-config-sha256", "reviewed"]))


if __name__ == "__main__":
    unittest.main()
