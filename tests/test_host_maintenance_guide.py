"""Host consent, post-consent drift and truthful reboot evidence boundaries."""
from __future__ import annotations

from hybrid_recipients import NEW_OPERATIONAL as FIXTURE_NEW_OPERATIONAL

import contextlib
import copy
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from fixture_recovery_state import journal_probe
from vaultwarden_oci import (
    cli, host_maintenance_guide as guide, install, operations, recovery,
    update_appliance as owner,
)
from vaultwarden_oci.update_versions import UpdateError


def observation():
    return {
        "runtime": {"overall": "running"}, "doctor": {"overall": "PASS"},
        "storage": {"state": "ok"}, "reboot_required": True,
        "operational": {
            "update_guard": {"state": "absent"},
            "automation": {"activation": "PASS", "boot_persistence": "persistent"},
            "backup": {"local": {"state": "current"}},
            "crowdsec": {
                "worker": {"invocation_observed": True, "fail_open_confirmation": "recorded_for_observed_invocation"},
                "boot_reconciliation": {"enabled": "enabled", "state": "success_recorded",
                                        "boot_scope": "current_boot", "freshness": "current"},
            },
            "jobs": {name: {"state": "success_recorded", "boot_scope": "current_boot",
                            "freshness": "current", "source_relevance": "not_established",
                            "dispatch": "not_established"}
                     for name in operations._REQUIRED_JOBS},
        },
    }


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.payload = observation()
        required = set(operations._REQUIRED_FOUNDATIONS) | {
            "diagnostics.overall", "runtime.running", "update.guard", "automation.required",
            "automation.persistence", "automation.execution", "recovery.local_receipt", "https.loopback",
        }
        self.ready = {"schema_version": 1, "overall": "PASS", "scope": "local_machine_foundations_only",
                      "required": [{"id": name, "status": "PASS", "message": "verified"} for name in sorted(required)],
                      "operational": self.payload["operational"]}
        self.selected = mock.Mock()
        self.run = mock.Mock()
        self.output = io.StringIO()
        patches = (
            mock.patch.object(guide, "_interactive"),
            mock.patch.object(operations, "status_payload", side_effect=lambda: copy.deepcopy(self.payload)),
            mock.patch.object(operations, "readiness_payload", side_effect=lambda: copy.deepcopy(self.ready)),
            mock.patch.object(operations, "_boot_id", return_value="b" * 32),
            mock.patch.object(guide, "_worker_invocation", return_value="c" * 32),
            mock.patch.object(owner, "host_upgrade_identity", return_value=("/release", "binding")),
        )
        for patch in patches:
            patch.start(); self.addCleanup(patch.stop)
        self.check = mock.patch.object(owner, "host_upgrade_check", return_value=(2, True, "Inst one\nInst two\n")).start()
        self.apply = mock.patch.object(owner, "host_upgrade_apply", return_value=(
            recovery.VerifiedRecovery(Path("/backup.vwrec"), "a" * 64, 10, "2026-12-09T00:00:00Z"), True,
        )).start()
        self.addCleanup(mock.patch.stopall)

    def invoke(self, answers, *, reboot=False):
        with mock.patch("builtins.input", side_effect=answers), contextlib.redirect_stdout(self.output):
            return (guide.reboot_main if reboot else guide.main)(run=self.run, ensure_selected=self.selected)

    def test_local_overview_never_dispatches_package_or_reboot_actions(self):
        self.assertEqual(self.invoke([""]), 0)
        self.check.assert_not_called(); self.apply.assert_not_called(); self.run.assert_not_called()
        self.assertIn("not a fresh provider readback", self.output.getvalue())

    def test_index_refresh_requires_its_own_explicit_consent(self):
        self.assertEqual(self.invoke(["1", ""]), 2)
        self.check.assert_not_called(); self.apply.assert_not_called()
        self.assertIn("CANCELLED", self.output.getvalue())

    def test_index_consent_does_not_authorize_package_upgrade(self):
        self.assertEqual(self.invoke(["1", "REFRESH", ""]), 0)
        self.check.assert_called_once_with(expected_identity=("/release", "binding"))
        self.apply.assert_not_called()
        self.assertIn("no package upgrade requested", self.output.getvalue())

    def test_apply_uses_reviewed_identity_and_reports_post_package_health_failure(self):
        self.ready["overall"] = "FAIL"
        next(row for row in self.ready["required"] if row["id"] == "runtime.running")["status"] = "FAIL"
        self.assertEqual(self.invoke(["1", "REFRESH", "HOST-UPGRADE"]), 1)
        self.apply.assert_called_once_with(expected_identity=("/release", "binding"))
        self.assertIn("owner completed", self.output.getvalue())
        self.assertIn("Local machine verification: FAIL", self.output.getvalue())
        self.run.assert_not_called()

    def test_interrupted_package_owner_never_claims_completion(self):
        self.apply.side_effect = KeyboardInterrupt
        self.assertEqual(self.invoke(["1", "REFRESH", "HOST-UPGRADE"]), 2)
        self.assertNotIn("owner completed", self.output.getvalue())
        self.assertIn("package changes may exist", self.output.getvalue())

    def test_same_or_missing_boot_identity_cannot_prove_reboot(self):
        for previous in ("", "b" * 32, "0" * 32, "not-a-boot"):
            with self.subTest(previous=previous):
                self.assertEqual(self.invoke(["2", previous], reboot=True), 2)
        self.run.assert_not_called(); self.apply.assert_not_called(); self.check.assert_not_called()

    def test_previous_boot_job_history_is_not_postboot_completion(self):
        row = self.ready["operational"]["jobs"]["vaultwarden-oci-backup.service"]
        row["boot_scope"] = "previous_boot"
        self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 2)
        self.assertIn("previous_boot", self.output.getvalue())
        self.assertIn("do not run duplicate backups", self.output.getvalue())
        self.run.assert_not_called()

    def test_current_boot_success_keeps_source_and_dispatch_limits_visible(self):
        self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 0)
        self.assertIn("source=not_established", self.output.getvalue())
        self.assertIn("dispatch=not_established", self.output.getvalue())
        self.assertIn("operator-supplied prior", self.output.getvalue())
        self.assertIn("not a fresh provider readback", self.output.getvalue())
        self.run.assert_not_called()

    def test_preboot_does_not_enable_optional_reconciliation(self):
        self.ready["operational"]["crowdsec"]["boot_reconciliation"]["enabled"] = "disabled"
        self.assertEqual(self.invoke(["1"], reboot=True), 2)
        self.assertIn("arrange supported manual re-arm", self.output.getvalue())
        self.run.assert_not_called()

    def test_enabled_boot_unit_needs_current_boot_completion(self):
        self.ready["operational"]["crowdsec"]["boot_reconciliation"]["boot_scope"] = "previous_boot"
        self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 2)
        self.assertIn("no current-boot completion proof", self.output.getvalue())

    def test_malformed_reboot_boolean_never_yields_readiness_success(self):
        for value in ("false", 0, None):
            with self.subTest(value=value):
                self.payload["reboot_required"] = value
                self.assertEqual(self.invoke([], reboot=True), 2)
        self.check.assert_not_called(); self.apply.assert_not_called()

    def test_readiness_aggregate_cannot_hide_missing_or_failed_required_evidence(self):
        for required in ([], [dict(row, status="FAIL") for row in self.ready["required"]]):
            with self.subTest(required=bool(required)):
                self.ready["required"] = required
                self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 2)

    def test_boot_change_during_either_snapshot_never_claims_postboot_verification(self):
        for sequence, answers in ((["b" * 32, "d" * 32], []),
                                  (["b" * 32, "b" * 32, "d" * 32], ["2", "a" * 32])):
            with mock.patch.object(operations, "_boot_id", side_effect=sequence):
                self.assertEqual(self.invoke(answers, reboot=True), 2)
        self.assertNotIn("post-reboot observations complete", self.output.getvalue())

    def test_worker_invocation_drift_or_malformed_observation_blocks_completion(self):
        with mock.patch.object(guide, "_worker_invocation", side_effect=["c" * 32, "d" * 32]):
            self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 2)
        self.ready["operational"]["crowdsec"]["worker"]["invocation_observed"] = "true"
        self.assertEqual(self.invoke(["2", "a" * 32], reboot=True), 2)
        self.assertNotIn("post-reboot observations complete", self.output.getvalue())


class HostMutationBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.config = self.root / "config.toml"; self.config.write_bytes(b"reviewed configuration")
        self.secrets = self.root / "secrets.sops.yaml"; self.secrets.write_bytes(b"encrypted credentials")
        releases = self.root / "releases"
        (releases / "old").mkdir(parents=True); (releases / "new").mkdir()
        self.current = self.root / "current"; self.current.symlink_to("releases/old")
        self.artifact = self.root / "pre.vwrec"; self.artifact.write_bytes(b"verified encrypted recovery")
        self.verified = recovery.VerifiedRecovery(self.artifact, hashlib.sha256(self.artifact.read_bytes()).hexdigest(), self.artifact.stat().st_size, "2026-12-09T00:00:00Z")
        self.commands = []
        patches = (
            mock.patch.object(install, "CURRENT_LINK", self.current),
            mock.patch.object(install, "RELEASES_DIR", releases),
            mock.patch.object(install, "CONFIG_PATH", self.config),
            mock.patch.object(install, "SECRETS_PATH", self.secrets),
            mock.patch.object(owner.os, "geteuid", return_value=0),
            mock.patch.object(owner.storage, "verify"),
            mock.patch.object(owner.update_guard, "load", return_value=None),
            journal_probe(self.root / "restore-transaction.json"),
            mock.patch.object(owner.runtime, "load_config", return_value=SimpleNamespace(offline_recovery_recipient=FIXTURE_NEW_OPERATIONAL)),
            mock.patch.object(owner, "_host_lock", return_value=self.root / "lock"),
        )
        for patch in patches:
            patch.start(); self.addCleanup(patch.stop)
        self.create = mock.patch.object(recovery, "create_recovery", return_value=self.verified).start()
        self.addCleanup(mock.patch.stopall)

    def runner(self, argv, **kwargs):
        self.commands.append(tuple(argv))
        return cli.CommandResult(tuple(argv), "success", 0, "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n" if "-s" in argv else "", "")

    def test_changed_configuration_after_consent_refuses_before_snapshot(self):
        identity = owner.host_upgrade_identity()
        self.config.write_bytes(b"different configuration")
        with self.assertRaisesRegex(UpdateError, "changed since review"):
            owner.host_upgrade_apply(runner=self.runner, expected_identity=identity)
        self.create.assert_not_called(); self.assertEqual(self.commands, [])

    def test_installed_launcher_drift_after_consent_blocks_snapshot_and_packages(self):
        launcher = self.root / "vwctl"; launcher.symlink_to(self.current / "vwctl")
        with (mock.patch.object(install, "VWCTL_LINK", launcher),
              mock.patch.object(owner, "__file__", str(self.root / "releases/old/vaultwarden_oci/update_appliance.py"))):
            identity = owner.host_upgrade_identity()
            launcher.unlink(); launcher.symlink_to(self.root / "unreviewed-vwctl")
            with self.assertRaisesRegex(UpdateError, "launcher is not canonical"):
                owner.host_upgrade_apply(runner=self.runner, expected_identity=identity)
        self.create.assert_not_called(); self.assertEqual(self.commands, [])

    def test_guard_appearing_during_snapshot_blocks_all_apt_work(self):
        def create(*args, **kwargs):
            owner.update_guard.load.return_value = {"recovery_required": True}
            return self.verified
        self.create.side_effect = create
        with self.assertRaisesRegex(UpdateError, "recorded update recovery"):
            owner.host_upgrade_apply(runner=self.runner)
        self.assertEqual(self.commands, [])
        self.assertTrue(self.artifact.is_file())

    def test_selected_release_change_at_lock_boundary_blocks_apt(self):
        @contextlib.contextmanager
        def changed_lock(*args, **kwargs):
            self.current.unlink(); self.current.symlink_to("releases/new")
            yield
        with mock.patch.object(cli, "mutation_lock", changed_lock), self.assertRaisesRegex(UpdateError, "changed since review"):
            owner.host_upgrade_apply(runner=self.runner)
        self.assertEqual(self.commands, [])

    def test_secret_change_during_index_refresh_blocks_upgrade(self):
        def refresh(argv, **kwargs):
            result = self.runner(argv, **kwargs)
            self.secrets.write_bytes(b"new encrypted credentials")
            return result
        with self.assertRaisesRegex(UpdateError, "changed since review"):
            owner.host_upgrade_apply(runner=refresh)
        self.assertEqual(self.commands, [("apt-get", "update")])

    def test_modified_recovery_artifact_blocks_package_changes(self):
        def corrupt(*args, **kwargs):
            self.artifact.write_bytes(b"corrupt")
            return self.verified
        self.create.side_effect = corrupt
        with self.assertRaisesRegex(UpdateError, "recovery artifact changed"):
            owner.host_upgrade_apply(runner=self.runner)
        self.assertEqual(self.commands, [])

    def test_success_creates_one_snapshot_then_only_explicit_apt_commands(self):
        result, _ = owner.host_upgrade_apply(runner=self.runner, expected_identity=owner.host_upgrade_identity())
        self.assertEqual(result, self.verified)
        self.create.assert_called_once()
        self.assertEqual(self.commands, [("apt-get", "update"), ("apt-get", "-s", "--with-new-pkgs", "--no-remove", "upgrade"), ("apt-get", "-y", "--with-new-pkgs", "--no-remove", "upgrade")])

    def test_apply_rejects_failed_malformed_or_removal_preview_before_packages(self):
        for kind, raw in (
            ("nonzero", ""),
            ("success", "unrecognized"),
            ("success", "0 upgraded, 0 newly installed, 1 to remove and 0 not upgraded.\nRemv docker-ce\n"),
        ):
            self.commands.clear()
            def invalid(argv, **kwargs):
                result = self.runner(argv, **kwargs)
                return cli.CommandResult(tuple(argv), kind, 0 if kind == "success" else 1, raw, "") if "-s" in argv else result
            with self.subTest(kind=kind, raw=raw), self.assertRaises(UpdateError):
                owner.host_upgrade_apply(runner=invalid)
            self.assertEqual([cmd[1] for cmd in self.commands], ["update", "-s"])
            self.assertTrue(self.artifact.is_file())

    def test_config_drift_during_fresh_simulation_blocks_apply(self):
        def drift(argv, **kwargs):
            result = self.runner(argv, **kwargs)
            if "-s" in argv:
                self.config.write_bytes(b"changed after simulation")
            return result
        with self.assertRaisesRegex(UpdateError, "changed since review"):
            owner.host_upgrade_apply(runner=drift)
        self.assertEqual([cmd[1] for cmd in self.commands], ["update", "-s"])

    def test_partial_package_failure_preserves_artifact_and_does_not_claim_rollback(self):
        def failed(argv, **kwargs):
            result = self.runner(argv, **kwargs)
            return cli.CommandResult(tuple(argv), "nonzero", 1, "", "dpkg failed") if "-y" in argv else result
        with self.assertRaisesRegex(UpdateError, "package changes may be partial"):
            owner.host_upgrade_apply(runner=failed)
        self.assertTrue(self.artifact.is_file())
        self.assertEqual(self.commands, [("apt-get", "update"), ("apt-get", "-s", "--with-new-pkgs", "--no-remove", "upgrade"), ("apt-get", "-y", "--with-new-pkgs", "--no-remove", "upgrade")])


if __name__ == "__main__":
    unittest.main()
