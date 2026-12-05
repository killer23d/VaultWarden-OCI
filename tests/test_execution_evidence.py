"""Truthful service history from bounded, invocation-bound systemd evidence."""
from __future__ import annotations

import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import operations


NOW = 1_800_000_000
BOOT = "a" * 32
PREVIOUS_BOOT = "b" * 32
INVOCATION = "c" * 32
NEW_INVOCATION = "d" * 32
BACKUP = "vaultwarden-oci-backup.service"
DNS = "vaultwarden-oci-dns.service"


def properties(unit=BACKUP, **changes):
    return {"unit": unit, "load_state": "loaded", "active_state": "inactive",
            "result": "success", "last_exited": None, "last_started": None,
            "invocation_id": None, **changes}


def event(message_id, *, unit=BACKUP, invocation=INVOCATION, at=NOW - 60, boot=BOOT, **changes):
    return {"_PID": "1", "UNIT": unit, "INVOCATION_ID": invocation,
            "_BOOT_ID": boot, "MESSAGE_ID": message_id,
            "__REALTIME_TIMESTAMP": str(at * 1_000_000), **changes}


def application(message, *, unit=BACKUP, invocation=INVOCATION, at=NOW - 61, boot=BOOT):
    return {"_PID": "200", "_SYSTEMD_UNIT": unit, "_SYSTEMD_INVOCATION_ID": invocation,
            "_BOOT_ID": boot, "MESSAGE": message,
            "__REALTIME_TIMESTAMP": str(at * 1_000_000)}


def complete(*, unit=BACKUP, invocation=INVOCATION, at=NOW - 60, boot=BOOT):
    return [event(operations._UNIT_SUCCESS, unit=unit, invocation=invocation, at=at, boot=boot),
            event(operations._UNIT_STARTED, unit=unit, invocation=invocation, at=at, boot=boot,
                  JOB_TYPE="start", JOB_RESULT="done")]


