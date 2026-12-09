from __future__ import annotations

import contextlib
import hashlib
import json
import os
import stat
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from vaultwarden_oci import (
    cli,
    install,
    recovery,
    update,
    update_appliance,
    update_candidate,
    update_guard,
    update_recovery,
    update_versions,
)


def digest(char: str) -> str:
    return "sha256:" + char * 64


def frozen(project: str = "2.0.0") -> update_versions.FrozenVersions:
    return update_versions.FrozenVersions(
        "pinned",
        "amd64",
        project,
        "1.40.0",
        "2.12.0",
        "v0.3.0",
        update_versions.ImagePin("vaultwarden", "vaultwarden/server", "1.40.0", digest("a")),
        update_versions.ImagePin("caddy_builder", "caddy", "2.12.0-builder-alpine", digest("b")),
        update_versions.ImagePin("caddy_runtime", "caddy", "2.12.0-alpine", digest("c")),
        caddy_cloudflare_ip="d" * 40,
        caddy_combine_ip_ranges="v0.0.2",
        caddy_ratelimit="v0.2.0",
    )


def result(argv, *, ok: bool = True, stderr: str = "") -> cli.CommandResult:
    return cli.CommandResult(
        tuple(argv),
        "success" if ok else "nonzero",
        0 if ok else 1,
        "",
        stderr,
    )


def failure(temp: Path, *, root: Path = Path("/")) -> update_appliance.PersistentStateFailure:
    artifact = temp / "pre.vwrec"
    artifact.write_bytes(b"verified")
    verified = recovery.VerifiedRecovery(
        artifact,
        hashlib.sha256(artifact.read_bytes()).hexdigest(),
        artifact.stat().st_size,
        "2026-08-23T00:00:00Z",
    )
    plan = update.UpdatePlan(
        temp / "candidate-source",
        root,
        Path("releases/1.0.0"),
        "1.0.0",
        "2.0.0",
        frozen(),
    )
    return update_appliance.PersistentStateFailure(
        "post-start failure",
        plan=plan,
        verified=verified,
        services_stopped=True,
    )


class RecoveryCommandTests(unittest.TestCase):
    def test_recovery_command_uses_exact_candidate_vwctl_and_both_release_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            item = failure(Path(directory))
            command = update_appliance.recovery_command(item)
        self.assertTrue(command.startswith("/opt/vaultwarden-oci/releases/2.0.0/vwctl update rollback "))
        self.assertIn("--previous-release 1.0.0", command)
        self.assertIn("--candidate-release 2.0.0", command)
        self.assertIn("--recovery-sha256 ", command)
        self.assertIn("--identity /path/to/offline-age-identity.txt", command)
        self.assertTrue(command.endswith("--yes"))

    def test_explicit_rollback_reconstructs_when_current_is_quarantined(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "host"
            install_root = root / "opt/vaultwarden-oci"
            previous = install_root / "releases/1.0.0"
            candidate = install_root / "releases/2.0.0"
            previous.mkdir(parents=True)
            candidate.mkdir(parents=True)
            (install_root / "current").symlink_to("recovery-required")
            artifact = Path(directory) / "pre.vwrec"
            artifact.write_bytes(b"verified")
            sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            with (
                mock.patch.object(update_appliance.recovery, "_sha256", return_value=sha),
                mock.patch.object(update_appliance, "resolve_pinned_file", return_value=frozen()),
            ):
                rebuilt = update_appliance.reconstruct_failure(
                    artifact,
                    sha,
                    "1.0.0",
                    "2.0.0",
                    root=root,
                )
        self.assertEqual(rebuilt.plan.current_release, "1.0.0")
        self.assertEqual(rebuilt.plan.target_release, "2.0.0")
        self.assertFalse(rebuilt.services_stopped)


class CandidateResourceModeTests(unittest.TestCase):
    def test_prevalidated_caddyfile_mode_survives_atomic_activation_copy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "prepared-Caddyfile"
            destination = root / "production" / "Caddyfile"
            source.write_text("example.invalid {}\n", encoding="utf-8")
            os.chmod(source, 0o444)
            update_candidate._atomic_copy(source, destination)
            self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o444)
            self.assertEqual(destination.read_bytes(), source.read_bytes())


