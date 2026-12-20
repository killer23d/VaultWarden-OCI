"""Guided security consent, state transitions, and invocation binding."""
from __future__ import annotations

import contextlib
import copy
import io
import unittest
import tempfile
from types import SimpleNamespace
from unittest import mock
from pathlib import Path

from fixture_recovery_state import journal_probe
from vaultwarden_oci import cli, crowdsec_boot, edge, security_guide as guide

INV = "1" * 32


def observation(*, active="active", policy=True, confirmed=True):
    return {
        "payload": {
            "storage": {"state": "ok"},
            "runtime": {"overall": "running", "services": [{"state": "running"}, {"state": "running"}]},
            "doctor": {"checks": [
                {"id": name, "status": "PASS", "message": "verified"}
                for name in (*guide._FOUNDATIONS, *guide._CROWDSEC, "edge.cloudflare.iptables")
            ]},
            "operational": {
                "update_guard": {"state": "absent"},
                "crowdsec": {"boot_reconciliation": {
                    "enabled": "disabled", "state": "not_recorded", "source": "none",
                    "boot_scope": "unknown", "freshness": "unknown",
                }},
            },
        },
        "worker": {"LoadState": "loaded", "ActiveState": active, "UnitFileState": "disabled",
                   "Restart": "no", "MainPID": "11" if active == "active" else "0", "Result": "success"},
        "invocation": INV if active == "active" else None,
        "policy": policy,
        "confirmed": confirmed,
    }


