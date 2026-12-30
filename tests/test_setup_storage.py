from __future__ import annotations

import json
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

from vaultwarden_oci import cli, setup, storage, update_cli
from hybrid_recipients import OFFLINE, OPERATIONAL
from fixture_recovery_state import new_custody_paths


def result(argv, stdout="", rc=0, stderr=""):
    return storage.CommandResult(tuple(argv), rc, stdout, stderr)


class StorageContractTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, path in (("HOST_IDENTITY_FILE", Path(tmp.name) / "identity"),
                           ("VOLUME_MARKER", Path(tmp.name) / "marker"),
                           ("STATE_ROOT", Path(tmp.name) / "state")):
            patcher = mock.patch.object(storage, name, path)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_boot_device_and_parent_are_rejected(self) -> None:
        def runner(argv):
            command = list(argv)
            if command[:4] == ["findmnt", "-n", "-o", "SOURCE"]: return result(argv, "/dev/vda1\n")
            if command[0] == "lsblk" and "-s" in command:
                dev = command[-1]; return result(argv, f"{dev}\n/dev/vda\n" if dev == "/dev/vda1" else f"{dev}\n")
            if command[0] == "lsblk" and "-r" in command:
                dev = command[-1]; return result(argv, "/dev/vda\n/dev/vda1\n" if dev == "/dev/vda" else f"{dev}\n")
            raise AssertionError(command)
        with mock.patch.object(storage, "_real_device", side_effect=lambda value: value):
            with self.assertRaisesRegex(storage.StorageError, "boot/root"): storage.reject_boot_related("/dev/vda", runner=runner)

    def test_separate_device_is_accepted_by_boot_lineage_gate(self) -> None:
        def runner(argv):
            command = list(argv)
            if command[0] == "findmnt": return result(argv, "/dev/vda1\n")
            if command[0] == "lsblk":
                dev = command[-1]
                if dev == "/dev/vda1": return result(argv, "/dev/vda1\n/dev/vda\n")
                if dev == "/dev/vda": return result(argv, "/dev/vda\n/dev/vda1\n")
                return result(argv, f"{dev}\n")
            raise AssertionError(command)
        with mock.patch.object(storage, "_real_device", side_effect=lambda value: value): storage.reject_boot_related("/dev/vdb", runner=runner)

    def test_missing_mount_and_host_side_wrong_identity_fail_closed(self) -> None:
        with mock.patch.object(storage.Path, "is_mount", return_value=False):
            with self.assertRaisesRegex(storage.StorageError, "mount is absent"): storage.verify()
        actual = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/vdb"); expected = storage.StorageIdentity("cccc-dddd", "ext4", "/dev/vdc")
        with mock.patch.object(storage, "_identity_from_mount", return_value=actual), mock.patch.object(storage, "load_identity", return_value=expected), mock.patch.object(storage, "load_volume_marker", return_value=actual):
            with self.assertRaisesRegex(storage.StorageError, "wrong filesystem"): storage.verify()

    def test_volume_marker_cannot_self_authenticate_against_host_identity(self) -> None:
        actual = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/vdb"); expected = storage.StorageIdentity("cccc-dddd", "ext4", "/dev/vdc")
        with mock.patch.object(storage, "_identity_from_mount", return_value=actual), mock.patch.object(storage, "load_identity", return_value=expected), mock.patch.object(storage, "load_volume_marker", return_value=actual):
            with self.assertRaises(storage.StorageError): storage.verify()

    def test_conflicting_rerun_fails_before_fstab_or_identity_mutation(self) -> None:
        mounted = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/vdb"); selected = storage.StorageIdentity("cccc-dddd", "ext4", "/dev/vdc")
        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdc", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage, "_blkid", return_value="ext4"), mock.patch.object(storage, "_signature_types", return_value={"ext4"}), mock.patch.object(storage, "_selected_identity", return_value=selected), mock.patch.object(storage.Path, "mkdir"), mock.patch.object(storage.Path, "is_mount", return_value=True), mock.patch.object(storage, "_identity_from_mount", return_value=mounted), mock.patch.object(storage, "ensure_fstab") as fstab, mock.patch.object(storage, "write_identity") as identity:
            with self.assertRaisesRegex(storage.StorageError, "refusing to rewrite"): storage.provision("/dev/vdc", acknowledge_existing=True, runner=lambda argv: result(argv, "disk\n"))
        fstab.assert_not_called(); identity.assert_not_called()

    def test_existing_and_blank_require_separate_acknowledgements(self) -> None:
        def existing_blkid(_device, field, *, runner):
            del runner
            return "ext4" if field == "TYPE" else "aaaa-bbbb"

        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdb", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage.Path, "is_mount", return_value=False), mock.patch.object(storage, "_blkid", side_effect=existing_blkid), mock.patch.object(storage, "_unique_uuid"), mock.patch.object(storage, "_signature_types", return_value={"ext4"}):
            with self.assertRaisesRegex(storage.StorageError, "acknowledgement"): storage.provision("/dev/vdb", runner=lambda argv: result(argv, "disk\n"))
        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdb", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage, "_blkid", return_value=""), mock.patch.object(storage, "_signature_types", return_value=set()), mock.patch.object(storage, "_disk_sequence", return_value=123):
            with self.assertRaisesRegex(storage.StorageError, "acknowledgement"): storage.provision("/dev/vdb", runner=lambda argv: result(argv, "disk\n"))

    def test_confirm_format_rerun_accepts_only_previously_proven_filesystem(self) -> None:
        identity = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/vdb")
        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdb", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage, "_blkid", return_value="ext4"), mock.patch.object(storage, "_signature_types", return_value={"ext4"}), mock.patch.object(storage, "_selected_identity", return_value=identity), mock.patch.object(storage.Path, "mkdir"), mock.patch.object(storage.Path, "is_mount", return_value=True), mock.patch.object(storage, "load_identity", return_value=identity), mock.patch.object(storage, "load_volume_marker", return_value=identity), mock.patch.object(storage, "_identity_from_mount", return_value=identity), mock.patch.object(storage, "write_identity"), mock.patch.object(storage, "write_volume_marker"), mock.patch.object(storage, "ensure_fstab"), mock.patch.object(storage, "ensure_docker_guard"), mock.patch.object(storage, "verify", return_value=identity):
            actual = storage.provision("/dev/vdb", acknowledge_format=True, interactive=False, runner=lambda argv: result(argv, "disk\n"))
        self.assertEqual(actual, identity)

    def test_confirm_format_cannot_adopt_unproven_existing_filesystem(self) -> None:
        identity = storage.StorageIdentity("aaaa-bbbb", "ext4", "/dev/vdb")
        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdb", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage, "_blkid", return_value="ext4"), mock.patch.object(storage, "_signature_types", return_value={"ext4"}), mock.patch.object(storage, "_selected_identity", return_value=identity), mock.patch.object(storage.Path, "is_mount", return_value=True), mock.patch.object(storage, "_identity_from_mount", return_value=identity), mock.patch.object(storage, "load_identity", side_effect=storage.StorageError("missing")):
            with self.assertRaisesRegex(storage.StorageError, "acknowledgement"): storage.provision("/dev/vdb", acknowledge_format=True, interactive=False, runner=lambda argv: result(argv, "disk\n"))

    def test_mixed_signatures_fail_closed(self) -> None:
        with mock.patch.object(storage, "_selected_device", return_value=("/dev/vdb", "local", None)), mock.patch.object(storage, "_fstab_preflight"), mock.patch.object(storage, "_blkid", return_value="ext4"), mock.patch.object(storage, "_signature_types", return_value={"ext4", "crypto_LUKS"}):
            with self.assertRaisesRegex(storage.StorageError, "mixed/unknown"): storage.provision("/dev/vdb", acknowledge_existing=True, runner=lambda argv: result(argv, "disk\n"))

    def test_signature_scan_uses_read_only_wipefs_listing_mode(self) -> None:
        seen: list[tuple[str, ...]] = []
        def runner(argv):
            seen.append(tuple(argv))
            return result(argv, "ext4\n")
        self.assertEqual(storage._signature_types("/dev/vdb", runner=runner), {"ext4"})
        self.assertEqual(seen, [("wipefs", "--noheadings", "--output", "TYPE", "/dev/vdb")])
        self.assertNotIn("--all", seen[0])

    def test_signature_scan_surfaces_wipefs_failure_detail(self) -> None:
        error = "wipefs: mutually exclusive arguments: --output --all --offset"
        with self.assertRaisesRegex(storage.StorageError, "mutually exclusive arguments"):
            storage._signature_types("/dev/vdb", runner=lambda argv: result(argv, rc=1, stderr=error))

    def test_auto_does_not_guess_storage(self) -> None:
        args = Namespace(data_mount=str(storage.STATE_ROOT), data_device=None, auto=True)
        with self.assertRaisesRegex(setup.SetupError, "requires --data-device"): setup._select_storage(args, setup.UI(color=False))

    def test_docker_guard_requires_canonical_mount(self) -> None:
        identity = storage.StorageIdentity("abcd-1234", "ext4", "/dev/vdb")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "guard.conf"; storage.ensure_docker_guard(identity, path=path); text = path.read_text()
            self.assertIn(f"RequiresMountsFor={storage.STATE_ROOT}", text); self.assertIn(f"ConditionPathIsMountPoint={storage.STATE_ROOT}", text)


