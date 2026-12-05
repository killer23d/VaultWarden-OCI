from __future__ import annotations

import io
import unittest
from contextlib import ExitStack, redirect_stdout
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import automation, dashboard, notification, runtime

REVIEWED = "a" * 64
BOUND = ["--expected-config-sha256", REVIEWED]


class NotificationGuideTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.output = self.stack.enter_context(redirect_stdout(io.StringIO()))
        payload = {"operational": {"notification": {
            "application_smtp": "configured", "operational_route": "configured",
            "delivery_history": {"state": "success", "transport": "https", "detail": "past receipt"},
        }}}
        self.stack.enter_context(mock.patch.object(dashboard, "_status", return_value=payload))
        self.stack.enter_context(mock.patch.object(dashboard, "_status_problem", return_value=None))
        self.stack.enter_context(mock.patch.object(dashboard, "_ensure_selected"))
        self.run = self.stack.enter_context(mock.patch.object(dashboard, "_run", return_value=SimpleNamespace(returncode=0)))
        self.config = SimpleNamespace(notification_provider="cyberpersons", notification_to_email="ops@example.net", acme_email="admin@example.net")
        self.stack.enter_context(mock.patch.object(runtime, "load_config", return_value=self.config))
        self.identity = self.stack.enter_context(mock.patch.object(automation, "configuration_identity", return_value=REVIEWED))

    def guide(self, answers):
        with mock.patch("builtins.input", side_effect=answers):
            return dashboard._notification_guide()

    def test_opening_cancel_invalid_eof_and_interrupt_never_send_or_edit(self):
        for answer in ("", "invalid", EOFError(), KeyboardInterrupt()):
            self.assertEqual(self.guide([answer]), 2)
            self.run.assert_not_called()

    def test_configuration_edits_require_default_no_consent(self):
        for choice in ("1", "2"):
            self.assertEqual(self.guide([choice, ""]), 2)
            self.run.assert_not_called()
        self.assertEqual(self.guide(["1", "yes"]), 0)
        self.run.assert_called_once_with(["config", "edit"])

    def test_credentials_only_use_existing_sops_editor(self):
        self.assertEqual(self.guide(["2", "yes"]), 0)
        self.run.assert_called_once_with(["secrets", "edit"])

    def test_local_validation_never_sends_mail(self):
        self.assertEqual(self.guide(["3"]), 0)
        self.assertEqual([call.args[0][:2] for call in self.run.call_args_list], [["config", "validate"], ["secrets", "validate"]])

    def test_validation_failure_stops_before_followup(self):
        self.run.return_value.returncode = 1
        self.assertEqual(self.guide(["3"]), 1)
        self.assertEqual(self.run.call_count, 1)

    def test_send_requires_exact_consent_and_current_config(self):
        self.assertEqual(self.guide(["4", "yes"]), 2)
        self.run.assert_not_called()
        self.identity.side_effect = [REVIEWED, REVIEWED, "b" * 64]
        self.assertEqual(self.guide(["4", "SEND"]), 2)
        self.run.assert_not_called()

    def test_change_while_preview_loads_blocks_before_send_consent(self):
        self.identity.side_effect = [REVIEWED, "b" * 64]
        self.assertEqual(self.guide(["4"]), 2)
        self.run.assert_not_called()
        self.assertNotIn("Send one real test", self.output.getvalue())

    def test_release_selection_drift_reaches_console_shutdown_handler(self):
        self.run.side_effect = dashboard.ReleaseChanged("selected release changed")
        with self.assertRaises(dashboard.ReleaseChanged):
            self.guide(["4", "SEND"])
        self.run.assert_called_once()

    def test_provider_and_direct_smtp_are_distinct_tests_with_mailbox_ack(self):
        for choice, args in (("4", ["notification", "test"]), ("5", ["notification", "test", "--smtp"])):
            self.run.reset_mock()
            self.assertEqual(self.guide([choice, "SEND", "RECEIVED"]), 0)
            self.run.assert_called_once_with(args + BOUND)

    def test_transport_success_without_mailbox_receipt_is_incomplete_and_not_retried(self):
        self.assertEqual(self.guide(["5", "SEND", ""]), 2)
        self.run.assert_called_once_with(["notification", "test", "--smtp", *BOUND])
        self.assertIn("INCOMPLETE", self.output.getvalue())

    def test_failure_does_not_trigger_a_second_direct_smtp_test(self):
        self.run.return_value.returncode = 1
        self.assertEqual(self.guide(["4", "SEND"]), 1)
        self.run.assert_called_once_with(["notification", "test", *BOUND])

    def test_unconfigured_operational_route_is_blocked_but_direct_smtp_uses_fallback_recipient(self):
        self.config.notification_provider = None
        self.config.notification_to_email = None
        self.assertEqual(self.guide(["4"]), 2)
        self.run.assert_not_called()
        self.assertEqual(self.guide(["5", "SEND", "RECEIVED"]), 0)
        self.assertIn("admin@example.net", self.output.getvalue())

    def test_eof_after_send_preserves_unknown_delivery_without_retry(self):
        self.assertEqual(self.guide(["4", "SEND", EOFError()]), 2)
        self.run.assert_called_once_with(["notification", "test", *BOUND])

    def test_catalog_stays_closed_and_no_transport_is_called_by_overview(self):
        with mock.patch.object(notification, "deliver") as deliver, mock.patch.object(notification, "send_smtp") as smtp:
            self.assertEqual(self.guide([""]), 2)
            deliver.assert_not_called()
            smtp.assert_not_called()
        self.assertIn("Historical operational delivery", self.output.getvalue())
        self.assertIn("Supported operational providers", self.output.getvalue())


if __name__ == "__main__":
    unittest.main()