class ExecutionEvidenceTests(unittest.TestCase):
    def evidence(self, rows, state=None, timer=None):
        output = "\n".join(json.dumps(row) for row in rows)
        with (
            mock.patch.object(operations.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output, "")),
            mock.patch.object(operations, "_now", return_value=NOW),
            mock.patch.object(operations, "_boot_id", return_value=BOOT),
            mock.patch.object(operations.cli, "load_versions", return_value=SimpleNamespace(version="0.1.0-rc.21")),
        ):
            return operations.job_execution_evidence(state or properties(), timer=timer)

    def test_unloaded_oneshot_properties_do_not_erase_completed_journal_invocation(self):
        rows = [event(operations._UNIT_STARTING, at=NOW - 80), *complete()]
        value = self.evidence(rows, timer={"last_trigger": None})
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["source"], "journal")
        self.assertEqual(value["invocation_id"], INVOCATION)
        self.assertEqual(value["freshness"], "current")
        self.assertEqual(value["boot_scope"], "current_boot")
        self.assertEqual(value["dispatch"], "not_established")
        self.assertEqual(value["source_relevance"], "not_established")
        self.assertEqual(value["policy_relevance"], "not_established")

    def test_previous_boot_success_is_retained_and_labelled_historical(self):
        value = self.evidence(complete(boot=PREVIOUS_BOOT))
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["boot_scope"], "previous_boot")
        self.assertEqual(value["freshness"], "current")

    def test_new_failed_invocation_beats_old_success_even_after_reset_failed(self):
        rows = [*complete(at=NOW - 120),
                event(operations._UNIT_STARTING, invocation=NEW_INVOCATION, at=NOW - 40),
                event(operations._UNIT_FAILED, invocation=NEW_INVOCATION, at=NOW - 30)]
        value = self.evidence(rows)
        self.assertEqual(value["state"], "failed")
        self.assertEqual(value["invocation_id"], NEW_INVOCATION)

    def test_failure_without_invocation_never_inherits_old_success_identity(self):
        value = self.evidence([*complete(at=NOW - 120),
                               event(operations._UNIT_FAILED, invocation=None, at=NOW - 30)])
        self.assertEqual(value["state"], "failed")
        self.assertIsNone(value["invocation_id"])

    def test_new_interrupted_cycle_cannot_reuse_previous_boot_success(self):
        value = self.evidence([*complete(boot=PREVIOUS_BOOT),
                               event(operations._UNIT_STARTING, invocation=NEW_INVOCATION, at=NOW - 20)])
        self.assertEqual(value["state"], "incomplete")
        self.assertEqual(value["boot_scope"], "current_boot")

    def test_old_boot_clock_cannot_put_history_ahead_of_current_boot_failure(self):
        rows = [event(operations._UNIT_FAILED, invocation=NEW_INVOCATION),
                *complete(boot=PREVIOUS_BOOT, at=NOW + 3600)]
        value = self.evidence(rows)
        self.assertEqual(value["state"], "failed")
        self.assertEqual(value["boot_scope"], "current_boot")

    def test_new_property_invocation_without_journal_or_exit_cannot_reuse_old_success(self):
        value = self.evidence(complete(), properties(invocation_id=NEW_INVOCATION))
        self.assertEqual(value["state"], "not_recorded")
        self.assertEqual(value["invocation_id"], NEW_INVOCATION)

    def test_current_failed_unit_and_running_unit_override_historical_success(self):
        failed = self.evidence(complete(), properties(active_state="failed", result="timeout"))
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(failed["source"], "systemd_properties")
        active = self.evidence(complete(), properties(active_state="activating"))
        self.assertEqual(active["state"], "running_or_active")

    def test_start_job_success_without_completed_runtime_cycle_is_not_completion(self):
        # systemd can finish a start job successfully when a Condition= skipped it.
        value = self.evidence([event(operations._UNIT_STARTED, JOB_TYPE="start", JOB_RESULT="done")])
        self.assertEqual(value["state"], "incomplete")

    def test_clean_deactivation_without_finished_start_job_is_not_completion(self):
        # A manually stopped, still-starting oneshot must not look completed.
        value = self.evidence([event(operations._UNIT_STARTING), event(operations._UNIT_SUCCESS)])
        self.assertEqual(value["state"], "incomplete")

    def test_dns_exit_zero_and_systemd_success_need_current_application_evidence(self):
        with self.subTest("missing stdout"):
            self.assertEqual(self.evidence(complete(unit=DNS), properties(DNS))["state"], "not_recorded")
        for text in ("SKIP: DNS synchronization deferred because another vwctl mutation owns the lock",
                     "WARN: transient DNS synchronization failure 1/3; OnFailure notification deferred"):
            with self.subTest(text=text):
                value = self.evidence([application(text, unit=DNS), *complete(unit=DNS)], properties(DNS))
                self.assertEqual(value["state"], "deferred")
        for text in ("PASS: DNS already current: vault.example -> 203.0.113.1 (proxied=true)",
                     "PASS: DNS updated and verified: vault.example -> 203.0.113.1 (proxied=true)"):
            with self.subTest(text=text):
                value = self.evidence([application(text, unit=DNS), *complete(unit=DNS)], properties(DNS))
                self.assertEqual(value["state"], "success_recorded")

    def test_dns_old_pass_does_not_qualify_new_invocation(self):
        value = self.evidence([
            application("PASS: DNS already current: example", unit=DNS), *complete(unit=DNS),
            event(operations._UNIT_STARTING, unit=DNS, invocation=NEW_INVOCATION, at=NOW - 20),
            *complete(unit=DNS, invocation=NEW_INVOCATION, at=NOW - 10),
        ], properties(DNS))
        self.assertEqual(value["state"], "not_recorded")
        self.assertEqual(value["invocation_id"], NEW_INVOCATION)

    def test_dns_properties_alone_cannot_distinguish_deferral(self):
        state = properties(DNS, last_exited="2027-01-15T07:59:00+00:00", invocation_id=INVOCATION)
        self.assertEqual(self.evidence([], state)["state"], "not_recorded")

    def test_scheduler_marker_needs_independent_manager_completion(self):
        marker = "VWOCI_JOB " + json.dumps({"schema_version": 1, "job": "backup", "outcome": "completed",
                                           "release": "0.1.0-rc.21", "trigger_unit": "vaultwarden-oci-backup.timer"})
        self.assertEqual(self.evidence([application(marker)])["state"], "incomplete")
        value = self.evidence([application(marker), *complete()])
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["dispatch"], "timer_reported")
        self.assertEqual(value["source_relevance"], "current_release")
        self.assertEqual(value["policy_relevance"], "not_established")

    def test_scheduled_command_name_and_timer_timestamp_cannot_prove_dispatch(self):
        marker = "VWOCI_JOB " + json.dumps({"schema_version": 1, "job": "backup", "outcome": "completed"})
        value = self.evidence([application(marker), *complete()], timer={"last_trigger": "Fri 2027-01-15 07:59:00 UTC"})
        self.assertEqual(value["dispatch"], "not_established")

    def test_blocked_and_interrupted_markers_do_not_become_green_on_exit_zero(self):
        for outcome, state in (("blocked", "blocked"), ("interrupted", "incomplete"), ("failed", "failed")):
            with self.subTest(outcome=outcome):
                marker = "VWOCI_JOB " + json.dumps({"schema_version": 1, "job": "backup", "outcome": outcome})
                self.assertEqual(self.evidence([application(marker), *complete()])["state"], state)

    def test_late_stdout_cannot_overwrite_independent_manager_failure(self):
        marker = "VWOCI_JOB " + json.dumps({"schema_version": 1, "job": "backup", "outcome": "completed"})
        rows = [event(operations._UNIT_FAILED), application(marker, at=NOW - 59), *complete(at=NOW - 58)]
        self.assertEqual(self.evidence(rows)["state"], "failed")

    def test_spoofed_pid_and_other_service_messages_cannot_prove_completion(self):
        rows = [event(operations._UNIT_SUCCESS, _PID="200"),
                event(operations._UNIT_STARTED, _PID="200", JOB_TYPE="start", JOB_RESULT="done"),
                application('VWOCI_JOB {"schema_version":1,"job":"backup","outcome":"completed"}', unit=DNS)]
        value = self.evidence(rows)
        self.assertEqual(value["state"], "not_recorded")

    def test_manager_own_invocation_field_is_never_mistaken_for_service_invocation(self):
        rows = complete()
        for row in rows:
            row["_SYSTEMD_INVOCATION_ID"] = NEW_INVOCATION
        self.assertEqual(self.evidence(rows)["invocation_id"], INVOCATION)
        for row in rows:
            del row["INVOCATION_ID"]
        self.assertEqual(self.evidence(rows)["state"], "not_recorded")

    def test_stale_history_is_visible_but_does_not_satisfy_execution_readiness(self):
        value = self.evidence(complete(at=NOW - 37 * 60 * 60))
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["freshness"], "stale")
        jobs = {name: {"state": "success_recorded", "freshness": "current"} for name in operations._REQUIRED_JOBS}
        jobs[BACKUP] = value
        summary = operations._automation_evidence({"automation": {}}, jobs)
        self.assertEqual(summary["execution"], "not_established")
        self.assertIn(BACKUP, summary["stale_jobs"])

    def test_missing_or_null_freshness_cannot_satisfy_readiness(self):
        for extra in ({}, {"freshness": None}, {"freshness": "unknown"}):
            with self.subTest(extra=extra):
                jobs = {name: {"state": "success_recorded", **extra} for name in operations._REQUIRED_JOBS}
                self.assertEqual(operations._automation_evidence({"automation": {}}, jobs)["execution"], "not_established")

    def test_future_or_unparseable_times_cannot_be_fresh(self):
        value = self.evidence(complete(at=NOW + 1))
        self.assertEqual(value["freshness"], "unknown")
        rows = complete()
        rows[-1]["__REALTIME_TIMESTAMP"] = "not-a-timestamp"
        self.assertEqual(self.evidence(rows)["freshness"], "unknown")

    def test_multivalued_journal_fields_and_invalid_markers_fail_closed(self):
        rows = [event([operations._UNIT_SUCCESS]),
                application('VWOCI_JOB {"schema_version":1,"job":"backup","outcome":{}}')]
        value = self.evidence(rows)
        self.assertNotEqual(value["state"], "success_recorded")
        self.assertEqual(self.evidence(complete(invocation="0" * 32))["state"], "not_recorded")

    def test_newer_current_property_execution_supersedes_older_journal_failure(self):
        state = properties(invocation_id=NEW_INVOCATION, last_exited="Fri 2027-01-15 07:59:30 UTC")
        value = self.evidence([event(operations._UNIT_FAILED, at=NOW - 60)], state)
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["source"], "systemd_properties")
        self.assertEqual(value["invocation_id"], NEW_INVOCATION)
        self.assertEqual(value["freshness"], "current")

    def test_source_change_is_reported_without_rewriting_historical_success(self):
        marker = "VWOCI_JOB " + json.dumps({"schema_version": 1, "job": "backup", "outcome": "completed", "release": "0.1.0-rc.20"})
        value = self.evidence([application(marker), *complete()])
        self.assertEqual(value["state"], "success_recorded")
        self.assertEqual(value["source_relevance"], "different_release")

    def test_optional_boot_history_uses_the_same_precedence(self):
        unit = operations._BOOT_UNIT
        value = self.evidence([*complete(unit=unit, boot=PREVIOUS_BOOT),
                               event(operations._UNIT_FAILURE, unit=unit, invocation=NEW_INVOCATION, at=NOW - 20)],
                              properties(unit, enabled="enabled"))
        self.assertEqual(value["state"], "failed")
        self.assertEqual(value["boot_scope"], "current_boot")

    def test_unavailable_invalid_and_oversized_journal_never_supply_success(self):
        for response in (subprocess.CompletedProcess([], 1, "", "permission denied"),
                         subprocess.CompletedProcess([], 0, "{", ""),
                         subprocess.CompletedProcess([], 0, "x" * (operations._JOURNAL_BYTES + 1), "")):
            with self.subTest(response=response.returncode), mock.patch.object(operations.subprocess, "run", return_value=response):
                value = operations.job_execution_evidence(properties())
            self.assertEqual(value["state"], "not_recorded")
            self.assertIn(value["journal"], {"unavailable", "invalid"})
        with mock.patch.object(operations.subprocess, "run", side_effect=subprocess.TimeoutExpired("journalctl", 3)):
            self.assertEqual(operations.job_execution_evidence(properties())["journal"], "unavailable")

    def test_journal_reader_is_bounded_and_no_raw_message_is_returned(self):
        secret = "credential-that-must-not-appear"
        output = "\n".join(json.dumps(row) for row in [application(secret), *complete()])
        with mock.patch.object(operations.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output, "")) as run:
            value = operations.job_execution_evidence(properties())
        call = run.call_args
        self.assertGreater(call.kwargs["timeout"], 0)
        self.assertLessEqual(call.kwargs["timeout"], 3)
        self.assertIn("--since=-7 days", call.args[0])
        self.assertTrue(any(arg.startswith("--lines=") for arg in call.args[0]))
        self.assertNotIn(secret, json.dumps(value))

    def test_bounded_systemd_property_read_reports_unknown_on_timeout(self):
        with mock.patch.object(operations.subprocess, "run", side_effect=subprocess.TimeoutExpired("systemctl", .2)) as run:
            value = operations._systemd_properties(BACKUP, timeout_seconds=.2)
        self.assertEqual(run.call_args.kwargs["timeout"], .2)
        self.assertEqual(value["load_state"], "unknown")
        self.assertEqual(value["active_state"], "unknown")
        self.assertEqual(value["result"], "unknown")

    def test_bounded_systemd_property_read_preserves_parsing(self):
        response = subprocess.CompletedProcess([], 0,
            f"LoadState=loaded\nActiveState=inactive\nResult=success\nInvocationID={INVOCATION}\n", "")
        with mock.patch.object(operations.subprocess, "run", return_value=response):
            value = operations._systemd_properties(BACKUP, timeout_seconds=3)
        self.assertEqual(value["load_state"], "loaded")
        self.assertEqual(value["active_state"], "inactive")
        self.assertEqual(value["invocation_id"], INVOCATION)

    def test_expired_systemd_read_budget_never_starts_a_process(self):
        with mock.patch.object(operations.subprocess, "run") as run:
            self.assertEqual(operations._systemd_properties(BACKUP, timeout_seconds=0)["load_state"], "unknown")
        run.assert_not_called()