class RecoveryGuardTests(unittest.TestCase):
    def test_guard_is_secret_free_atomic_and_clearable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "guard.json"
            artifact = root / "pre.vwrec"
            artifact.write_bytes(b"verified guard recovery")
            update_guard.engage(
                candidate_release="2.0.0",
                previous_release="1.0.0",
                recovery_artifact=str(artifact),
                recovery_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
                path=path,
            )
            loaded = update_guard.load(path)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertTrue(loaded["recovery_required"])
            self.assertEqual(loaded["candidate_release"], "2.0.0")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            update_guard.clear(path)
            self.assertFalse(path.exists())

    def test_unsafe_or_oversized_guard_is_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text(json.dumps({"schema_version": 1, "recovery_required": True}))
            link = root / "guard.json"
            link.symlink_to(target)
            self.assertEqual(update_guard.status_snapshot(link)["state"], "unknown")
            target.chmod(0o666)
            self.assertEqual(update_guard.status_snapshot(target)["state"], "unknown")
            target.chmod(0o600)
            target.write_bytes(b" " * (20 * 1024))
            self.assertEqual(update_guard.status_snapshot(target)["state"], "unknown")


class RecordedRecoveryBindingTests(unittest.TestCase):
    @contextlib.contextmanager
    def _recorded_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            root = temp / "host"
            layout = install.Layout(root)
            releases = layout.path(install.RELEASES_DIR)
            (releases / "1.0.0").mkdir(parents=True)
            candidate = releases / "2.0.0"
            candidate.mkdir()
            manifest = replace(frozen(), architecture=update_versions.architecture_name())
            (candidate / "versions.toml").write_text(update_versions.frozen_versions_toml(manifest))
            layout.path(install.CURRENT_LINK).symlink_to("recovery-required")
            item = failure(temp, root=root)
            guard = layout.path(update_guard.RECOVERY_REQUIRED_STATE)
            update_guard.engage(
                candidate_release=item.plan.target_release,
                previous_release=item.plan.current_release,
                recovery_artifact=str(item.verified.artifact),
                recovery_sha256=item.verified.sha256,
                path=guard,
            )
            yield temp, layout, item, guard

    def test_guided_reconstruction_uses_actual_guard_and_quarantined_selection(self) -> None:
        with self._recorded_recovery() as (_temp, layout, item, guard):
            before = guard.read_bytes()
            rebuilt = update_appliance.guarded_failure(root=layout.root)
            self.assertEqual(rebuilt.plan.current_release, item.plan.current_release)
            self.assertEqual(rebuilt.plan.target_release, item.plan.target_release)
            self.assertEqual(rebuilt.verified.artifact, item.verified.artifact)
            self.assertEqual(rebuilt.verified.sha256, item.verified.sha256)
            self.assertTrue(rebuilt.recovery_guard_required)
            self.assertEqual(guard.read_bytes(), before)
            self.assertEqual(os.readlink(layout.path(install.CURRENT_LINK)), "recovery-required")

    def test_explicit_reconstruction_refuses_every_conflicting_binding_before_artifact_access(self) -> None:
        for field, foreign in (
            ("candidate_release", "3.0.0"),
            ("previous_release", "0.9.0"),
            ("recovery_artifact", "/different/recovery.vwrec"),
            ("recovery_sha256", "a" * 64),
        ):
            with self.subTest(field=field), self._recorded_recovery() as (_temp, layout, item, guard):
                state = json.loads(guard.read_text())
                state[field] = foreign
                guard.write_text(json.dumps(state))
                before = guard.read_bytes()
                with mock.patch.object(update_appliance, "_durable_recovery_artifact") as touch:
                    with self.assertRaisesRegex(update_versions.UpdateError, "does not match"):
                        update_appliance.reconstruct_failure(
                            item.verified.artifact, item.verified.sha256,
                            item.plan.current_release, item.plan.target_release,
                            root=layout.root,
                        )
                touch.assert_not_called()
                self.assertEqual(guard.read_bytes(), before)

    def test_guided_reconstruction_refuses_missing_or_malformed_binding(self) -> None:
        invalid = (
            ("schema_version", True),
            ("candidate_release", "../../another"),
            ("previous_release", "2.0.0"),
            ("recovery_artifact", "relative.vwrec"),
            ("recovery_artifact", "/tmp/first\nsecond.vwrec"),
            ("recovery_sha256", None),
            ("recovery_sha256", "not-a-digest"),
        )
        for field, value in invalid:
            with self.subTest(field=field, value=value), self._recorded_recovery() as (_temp, layout, _item, guard):
                state = json.loads(guard.read_text())
                state[field] = value
                guard.write_text(json.dumps(state))
                with self.assertRaises(update_versions.UpdateError):
                    update_appliance.guarded_failure(root=layout.root)
        with self._recorded_recovery() as (_temp, layout, _item, guard):
            guard.unlink()
            with self.assertRaisesRegex(update_versions.UpdateError, "no recorded"):
                update_appliance.guarded_failure(root=layout.root)

    def test_guided_recovery_cannot_proceed_after_its_guard_disappears(self) -> None:
        with self._recorded_recovery() as (temp, layout, _item, guard):
            rebuilt = update_appliance.guarded_failure(root=layout.root)
            guard.unlink()
            with (
                mock.patch.object(update_appliance.storage, "verify"),
                mock.patch.object(update_appliance.update_recovery, "prepare_restore") as prepare,
            ):
                with self.assertRaisesRegex(update_versions.UpdateError, "no longer present"):
                    update_appliance.coherent_rollback(rebuilt, temp / "offline.age")
            prepare.assert_not_called()
            self.assertFalse(guard.exists())

    def test_guard_or_artifact_drift_during_preparation_cannot_mutate_live_state(self) -> None:
        for drift in ("replacement", "removed", "artifact", "release"):
            with self.subTest(drift=drift), self._recorded_recovery() as (temp, layout, _item, guard):
                rebuilt = update_appliance.guarded_failure(root=layout.root)
                promoted = mock.Mock()
                changed_guard = None

                @contextlib.contextmanager
                def prepared_restore(*_args, **_kwargs):
                    nonlocal changed_guard
                    if drift == "replacement":
                        state = json.loads(guard.read_text())
                        state["candidate_release"] = "3.0.0"
                        guard.write_text(json.dumps(state))
                    elif drift == "removed":
                        guard.unlink()
                    elif drift == "artifact":
                        rebuilt.verified.artifact.write_bytes(b"changed ciphertext")
                    else:
                        candidate = layout.path(install.RELEASES_DIR) / rebuilt.plan.target_release
                        candidate.rename(candidate.with_name("another"))
                        candidate.symlink_to("another")
                    changed_guard = guard.read_bytes() if guard.exists() else None
                    yield mock.Mock(promote_locked=promoted)

                with (
                    mock.patch.object(update_appliance.storage, "verify"),
                    mock.patch.object(update_appliance.update_recovery, "prepare_restore", prepared_restore),
                    mock.patch.object(update_appliance, "_stop_candidate_locked") as stop,
                ):
                    with self.assertRaises(update_versions.UpdateError):
                        update_appliance.coherent_rollback(rebuilt, temp / "offline.age")
                promoted.assert_not_called()
                stop.assert_not_called()
                self.assertEqual(os.readlink(layout.path(install.CURRENT_LINK)), "recovery-required")
                self.assertEqual(guard.read_bytes() if guard.exists() else None, changed_guard)

    def test_preparation_refusal_does_not_stop_systemd_on_a_real_root_layout(self) -> None:
        with self._recorded_recovery() as (temp, layout, item, guard):
            real_root_layout = mock.Mock(root=Path("/"), path=layout.path)
            with (
                mock.patch.object(update_appliance.storage, "verify"),
                mock.patch.object(update_appliance.install, "Layout", return_value=real_root_layout),
                mock.patch.object(update_appliance.install, "ensure_lock_path", return_value=temp / "lock"),
                mock.patch.object(update_appliance.update_recovery, "prepare_restore", side_effect=recovery.RecoveryError("wrong identity")),
                mock.patch.object(update_appliance, "_settle_systemd_stopped") as settle,
            ):
                before = guard.read_bytes()
                with self.assertRaisesRegex(recovery.RecoveryError, "wrong identity"):
                    update_appliance.coherent_rollback(item, temp / "offline.age")
            settle.assert_not_called()
            self.assertEqual(guard.read_bytes(), before)


