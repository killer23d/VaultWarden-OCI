"""Consent, exact-plan reuse and offline custody at the human update boundary."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shlex
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import (
    automation, dashboard, install, recovery, recovery_ux, runtime, update,
    sevenzip_secure, storage, update_appliance, update_cli, update_guard, update_status, update_versions,
)


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


@contextlib.contextmanager
def human():
    output, errors = Terminal(), Terminal()
    with mock.patch.object(update_cli.os, "geteuid", return_value=0), \
            mock.patch("sys.stdin", Terminal()), mock.patch("sys.stdout", output), mock.patch("sys.stderr", errors):
        yield output, errors


@contextlib.contextmanager
def installed_source():
    with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
        root = Path(directory)
        releases = root / "releases"
        previous, candidate = releases / "1.0.0", releases / "2.0.0"
        previous.mkdir(parents=True)
        candidate.mkdir()
        current, launcher = root / "current", root / "vwctl"
        current.symlink_to("releases/1.0.0")
        launcher.symlink_to(current / "vwctl")
        for owner, name, value in (
            (install, "INSTALL_ROOT", root), (install, "RELEASES_DIR", releases),
            (install, "CURRENT_LINK", current), (install, "VWCTL_LINK", launcher),
            (update_cli, "RELEASE_ROOT", previous),
        ):
            stack.enter_context(mock.patch.object(owner, name, value))
        yield SimpleNamespace(previous=previous, candidate=candidate, current=current, launcher=launcher)


def prepared_plan() -> update_appliance.PreparedPlan:
    frozen = update_versions.resolve_pinned_file(Path(__file__).resolve().parents[1] / "versions.toml", machine="amd64")
    return update_appliance.PreparedPlan(
        update.UpdatePlan(Path("/tmp/exact-source"), Path("/"), Path("releases/1.0.0"), "1.0.0", frozen.project_version, frozen),
        None, False,
    )


@contextlib.contextmanager
def plan_owners(prepared):
    with contextlib.ExitStack() as stack:
        patches = {
            "source": stack.enter_context(mock.patch.object(update_appliance, "candidate_source", return_value=contextlib.nullcontext((Path("/tmp/exact-source"), None)))),
            "prepare": stack.enter_context(mock.patch.object(update_appliance, "prepare_plan", return_value=prepared)),
            "apply": stack.enter_context(mock.patch.object(update_appliance, "apply_prepared", return_value=Path("/opt/selected"))),
            "identity": stack.enter_context(mock.patch.object(automation, "configuration_identity", return_value="a" * 64)),
        }
        stack.enter_context(mock.patch.object(update_cli, "_require_storage", return_value=True))
        stack.enter_context(mock.patch.object(update_cli, "_guard_error", return_value=False))
        stack.enter_context(mock.patch.object(update_cli, "_current_frozen", return_value=prepared.plan.frozen))
        stack.enter_context(mock.patch.object(update_status, "snapshot", return_value={
            "installed": "1.0.0", "check_state": "stale", "check_age_seconds": 999999,
            "available": True, "candidate": "9.0.0", "availability_reason": "historical candidate",
        }))
        yield patches


class GuidedUpdateTests(unittest.TestCase):
    def test_nonterminal_cannot_discover_or_apply(self):
        with mock.patch("sys.stdin", io.StringIO()), mock.patch("sys.stderr", io.StringIO()), \
                mock.patch.object(update_appliance, "candidate_source") as source, \
                mock.patch.object(update_appliance, "apply_prepared") as apply:
            self.assertEqual(update_cli._update_command(["guide"]), 1)
        source.assert_not_called()
        apply.assert_not_called()

    def test_default_no_performs_no_lookup_and_does_not_promote_stale_history(self):
        with installed_source(), human() as (output, _), plan_owners(prepared_plan()) as owners, \
                mock.patch("builtins.input", return_value=""):
            self.assertEqual(update_cli._update_command(["guide"]), 2)
        owners["source"].assert_not_called()
        owners["apply"].assert_not_called()
        self.assertIn("stale", output.getvalue())
        self.assertNotIn("historical candidate", output.getvalue())

    def test_review_and_consent_apply_the_same_prepared_object_once(self):
        prepared = prepared_plan()
        with installed_source(), human() as (output, _), plan_owners(prepared) as owners, \
                mock.patch("builtins.input", side_effect=["REVIEW", "yes"]), \
                mock.patch.object(update_appliance, "record_check") as record:
            self.assertEqual(update_cli._update_command(["guide"]), 0)
        owners["source"].assert_called_once()
        owners["prepare"].assert_called_once()
        owners["apply"].assert_called_once_with(prepared, expected_configuration="a" * 64)
        record.assert_not_called()
        self.assertIn(prepared.plan.frozen.vaultwarden_image.reference, output.getvalue())

    def test_cancel_after_plan_does_not_create_recovery_or_apply(self):
        with installed_source(), human(), plan_owners(prepared_plan()) as owners, \
                mock.patch("builtins.input", side_effect=["REVIEW", ""]):
            self.assertEqual(update_cli._update_command(["guide"]), 2)
        owners["source"].assert_called_once()
        owners["apply"].assert_not_called()

    def test_configuration_drift_after_consent_refuses_before_apply(self):
        with installed_source(), human() as (_, errors), plan_owners(prepared_plan()) as owners, \
                mock.patch("builtins.input", side_effect=["REVIEW", "yes"]):
            owners["identity"].side_effect = ["a" * 64, "a" * 64, "b" * 64]
            self.assertEqual(update_cli._update_command(["guide"]), 1)
        owners["apply"].assert_not_called()
        self.assertIn("changed since consent", errors.getvalue())

    def test_selection_drift_during_consent_stops_old_guide(self):
        with installed_source() as host, human(), plan_owners(prepared_plan()) as owners:
            def consent(prompt):
                if prompt.startswith("Type REVIEW"):
                    return "REVIEW"
                host.current.unlink()
                host.current.symlink_to("releases/2.0.0")
                return "yes"
            with mock.patch("builtins.input", side_effect=consent):
                self.assertEqual(update_cli._update_command(["guide"]), 1)
        owners["apply"].assert_not_called()

    def test_no_stable_release_is_not_applied_and_history_is_not_replaced(self):
        with installed_source(), human() as (output, _), plan_owners(prepared_plan()) as owners, \
                mock.patch("builtins.input", return_value="REVIEW"), \
                mock.patch.object(update_appliance, "record_check") as record:
            owners["source"].side_effect = update_appliance.NoStableProjectRelease(update_appliance.NO_STABLE_PROJECT_RELEASE_REASON)
            self.assertEqual(update_cli._update_command(["guide"]), 0)
        owners["apply"].assert_not_called()
        record.assert_not_called()
        self.assertIn(update_appliance.NO_STABLE_PROJECT_RELEASE_REASON, output.getvalue())

    def test_launcher_drift_refuses_before_network(self):
        with installed_source() as host, human(), plan_owners(prepared_plan()) as owners, \
                mock.patch("builtins.input") as prompt:
            host.launcher.unlink()
            host.launcher.symlink_to(host.candidate / "vwctl")
            self.assertEqual(update_cli._update_command(["guide"]), 1)
        prompt.assert_not_called()
        owners["source"].assert_not_called()


class GuidedRecoveryTests(unittest.TestCase):
    def test_direct_recovery_normalizes_identity_eof_and_zip_transport_refusal(self):
        for problem, expected in ((EOFError(), 2), (sevenzip_secure.SevenZipError("secure ZIP transport unavailable"), 1)):
            with self.subTest(problem=type(problem).__name__), human() as (_, errors), \
                    mock.patch.object(update_cli, "_require_storage", return_value=True), \
                    mock.patch.object(update_appliance, "guarded_failure", return_value=SimpleNamespace(plan=SimpleNamespace(target_release="2.0.0"))), \
                    mock.patch.object(update_cli, "_guided_source"), \
                    mock.patch.object(update_cli, "_recover_interactively", side_effect=problem):
                self.assertEqual(update_cli._update_command(["recover"]), expected)
            self.assertNotIn("Traceback", errors.getvalue())

    def failure(self, root):
        artifact = root / "pre-update.vwrec"
        artifact.write_bytes(b"encrypted fixture")
        verified = recovery.VerifiedRecovery(artifact, hashlib.sha256(artifact.read_bytes()).hexdigest(), artifact.stat().st_size, "recorded")
        plan = prepared_plan().plan
        return update_appliance.PersistentStateFailure("guarded", plan=plan, verified=verified, services_stopped=True)

    @contextlib.contextmanager
    def custody(self, root):
        key = root / "volatile" / "identity"
        key.parent.mkdir(mode=0o700)
        key.write_text("test-private-identity")
        key.chmod(0o600)
        try:
            yield key
        finally:
            key.unlink()
            key.parent.rmdir()

    def run_recovery(self, root, *, answer="", verification_error=None, rollback_error=None, storage_error=None):
        failure = self.failure(root)
        with human() as (output, errors), \
                mock.patch.object(runtime, "load_config", return_value=SimpleNamespace(offline_recovery_recipient="public-recipient")), \
                mock.patch.object(recovery_ux, "acquire_offline_identity", return_value=self.custody(root)), \
                mock.patch.object(storage, "verify", side_effect=storage_error), \
                mock.patch.object(recovery_ux, "verify_local", return_value=failure.verified, side_effect=verification_error) as verify, \
                mock.patch.object(update_appliance, "coherent_rollback", side_effect=rollback_error) as rollback, \
                mock.patch("builtins.input", return_value=answer) as prompt:
            try:
                result = update_cli._recover_interactively(failure, update_cli.UI(color=False))
            except Exception as exc:
                result = exc
        self.assertFalse((root / "volatile").exists())
        self.assertNotIn("test-private-identity", output.getvalue() + errors.getvalue())
        return result, verify, rollback, prompt

    def test_offline_verification_then_default_no_cleans_key_without_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            result, verify, rollback, _ = self.run_recovery(Path(directory))
        self.assertEqual(result, 2)
        self.assertFalse(verify.call_args.kwargs["record"])
        rollback.assert_not_called()

    def test_wrong_key_refuses_before_final_consent_or_rollback_and_cleans_key(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, rollback, prompt = self.run_recovery(Path(directory), verification_error=recovery.RecoveryError("decryption failed"))
        self.assertIsInstance(result, recovery.RecoveryError)
        rollback.assert_not_called()
        prompt.assert_not_called()

    def test_storage_lost_during_identity_entry_refuses_before_plaintext_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            result, verify, rollback, prompt = self.run_recovery(Path(directory), storage_error=storage.StorageError("dedicated mount unavailable"))
        self.assertIsInstance(result, storage.StorageError)
        verify.assert_not_called()
        rollback.assert_not_called()
        prompt.assert_not_called()

    def test_exact_confirmation_runs_existing_rollback_and_cleans_key_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, rollback, _ = self.run_recovery(Path(directory), answer="ROLLBACK 1.0.0", rollback_error=update_versions.UpdateError("guard drift"))
        self.assertIsInstance(result, update_versions.UpdateError)
        rollback.assert_called_once()

    def test_quarantine_accepts_only_recorded_candidate_without_relaxing_normal_guide(self):
        with installed_source() as host, human():
            host.current.unlink()
            host.current.symlink_to("recovery-required")
            with mock.patch.object(update_cli, "RELEASE_ROOT", host.candidate):
                update_cli._guided_source(candidate="2.0.0")
                with self.assertRaises(update_versions.UpdateError):
                    update_cli._guided_source(candidate="3.0.0")
                with self.assertRaises(update_versions.UpdateError):
                    update_cli._guided_source()
            with self.assertRaises(update_versions.UpdateError):
                update_cli._guided_source(candidate="2.0.0")

    def test_recovery_command_quotes_artifact_and_rejects_malformed_binding(self):
        state = {"schema_version": 1, "recovery_required": True, "candidate_release": "2.0.0",
                 "previous_release": "1.0.0", "recovery_sha256": "a" * 64,
                 "recovery_artifact": "/safe/backup with 'quote';$value.vwrec"}
        command = shlex.split(update_cli._guard_recovery_command(state))
        self.assertEqual(command[command.index("--recovery-artifact") + 1], state["recovery_artifact"])
        for invalid in ("../../escape", "2.0.0;command", "2.0.0\ncommand"):
            with self.subTest(candidate=invalid):
                self.assertIsNone(update_cli._guard_recovery_command({**state, "candidate_release": invalid}))


class GuidedDispatchTests(unittest.TestCase):
    def test_new_update_guides_delegate_through_canonical_owner(self):
        for topic, command in (("update", "guide"), ("update-recovery", "recover")):
            with self.subTest(topic=topic), human(), mock.patch.object(dashboard, "_ensure_selected"), \
                    mock.patch.object(dashboard, "_installed_context", return_value=True), \
                    mock.patch.object(dashboard, "_run", return_value=SimpleNamespace(returncode=2)) as run:
                self.assertEqual(dashboard.guide([topic]), 2)
            run.assert_called_once_with(["update", command])


if __name__ == "__main__":
    unittest.main()
