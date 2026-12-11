from __future__ import annotations

import io
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import cli, handover, setup_frontend


class HandoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.versions = cli.VersionsManifest(
            1, "0.1.0-rc.26", "1.37.5", "2.11.9", "v0.2.4", "a" * 40, "v0.0.1", "v0.1.0"
        )
        self.config = SimpleNamespace(domain="vault.example.test", local_retention_days=0,
                                      remote_retention_days=14, offsite_remote="secret-remote:PRIVATE")
        self.payload = {
            "storage": {"state": "ok", "uuid": "PRIVATE", "source": "/dev/PRIVATE"},
            "runtime": {"overall": "running"},
            "doctor": {"overall": "WARN", "checks": [{"message": "password=PRIVATE"}]},
            "update": {"check_state": "current", "error": "PRIVATE"},
            "timers": [{"unit": "vaultwarden-oci-backup.timer", "next": "Fri 2026-12-11 03:15:00 UTC"}],
            "operational": {
                "state": "OPERATIONAL", "reason": "PRIVATE",
                "update_guard": {"state": "absent"},
                "backup": {"policy": "offsite_enabled", "destination": "secret-remote:PRIVATE",
                           "local": {"state": "current", "age_seconds": 7200, "location": "/PRIVATE"},
                           "offsite": {"state": "current", "historical_receipt": {"state": "current", "age_seconds": 7200}},
                           "destination_state": "configured_locally"},
                "automation": {"activation": "PASS", "boot_persistence": "persistent", "execution": "success_recorded"},
                "notification": {"application_smtp": "configured", "operational_route": "not_configured",
                                 "delivery_history": {"state": "never", "detail": "PRIVATE"}},
                "crowdsec": {"boot_reconciliation": {"enabled": "disabled", "invocation_id": "PRIVATE"},
                             "worker": {"fail_open_confirmation": "not_established"}},
                "jobs": {"vaultwarden-oci-backup.service": {"state": "success_recorded", "freshness": "current",
                         "boot_scope": "current_boot", "source_relevance": "different_release",
                         "dispatch": "not_established", "invocation_id": "PRIVATE"}},
            },
        }

    def test_allowlisted_report_and_historical_scope(self) -> None:
        report, code = handover.render(self.payload, self.config, self.versions, "Ubuntu 26.04 LTS (resolute), arm64")
        self.assertEqual(code, 0)
        for expected in ("https://vault.example.test", "0.1.0-rc.26", "03:15", "14 days",
                         "disabled (0 days)", "offsite_enabled", "source=different_release",
                         "dispatch=not_established", "not_configured", "not established",
                         "separate root rclone credentials", "no current"):
            self.assertIn(expected.lower(), report.lower())
        self.assertNotIn("PRIVATE", report)
        self.assertNotIn("secret-remote", report)

    def test_negative_and_unknown_state_remain_nonzero(self) -> None:
        self.payload["operational"]["state"] = "CRITICAL"
        self.payload["doctor"]["overall"] = "FAIL"
        self.payload["operational"]["backup"]["local"]["state"] = "AGE-SECRET-KEY-PRIVATE"
        self.payload["timers"][0]["next"] = "PRIVATE"
        report, code = handover.render(self.payload, None, self.versions, "unsupported or not established")
        self.assertEqual(code, 1)
        self.assertIn("CRITICAL", report)
        self.assertIn("Doctor: FAIL", report)
        self.assertIn("Vault URL: not_established", report)
        self.assertNotIn("PRIVATE", report)
        self.assertEqual(handover.render({}, None, self.versions, "unsupported or not established")[1], 1)

    def test_authoritative_negative_evidence_is_not_erased(self) -> None:
        op = self.payload["operational"]
        op["state"] = "RECOVERY REQUIRED"
        op["update_guard"]["state"] = "active"
        op["notification"]["delivery_history"]["state"] = "warning"
        op["jobs"]["vaultwarden-oci-dns.service"] = {"state": "deferred"}
        op["jobs"]["vaultwarden-oci-health.service"] = {"state": "incomplete"}
        self.payload["update"]["available"] = False
        self.payload["reboot_required"] = True
        report, code = handover.render(self.payload, self.config, self.versions, "Ubuntu 26.04 LTS (resolute), arm64")
        self.assertEqual(code, 1)
        for item in ("update recovery guard: active", "Historical delivery: warning",
                     "dns: deferred", "health: incomplete", "candidate: not reported available",
                     "Host reboot-required marker: present"):
            self.assertIn(item, report)

    def test_invalid_url_and_version_are_not_echoed(self) -> None:
        self.config.domain = "https://PRIVATE@vault.example.test/"
        self.assertEqual(handover._url(self.config), handover.UNKNOWN)
        self.assertEqual(handover._pin("token=PRIVATE"), handover.UNKNOWN)
        self.assertEqual(handover._days(True), handover.UNKNOWN)

    def test_command_uses_selected_source(self) -> None:
        selected = (self.versions.version, Path("/selected"))
        with (
            mock.patch.object(handover, "_selected", return_value=selected),
            mock.patch.object(cli, "load_versions", return_value=self.versions),
            mock.patch.object(handover.operations, "_config_snapshot", return_value=self.config),
            mock.patch.object(handover.operations, "status_payload", return_value=self.payload) as status,
            mock.patch.object(handover, "_platform", return_value="Ubuntu 26.04 LTS (resolute), arm64"),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
        ):
            self.assertEqual(cli.main(["handover"]), 0)
        status.assert_called_once_with()
        self.assertIn("read-only local observation", out.getvalue())
        self.assertNotIn("PRIVATE", out.getvalue())

    def test_drift_and_exception_withhold_report(self) -> None:
        selected = (self.versions.version, Path("/selected"))
        with (
            mock.patch.object(handover, "_selected", side_effect=[selected, ("other", Path("/other"))]),
            mock.patch.object(cli, "load_versions", return_value=self.versions),
            mock.patch.object(handover.operations, "_config_snapshot", return_value=self.config),
            mock.patch.object(handover.operations, "status_payload", return_value=self.payload),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
        ):
            self.assertEqual(handover.command(), 1)
        self.assertIn("changed during observation", out.getvalue())
        self.assertNotIn("https://", out.getvalue())
        with (
            mock.patch.object(handover, "_selected", side_effect=OSError("password=PRIVATE")),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
        ):
            self.assertEqual(handover.command(), 1)
        self.assertNotIn("PRIVATE", out.getvalue())

    def test_setup_guidance_uses_guarded_automation_and_truthful_update_history(self) -> None:
        with mock.patch.object(setup_frontend, "_ui") as ui:
            setup_frontend._print_post_handoff_next_actions()
        messages = "\n".join(call.args[0] for call in ui.return_value.method_calls if call.args)
        self.assertIn("sudo vwctl guide automation", messages)
        self.assertIn("does not persist scheduled history", messages)
        self.assertIn("no stable candidate is not a discovery failure", messages)
        self.assertIn("sudo vwctl handover", messages)
        self.assertNotIn("systemctl enable --now", messages)
        self.assertNotIn("seed the initial update-status snapshot", messages)


if __name__ == "__main__":
    unittest.main()
