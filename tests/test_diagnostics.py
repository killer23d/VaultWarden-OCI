from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import cli, dashboard, diagnostics, install, update_versions


def status_fixture() -> dict[str, object]:
    return {
        "schema_version": 1,
        "runtime": {
            "overall": "running",
            "services": [
                {"service": "vaultwarden", "state": "running", "health": "healthy"},
                {"service": "caddy", "state": "running", "health": "healthy"},
            ],
        },
        "doctor": {
            "overall": "PASS",
            "checks": [
                {"id": check_id, "status": "PASS", "message": "unsafe raw detail"}
                for check_id in (
                    "host.os", "host.architecture", "runtime.docker", "runtime.compose",
                    "runtime.paths", "edge.caddy.health", "edge.cloudflare.iptables",
                    "edge.admin.protection", "crowdsec.engine", "crowdsec.cloudflare",
                )
            ],
        },
        "storage": {"state": "ok", "used_percent": 20},
        "operational": {
            "state": "OPERATIONAL",
            "reason": "healthy",
            "update_guard": {"state": "absent", "detail": "clear"},
            "backup": {
                "policy": "local_only",
                "local": {"state": "current", "age_seconds": 10},
                "offsite": {"state": "local_only"},
                "scheduled_job": "success_recorded",
            },
            "automation": {
                "activation": "PASS",
                "boot_persistence": "persistent",
                "execution": "success_recorded",
                "failed_jobs": [],
            },
            "notification": {
                "operational_route": "not_configured",
                "application_smtp": "configured",
                "delivery_history": {"state": "unknown"},
            },
            "jobs": {},
            "crowdsec": {"boot_reconciliation": {"state": "success_recorded"}},
        },
        "automation": {"overall": "PASS"},
        "update": {
            "installed": "test-release",
            "check_state": "current",
            "check_stale": False,
            "available": False,
        },
        "reboot_required": False,
    }