class SystemdStopTruthTests(unittest.TestCase):
    def test_systemd_stop_is_proven_inactive_after_lock_safe_container_stop(self) -> None:
        calls: list[tuple[str, ...]] = []

        def runner(argv, **_kwargs):
            calls.append(tuple(argv))
            if argv[:3] == ["systemctl", "is-active", "--quiet"]:
                return result(argv, ok=False, stderr="inactive")
            return result(argv)

        self.assertTrue(update_appliance._settle_systemd_stopped(install.Layout(Path("/")), runner))
        self.assertEqual(
            calls,
            [
                ("systemctl", "stop", "vaultwarden-oci.service"),
                ("systemctl", "is-active", "--quiet", "vaultwarden-oci.service"),
            ],
        )

    def test_active_systemd_state_is_not_reported_as_safely_stopped(self) -> None:
        self.assertFalse(
            update_appliance._settle_systemd_stopped(
                install.Layout(Path("/")),
                lambda argv, **_kwargs: result(argv),
            )
        )


class PromotionProofTests(unittest.TestCase):
    def test_failed_promotion_restores_original_target_and_reports_proven_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first_target = root / "one"
            second_target = root / "two"
            first_target.write_text("old-one", encoding="utf-8")
            second_target.write_text("old-two", encoding="utf-8")
            first_candidate = root / "new-one"
            second_candidate = root / "new-two"
            first_candidate.write_text("new-one", encoding="utf-8")
            second_candidate.write_text("new-two", encoding="utf-8")
            real_replace = update_recovery.os.replace

            def replace(source, target):
                if Path(source) == second_candidate and Path(target) == second_target:
                    raise OSError("injected promotion failure")
                return real_replace(source, target)

            with mock.patch.object(update_recovery.os, "replace", side_effect=replace):
                with self.assertRaises(update_recovery.PromotionError) as caught:
                    update_recovery._promote_with_proven_rollback(
                        [(first_candidate, first_target), (second_candidate, second_target)]
                    )
            self.assertTrue(caught.exception.rollback_complete)
            self.assertEqual(first_target.read_text(encoding="utf-8"), "old-one")
            self.assertEqual(second_target.read_text(encoding="utf-8"), "old-two")


