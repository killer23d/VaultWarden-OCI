from __future__ import annotations

import copy
import io
import json
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from vaultwarden_oci import cli, dashboard, troubleshooting
from test_dashboard_console import Terminal, installed_console, status_fixture


class ExceptionExplanationTests(unittest.TestCase):
    def test_healthy_local_only_has_no_offsite_failure_or_reason_word_routing(self):
        payload = status_fixture()
        payload["operational"]["reason"] = "backup DNS update security failure"
        payload["doctor"]["checks"] = [
            {"id": "recovery.offsite", "status": "WARN", "message": "no historical offsite receipt"},
            {"id": "recovery.rclone", "status": "WARN", "message": "not configured"},
        ]
        self.assertEqual(troubleshooting.classify(payload), ())

    def test_all_simultaneous_failures_remain_visible_with_specific_routes(self):
        payload = status_fixture("CRITICAL")
        ids = ("config.toml", "secrets.decrypt", "edge.caddy.health", "edge.cloudflare.iptables",
               "crowdsec.cloudflare", "notification.provider", "runtime.paths")
        payload["doctor"] = {"overall": "FAIL", "checks": [
            {"id": name, "status": "FAIL", "message": "private diagnostic detail"} for name in ids
        ]}
        issues = troubleshooting.classify(payload)
        self.assertEqual({issue.id for issue in issues}, {"doctor." + name for name in ids})
        routes = {issue.id: issue.guide for issue in issues}
        self.assertEqual(routes["doctor.edge.cloudflare.iptables"], "security")
        self.assertEqual(routes["doctor.secrets.decrypt"], "setup")
        self.assertIsNone(routes["doctor.edge.caddy.health"])
        output = io.StringIO()
        with redirect_stdout(output):
            dashboard.draw_status(payload)
        for name in ids:
            self.assertIn(name, output.getvalue())
        self.assertNotIn("private diagnostic detail", output.getvalue())

    def test_unknown_check_has_diagnostic_fallback_without_prefix_inference(self):
        payload = status_fixture("ATTENTION")
        payload["doctor"]["checks"] = [{"id": "edge.new_secret_token", "status": "WARN", "message": "secret=do-not-copy"}]
        issue, = troubleshooting.classify(payload)
        self.assertEqual(issue.id, "diagnostic.unclassified")
        self.assertEqual(issue.severity, "WARNING")
        self.assertIsNone(issue.guide)
        self.assertNotIn("new_secret_token", repr(issue))
        self.assertNotIn("do-not-copy", repr(issue))
        payload["doctor"]["checks"][0]["status"] = "FAIL"
        self.assertEqual(troubleshooting.classify(payload)[0].severity, "CRITICAL")
        payload["doctor"]["checks"][0]["id"] = {"malformed": "value"}
        self.assertEqual(troubleshooting.classify(payload)[0].id, "diagnostic.unclassified")

    def test_empty_failure_diagnostics_stay_visible_beside_other_issues(self):
        payload = status_fixture("CRITICAL")
        payload["doctor"]["overall"] = "FAIL"
        payload["reboot_required"] = True
        self.assertIn("diagnostic.unclassified", {issue.id for issue in troubleshooting.classify(payload)})

    def test_current_receipt_does_not_clear_a_later_scheduled_backup_failure(self):
        backup = status_fixture()["operational"]["backup"]
        backup["scheduled_job"] = "failed"
        issues = troubleshooting.backup_issues(backup)
        self.assertEqual([issue.id for issue in issues], ["backup.scheduled"])
        self.assertEqual(issues[0].severity, "CRITICAL")
        backup["local"]["state"] = "stale"
        self.assertEqual({issue.id for issue in troubleshooting.backup_issues(backup)}, {"backup.local", "backup.scheduled"})

    def test_each_backup_scope_uses_its_own_classified_receipt(self):
        backup = {"policy": "offsite_enabled", "local": {"state": "current", "age_seconds": 20},
                  "offsite": {"state": "stale", "historical_receipt": {"age_seconds": 37 * 3600}},
                  "destination": "must-not-copy:secret-folder"}
        issue, = troubleshooting.backup_issues(backup)
        self.assertEqual(issue.id, "backup.offsite")
        self.assertEqual(issue.severity, "WARNING")
        self.assertNotIn("secret-folder", repr(issue))
        backup["offsite"]["state"] = "current"
        backup["local"]["state"] = "failed"
        issue, = troubleshooting.backup_issues(backup)
        self.assertEqual((issue.id, issue.severity), ("backup.local", "CRITICAL"))

    def test_current_offsite_receipt_does_not_hide_unestablished_destination_configuration(self):
        payload = status_fixture("ATTENTION")
        payload["operational"]["backup"].update(
            policy="offsite_enabled", destination_state="not_established", offsite={"state": "current"},
        )
        payload["reboot_required"] = True
        issues = {issue.id: issue for issue in troubleshooting.classify(payload)}
        self.assertEqual(set(issues), {"backup.destination", "host.reboot"})
        self.assertEqual(issues["backup.destination"].guide, "offsite")
        self.assertEqual(issues["backup.destination"].severity, "WARNING")
        # This extra status observation must not enter the narrow scheduled
        # receipt-only function or turn a matching fresh receipt into failure.
        self.assertEqual(troubleshooting.backup_issues(payload["operational"]["backup"]), ())

    def test_unknown_receipts_remain_issues_and_unknown_policy_is_not_recovery(self):
        issues = troubleshooting.backup_issues({"policy": "unknown", "local": {"state": "unknown"}})
        self.assertEqual({issue.id for issue in issues}, {"backup.local", "backup.policy"})
        self.assertTrue(all(issue.severity == "WARNING" for issue in issues))
        issues = troubleshooting.backup_issues({"policy": "offsite_enabled", "local": {"state": "current"},
                                                "offsite": {"state": "local_only"}})
        self.assertEqual([issue.id for issue in issues], ["backup.offsite"])

    def test_storage_and_guard_override_ordinary_routes(self):
        payload = status_fixture("ATTENTION")
        payload["operational"]["backup"]["local"]["state"] = "stale"
        backup, = troubleshooting.classify(payload)
        self.assertEqual(troubleshooting.allowed_guide(backup, payload), "backup")
        payload["operational"]["update_guard"]["state"] = "active"
        issues = troubleshooting.classify(payload)
        self.assertEqual(issues[0].id, "update.guard")
        self.assertEqual(troubleshooting.allowed_guide(issues[0], payload), "update-recovery")
        self.assertIsNone(troubleshooting.allowed_guide(backup, payload))
        payload["storage"]["state"] = "failure"
        issues = troubleshooting.classify(payload)
        self.assertEqual(issues[0].id, "storage.unverified")
        self.assertNotIn("backup.local", {issue.id for issue in issues})
        self.assertTrue(all(troubleshooting.allowed_guide(issue, payload) is None for issue in issues))

    def test_blocked_guide_recommendations_are_replaced_by_diagnostic_guidance(self):
        guarded = status_fixture("RECOVERY REQUIRED")
        guarded["operational"]["update_guard"]["state"] = "active"
        guarded["operational"]["backup"]["local"]["state"] = "stale"
        unmounted = status_fixture("CRITICAL")
        unmounted["storage"]["state"] = "failure"
        unmounted["doctor"]["checks"] = [{"id": "edge.cloudflare.iptables", "status": "FAIL"}]
        for payload, issue_id, blocked_command in ((guarded, "backup.local", "sudo vwctl guide backup"),
                                                   (unmounted, "doctor.edge.cloudflare.iptables", "sudo vwctl guide security")):
            with self.subTest(issue=issue_id):
                output = io.StringIO()
                with redirect_stdout(output):
                    dashboard._exceptions(payload, None)
                self.assertNotIn(blocked_command, output.getvalue())
                self.assertIn("diagnostic", output.getvalue())
                issues = troubleshooting.classify(payload)
                selection = next(str(i) for i, issue in enumerate(issues, 1) if issue.id == issue_id)
                output = io.StringIO()
                with mock.patch.object(dashboard, "_status", return_value=payload), \
                     mock.patch.object(dashboard, "_prompt", side_effect=[selection, ""]), redirect_stdout(output):
                    self.assertEqual(dashboard._troubleshoot(), 0)
                self.assertNotIn(blocked_command, output.getvalue())
                self.assertIn("diagnostic", output.getvalue())

    def test_dns_deferral_is_visible_without_claiming_provider_completion(self):
        payload = status_fixture("ATTENTION")
        payload["operational"]["jobs"] = {"vaultwarden-oci-dns.service": {"state": "deferred"}}
        issue, = troubleshooting.classify(payload)
        self.assertEqual((issue.id, issue.severity, issue.guide), ("dns.execution", "WARNING", "security"))