class SetupContractTests(unittest.TestCase):
    def test_unsupported_host_fails_before_storage_or_dependency_mutation(self) -> None:
        offline = OFFLINE
        argv = [
            "install",
            "--domain", "example.com",
            "--url", "https://vault.example.com",
            "--email", "admin@example.com",
            "--data-device", "/dev/vdb",
            "--offline-recipient", offline,
            "--auto",
        ]
        with (
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(
                setup.install,
                "validate_host",
                side_effect=setup.install.InstallError("unsupported host"),
            ),
            mock.patch.object(setup, "_select_storage") as select_storage,
            mock.patch.object(setup.storage, "provision") as provision,
            mock.patch.object(setup, "_install_dependencies") as install_dependencies,
            mock.patch("builtins.print"),
        ):
            self.assertEqual(setup.main(argv), 1)
        select_storage.assert_not_called()
        provision.assert_not_called()
        install_dependencies.assert_not_called()

    def test_domain_url_email_normalization_has_one_url_authority(self) -> None:
        host, url, email = setup._normalize("Example.COM.", "https://vault.example.com/", "admin@example.com")
        self.assertEqual((host, url, email), ("vault.example.com", "https://vault.example.com", "admin@example.com")); self.assertNotIn("https://vault.example.com", setup._config_text(host, email, OFFLINE))

    def test_setup_dependencies_install_and_verify_default_nano_editor(self) -> None:
        commands: list[tuple[str, ...]] = []
        checks: list[tuple[str, ...]] = []

        def fake_must(argv, label, *, input_text=None, env=None):
            del label, input_text, env
            commands.append(tuple(argv))
            return mock.Mock(returncode=0, stdout="", stderr="")

        def fake_run(argv, *, input_text=None, env=None):
            del input_text, env
            checks.append(tuple(argv))
            return mock.Mock(returncode=0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                mock.patch.object(setup, "DOCKER_KEYRING", root / "docker.asc"),
                mock.patch.object(setup, "DOCKER_SOURCE", root / "docker.sources"),
                mock.patch.object(setup, "_must", side_effect=fake_must),
                mock.patch.object(setup, "_run", side_effect=fake_run),
                mock.patch.object(setup, "_write_atomic"),
                mock.patch.object(setup, "_sha256", return_value=setup.SOPS_SHA256["amd64"]),
                mock.patch.object(setup.os, "chmod"),
                mock.patch.object(setup, "_install_age"),
                mock.patch.object(setup, "_publish_verified_sops"),
                mock.patch.object(setup, "_install_sevenzip"),
            ):
                setup._install_dependencies(setup.install.HostInfo("ubuntu", "26.04", "resolute", "amd64"), setup.UI(color=False))

        package_install = next(
            command
            for command in commands
            if command[:3] == ("apt-get", "install", "-y") and "ca-certificates" in command
        )
        self.assertIn("nano", package_install)
        self.assertIn("python3-yaml", package_install)
        self.assertIn(("nano", "--version"), checks)

    def test_docker_source_uses_only_validated_supported_host_suite(self) -> None:
        resolute = setup.install.HostInfo("ubuntu", "26.04", "resolute", "arm64")
        self.assertIn("Suites: resolute", setup._docker_source(resolute))
        self.assertIn("Architectures: arm64", setup._docker_source(resolute))
        with self.assertRaisesRegex(setup.SetupError, "validated supported Ubuntu host"):
            setup._docker_source(setup.install.HostInfo("ubuntu", "24.04", "noble", "amd64"))

        forged = setup.install.HostInfo("ubuntu", "26.04", "noble", "amd64")
        with self.assertRaisesRegex(setup.SetupError, "validated supported Ubuntu host"):
            setup._docker_source(forged)

    def test_setup_dependency_verification_fails_without_default_nano_editor(self) -> None:
        def fake_must(argv, label, *, input_text=None, env=None):
            del argv, label, input_text, env
            return mock.Mock(returncode=0, stdout="", stderr="")

        def fake_run(argv, *, input_text=None, env=None):
            del input_text, env
            return mock.Mock(
                returncode=127 if tuple(argv) == ("nano", "--version") else 0,
                stdout="",
                stderr="",
            )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                mock.patch.object(setup, "DOCKER_KEYRING", root / "docker.asc"),
                mock.patch.object(setup, "DOCKER_SOURCE", root / "docker.sources"),
                mock.patch.object(setup, "_must", side_effect=fake_must),
                mock.patch.object(setup, "_run", side_effect=fake_run),
                mock.patch.object(setup, "_write_atomic"),
                mock.patch.object(setup, "_sha256", return_value=setup.SOPS_SHA256["amd64"]),
                mock.patch.object(setup.os, "chmod"),
                mock.patch.object(setup, "_install_age"),
                mock.patch.object(setup, "_publish_verified_sops"),
                mock.patch.object(setup, "_install_sevenzip"),
            ):
                with self.assertRaisesRegex(
                    setup.SetupError,
                    "dependency verification failed: nano editor",
                ):
                    setup._install_dependencies(setup.install.HostInfo("ubuntu", "26.04", "resolute", "amd64"), setup.UI(color=False))

    def test_malformed_email_cannot_generate_invalid_toml(self) -> None:
        with self.assertRaisesRegex(setup.SetupError, "email"): setup._normalize("example.com", "https://vault.example.com", 'admin"@example.com')

    def test_generated_config_is_parsed_by_canonical_runtime_owner(self) -> None:
        setup._validate_config_text(setup._config_text("vault.example.com", "admin@example.com", OFFLINE))

    def test_config_rerun_is_idempotent_and_does_not_overwrite_operator_changes(self) -> None:
        offline = OFFLINE
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"; desired = setup._config_text("vault.example.com", "admin@example.com", offline); path.write_text(desired); path.chmod(0o600)
            with mock.patch.object(setup, "CONFIG", path), mock.patch.object(setup, "CUSTODY_UID", os.geteuid()):
                setup._ensure_config("vault.example.com", "admin@example.com", offline); path.write_text(desired.replace("signups_allowed = false", "signups_allowed = true"))
                with self.assertRaisesRegex(setup.SetupError, "differs"): setup._ensure_config("vault.example.com", "admin@example.com", offline)

    def test_corrupt_existing_secrets_fail_rerun(self) -> None:
        offline = OFFLINE; operational = OPERATIONAL
        with tempfile.TemporaryDirectory() as directory:
            encrypted = Path(directory) / "secrets.sops.yaml"; encrypted.write_text("broken\n")
            with (
                mock.patch.object(setup, "ENCRYPTED", encrypted),
                mock.patch.object(setup.secret_owner, "validate_recipient_with_tool"),
                mock.patch.object(setup.secret_owner, "encrypted_recipients", side_effect=setup.secret_owner.SecretsError("bad metadata")),
            ):
                with self.assertRaises(setup.secret_owner.SecretsError): setup._ensure_secret_start(operational, offline)

    def test_supported_operational_exceptions_use_fail_action_ui(self) -> None:
        offline = OFFLINE
        argv = ["install", "--domain", "example.com", "--url", "https://vault.example.com", "--email", "admin@example.com", "--data-device", "/dev/vdb", "--offline-recipient", offline, "--accept-existing-filesystem", "--auto"]
        host = mock.Mock(distro="ubuntu", version="26.04", codename="resolute", architecture="amd64")
        with tempfile.TemporaryDirectory() as directory, new_custody_paths(Path(directory)):
            for exc in (setup.secret_owner.SecretsError("bad metadata"), setup.UpdateError("registry unavailable"), cli.LockBusyError("busy")):
                with self.subTest(exc=type(exc).__name__), mock.patch.object(setup.os, "geteuid", return_value=0), mock.patch.object(setup.install, "validate_host", return_value=host), mock.patch.object(setup, "ensure_recovery_custody_tooling"), mock.patch.object(setup.secret_owner, "validate_recipient_with_tool"), mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123)), mock.patch.object(setup.storage, "provision", side_effect=exc) as provision, mock.patch("builtins.print") as printer:
                    self.assertEqual(setup.main(argv), 1)
                    rendered = "\n".join(" ".join(str(value) for value in call.args) for call in printer.call_args_list)
                    self.assertIn("FAIL", rendered); self.assertIn("ACTION", rendered)
                    self.assertIn(str(exc), rendered)
                    provision.assert_called_once()

    def test_secret_plaintext_is_stdin_only_not_argv(self) -> None:
        offline = OFFLINE; operational = OPERATIONAL; captured = {}
        with tempfile.TemporaryDirectory() as directory:
            encrypted = Path(directory) / "secrets.sops.yaml"
            def fake_must(argv, label, input_text=None, env=None):
                captured["argv"] = tuple(argv); captured["input"] = input_text
                class Done: stdout = "sops:\n  age: []\n"
                return Done()
            with mock.patch.object(setup, "ENCRYPTED", encrypted), mock.patch.object(setup.secret_owner, "validate_recipient_with_tool"), mock.patch.object(setup, "_must", side_effect=fake_must), mock.patch.object(setup, "_validate_existing_secrets"):
                setup._ensure_secret_start(operational, offline)
            self.assertNotIn(json.loads(captured["input"])["vaultwarden_admin_token"], " ".join(captured["argv"]))

    def test_use_latest_freezes_once_before_install(self) -> None:
        frozen = mock.Mock(); context = mock.MagicMock(); context.__enter__.return_value = Path("/tmp/frozen"); context.__exit__.return_value = False
        with mock.patch.object(setup, "resolve_latest", return_value=frozen) as latest, mock.patch.object(setup, "frozen_versions_toml", return_value="schema_version = 1\n"), mock.patch.object(setup.install, "_frozen_source", return_value=context), mock.patch.object(setup.install, "install_layout", return_value="/opt/vaultwarden-oci/releases/frozen") as installer, mock.patch.object(setup, "record_frozen"):
            self.assertEqual(setup._install_release(Path("/source"), use_latest=True), "/opt/vaultwarden-oci/releases/frozen")
        latest.assert_called_once(); installer.assert_called_once_with(Path("/tmp/frozen"), require_all_architectures=False)

    def test_all_persistent_state_commands_fail_before_cli_when_storage_missing(self) -> None:
        for command in ("start", "backup", "restore", "recovery", "edge", "crowdsec", "notify"):
            with self.subTest(command=command), mock.patch.object(update_cli.storage, "verify", side_effect=storage.StorageError("missing mount")), mock.patch.object(update_cli.cli, "main") as delegated:
                self.assertEqual(update_cli.main([command]), 1); delegated.assert_not_called()

    def test_doctor_storage_id_is_in_canonical_order_without_ansi(self) -> None:
        base = [cli.DoctorCheck(check_id, "PASS", "ok") for check_id in cli.DOCTOR_CHECK_IDS if check_id != "storage.dedicated"]
        with mock.patch.object(update_cli.cli, "doctor_checks", return_value=base), mock.patch.object(update_cli.storage, "verify", side_effect=storage.StorageError("missing mount")), mock.patch("builtins.print") as printer:
            self.assertEqual(update_cli.main(["doctor"]), 1)
        rendered = "\n".join(" ".join(str(value) for value in call.args) for call in printer.call_args_list); self.assertIn("storage.dedicated", rendered); self.assertNotIn("\x1b[", rendered)


if __name__ == "__main__": unittest.main()
