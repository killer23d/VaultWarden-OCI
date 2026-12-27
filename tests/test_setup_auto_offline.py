from __future__ import annotations

from hybrid_recipients import OFFLINE as FIXTURE_OFFLINE

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fixture_recovery_state import new_custody_paths
from vaultwarden_oci import recovery_ux, setup, setup_frontend

OFFLINE = FIXTURE_OFFLINE


def install_args(*extra: str) -> list[str]:
    return [
        "install",
        "--domain",
        "example.net",
        "--url",
        "https://example.net",
        "--email",
        "admin@example.net",
        "--data-device",
        "/dev/vdb",
        "--confirm-format",
        "--auto",
        *extra,
    ]


class AutoOfflineRecoverySetupTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.custody_root = Path(directory.name)
        self.enterContext(new_custody_paths(self.custody_root))

    def test_existing_or_uncertain_custody_refuses_generation_before_install(self):
        for condition in ("config", "encrypted", "workspace", "inaccessible"):
            with self.subTest(condition=condition):
                path = {
                    "config": setup.CONFIG,
                    "encrypted": setup.ENCRYPTED,
                    "workspace": setup_frontend.SENSITIVE_RUN / "setup-offline-recovery-existing",
                    "inaccessible": setup.CONFIG,
                }[condition]
                path.parent.mkdir(parents=True, exist_ok=True)
                if condition == "workspace":
                    path.mkdir()
                elif condition != "inaccessible":
                    path.touch()
                lstat = Path.lstat

                def inspect(candidate, *args, **kwargs):
                    if condition == "inaccessible" and candidate == path:
                        raise PermissionError("fixture private config cannot be inspected")
                    return lstat(candidate, *args, **kwargs)

                with (
                    mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
                    mock.patch.object(Path, "lstat", inspect),
                    mock.patch.object(setup_frontend, "_generate_offline_identity") as generate,
                    mock.patch.object(setup_frontend.setup, "main") as install,
                ):
                    self.assertEqual(setup_frontend.main(install_args()), 1)
                generate.assert_not_called()
                install.assert_not_called()
                if condition == "workspace":
                    path.rmdir()
                elif condition != "inaccessible":
                    path.unlink()

    def test_auto_tty_without_recipient_uses_generated_custody_flow(self) -> None:
        with mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True):
            self.assertTrue(setup_frontend._should_generate(install_args()))

    def test_auto_tty_explicit_recipient_forms_do_not_generate(self) -> None:
        forms = (
            ["--offline-recipient", OFFLINE],
            [f"--offline-recipient={OFFLINE}"],
            [f"--offline-recip={OFFLINE}"],
        )
        for form in forms:
            with self.subTest(form=form), mock.patch.object(
                setup_frontend.sys.stdin, "isatty", return_value=True
            ):
                self.assertFalse(setup_frontend._should_generate(install_args(*form)))

    def test_explicit_recipient_defers_setup_actions_to_shared_frontend_guidance(self) -> None:
        forms = (
            ["--offline-recipient", OFFLINE],
            [f"--offline-recipient={OFFLINE}"],
        )
        for form in forms:
            args = install_args(*form)
            with self.subTest(form=form):
                with (
                    mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
                    mock.patch.object(setup_frontend, "_generate_offline_identity") as generate,
                    mock.patch.object(setup_frontend.setup, "main", return_value=0) as setup_main,
                ):
                    self.assertEqual(setup_frontend.main(args), 0)
                generate.assert_not_called()
                setup_main.assert_called_once_with(args, defer_next_actions=True)

    def test_headless_auto_without_recipient_fails_before_storage_mutation(self) -> None:
        host = mock.Mock(distro="ubuntu", version="26.04", codename="resolute", architecture="amd64")
        with (
            mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=False),
            mock.patch.object(setup_frontend, "_generate_offline_identity") as generate,
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(setup.install, "validate_host", return_value=host),
            mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123)),
            mock.patch.object(setup.storage, "provision") as provision,
        ):
            self.assertEqual(setup_frontend.main(install_args()), 1)
        generate.assert_not_called()
        provision.assert_not_called()

    def test_abbreviated_use_latest_still_gets_confirmation(self) -> None:
        args = [value for value in install_args() if value != "--auto"] + ["--use-lat"]
        with (
            mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
            mock.patch.object(setup_frontend.sys.stderr, "isatty", return_value=False),
            mock.patch("builtins.input", return_value="n") as prompt,
        ):
            self.assertFalse(setup_frontend._confirm_use_latest(args))
        prompt.assert_called_once()

    def test_recipient_derivation_failure_cleans_generated_private_identity(self) -> None:
        created: dict[str, Path] = {}
        args = install_args()
        host = mock.Mock(distro="ubuntu", version="26.04", codename="resolute", architecture="amd64")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "run"
            real_generate = setup_frontend._generate_offline_identity

            def fake_age_keygen(argv):
                identity = Path(argv[-1])
                identity.write_text("AGE-SECRET-KEY-TEST", encoding="utf-8")
                created["identity"] = identity
                created["workspace"] = identity.parent
                return mock.Mock(ok=True)

            with (
                mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
                mock.patch.object(setup.os, "geteuid", return_value=0),
                mock.patch.object(setup.install, "validate_host", return_value=host),
                mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123)),
                mock.patch.object(setup, "ensure_recovery_custody_tooling"),
                mock.patch.object(
                    setup_frontend,
                    "_generate_offline_identity",
                    side_effect=lambda: real_generate(root),
                ),
                mock.patch.object(
                    setup_frontend.recovery_ux.recovery,
                    "run_command",
                    side_effect=fake_age_keygen,
                ),
                mock.patch.object(
                    setup_frontend.secrets,
                    "derive_recipient",
                    side_effect=setup_frontend.secrets.SecretsError("recipient derivation failed"),
                ),
                mock.patch.object(setup.storage, "provision") as provision,
            ):
                self.assertEqual(setup_frontend.main(args), 1)

            provision.assert_not_called()
            self.assertIn("identity", created)
            self.assertIn("workspace", created)
            self.assertFalse(created["identity"].exists())
            self.assertFalse(created["workspace"].exists())
            self.assertTrue(root.exists())

    def test_blank_vm_preflights_then_bootstraps_age_before_generated_identity_and_storage(self) -> None:
        events: list[tuple[str, ...] | str] = []
        host = mock.Mock(distro="ubuntu", version="26.04", codename="resolute", architecture="amd64")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            identity = workspace / "offline.age"
            identity.write_text("OFFLINE", encoding="utf-8")

            def fake_select(_args, _ui):
                events.append("preflight")
                return setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123)

            def fake_must(argv, label, *, input_text=None, env=None):
                del label, input_text, env
                events.append(tuple(argv))
                return mock.Mock(returncode=0, stdout="", stderr="")

            def fake_generate():
                events.append("generate")
                return workspace, identity, OFFLINE

            def stop_at_provision(device, **kwargs):
                self.assertEqual(device, "/dev/vdb")
                self.assertEqual(kwargs["selection"], setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123))
                events.append("provision")
                raise setup.storage.StorageError("stop after ordering proof")

            with (
                mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
                mock.patch.object(setup.os, "geteuid", return_value=0),
                mock.patch.object(setup.install, "validate_host", return_value=host),
                mock.patch.object(setup, "_select_storage", side_effect=fake_select),
                mock.patch.object(setup.shutil, "which", return_value=None),
                mock.patch.object(setup, "_verified_binary", side_effect=[False, True, True, True]),
                mock.patch.object(setup, "_install_age", side_effect=lambda arch: events.append(("install-verified-age", arch))),
                mock.patch.object(setup.secret_owner, "validate_recipient_with_tool", side_effect=lambda _: events.append("validate-hybrid")),
                mock.patch.object(setup, "_must", side_effect=fake_must),
                mock.patch.object(setup_frontend, "_generate_offline_identity", side_effect=fake_generate),
                mock.patch.object(setup, "_warn_host_maintenance", side_effect=lambda _ui: events.append("maintenance-advisory")),
                mock.patch.object(setup.storage, "provision", side_effect=stop_at_provision),
            ):
                self.assertEqual(setup_frontend.main(install_args()), 1)

        self.assertEqual(
            events,
            [
                "preflight",
                ("apt-get", "update"),
                ("apt-get", "install", "-y", "ca-certificates", "curl"),
                ("install-verified-age", "amd64"),
                (str(setup.secret_owner.AGE_BINARY), "--version"),
                (str(setup.secret_owner.AGE_KEYGEN_BINARY), "--version"),
                (str(setup.secret_owner.AGE_INSPECT_BINARY), "--help"),
                "generate",
                "validate-hybrid",
                "maintenance-advisory",
                "provision",
            ],
        )

    def test_age_bootstrap_failure_stops_after_preflight_before_private_identity_or_storage(self) -> None:
        host = mock.Mock(distro="ubuntu", version="26.04", codename="resolute", architecture="amd64")
        with (
            mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(setup.install, "validate_host", return_value=host),
            mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection("/dev/vdb", "/dev/vdb", "local", None, 123)) as select_storage,
            mock.patch.object(
                setup,
                "ensure_recovery_custody_tooling",
                side_effect=setup.SetupError("Age recovery tooling installation failed: apt unavailable"),
            ),
            mock.patch.object(setup_frontend, "_generate_offline_identity") as generate,
            mock.patch.object(setup.storage, "provision") as provision,
        ):
            self.assertEqual(setup_frontend.main(install_args()), 1)
        select_storage.assert_called_once()
        generate.assert_not_called()
        provision.assert_not_called()

    def test_auto_tty_generated_identity_enters_existing_recovery_kit_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            identity = workspace / "offline.age"
            identity.write_text("OFFLINE", encoding="utf-8")
            kit = root / "kit.zip"
            kit.write_bytes(b"encrypted")
            args = install_args()
            captured: dict[str, object] = {}

            events: list[str] = []

            def fake_setup_main(argv, *, offline_recipient_factory=None, defer_next_actions=False):
                captured["argv"] = list(argv)
                self.assertIsNotNone(offline_recipient_factory)
                self.assertTrue(defer_next_actions)
                captured["recipient"] = offline_recipient_factory()
                events.append("setup")
                return 0

            with (
                mock.patch.object(setup_frontend.sys.stdin, "isatty", return_value=True),
                mock.patch.object(
                    setup_frontend,
                    "_generate_offline_identity",
                    return_value=(workspace, identity, OFFLINE),
                ),
                mock.patch.object(setup_frontend.setup, "main", side_effect=fake_setup_main),
                mock.patch.object(
                    setup_frontend,
                    "_complete_external_credentials_before_handoff",
                    side_effect=lambda: events.append("credentials"),
                ),
                mock.patch.object(
                    setup_frontend.recovery_ux,
                    "export_recovery_kit",
                    side_effect=lambda _identity: (
                        events.append("export")
                        or recovery_ux.KitResult(kit, recovery_ux.KIT_MEMBERS, False)
                    ),
                ) as export,
                mock.patch("builtins.input", return_value="SAVED"),
            ):
                self.assertEqual(setup_frontend.main(args), 0)
            self.assertEqual(captured["argv"], args)
            self.assertEqual(captured["recipient"], OFFLINE)
            self.assertEqual(events, ["setup", "credentials", "export"])
            export.assert_called_once_with(identity)
            self.assertFalse(workspace.exists())
            self.assertFalse(identity.exists())

    def test_external_credentials_are_completed_with_existing_validated_owners(self) -> None:
        placeholder = mock.Mock(smtp_host="smtp.invalid", offline_recovery_recipient=OFFLINE)
        ready = mock.Mock(smtp_host="smtp.example.net", offline_recovery_recipient=OFFLINE)
        with (
            mock.patch.object(setup_frontend.runtime, "load_config", side_effect=[placeholder, ready, ready]),
            mock.patch.object(setup_frontend.runtime, "edit_config") as edit_config,
            mock.patch.object(
                setup_frontend.secrets,
                "validate_encrypted",
                side_effect=[
                    setup_frontend.secrets.SecretsError("missing required"),
                    {"cloudflare_remediation_token": "remediation-token"},
                ],
            ) as validate,
            mock.patch.object(setup_frontend.secrets, "edit_encrypted") as edit_secrets,
        ):
            setup_frontend._complete_external_credentials_before_handoff()
        edit_config.assert_called_once_with()
        edit_secrets.assert_called_once()
        self.assertEqual(validate.call_count, 2)

    def test_generated_custody_requires_remediation_token_before_handoff(self) -> None:
        ready = mock.Mock(smtp_host="smtp.example.net", offline_recovery_recipient=OFFLINE)
        generic_required_only = {
            "cloudflare_dns_token": "dns-token",
            "smtp_username": "user",
            "smtp_password": "password",
        }
        standard_baseline = {
            **generic_required_only,
            "cloudflare_remediation_token": "remediation-token",
        }
        with (
            mock.patch.object(setup_frontend.runtime, "load_config", side_effect=[ready, ready]),
            mock.patch.object(
                setup_frontend.secrets,
                "validate_encrypted",
                side_effect=[generic_required_only, standard_baseline],
            ) as validate,
            mock.patch.object(setup_frontend.secrets, "edit_encrypted") as edit_secrets,
        ):
            setup_frontend._complete_external_credentials_before_handoff()

        edit_secrets.assert_called_once()
        self.assertEqual(validate.call_count, 2)


if __name__ == "__main__":
    unittest.main()