class TroubleshootingInteractionTests(unittest.TestCase):
    def stale_backup(self):
        payload = status_fixture("ATTENTION")
        payload["operational"]["backup"]["local"]["state"] = "stale"
        return payload

    def test_partial_installed_status_keeps_known_failure_and_unknown_warning_diagnostic_only(self):
        partial = {"storage": {"state": "ok"}, "operational": {"update_guard": {"state": "absent"}},
                   "doctor": {"overall": "FAIL", "checks": [
                       {"id": "crowdsec.firewall", "status": "FAIL", "message": "secret-do-not-copy"},
                       {"id": "edge.private-new-field", "status": "WARN", "message": "other-private-detail"},
                       {"id": "crowdsec.engine", "status": "PASS", "message": "not-valid-aggregate-proof"},
                   ]}}
        result = subprocess.CompletedProcess([], 1, json.dumps(partial), "")
        with mock.patch.object(dashboard, "_run", return_value=result):
            observed = dashboard._status()
        self.assertIn("presentation_error", observed)
        self.assertNotIn("secret-do-not-copy", repr(observed))
        self.assertNotIn("private-new-field", repr(observed))
        self.assertNotIn("not-valid-aggregate-proof", repr(observed))
        issues = {issue.id: issue for issue in troubleshooting.classify(observed)}
        self.assertEqual(set(issues), {"doctor.crowdsec.firewall", "diagnostic.unclassified", "evidence.unavailable"})
        self.assertEqual(issues["doctor.crowdsec.firewall"].severity, "CRITICAL")
        self.assertEqual(issues["diagnostic.unclassified"].severity, "WARNING")
        self.assertTrue(all(troubleshooting.allowed_guide(issue, observed) is None for issue in issues.values()))
        output = io.StringIO()
        with redirect_stdout(output):
            dashboard.draw_status(observed)
        self.assertIn("INCOMPLETE VERIFICATION", output.getvalue())
        self.assertIn("crowdsec.firewall FAIL", output.getvalue())
        self.assertNotIn("sudo vwctl guide security", output.getvalue())
        with installed_console(), mock.patch.object(dashboard, "_status", return_value=observed), \
             mock.patch.object(dashboard, "_prompt", side_effect=["1", "y"]), \
             mock.patch.object(dashboard, "guide") as guide, \
             mock.patch.object(dashboard, "diagnostics_menu") as diagnostics, redirect_stdout(io.StringIO()):
            self.assertEqual(dashboard._troubleshoot(), 0)
        guide.assert_not_called()
        diagnostics.assert_called_once_with()

    def test_parser_and_nonterminal_contract(self):
        self.assertEqual(cli._parser().parse_args(["guide", "troubleshoot"]).workflow, "troubleshoot")
        with mock.patch.object(dashboard.os, "geteuid", return_value=0), \
             mock.patch.object(dashboard.sys.stdin, "isatty", return_value=False), \
             mock.patch.object(dashboard, "_status") as status, redirect_stderr(io.StringIO()):
            self.assertEqual(dashboard.guide(["troubleshoot"]), 1)
        status.assert_not_called()

    def test_open_and_default_cancel_do_not_dispatch_an_operation(self):
        for answers in ([""], ["1", ""]):
            with self.subTest(answers=answers), installed_console(), \
                 mock.patch.object(dashboard, "_status", return_value=self.stale_backup()) as observe, \
                 mock.patch.object(dashboard, "_prompt", side_effect=answers), \
                 mock.patch.object(dashboard, "_run") as command, \
                 mock.patch.object(dashboard, "guide") as guide, redirect_stdout(io.StringIO()):
                self.assertEqual(dashboard._troubleshoot(), 0)
                self.assertEqual(observe.call_count, 1)
                command.assert_not_called()
                guide.assert_not_called()

    def test_explicit_continue_reobserves_before_delegating_to_existing_guide(self):
        with installed_console(), mock.patch.object(dashboard, "_status", return_value=self.stale_backup()) as observe, \
             mock.patch.object(dashboard, "_prompt", side_effect=["1", "y"]), \
             mock.patch.object(dashboard, "guide", return_value=0) as guide, \
             mock.patch.object(dashboard, "_run") as command, redirect_stdout(io.StringIO()):
            self.assertEqual(dashboard._troubleshoot(), 0)
        self.assertEqual(observe.call_count, 2)
        guide.assert_called_once_with(["backup"], nested=True)
        command.assert_not_called()

    def test_recovered_issue_or_new_storage_guard_blocker_stops_navigation(self):
        before = self.stale_backup()
        recovered = status_fixture()
        failed_storage = copy.deepcopy(before)
        failed_storage["storage"]["state"] = "failure"
        guarded = copy.deepcopy(before)
        guarded["operational"]["update_guard"]["state"] = "active"
        for after in (recovered, failed_storage, guarded):
            with self.subTest(after=after), installed_console(), \
                 mock.patch.object(dashboard, "_status", side_effect=[before, after]), \
                 mock.patch.object(dashboard, "_prompt", side_effect=["1", "y"]), \
                 mock.patch.object(dashboard, "guide") as guide, \
                 mock.patch.object(dashboard, "diagnostics_menu") as diagnostics, redirect_stdout(io.StringIO()):
                self.assertEqual(dashboard._troubleshoot(), 2)
                guide.assert_not_called()
                diagnostics.assert_not_called()

    def test_bad_storage_allows_diagnostics_only(self):
        payload = status_fixture("CRITICAL")
        payload["storage"]["state"] = "failure"
        with installed_console(), mock.patch.object(dashboard, "_status", return_value=payload), \
             mock.patch.object(dashboard, "_prompt", side_effect=["1", "y"]), \
             mock.patch.object(dashboard, "guide") as guide, \
             mock.patch.object(dashboard, "diagnostics_menu") as diagnostics, redirect_stdout(io.StringIO()):
            self.assertEqual(dashboard._troubleshoot(), 0)
        guide.assert_not_called()
        diagnostics.assert_called_once_with()

    def test_selected_release_drift_before_continue_refuses_dispatch(self):
        with installed_console() as host:
            def change_source(_text):
                host.current.unlink()
                host.current.symlink_to(host.candidate)
                return "1"
            with mock.patch.object(dashboard, "_status", return_value=self.stale_backup()), \
                 mock.patch.object(dashboard, "_prompt", side_effect=change_source), \
                 mock.patch.object(dashboard, "guide") as guide, \
                 mock.patch.object(dashboard, "_run") as command, redirect_stdout(io.StringIO()):
                with self.assertRaises(dashboard.ReleaseChanged):
                    dashboard._troubleshoot()
            guide.assert_not_called()
            command.assert_not_called()

    def test_no_color_and_malformed_observation_are_safe_to_display(self):
        output = Terminal()
        with mock.patch.dict("os.environ", {"NO_COLOR": "1"}), \
             mock.patch.object(dashboard, "STYLE", dashboard.Style(stream=output)), \
             mock.patch.object(dashboard, "_status", return_value={"presentation_error": "token=never-display"}), \
             mock.patch.object(dashboard, "_prompt", return_value=""), redirect_stdout(output):
            self.assertEqual(dashboard._troubleshoot(), 0)
        self.assertNotIn("\x1b", output.getvalue())
        self.assertNotIn("never-display", output.getvalue())
        self.assertIn("unavailable", output.getvalue())
