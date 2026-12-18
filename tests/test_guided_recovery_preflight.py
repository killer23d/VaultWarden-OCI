"""Safety of the read-only recovery baseline; no live-host claim."""
from __future__ import annotations

import copy
import importlib.util
import io
import json
import tempfile
import types
import unittest
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("recovery_preflight", ROOT / "tests/host-acceptance/guided-recovery-preflight.py")
assert spec and spec.loader
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def status():
    return {
        "schema_version": 1,
        "doctor": {"schema_version": 1, "overall": "WARN", "checks": [
            {"id": "storage.dedicated", "status": "PASS", "message": "withheld"},
            {"id": "recovery.offsite", "status": "WARN", "message": "private destination withheld"},
        ]},
        "runtime": {"overall": "running", "services": [
            {"service": name, "state": "running", "health": "healthy"}
            for name in ("vaultwarden", "caddy")
        ]},
        "automation": {"overall": "PASS", "healthy": 4, "expected": 4,
                       "target": {"enabled": "enabled", "active_state": "active", "health": "PASS"}},
        "timers": [{"unit": name, "active_state": "active", "health": "PASS"}
                   for name in sorted(preflight.TIMERS)],
    }


class RecoveryPreflightTests(unittest.TestCase):
    def test_inventory_comparison_distinguishes_scope_from_shared_preservation(self):
        before = {f"unit-{index}": ("private snapshot value", index) for index in range(6)}
        after = {f"unit-{index}": ("private snapshot value", index) for index in range(13)}
        result = preflight.compare_inventory(before, after)
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual((result["before_entries"], result["after_entries"], result["shared_entries"]), (6, 13, 6))
        self.assertTrue(result["shared_unchanged"])
        self.assertEqual(result["scope_change"], "expanded")
        self.assertEqual(len(result["added_paths"]), 7)
        self.assertEqual((result["missing_paths"], result["changed_paths"]), ([], []))
        self.assertFalse(result["full_match"])
        self.assertNotIn("private snapshot value", json.dumps(result))

    def test_inventory_changes_missing_and_new_entries_never_report_full_match(self):
        before = {"unchanged": (1,), "changed": (2,), "missing": (3,)}
        after = {"unchanged": (1,), "changed": (4,), "added": (5,)}
        result = preflight.compare_inventory(before, after)
        self.assertEqual(result["scope_change"], "mixed")
        self.assertFalse(result["shared_unchanged"])
        self.assertEqual(result["changed_paths"], ["changed"])
        self.assertEqual(result["missing_paths"], ["missing"])
        self.assertEqual(result["added_paths"], ["added"])
        self.assertFalse(result["full_match"])
        reduced = preflight.compare_inventory(before, {"unchanged": (1,)})
        self.assertEqual(reduced["scope_change"], "reduced")
        self.assertTrue(reduced["shared_unchanged"])
        self.assertFalse(reduced["full_match"])
        identical = preflight.compare_inventory(before, before.copy())
        self.assertEqual(identical["scope_change"], "unchanged")
        self.assertTrue(identical["full_match"])

    def test_observing_saved_policy_is_explicit_and_does_not_approve_it(self):
        config = types.SimpleNamespace(offsite_remote=None, local_retention_days=0, remote_retention_days=0)
        self.assertEqual(preflight.saved_policy(config, observe=False), {
            "mode": "local-only", "local_retention_days": 0, "remote_retention_days": 0,
        })
        config.offsite_remote = "offsite:approved-existing-folder"
        config.local_retention_days = 30
        config.remote_retention_days = 90
        before = vars(config).copy()
        with self.assertRaisesRegex(preflight.Hold, "local-only"):
            preflight.saved_policy(config, observe=False)
        observed = preflight.saved_policy(config, observe=True)
        self.assertEqual(observed["remote"], config.offsite_remote)
        self.assertEqual(observed["assessment"], "observed_not_approved")
        self.assertEqual(observed["remote_access"], "not_tested")
        self.assertEqual((observed["local_retention_days"], observed["remote_retention_days"]), (30, 90))
        self.assertEqual(vars(config), before)

    def test_malformed_policy_is_withheld_even_in_observation_mode(self):
        for remote, local, offsite in (("private\ntext", 0, 0), ([], 0, 0), (None, True, 0), (None, 0, -1)):
            config = types.SimpleNamespace(offsite_remote=remote, local_retention_days=local, remote_retention_days=offsite)
            with self.subTest(remote=remote, local=local, offsite=offsite), self.assertRaises(preflight.Hold):
                preflight.saved_policy(config, observe=True)

    def test_observed_operational_evidence_preserves_limits_and_omits_messages(self):
        job = {"state": "success_recorded", "boot_scope": "previous_boot", "freshness": "stale",
               "source_relevance": "different_release", "dispatch": "not_established",
               "invocation_id": "a" * 32, "message": "private diagnostic must not escape"}
        jobs = {name.removesuffix(".timer") + ".service": job.copy() for name in preflight.TIMERS}
        jobs["vaultwarden-oci-dns.service"] = dict(job, state="deferred")
        payload = {"operational": {"state": "ATTENTION", "reason": "private reason", "jobs": jobs,
                   "crowdsec": {"boot_reconciliation": dict(job, enabled="disabled"),
                                "worker": {"invocation_observed": True,
                                           "fail_open_confirmation": "recorded_for_observed_invocation"}}}}
        observed = preflight.operational_evidence(payload)
        self.assertEqual(observed["state"], "ATTENTION")
        dns = observed["jobs"]["vaultwarden-oci-dns.service"]
        self.assertEqual(dns["state"], "deferred")
        self.assertEqual(dns["boot_scope"], "previous_boot")
        self.assertEqual(dns["source_relevance"], "different_release")
        self.assertEqual(dns["dispatch"], "not_established")
        self.assertEqual(observed["provider_readback"], "not_performed")
        self.assertNotIn("private", json.dumps(observed))
        for change in (lambda p: p["operational"]["jobs"].pop("vaultwarden-oci-dns.service"),
                       lambda p: p["operational"]["crowdsec"]["worker"].update(invocation_observed="yes"),
                       lambda p: p["operational"]["crowdsec"]["boot_reconciliation"].update(invocation_id="unsafe")):
            invalid = copy.deepcopy(payload)
            change(invalid)
            with self.subTest(change=change), self.assertRaises(preflight.Hold):
                preflight.operational_evidence(invalid)

    def test_moving_source_ref_refused_before_host_access(self):
        output = io.StringIO()
        with mock.patch.object(preflight, "console_helper") as helper, redirect_stdout(output):
            code = preflight.main([
                "--expected-host", "disposable", "--expected-sha", "moving-branch",
                "--source", "/tmp/source", "--expected-version", "0.1.0-rc.19",
                "--expected-os", "26.04", "--expected-files", "57", "--expected-units", "13",
                "--storage-uuid", "aaaa-bbbb", "--domain", "example.invalid",
            ])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["verdict"], "HOLD")
        helper.assert_not_called()

    def test_changed_companion_is_not_executed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "companion.py"
            path.write_text("raise AssertionError('unreviewed code executed')\n", encoding="utf-8")
            with self.assertRaisesRegex(preflight.Hold, "checksum"):
                preflight.console_helper(path)
        self.assertTrue(callable(preflight.console_helper().verify_installation))

    def test_valid_status_preserves_warnings_without_disclosing_messages(self):
        result = preflight.summarize_status(status(), 0, ("storage.dedicated",))
        self.assertEqual(result["doctor_overall"], "WARN")
        self.assertEqual(result["doctor_warn_ids"], ["recovery.offsite"])
        self.assertEqual(result["required_checks_missing"], [])
        self.assertNotIn("withheld", json.dumps(result))
        self.assertEqual(result["automation_enabled"], "enabled")

    def test_missing_mandatory_foundation_is_reported(self):
        result = preflight.summarize_status(status(), 0, ("secrets.custody",))
        self.assertEqual(result["required_checks_missing"], ["secrets.custody"])

    def test_real_failure_and_disabled_automation_remain_visible(self):
        payload = status()
        payload["doctor"]["checks"][0]["status"] = "FAIL"
        payload["doctor"]["overall"] = "FAIL"
        payload["automation"]["overall"] = "FAIL"
        payload["automation"]["target"].update(enabled="disabled", active_state="inactive", health="FAIL")
        result = preflight.summarize_status(payload, 1, ("storage.dedicated",))
        self.assertEqual(result["doctor_fail_ids"], ["storage.dedicated"])
        self.assertEqual(result["automation_overall"], "FAIL")
        self.assertEqual(result["automation_enabled"], "disabled")

    def test_malformed_or_inconsistent_status_cannot_pass(self):
        modifications = [
            lambda p: p.update(schema_version=999),
            lambda p: p["doctor"].update(overall="PASS"),
            lambda p: p["doctor"]["checks"].append(copy.deepcopy(p["doctor"]["checks"][0])),
            lambda p: p["doctor"]["checks"][0].update(id="private\ntext"),
            lambda p: p["runtime"]["services"][0].update(health="unhealthy"),
            lambda p: p["timers"].pop(),
            lambda p: p["timers"][0].update(active_state="inactive"),
            lambda p: p["automation"]["target"].update(enabled="disabled"),
            lambda p: p["automation"].update(healthy=3),
        ]
        for change in modifications:
            payload = status()
            change(payload)
            with self.subTest(change=change), self.assertRaises(preflight.Hold):
                preflight.summarize_status(payload, 0, ("storage.dedicated",))
        with self.assertRaisesRegex(preflight.Hold, "exit code"):
            preflight.summarize_status(status(), 1, ("storage.dedicated",))

    def test_missing_or_wrong_object_shapes_are_holds_without_tracebacks(self):
        for key in ("schema_version", "doctor", "runtime", "automation", "timers"):
            payload = status()
            del payload[key]
            with self.subTest(missing=key), self.assertRaises(preflight.Hold):
                preflight.summarize_status(payload, 0, ("storage.dedicated",))
        for key in ("doctor", "runtime", "automation"):
            for malformed in (None, "untrusted", [], 1):
                payload = status()
                payload[key] = malformed
                with self.subTest(key=key, value=malformed), self.assertRaises(preflight.Hold):
                    preflight.summarize_status(payload, 0, ("storage.dedicated",))
        for key in ("unit", "health", "active_state"):
            payload = status()
            payload["timers"][0][key] = {"unexpected": "private"}
            with self.subTest(timer=key), self.assertRaises(preflight.Hold):
                preflight.summarize_status(payload, 0, ("storage.dedicated",))

    def test_artifact_inventory_never_opens_private_contents_and_refuses_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            artifact = root / "recovery.vwrec"
            artifact.write_bytes(b"private contents must not be opened")
            artifact.chmod(0o600)
            original = Path.lstat
            def root_owned(path):
                info = original(path)
                return types.SimpleNamespace(st_mode=info.st_mode, st_uid=0, st_gid=0, st_size=info.st_size)
            # Keep the real file types/modes and mock only UID/GID, so the
            # same filesystem fixture runs in ordinary unprivileged CI.
            with mock.patch.object(Path, "lstat", root_owned), mock.patch.object(Path, "read_bytes", side_effect=AssertionError("private bytes were read")):
                result = preflight.metadata_inventory(root, "*.vwrec")
            self.assertEqual(result, {"count": 1, "bytes": artifact.stat().st_size})
            (root / "linked.vwrec").symlink_to(artifact)
            with mock.patch.object(Path, "lstat", root_owned), self.assertRaises(preflight.Hold):
                preflight.metadata_inventory(root, "*.vwrec")

    def test_unprotected_artifact_is_refused(self):
        path = mock.Mock()
        path.lstat.return_value = types.SimpleNamespace(st_mode=0o100600, st_uid=1000, st_gid=0, st_size=3)
        with self.assertRaisesRegex(preflight.Hold, "private root-owned"):
            preflight.protected_files([path])
        path.lstat.return_value = types.SimpleNamespace(st_mode=0o100644, st_uid=0, st_gid=0, st_size=3)
        with self.assertRaisesRegex(preflight.Hold, "private root-owned"):
            preflight.protected_files([path])

    def test_all_custody_workspace_types_block_without_opening_or_removing_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            original = Path.lstat
            def root_owned(path):
                info = original(path)
                return types.SimpleNamespace(st_mode=info.st_mode, st_uid=0, st_gid=0, st_size=info.st_size)
            with mock.patch.object(Path, "lstat", root_owned):
                preflight.require_no_plaintext_workspaces(root)
                for prefix in ("offline-identity-", "setup-offline-recovery-", "recovery-kit-"):
                    workspace = root / (prefix + "fixture")
                    workspace.mkdir(mode=0o700)
                    material = workspace / "private.txt"
                    material.write_text("fixture remains untouched", encoding="utf-8")
                    before = material.stat()
                    with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("custody read")), self.assertRaisesRegex(preflight.Hold, "not read or removed"):
                        preflight.require_no_plaintext_workspaces(root)
                    self.assertEqual(material.stat(), before)
                    material.unlink()
                    workspace.rmdir()