class DiagnosticCollectionTests(unittest.TestCase):
    def collect_quick(self, payload: dict[str, object] | None = None) -> dict[str, object]:
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            return diagnostics.collect(
                "quick",
                status_observer=lambda: payload if payload is not None else status_fixture(),
            )

    def test_quick_is_local_only_and_never_reports_raw_doctor_messages(self) -> None:
        with (
            mock.patch.object(diagnostics, "_dns_probe") as dns,
            mock.patch.object(diagnostics, "_https_probe") as https,
            mock.patch.object(diagnostics, "_offsite_probe") as offsite,
            mock.patch.object(diagnostics, "_image_identity_results", return_value=[]),
        ):
            report = diagnostics.collect("quick", status_observer=status_fixture)
        dns.assert_not_called()
        https.assert_not_called()
        offsite.assert_not_called()
        self.assertNotIn("unsafe raw detail", json.dumps(report))
        self.assertEqual(report["overall"], "PASS")
        self.assertTrue(all(row["status"] in diagnostics.STATUSES for row in report["results"]))

    def test_complete_continues_when_one_external_probe_raises(self) -> None:
        def unavailable() -> diagnostics.DiagnosticResult:
            raise TimeoutError("provider timeout")

        with (
            mock.patch.object(diagnostics, "_image_identity_results", return_value=[]),
            mock.patch.object(diagnostics, "_dns_probe", side_effect=unavailable),
            mock.patch.object(
                diagnostics,
                "_https_probe",
                return_value=diagnostics.DiagnosticResult(
                    "website.https", "website", "PASS", "HTTPS", "safe", "safe", "safe",
                ),
            ),
            mock.patch.object(diagnostics, "_offsite_probe") as offsite,
        ):
            report = diagnostics.collect("complete", status_observer=status_fixture)
        offsite.assert_called_once_with()
        unknown = [
            row for row in report["results"]
            if row["result_id"] == "website.external_unavailable"
        ]
        self.assertEqual(len(unknown), 1)
        self.assertEqual(unknown[0]["status"], "UNKNOWN")
        self.assertNotIn("provider timeout", json.dumps(report))

    def test_missing_and_malformed_evidence_remains_unknown_not_pass(self) -> None:
        for payload in ({}, {"doctor": []}, {"runtime": {"overall": "future"}}):
            with self.subTest(payload=payload):
                report = self.collect_quick(payload)
            self.assertIn(report["overall"], {"WARN", "UNKNOWN"})
            self.assertTrue(any(row["status"] == "UNKNOWN" for row in report["results"]))

    def test_additional_structured_fields_and_unknown_optional_values_are_safe(self) -> None:
        payload = status_fixture()
        payload["future_extension"] = {"new": "value"}
        payload["runtime"]["future_service_shape"] = ["ignored"]  # type: ignore[index]
        first = self.collect_quick(payload)
        payload["update"]["check_state"] = "future-enum"  # type: ignore[index]
        second = self.collect_quick(payload)
        self.assertEqual(first["overall"], "PASS")
        self.assertIn("future", json.dumps(second))
        self.assertNotIn("new", json.dumps(second))
        update = next(row for row in second["results"] if row["result_id"] == "update.check")
        self.assertEqual(update["status"], "UNKNOWN")

    def test_platform_result_inherits_authoritative_qualification_status(self) -> None:
        for qualified, expected in ((True, "PASS"), (False, "FAIL")):
            payload = status_fixture()
            for row in payload["doctor"]["checks"]:  # type: ignore[index]
                if row["id"] in {"host.os", "host.architecture"}:
                    row["status"] = "PASS" if qualified else "FAIL"
            report = self.collect_quick(payload)
            rows = {
                row["result_id"]: row for row in report["results"]
                if row["result_id"] in {"host.os", "host.architecture"}
            }
            self.assertEqual({row["status"] for row in rows.values()}, {expected})

    def test_status_observer_exception_is_reported_without_false_success(self) -> None:
        def failed() -> dict[str, object]:
            raise OSError("unsafe local failure")

        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=failed)
        self.assertEqual(report["overall"], "UNKNOWN")
        self.assertIn("OSError", json.dumps(report))
        self.assertNotIn("unsafe local failure", json.dumps(report))
        self.assertEqual(diagnostics.exit_code(report), 2)

    def test_unknown_backup_update_and_total_evidence_are_not_downgraded_to_warn(self) -> None:
        payload = status_fixture()
        payload["operational"]["backup"]["local"] = {"state": "unknown"}  # type: ignore[index]
        payload["operational"]["backup"]["offsite"] = {"state": "unknown"}  # type: ignore[index]
        payload["operational"]["backup"]["policy"] = "offsite_enabled"  # type: ignore[index]
        payload["update"]["check_state"] = "unknown"  # type: ignore[index]
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        rows = {row["result_id"]: row for row in report["results"]}
        self.assertEqual(rows["backup.local"]["status"], "UNKNOWN")
        self.assertEqual(rows["backup.offsite"]["status"], "UNKNOWN")
        self.assertEqual(rows["update.check"]["status"], "UNKNOWN")
        self.assertEqual(rows["update.review"]["status"], "UNKNOWN")

    def test_unknown_backup_policy_is_unknown_not_standalone_warning(self) -> None:
        payload = status_fixture()
        payload["operational"]["backup"]["policy"] = "unknown"  # type: ignore[index]
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        row = next(
            item for item in report["results"]
            if item["result_id"] == "backup.policy"
        )
        self.assertEqual(row["status"], "UNKNOWN")

    def test_suspended_automation_is_warning_not_recorded_failure(self) -> None:
        payload = status_fixture()
        payload["automation"]["overall"] = "FAIL"  # type: ignore[index]
        payload["operational"]["automation"].update(  # type: ignore[index]
            activation="FAIL",
            boot_persistence="disabled",
            execution="success_recorded",
        )
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        row = next(
            item for item in report["results"]
            if item["result_id"] == "automation.overall"
        )
        self.assertEqual(row["status"], "WARN")

    def test_guarded_or_incomplete_evidence_suppresses_corrective_guides(self) -> None:
        for guard in (
            {"state": "active", "detail": "update recovery guard"},
            {"state": "active", "detail": "ordinary restore transaction requires reconciliation"},
        ):
            payload = status_fixture()
            payload["operational"]["update_guard"] = guard  # type: ignore[index]
            with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
                report = diagnostics.collect("quick", status_observer=lambda: payload)
            guarded = next(
                row for row in report["results"]
                if row["result_id"] == "backup.local"
            )
            self.assertIsNone(guarded["guide"])
        payload = status_fixture()
        payload["storage"]["state"] = "failure"  # type: ignore[index]
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        self.assertTrue(all(row["guide"] is None for row in report["results"]))

    def test_unknown_recovery_guard_does_not_claim_an_active_recovery(self) -> None:
        payload = status_fixture()
        payload["operational"]["update_guard"] = {  # type: ignore[index]
            "state": "unknown",
            "detail": "dedicated storage is not verified",
        }
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        rows = {row["result_id"]: row for row in report["results"]}
        for result_id in ("backup.recovery_guard", "update.guard"):
            self.assertEqual(rows[result_id]["status"], "UNKNOWN")
            self.assertNotIn("active", rows[result_id]["observed"].lower())
            self.assertIsNone(rows[result_id]["guide"])

    def test_email_success_from_another_provider_is_not_a_pass(self) -> None:
        payload = status_fixture()
        payload["operational"]["notification"].update(  # type: ignore[index]
            operational_route="configured",
            delivery_history={"state": "success", "provider": "old"},
            history_provider_match="different_provider",
        )
        with mock.patch.object(diagnostics, "_image_identity_results", return_value=[]):
            report = diagnostics.collect("quick", status_observer=lambda: payload)
        row = next(
            item for item in report["results"]
            if item["result_id"] == "email.operational"
        )
        self.assertEqual(row["status"], "WARN")

    def test_subsystem_selection_only_returns_requested_scope(self) -> None:
        report = diagnostics.collect(
            "quick",
            "backup",
            status_observer=status_fixture,
        )
        self.assertTrue(report["results"])
        self.assertTrue(all(row["subsystem"] == "backup" for row in report["results"]))

    def test_optional_notification_and_local_only_backup_are_not_failures(self) -> None:
        report = self.collect_quick()
        by_id = {row["result_id"]: row for row in report["results"]}
        self.assertEqual(by_id["email.operational"]["status"], "SKIP")
        self.assertEqual(by_id["backup.offsite"]["status"], "SKIP")

    def test_changed_backup_policy_is_consumed_without_diagnostic_configuration(self) -> None:
        payload = status_fixture()
        payload["operational"]["backup"].update(  # type: ignore[index]
            policy="offsite_enabled",
            offsite={"state": "current"},
        )
        report = self.collect_quick(payload)
        offsite = next(
            row for row in report["results"] if row["result_id"] == "backup.offsite"
        )
        self.assertEqual(offsite["status"], "PASS")

    def test_image_identity_uses_frozen_manifest_without_source_version_coupling(self) -> None:
        for release in ("0.1.0", "9.8.7"):
            frozen = SimpleNamespace(
                vaultwarden_image=SimpleNamespace(reference=f"vaultwarden/server:{release}@sha256:{'a' * 64}"),
                caddy_image=f"vaultwarden-oci/caddy:{release}-edge-test",
            )
            completed = [
                subprocess.CompletedProcess([], 0, frozen.vaultwarden_image.reference + "\n", ""),
                subprocess.CompletedProcess([], 0, frozen.caddy_image + "\n", ""),
            ]
            with (
                mock.patch.object(update_versions, "resolve_pinned_file", return_value=frozen),
                mock.patch.object(diagnostics.subprocess, "run", side_effect=completed),
            ):
                results = diagnostics._image_identity_results()
            self.assertTrue(all(row.status == "PASS" for row in results), results)

    def test_image_identity_mismatch_is_fail_and_missing_evidence_unknown(self) -> None:
        frozen = SimpleNamespace(
            vaultwarden_image=SimpleNamespace(reference="expected:v1"),
            caddy_image="expected-caddy:v1",
        )
        for response, expected in (
            (subprocess.CompletedProcess([], 0, "unexpected:v1\n", ""), "FAIL"),
            (subprocess.CompletedProcess([], 1, "", "absent"), "UNKNOWN"),
            (subprocess.TimeoutExpired(["docker"], 10), "UNKNOWN"),
        ):
            with (
                mock.patch.object(update_versions, "resolve_pinned_file", return_value=frozen),
                mock.patch.object(
                    diagnostics.subprocess,
                    "run",
                    side_effect=response if isinstance(response, BaseException) else [
                        response, response
                    ],
                ),
            ):
                results = diagnostics._image_identity_results()
            self.assertTrue(all(row.status == expected for row in results), results)

    def test_missing_release_metadata_does_not_become_pass(self) -> None:
        with mock.patch.object(
            update_versions, "resolve_pinned_file",
            side_effect=update_versions.UpdateError("missing required pin"),
        ):
            result, = diagnostics._image_identity_results()
        self.assertEqual(result.status, "UNKNOWN")


