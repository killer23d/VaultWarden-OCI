"""Real protected state/lock boundaries with no host mutation or mail delivery."""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import alerts, cli, install, notification, operations, operator_cosmetics, operator_entrypoint, recovery, runtime, scheduling, storage
from tests.test_execution_evidence import BOOT, NEW_INVOCATION, complete, event


class AlertTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.state = self.root / "state" / "alerts.json"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        patch = self.stack.enter_context
        patch(mock.patch.object(alerts, "STATE_PATH", self.state))
        patch(mock.patch.object(alerts, "LOCK_PATH", self.root / "alert.lock"))
        self.storage = patch(mock.patch.object(alerts, "_verify_storage"))
        self.binding = patch(mock.patch.object(alerts, "_binding", return_value=("selected", "a" * 64)))
        self.now = patch(mock.patch.object(alerts.time, "time", return_value=1_800_000_000.0))
        patch(mock.patch.object(operations, "_boot_id", return_value=BOOT))
        self.config = SimpleNamespace(notification_provider="mailgun", notification_to_email="ops@example.invalid",
                                      smtp_from_email="ops@example.invalid", smtp_from_name="appliance",
                                      offline_recovery_recipient="age1-public", offsite_remote="box:expected")
        self.load_config = patch(mock.patch.object(runtime, "load_config", return_value=self.config))
        self.secrets = patch(mock.patch.object(alerts.secrets, "load", return_value={"email_api_token": "private-token"}))
        self.evidence = {
            "policy": "offsite_enabled", "destination": "box:expected",
            "local": {"state": "stale", "age_seconds": 129601},
            "offsite": {"state": "stale", "historical_receipt": {"age_seconds": 129601}},
        }
        self.observe = patch(mock.patch.object(operations, "backup_freshness_evidence", side_effect=lambda *a: copy.deepcopy(self.evidence)))
        self.journal = patch(mock.patch.object(operations, "_journal_history", return_value=([], "unavailable")))
        self.outcome = "success"
        self.sender = patch(mock.patch.object(operator_cosmetics, "_deliver_with_transport_context", side_effect=self.deliver))
        self.output = io.StringIO()
        patch(redirect_stdout(self.output))
        patch(redirect_stderr(self.output))

    def deliver(self, **kwargs):
        kwargs["before_persist"]()
        return notification.DeliveryResult(kwargs["event_id"], "mailgun", "https", self.outcome,
                                           "accepted" if self.outcome == "success" else "provider_rejected",
                                           "safe result", "2027-01-15T08:00:00Z")

    def rows(self):
        return json.loads(self.state.read_text())["issues"]

    def test_backup_aggregates_two_issues_and_suppresses_until_24_hours(self):
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 1)
        summary = self.sender.call_args.kwargs["summary"]
        self.assertIn("Local backup", summary)
        self.assertIn("Offsite backup", summary)
        self.assertNotIn("private-token", summary)
        self.assertNotIn("box:expected", summary)
        self.assertNotIn("entered a failed state", summary)
        self.now.return_value += alerts.REMINDER_SECONDS - 1
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 1)
        self.now.return_value += 1
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 2)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(set(self.rows()), {"backup.local", "backup.offsite"})

    def test_new_escalated_policy_changed_and_recurrent_issues_are_immediate(self):
        self.evidence["offsite"]["state"] = "current"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.evidence["offsite"]["state"] = "stale"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 2)
        self.evidence["local"]["state"] = "failed"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 3)
        self.config.offsite_remote = "box:new-policy"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 4)
        self.evidence["local"]["state"] = "current"
        self.evidence["offsite"]["state"] = "current"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.rows(), {})
        self.evidence["local"]["state"] = "stale"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 5)

    def test_unknown_evidence_does_not_clear_and_local_only_is_not_offsite_failure(self):
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.evidence["local"]["state"] = "unknown"
        self.evidence["offsite"]["state"] = "unknown"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 1)
        self.assertEqual(set(self.rows()), {"backup.local", "backup.offsite"})
        self.config.offsite_remote = None
        self.evidence["policy"] = "local_only"
        self.evidence["local"]["state"] = "current"
        self.evidence["offsite"]["state"] = "local_only"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.rows(), {})

    def test_failed_delivery_stays_nonzero_and_does_not_poll_rate_retry(self):
        self.outcome = "failure"
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.assertEqual(self.sender.call_count, 1)
        self.assertEqual({row["outcome"] for row in self.rows().values()}, {"failure"})
        self.assertIn("previous delivery is incomplete or failed", self.output.getvalue())

    def test_secret_failure_keeps_incomplete_attempt_without_recursive_delivery(self):
        self.secrets.side_effect = alerts.secrets.SecretsError("private-token must never be echoed")
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.sender.assert_not_called()
        self.secrets.assert_called_once()
        self.assertEqual({row["outcome"] for row in self.rows().values()}, {"incomplete"})
        self.assertNotIn("private-token", self.output.getvalue())

    def test_unconfigured_skips_before_secrets_and_state(self):
        self.config.notification_provider = None
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertFalse(self.state.exists())
        self.secrets.assert_not_called()
        self.sender.assert_not_called()
        self.binding.assert_not_called()

    def test_route_disabled_before_locked_reload_skips_without_state_or_secrets(self):
        disabled = copy.copy(self.config)
        disabled.notification_provider = None
        self.load_config.side_effect = [self.config, disabled]
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertFalse(self.state.exists())
        self.observe.assert_not_called()
        self.secrets.assert_not_called()
        self.sender.assert_not_called()

    def test_public_routes_refuse_missing_storage_before_persistent_access(self):
        self.storage.side_effect = storage.StorageError("wrong dedicated mount")
        for args in (["notify", "--event", alerts.BACKUP_EVENT], ["notify", "--event=" + alerts.BACKUP_EVENT]):
            self.assertEqual(operator_entrypoint.main(args), 1)
        self.assertFalse(self.state.exists())
        self.load_config.assert_not_called()
        self.observe.assert_not_called()
        self.secrets.assert_not_called()
        self.sender.assert_not_called()

    def test_source_or_configuration_drift_after_lock_refuses_before_send(self):
        for changed in (("different", "a" * 64), ("selected", "b" * 64)):
            self.binding.side_effect = [("selected", "a" * 64), changed]
            self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
            self.assertFalse(self.state.exists())
        self.sender.assert_not_called()
        self.secrets.assert_not_called()

    def test_credential_load_drift_refuses_transport_and_keeps_attempt_incomplete(self):
        def change(_):
            self.binding.return_value = ("selected", "b" * 64)
            return {"email_api_token": "secret"}

        self.secrets.side_effect = change
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.sender.assert_not_called()
        self.assertEqual({row["outcome"] for row in self.rows().values()}, {"incomplete"})

    def test_storage_loss_during_transport_cannot_publish_successful_suppression(self):
        before = []

        def lose_mount(**kwargs):
            before.append(self.state.read_bytes())
            self.storage.side_effect = storage.StorageError("mount disappeared")
            kwargs["before_persist"]()
            self.fail("persistence should have been refused")

        self.sender.side_effect = lose_mount
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.assertEqual(self.state.read_bytes(), before[0])
        self.assertEqual({row["outcome"] for row in self.rows().values()}, {"incomplete"})

    def test_concurrent_notification_serializes_real_suppression_transaction(self):
        entered, finish = threading.Event(), threading.Event()
        codes = []

        def blocked(**kwargs):
            entered.set()
            if not finish.wait(3):
                raise AssertionError("test did not release send")
            return self.deliver(**kwargs)

        self.sender.side_effect = blocked
        worker = threading.Thread(target=lambda: codes.append(alerts.notify(alerts.BACKUP_EVENT)))
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        finally:
            finish.set()
            worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertEqual(codes, [0])
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.sender.call_count, 1)

    def test_distinct_failure_can_send_while_another_transport_is_in_flight(self):
        entered, finish = threading.Event(), threading.Event()
        codes = []
        health, backup = "vaultwarden-oci-health.service", "vaultwarden-oci-backup.service"

        def send(**kwargs):
            if kwargs["event_id"] == health:
                entered.set()
                if not finish.wait(3):
                    raise AssertionError("test did not release health notification")
            return self.deliver(**kwargs)

        self.sender.side_effect = send
        worker = threading.Thread(target=lambda: codes.append(alerts.notify(health)))
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(alerts.notify(backup), 0)
            self.assertEqual(alerts.notify(health), 1)
        finally:
            finish.set()
            worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertEqual(codes, [0])
        self.assertEqual(self.sender.call_count, 2)
        self.assertEqual({key: row["outcome"] for key, row in self.rows().items()},
                         {"unit.health": "success", "unit.backup": "success"})

    def test_late_delivery_completion_cannot_restore_a_cleared_exception(self):
        def send(**kwargs):
            self.evidence["local"]["state"] = "current"
            self.evidence["offsite"]["state"] = "current"
            self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
            self.assertEqual(self.rows(), {})
            return self.deliver(**kwargs)

        self.sender.side_effect = send
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        self.assertEqual(self.rows(), {})
        self.sender.assert_called_once()

    def test_invalid_future_unhashable_and_unsafe_state_never_suppress_as_success(self):
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 0)
        original = self.state.read_text()
        for field, value in (("last_attempt", self.now.return_value + 1), ("severity", []), ("outcome", {})):
            data = json.loads(original)
            data["issues"]["backup.local"][field] = value
            self.state.write_text(json.dumps(data))
            self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.state.write_text(original)
        self.state.chmod(0o666)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.state.unlink()
        target = self.root / "target"
        target.write_text(original)
        self.state.symlink_to(target)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.assertEqual(self.sender.call_count, 1)

    def test_state_parent_symlink_is_refused_without_reading_target(self):
        self.state.parent.symlink_to(self.root, target_is_directory=True)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.sender.assert_not_called()
        self.assertFalse((self.root / "alerts.json").exists())

    def test_unsafe_lock_refuses_without_traceback_or_state_mutation(self):
        target = self.root / "unrelated"
        target.write_text("preserved")
        (self.root / "alert.lock").symlink_to(target)
        self.assertEqual(alerts.notify(alerts.BACKUP_EVENT), 1)
        self.sender.assert_not_called()
        self.secrets.assert_not_called()
        self.assertFalse(self.state.exists())
        self.assertEqual(target.read_text(), "preserved")
        self.assertIn("FAIL: operational notification", self.output.getvalue())

    def test_old_journal_success_cannot_cancel_new_failure_event(self):
        unit = "vaultwarden-oci-backup.service"
        self.journal.return_value = (complete(unit=unit, at=int(self.now.return_value) - 600), "available")
        self.assertEqual(alerts.notify(unit), 0)
        self.sender.assert_called_once()
        self.assertIn("reported failure", self.sender.call_args.kwargs["summary"])

    def test_repeat_failures_suppress_but_intervening_completed_success_resets_episode(self):
        unit = "vaultwarden-oci-backup.service"
        now = int(self.now.return_value)
        first = event(operations._UNIT_FAILED, unit=unit, at=now - 100)
        self.journal.return_value = ([first], "available")
        self.assertEqual(alerts.notify(unit), 0)
        second = event(operations._UNIT_FAILED, unit=unit, invocation=NEW_INVOCATION, at=now - 10)
        self.journal.return_value = ([first, second], "available")
        self.assertEqual(alerts.notify(unit), 0)
        self.assertEqual(self.sender.call_count, 1)
        self.journal.return_value = ([first, *complete(unit=unit, invocation="e" * 32, at=now - 50), second], "available")
        self.assertEqual(alerts.notify(unit), 0)
        self.assertEqual(self.sender.call_count, 2)
        self.assertEqual(self.rows()["unit.backup"]["observed_at"], now - 10)

    def test_unknown_and_lifecycle_failure_events_remain_unsuppressed(self):
        for name in ("other.service", "vaultwarden-oci.service"):
            self.assertEqual(alerts.notify(name), 0)
            self.assertEqual(alerts.notify(name), 0)
        self.assertEqual(self.sender.call_count, 4)
        self.journal.assert_not_called()
        self.assertFalse(self.state.exists())