class SecurityGuideTests(unittest.TestCase):
    def setUp(self):
        journal_dir = tempfile.TemporaryDirectory()
        self.addCleanup(journal_dir.cleanup)
        self.journal = Path(journal_dir.name) / "restore-transaction.json"
        self.observed = observation()
        self.run = mock.Mock(return_value=SimpleNamespace(returncode=0))
        self.selected = mock.Mock()
        self.output = io.StringIO()
        patches = [
            mock.patch.object(guide, "_observe", side_effect=lambda: copy.deepcopy(self.observed)),
            mock.patch.object(guide, "_fingerprint", return_value=("config", "encrypted")),
            mock.patch.object(guide.storage, "verify"),
            mock.patch.object(guide.update_guard, "load", return_value=None),
            journal_probe(self.journal),
            mock.patch.object(cli, "mutation_lock", side_effect=lambda: contextlib.nullcontext()),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.api = mock.patch.object(guide.cloudflare_route_mode, "ensure_fail_open").start()
        self.manual = mock.patch.object(edge, "confirm_fail_open").start()
        self.boot = mock.patch.object(crowdsec_boot, "configure").start()
        self.addCleanup(mock.patch.stopall)

    def invoke(self, answers):
        with mock.patch("builtins.input", side_effect=answers), contextlib.redirect_stdout(self.output):
            return guide.main(run=self.run, ensure_selected=self.selected)

    def test_open_and_default_exit_only_review_local_evidence(self):
        self.assertEqual(self.invoke([""]), 0)
        self.run.assert_not_called()
        self.api.assert_not_called()
        self.manual.assert_not_called()
        self.boot.assert_not_called()
        self.assertIn("has not queried Cloudflare", self.output.getvalue())

    def test_inactive_start_default_no_cancels_before_mutation(self):
        self.observed = observation(active="inactive", policy=False, confirmed=False)
        self.assertEqual(self.invoke(["1", ""]), 2)
        self.run.assert_not_called()
        self.assertIn("CANCELLED", self.output.getvalue())

    def test_failed_worker_never_reset_or_restarted(self):
        self.observed = observation(active="failed", policy=False, confirmed=False)
        self.assertEqual(self.invoke(["1"]), 2)
        self.run.assert_not_called()
        self.api.assert_not_called()
        self.manual.assert_not_called()

    def test_active_unattested_worker_blocks_all_confirmation(self):
        self.observed["policy"] = False
        self.assertEqual(self.invoke(["1"]), 2)
        self.run.assert_not_called()
        self.api.assert_not_called()
        self.manual.assert_not_called()

    def test_current_confirmed_worker_is_not_restarted_or_reconfirmed_implicitly(self):
        self.assertEqual(self.invoke(["1", ""]), 0)
        self.run.assert_not_called()
        self.api.assert_not_called()
        self.manual.assert_not_called()

    def test_clean_inactive_worker_starts_once_then_manual_confirmation_is_bound(self):
        self.observed = observation(active="inactive", policy=False, confirmed=False)

        def start(args):
            self.assertEqual(args, ["crowdsec", "remediation-start"])
            self.observed = observation(confirmed=False)
            return SimpleNamespace(returncode=0)

        def confirm(**_kwargs):
            self.observed["confirmed"] = True

        self.run.side_effect = start
        self.manual.side_effect = confirm
        self.assertEqual(self.invoke(["1", "START-WORKER", "MANUAL", "FAIL-OPEN"]), 0)
        self.run.assert_called_once()
        self.manual.assert_called_once_with(expected_invocation=INV)
        self.api.assert_not_called()
        self.assertIn("not independent provider proof", self.output.getvalue())

    def test_invocation_change_while_awaiting_manual_consent_refuses_record(self):
        def answer(prompt):
            if "Choose [0]" in prompt:
                return "1"
            if "Choose MANUAL" in prompt:
                return "MANUAL"
            self.observed["invocation"] = "2" * 32
            return "FAIL-OPEN"
        self.assertEqual(self.invoke(answer), 2)
        self.manual.assert_not_called()

    def test_policy_change_while_awaiting_confirmation_refuses_record(self):
        def answer(prompt):
            if "Choose [0]" in prompt:
                return "1"
            if "Choose MANUAL" in prompt:
                return "MANUAL"
            self.observed["policy"] = False
            return "FAIL-OPEN"
        self.assertEqual(self.invoke(answer), 2)
        self.manual.assert_not_called()

    def test_api_assistance_uses_reviewed_invocation_without_worker_restart(self):
        self.assertEqual(self.invoke(["1", "API", "SET-FAIL-OPEN"]), 0)
        self.api.assert_called_once_with(expected_invocation=INV)
        self.manual.assert_not_called()
        self.run.assert_not_called()

    def test_unsupported_api_remains_failure_with_manual_fallback(self):
        self.api.side_effect = edge.EdgeError("provider field unsupported")
        self.assertEqual(self.invoke(["1", "API", "SET-FAIL-OPEN"]), 1)
        self.manual.assert_not_called()
        self.assertIn("MANUAL", self.output.getvalue())
        self.assertIn("FAIL:", self.output.getvalue())

    def test_boot_enable_is_explicit_bound_and_not_reboot_acceptance(self):
        self.boot.return_value = crowdsec_boot.BootConfiguration(True, True, "enabled", INV)
        self.assertEqual(self.invoke(["2", "BOOT-ENABLE"]), 0)
        self.boot.assert_called_once_with(enabled=True, expected_invocation=INV)
        self.run.assert_not_called()
        self.assertIn("still require observed evidence", self.output.getvalue())

    def test_boot_enable_cancellation_and_unconfirmed_worker_do_not_mutate(self):
        self.assertEqual(self.invoke(["2", ""]), 2)
        self.boot.assert_not_called()
        self.observed["confirmed"] = False
        self.assertEqual(self.invoke(["2"]), 2)
        self.boot.assert_not_called()

    def test_disable_future_boot_available_with_failed_worker_and_storage(self):
        self.observed = observation(active="failed", policy=False, confirmed=False)
        self.observed["payload"]["storage"]["state"] = "failure"
        self.boot.return_value = crowdsec_boot.BootConfiguration(False, True, "disabled", None)
        self.assertEqual(self.invoke(["3", "BOOT-DISABLE"]), 0)
        self.boot.assert_called_once_with(enabled=False)
        self.run.assert_not_called()
        self.api.assert_not_called()

    def test_setup_never_replays_on_running_application(self):
        self.assertEqual(self.invoke(["4"]), 2)
        self.run.assert_not_called()

    def test_changed_configuration_after_consent_blocks_api(self):
        with mock.patch.object(guide, "_fingerprint", side_effect=[("old", "old"), ("new", "old")]):
            self.assertEqual(self.invoke(["1", "API", "SET-FAIL-OPEN"]), 2)
        self.api.assert_not_called()

    def test_invalid_input_eof_and_interrupt_preserve_no_mutation(self):
        for answers, label in [(["bad"], "CANCELLED"), ([EOFError()], "INCOMPLETE"), ([KeyboardInterrupt()], "INCOMPLETE")]:
            with self.subTest(label=label):
                self.assertEqual(self.invoke(answers), 2)
                self.assertIn(label, self.output.getvalue())
        self.run.assert_not_called()
        self.boot.assert_not_called()
        self.api.assert_not_called()
        self.manual.assert_not_called()


if __name__ == "__main__":
    unittest.main()