class QuarantineTests(unittest.TestCase):
    def test_unproven_data_promotion_failure_quarantines_current_under_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            root = temp / "host"
            install_root = root / "opt/vaultwarden-oci"
            old = install_root / "releases/1.0.0"
            candidate = install_root / "releases/2.0.0"
            old.mkdir(parents=True)
            candidate.mkdir(parents=True)
            (install_root / "current").symlink_to("releases/2.0.0")
            item = failure(temp, root=root)
            lock_held = False
            switched: list[Path] = []

            @contextlib.contextmanager
            def mutation_lock(_path):
                nonlocal lock_held
                lock_held = True
                try:
                    yield
                finally:
                    lock_held = False

            class Prepared:
                def promote_locked(self, *, runner):
                    self_test.assertTrue(lock_held)
                    raise update_recovery.PromotionError(
                        "injected incomplete restore rollback",
                        rollback_complete=False,
                    )

            self_test = self

            @contextlib.contextmanager
            def prepared_restore(*_args, **_kwargs):
                yield Prepared()

            def switch(_layout, target):
                self.assertTrue(lock_held)
                switched.append(target)

            with (
                mock.patch.object(update_appliance.storage, "verify"),
                mock.patch.object(update_appliance.recovery, "_sha256", return_value=item.verified.sha256),
                mock.patch.object(update_appliance.update_recovery, "prepare_restore", prepared_restore),
                mock.patch.object(update_appliance.install, "ensure_lock_path", return_value=temp / "lock"),
                mock.patch.object(update_appliance.cli, "mutation_lock", mutation_lock),
                mock.patch.object(update_appliance, "_stop_candidate_locked", return_value=True),
                mock.patch.object(update_appliance.update_guard, "engage"),
                mock.patch.object(update_appliance.update_unit_migration, "converge_units", return_value={}),
                mock.patch.object(update_appliance, "_switch_current", side_effect=switch),
                mock.patch.object(update_appliance.update, "_daemon_reload"),
                mock.patch.object(update_appliance, "_settle_systemd_stopped", return_value=True),
                mock.patch.object(update_appliance, "_start_previous_service") as start,
            ):
                with self.assertRaisesRegex(update_versions.UpdateError, "quarantined"):
                    update_appliance.coherent_rollback(
                        item,
                        temp / "identity",
                        runner=lambda argv, **_kwargs: result(argv),
                    )
            self.assertEqual(switched, [Path("recovery-required")])
            start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