class GroupedBaselineTests(unittest.TestCase):
    @contextmanager
    def installed_baseline(self):
        """Isolate host reads while exercising the real baseline orchestration."""
        from vaultwarden_oci import install, operations, runtime, storage

        helper = preflight.console_helper()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selected = root / "release"
            selected.mkdir()
            (selected / "vwctl").write_text("fixture", encoding="utf-8")
            state = root / "state"
            state.mkdir()
            identity = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/fixture", "/fixture")
            config = types.SimpleNamespace(domain="example.invalid", offsite_remote=None,
                                           local_retention_days=0, remote_retention_days=0)
            args = [
                "--expected-host", "disposable", "--expected-sha", "a" * 40,
                "--source", str(ROOT), "--expected-version", install.load_versions(ROOT / "versions.toml").version,
                "--expected-os", "26.04", "--expected-files", "1", "--expected-units", str(len(install.SYSTEMD_UNITS)),
                "--storage-uuid", identity.uuid, "--domain", config.domain,
            ]
            with (
                mock.patch.object(preflight, "console_helper", return_value=helper),
                mock.patch.object(preflight.sys, "path", list(preflight.sys.path)),
                mock.patch.object(helper, "native_host", return_value=types.SimpleNamespace(pw_name="fixture")),
                mock.patch.object(helper, "verified_source"),
                mock.patch.object(helper, "verify_installation", return_value=(selected, "exact_source_manifest", [selected])),
                mock.patch.object(helper, "snapshot", return_value={"protected": ("private fingerprint",)}),
                mock.patch.object(helper, "read_command", return_value=types.SimpleNamespace(returncode=0, stdout=json.dumps(status()))),
                mock.patch.object(helper, "smoke_cases", return_value=(("exit_only", ["fixed-console"], b"q\n", ("expected marker",)),)),
                mock.patch.object(helper, "terminal", return_value=(0, "expected marker PRIVATE_TERMINAL_OUTPUT")),
                mock.patch.object(install, "STATE_DIR", state),
                mock.patch.object(install, "read_os_release", return_value={"VERSION_ID": "26.04"}),
                mock.patch.object(operations, "_REQUIRED_FOUNDATIONS", ("storage.dedicated",)),
                mock.patch.object(runtime, "load_config", return_value=config),
                mock.patch.object(storage, "verify", return_value=identity),
                mock.patch.object(preflight, "protected_files"),
                mock.patch.object(preflight, "metadata_inventory", return_value={"count": 1, "bytes": 20}),
                mock.patch.object(preflight, "require_no_plaintext_workspaces"),
            ):
                yield args, helper, storage, state

    def run_baseline(self, args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = preflight.main(args)
        return code, json.loads(output.getvalue())

    def test_default_baseline_does_not_open_console_and_revalidates_storage(self):
        with self.installed_baseline() as (args, helper, storage, _state):
            code, receipt = self.run_baseline(args)
            self.assertEqual((code, receipt["verdict"]), (0, "PASS"))
            helper.smoke_cases.assert_not_called()
            helper.terminal.assert_not_called()
            self.assertEqual(receipt["console_smoke"], {"requested": False, "result": "NOT RUN", "checks": []})
            self.assertEqual(storage.verify.call_count, 2)
            self.assertEqual(helper.verified_source.call_count, 2)
            self.assertTrue(receipt["inventory_comparison"]["full_match"])
            self.assertTrue(receipt["immutable_and_custody_unchanged"])

    def test_optional_console_reuses_verified_cases_and_never_returns_terminal_text(self):
        with self.installed_baseline() as (args, helper, storage, _state):
            code, receipt = self.run_baseline([*args, "--console-smoke"])
            self.assertEqual((code, receipt["verdict"]), (0, "PASS"))
            helper.smoke_cases.assert_called_once()
            helper.terminal.assert_called_once_with(["fixed-console"], b"q\n")
            self.assertEqual(receipt["console_smoke"], {
                "requested": True, "result": "PASS",
                "checks": [{"name": "exit_only", "result": "PASS", "exit_code": 0}],
            })
            self.assertNotIn("PRIVATE_TERMINAL_OUTPUT", json.dumps(receipt))
            self.assertNotIn("private fingerprint", json.dumps(receipt))
            self.assertEqual(storage.verify.call_count, 2)

    def test_failed_console_stays_hold_and_still_checks_protected_state(self):
        with self.installed_baseline() as (args, helper, storage, _state):
            helper.terminal.return_value = (1, "PRIVATE_FAILURE_DETAIL")
            code, receipt = self.run_baseline([*args, "--console-smoke"])
            self.assertEqual((code, receipt["verdict"], receipt["console_smoke"]["result"]), (2, "HOLD", "HOLD"))
            self.assertEqual(receipt["console_smoke"]["checks"], [])
            self.assertTrue(receipt["immutable_and_custody_unchanged"])
            self.assertEqual(helper.snapshot.call_count, 2)
            self.assertEqual(storage.verify.call_count, 2)
            self.assertEqual(helper.verified_source.call_count, 2)
            self.assertNotIn("PRIVATE_FAILURE_DETAIL", json.dumps(receipt))

    def test_changed_or_expanded_protected_scope_blocks_successful_console(self):
        for after in ({"protected": ("changed",)}, {"protected": ("private fingerprint",), "new": (1,)}, {}):
            with self.subTest(after=after), self.installed_baseline() as (args, helper, _storage, _state):
                helper.snapshot.side_effect = [{"protected": ("private fingerprint",)}, after]
                code, receipt = self.run_baseline([*args, "--console-smoke"])
                self.assertEqual((code, receipt["verdict"]), (2, "HOLD"))
                self.assertFalse(receipt["immutable_and_custody_unchanged"])
                self.assertFalse(receipt["inventory_comparison"]["full_match"])
                self.assertEqual(receipt["console_smoke"]["result"], "PASS")

    def test_storage_or_guard_drift_after_console_prevents_pass(self):
        for drift in ("storage", "guard"):
            with self.subTest(drift=drift), self.installed_baseline() as (args, helper, storage, state):
                original = storage.verify.return_value
                def recheck(*, runner):
                    if helper.terminal.called:
                        if drift == "guard":
                            (state / "update-recovery-required.json").write_text("{}", encoding="utf-8")
                        else:
                            return storage.StorageIdentity("cccc-dddd", "ext4", "/dev/other", "/fixture")
                    return original
                storage.verify.side_effect = recheck
                code, receipt = self.run_baseline([*args, "--console-smoke"])
                self.assertEqual((code, receipt["verdict"]), (2, "HOLD"))
                if drift == "storage":
                    self.assertEqual(receipt["dedicated_storage"], "HOLD")
                else:
                    self.assertEqual(receipt["recovery_guard"], "present")


if __name__ == "__main__":
    unittest.main()