class DiagnosticCommandTests(unittest.TestCase):
    def test_noninteractive_diagnose_defaults_to_quick_without_reading_input(self) -> None:
        output = io.StringIO()
        report = {"overall": "PASS", "mode": "quick", "subsystem": "all",
                  "installed_release": "test", "counts": {}, "limitations": [], "results": []}
        with (
            mock.patch.object(diagnostics.sys.stdin, "isatty", return_value=False),
            mock.patch.object(diagnostics, "collect", return_value=report) as collect,
            mock.patch("builtins.input") as prompt,
            redirect_stdout(output),
        ):
            self.assertEqual(diagnostics.command(mode=None, subsystem=None, machine=False), 0)
        prompt.assert_not_called()
        collect.assert_called_once_with("quick", None)

    def test_explicit_subsystem_or_output_never_opens_interactive_menu(self) -> None:
        report = {"overall": "PASS", "mode": "quick", "subsystem": "backup",
                  "installed_release": "test", "counts": {}, "limitations": [], "results": []}
        with (
            mock.patch.object(diagnostics.sys.stdin, "isatty", return_value=True),
            mock.patch.object(diagnostics.sys.stdout, "isatty", return_value=True),
            mock.patch.object(diagnostics, "collect", return_value=report) as collect,
            mock.patch.object(diagnostics, "interactive") as interactive,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                diagnostics.command(
                    mode=None,
                    subsystem="backup",
                    machine=False,
                    output=Path("/proc/diagnostics-test.txt"),
                ),
                1,
            )
        interactive.assert_not_called()
        collect.assert_called_once_with("quick", "backup")

    def test_cli_json_uses_canonical_command_and_never_hangs(self) -> None:
        report = {"overall": "PASS", "schema_version": 1, "results": []}
        output = io.StringIO()
        with mock.patch.object(
            diagnostics, "command", return_value=0
        ) as command, redirect_stdout(output):
            self.assertEqual(
                cli.main(["diagnose", "--mode", "complete", "--subsystem", "website", "--json"]),
                0,
            )
        command.assert_called_once_with(
            mode="complete",
            subsystem="website",
            machine=True,
            output=None,
            support_bundle=False,
        )

    def test_dashboard_routes_every_scope_through_canonical_diagnose_command(self) -> None:
        with mock.patch.object(dashboard, "_menu") as menu:
            dashboard.diagnostics_menu()
        handler = menu.call_args.args[2]
        expected = {
            "1": ["diagnose", "--mode", "quick"],
            "2": ["diagnose", "--mode", "complete"],
            "3": ["diagnose", "--mode", "quick", "--subsystem", "website"],
            "4": ["diagnose", "--mode", "quick", "--subsystem", "application"],
            "5": ["diagnose", "--mode", "quick", "--subsystem", "storage"],
            "6": ["diagnose", "--mode", "quick", "--subsystem", "backup"],
            "7": ["diagnose", "--mode", "quick", "--subsystem", "email"],
            "8": ["diagnose", "--mode", "quick", "--subsystem", "automation"],
            "9": ["diagnose", "--mode", "quick", "--subsystem", "update"],
            "s": ["diagnose", "--support-bundle"],
            "10": ["logs", "vaultwarden", "--tail", "200"],
            "11": ["logs", "caddy", "--tail", "200"],
            "12": ["versions"],
        }
        for choice, argv in expected.items():
            with self.subTest(choice=choice), mock.patch.object(dashboard, "_command_screen") as command:
                handler(choice)
            command.assert_called_once()
            self.assertEqual(command.call_args.args[1], argv)

    def test_diagnostics_shell_launcher_is_thin_and_uses_sibling_vwctl(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launcher = root / "diagnostics.sh"
            launcher.write_bytes((Path(__file__).resolve().parents[1] / "diagnostics.sh").read_bytes())
            launcher.chmod(0o755)
            command = root / "vwctl"
            command.write_text(
                "#!/usr/bin/env python3\nimport json,sys\n"
                "print(json.dumps(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            command.chmod(0o755)
            result = subprocess.run(
                [str(launcher), "--mode", "quick", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["diagnose", "--mode", "quick", "--json"])

    def test_shell_launcher_is_part_of_immutable_release_inventory(self) -> None:
        self.assertIn("diagnostics.sh", install.RELEASE_FILES)
        self.assertTrue(os.access(Path(__file__).resolve().parents[1] / "diagnostics.sh", os.X_OK))

    def test_support_bundle_uses_existing_owner_without_collecting_diagnostics(self) -> None:
        with (
            mock.patch.object(diagnostics.operations, "support_bundle") as bundle,
            mock.patch.object(diagnostics, "collect") as collect,
        ):
            self.assertEqual(
                diagnostics.command(
                    mode=None,
                    subsystem=None,
                    machine=False,
                    support_bundle=True,
                ),
                0,
            )
        bundle.assert_called_once_with()
        collect.assert_not_called()

    def test_report_export_is_protected_redacted_and_refuses_overwrite(self) -> None:
        payload = {
            "overall": "UNKNOWN",
            "mode": "quick",
            "subsystem": "all",
            "installed_release": "test",
            "counts": {"UNKNOWN": 1},
            "limitations": [],
            "results": [{
                "result_id": "email.test",
                "subsystem": "email",
                "status": "UNKNOWN",
                "title": "Email",
                "observed": "token=must-not-escape",
                "impact": "Unavailable",
                "next_step": "Review configuration",
                "guide": None,
            }],
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.txt"
            final = diagnostics.export_report(payload, output)
            self.assertEqual(final, output)
            self.assertEqual(os.stat(output).st_mode & 0o777, 0o600)
            text = output.read_text(encoding="utf-8")
            self.assertNotIn("must-not-escape", text)
            with self.assertRaises(diagnostics.DiagnosticsError):
                diagnostics.export_report(payload, output)

    def test_report_export_failure_is_not_success_shaped(self) -> None:
        output = Path("missing-parent/report.txt")
        report = {"overall": "PASS", "mode": "quick", "subsystem": "all",
                  "installed_release": "test", "counts": {}, "limitations": [], "results": []}
        rendered = io.StringIO()
        with (
            mock.patch.object(diagnostics, "collect", return_value=report),
            redirect_stdout(rendered),
            redirect_stderr(rendered),
        ):
            code = diagnostics.command(
                mode="quick", subsystem=None, machine=False, output=output
            )
        self.assertEqual(code, 1)
        self.assertIn("FAIL", rendered.getvalue())
        self.assertNotIn("PASS", rendered.getvalue())

    def test_missing_https_client_is_unknown_not_failure(self) -> None:
        completed = cli.CommandResult(("curl",), "unavailable", None, "", "missing")
        with (
            mock.patch.object(diagnostics.runtime, "load_config", return_value=SimpleNamespace(domain="vault.invalid")),
            mock.patch.object(diagnostics, "_bounded_runner", return_value=(lambda _argv: completed, {"timed_out": False})),
        ):
            result = diagnostics._https_probe()
        self.assertEqual(result.status, "UNKNOWN")

    def test_human_report_explains_blockers_without_exposing_raw_details(self) -> None:
        report = self_payload = {
            "mode": "quick",
            "subsystem": "all",
            "installed_release": "test",
            "overall": "FAIL",
            "counts": {"FAIL": 1},
            "limitations": [],
            "results": [
                {
                    "result_id": "storage.dedicated",
                    "subsystem": "storage",
                    "status": "FAIL",
                    "title": "Required storage",
                    "observed": "The expected mount is unavailable.",
                    "impact": "Application state cannot be trusted.",
                    "next_step": "Follow storage guidance.",
                    "guide": None,
                }
            ],
        }
        output = io.StringIO()
        with redirect_stdout(output):
            diagnostics.print_report(self_payload)
        rendered = output.getvalue()
        self.assertIn("Observed:", rendered)
        self.assertIn("Impact:", rendered)
        self.assertIn("Next step:", rendered)
        self.assertNotIn("secret", rendered.lower())

    def test_exit_codes_distinguish_failure_from_unavailable_evidence(self) -> None:
        self.assertEqual(diagnostics.exit_code({"overall": "PASS"}), 0)
        self.assertEqual(diagnostics.exit_code({"overall": "WARN"}), 0)
        self.assertEqual(diagnostics.exit_code({"overall": "FAIL"}), 1)
        self.assertEqual(diagnostics.exit_code({"overall": "UNKNOWN"}), 2)


if __name__ == "__main__":
    unittest.main()