class FreshnessObservationTests(unittest.TestCase):
    def test_bounded_receipt_exact_policy_threshold_and_no_external_probes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            artifact = root / "recovery-20270101T000000Z-test.vwrec"
            artifact.write_bytes(b"encrypted")
            receipt = root / "recovery.json"
            paths = recovery.RecoveryPaths(backups=root, state_file=receipt)
            now = int(datetime.now(timezone.utc).timestamp())

            def stamp(age):
                return datetime.fromtimestamp(now - age, timezone.utc).isoformat()

            payload = {"schema_version": 1,
                       "local": {"artifact": str(artifact), "size": 9, "sha256": "a" * 64, "verified_at": stamp(129600)},
                       "offsite": {"remote_object": "box:old/" + artifact.name, "size": 9, "sha256": "a" * 64, "verified_at": stamp(1)}}
            receipt.write_text(json.dumps(payload))
            with mock.patch.object(operations, "_now", return_value=now), mock.patch.object(recovery, "rclone_local_diagnostics") as rclone:
                config = SimpleNamespace(offsite_remote="box:new")
                result = operations.backup_freshness_evidence(config, True, paths=paths)
                self.assertEqual(result["local"]["state"], "current")
                self.assertEqual(result["offsite"]["state"], "never_verified")
                payload["local"]["verified_at"] = stamp(129601)
                receipt.write_text(json.dumps(payload))
                self.assertEqual(operations.backup_freshness_evidence(config, True, paths=paths)["local"]["state"], "stale")
                receipt.write_text(" " * 65537)
                self.assertEqual(operations.backup_freshness_evidence(config, True, paths=paths)["local"]["state"], "unknown")
                receipt.unlink()
                receipt.symlink_to(artifact)
                self.assertEqual(operations.backup_freshness_evidence(config, True, paths=paths)["local"]["state"], "unknown")
                rclone.assert_not_called()

    def test_health_dispatch_releases_global_lock_and_preserves_health_outcome(self):
        real_lock = cli.mutation_lock
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / "global.lock"
            held = []

            def dispatch():
                with real_lock(lock):
                    held.append("acquired after health")
                raise RuntimeError("dispatch failure")

            with mock.patch.object(cli, "mutation_lock", side_effect=lambda **kw: real_lock(lock, **kw)), \
                    mock.patch.object(scheduling.os, "geteuid", return_value=0), \
                    mock.patch.object(scheduling, "_preflight", return_value="test-release"), \
                    mock.patch.object(scheduling, "_run", return_value=0), \
                    mock.patch.object(alerts, "backup_check_needed", return_value=True), \
                    mock.patch.object(alerts, "request_backup_check", side_effect=dispatch), \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()):
                self.assertEqual(scheduling.main(["health"]), 0)
                self.assertIn('"outcome": "completed"', output.getvalue())
            self.assertEqual(held, ["acquired after health"])

    def test_storage_loss_after_transport_cannot_write_delivery_receipt(self):
        config = SimpleNamespace(notification_provider="mailersend", notification_to_email="ops@example.invalid",
                                 smtp_from_email="ops@example.invalid", smtp_from_name="appliance", notification_options=())
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(notification, "persist_result") as persist:
            with self.assertRaises(storage.StorageError):
                notification.deliver(event_id="backup-freshness", config=config,
                                     secrets={"email_api_token": "secret"}, subject="test", text="test",
                                     api_sender=lambda _: notification.AttemptResult(True, False, "accepted", "ok"),
                                     state_path=Path(folder) / "notification.json",
                                     before_persist=lambda: (_ for _ in ()).throw(storage.StorageError("mount changed")))
            persist.assert_not_called()


if __name__ == "__main__":
    unittest.main()