class AutomationCommandTests(unittest.TestCase):
    @staticmethod
    def snapshot(enabled="enabled"):
        timers = []
        for timer in operations.TIMER_UNITS:
            timers.append({"unit": timer, "load_state": "loaded", "active_state": "active",
                           "enabled": "disabled", "health": "PASS", "next": "tomorrow",
                           "trigger_unit": timer.removesuffix(".timer") + ".service",
                           "trigger_load_state": "loaded", "trigger_active_state": "inactive",
                           "trigger_result": "success", "trigger_last_exited": None,
                           "auxiliary_units": [properties(DNS)] if timer.endswith("health.timer") else []})
        return {"overall": "PASS", "target": {"active_state": "active", "enabled": enabled},
                "healthy": 4, "expected": 4, "timers": timers}

    def command(self, *, machine=False, journals=None, enabled="enabled"):
        def history(unit):
            if journals is not None and unit in journals:
                return journals[unit], "available"
            if unit == operations._BOOT_UNIT:
                return [], "empty"
            rows = complete(unit=unit)
            if unit == DNS:
                rows.insert(0, application("PASS: DNS already current: example", unit=DNS))
            return rows, "available"
        with (
            mock.patch.object(operations, "automation_snapshot", return_value=self.snapshot(enabled)),
            mock.patch.object(operations, "_systemd_properties", return_value=properties(operations._BOOT_UNIT, enabled="disabled")),
            mock.patch.object(operations, "_journal_history", side_effect=history),
            mock.patch.object(operations, "_boot_id", return_value=BOOT),
            mock.patch.object(operations, "_now", return_value=NOW),
            mock.patch.object(operations.cli, "load_versions", return_value=SimpleNamespace(version="0.1.0-rc.21")),
            redirect_stdout(io.StringIO()) as output,
        ):
            result = operations.automation_command(machine=machine)
        return result, output.getvalue()

    def test_human_report_displays_reconciled_history_and_scope(self):
        code, output = self.command(journals={BACKUP: complete(boot=PREVIOUS_BOOT)})
        self.assertEqual(code, 0)
        for value in (BACKUP, "success_recorded", "freshness=current", "source=journal",
                      "boot=previous_boot", "dispatch=not_established", "source relevance=not_established",
                      "does not establish current runtime protection or provider state", "enabled=disabled"):
            self.assertIn(value, output)
        self.assertNotIn("\x1b", output)

    def test_json_report_includes_target_timers_jobs_execution_and_optional_boot(self):
        code, output = self.command(machine=True)
        report = json.loads(output)
        self.assertEqual(code, 0)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["overall"], "PASS")
        self.assertEqual(len(report["timers"]), 4)
        self.assertEqual(set(report["jobs"]), set(operations._REQUIRED_JOBS))
        self.assertEqual(report["execution"]["execution"], "success_recorded")
        self.assertEqual(report["boot"]["enabled"], "disabled")
        self.assertEqual(report["jobs"][BACKUP]["invocation_id"], INVOCATION)
        self.assertEqual(report["current_runtime_protection"], "not_established")
        self.assertEqual(report["current_provider_state"], "not_established")

    def test_status_is_read_only_and_does_not_test_provider_or_start_jobs(self):
        with (
            mock.patch.object(operations.cli, "mutation_lock") as lock,
            mock.patch.object(operations.cli, "run_command") as command,
            mock.patch.object(operations.notification, "deliver") as deliver,
            mock.patch.object(operations.recovery, "create_recovery") as backup,
            mock.patch.object(operations.runtime, "status") as runtime,
            mock.patch.object(operations.edge, "worker_invocation_snapshot") as worker,
        ):
            self.assertEqual(self.command()[0], 0)
        for action in (lock, command, deliver, backup, runtime, worker):
            action.assert_not_called()

    def test_missing_stale_deferred_failed_and_runtime_only_automation_do_not_pass(self):
        cases = [({BACKUP: []}, "enabled", "HOLD"),
                 ({BACKUP: complete(at=NOW - 37 * 60 * 60)}, "enabled", "HOLD"),
                 ({DNS: [application("SKIP: DNS synchronization deferred", unit=DNS), *complete(unit=DNS)]}, "enabled", "HOLD"),
                 ({BACKUP: [event(operations._UNIT_FAILED)]}, "enabled", "FAIL"),
                 (None, "enabled-runtime", "FAIL")]
        for journals, enabled, expected in cases:
            with self.subTest(expected=expected, enabled=enabled):
                code, output = self.command(machine=True, journals=journals, enabled=enabled)
                self.assertEqual(code, 1)
                self.assertEqual(json.loads(output)["overall"], expected)

    def test_legacy_timers_command_keeps_its_schema_and_activation_only_exit(self):
        snapshot = self.snapshot()
        with (mock.patch.object(operations, "automation_snapshot", return_value=snapshot),
              mock.patch.object(operations, "_journal_history") as journal,
              redirect_stdout(io.StringIO()) as output):
            code = operations.timers_command(machine=True)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue()), {"schema_version": 1, **snapshot})
        journal.assert_not_called()


if __name__ == "__main__":
    unittest.main()
