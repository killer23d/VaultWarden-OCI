"""Interrupted first-time setup must resume; established credentials are never regenerated."""
from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from hybrid_recipients import OFFLINE, OPERATIONAL
from vaultwarden_oci import install, secrets, setup, setup_frontend

ARGS = [
    "install", "--domain", "vault.example.net", "--url", "https://vault.example.net",
    "--email", "admin@example.net", "--data-device", "/dev/fixture", "--auto", "--confirm-format",
    "--offline-recipient", OFFLINE,
]
IDENTITY = f"# public key: {OPERATIONAL}\nfixture-identity\n"


class Interrupted(setup.SetupError):
    pass


class SetupResumeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.etc = Path(directory.name) / "etc"
        self.run_dir = Path(directory.name) / "run"
        self.config = self.etc / "config.toml"
        self.key = self.etc / "age-key.txt"
        self.encrypted = self.etc / "secrets.sops.yaml"
        self.marker = self.etc / "credentials-established"
        self.lock = Path(directory.name) / "locks" / "mutation.lock"
        self.fail_at: str | None = None
        uid = os.geteuid()
        host = SimpleNamespace(distro="ubuntu", version="26.04", codename="resolute", architecture="arm64")
        for target, name, value in (
            (setup, "CONFIG", self.config), (setup, "AGE_KEY", self.key),
            (setup, "ENCRYPTED", self.encrypted), (setup, "CREDENTIALS_ESTABLISHED", self.marker),
            (setup, "CUSTODY_UID", uid), (setup, "SETUP_LOCK_PATH", self.lock),
            (setup_frontend, "SENSITIVE_RUN", self.run_dir),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for patcher in (
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(setup.install, "validate_host", return_value=host),
            mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection(
                "/dev/fixture", "/dev/fixture", "local", None, 123)),
            mock.patch.object(setup, "ensure_recovery_custody_tooling"),
            mock.patch.object(setup.secret_owner, "validate_recipient_with_tool"),
            mock.patch.object(setup.secret_owner, "require_crypto_tool"),
            mock.patch.object(setup.secret_owner, "derive_recipient", side_effect=self._derive),
            mock.patch.object(setup, "_validate_existing_secrets", side_effect=self._validate_secrets),
            mock.patch.object(setup, "_must", side_effect=self._must),
            mock.patch.object(setup, "_warn_host_maintenance"),
            mock.patch.object(setup, "_install_dependencies"),
            mock.patch.object(setup, "_install_release", side_effect=self._install_release),
            mock.patch.object(setup.storage, "finalize_docker_guard"),
            mock.patch.object(setup.storage, "verify"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        provision = mock.patch.object(setup.storage, "provision", return_value=setup.storage.StorageIdentity(
            "aaaa-bbbb", "ext4", "/dev/fixture"))
        self.provision = provision.start()
        self.addCleanup(provision.stop)

    def _derive(self, identity, **_kwargs):
        text = Path(identity).read_text()
        if text != IDENTITY:
            raise secrets.SecretsError("deriving Age recipient failed (exit 1)")
        return OPERATIONAL

    def _validate_secrets(self, operational, offline, *, encrypted=None):
        path = encrypted or self.encrypted
        if path.read_text() != f"sops {operational} {offline}\n":
            raise secrets.SecretsError("existing encrypted secrets validation failed")

    def _must(self, argv, label, input_text=None, env=None):
        del input_text, env
        stdout = ""
        if argv[0] == str(secrets.AGE_KEYGEN_BINARY) and argv[1] == "-o":
            Path(argv[2]).write_text(IDENTITY[:5] if self.fail_at == "keygen" else IDENTITY)
            if self.fail_at == "keygen":
                raise Interrupted("interrupted during key generation")
        elif argv[0] == str(secrets.AGE_KEYGEN_BINARY):
            stdout = self._derive(argv[2]) + "\n"
        elif "--encrypt" in argv:
            if self.fail_at == "encrypt":
                raise Interrupted("interrupted after key generation")
            stdout = "sops " + " ".join(argv[argv.index("--age") + 1].split(",")) + "\n"
        else:
            raise AssertionError((argv, label))
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    def _install_release(self, _source, *, use_latest):
        del use_latest
        # The real installer takes the same lock within setup's transaction.
        with setup.cli.mutation_lock(self.lock):
            return self._install_release_locked()

    def _install_release_locked(self):
        if self.fail_at == "release-preinstall":
            raise Interrupted("interrupted before release install")
        self.etc.mkdir(exist_ok=True)
        with mock.patch.object(install, "_owned_by_installer", return_value=True):
            for path, content in ((self.config, install.CONFIG_TEMPLATE), (self.encrypted, ""), (self.key, "")):
                install._ensure_regular_file(path, content, 0o600, preserve_existing=True)
        if self.fail_at == "release":
            raise Interrupted("interrupted after release install")
        return "/opt/vaultwarden-oci/releases/fixture"

    def _main(self, args=ARGS):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = setup.main(list(args), defer_next_actions=True)
        return code, output.getvalue()

    def _seed(self, path: Path, content: str, mode: int = 0o600) -> None:
        self.etc.mkdir(exist_ok=True)
        path.write_text(content)
        path.chmod(mode)

    def _snapshot(self):
        result = {}
        for path in (self.config, self.key, self.encrypted, self.marker):
            if path.is_symlink():
                result[path.name] = ("symlink", os.readlink(path))
            elif path.exists():
                result[path.name] = (path.stat().st_mode, path.read_text())
        return result

    def _assert_complete(self):
        self.assertEqual(self.key.read_text(), IDENTITY)
        self.assertEqual(self.encrypted.read_text(), f"sops {OPERATIONAL} {OFFLINE}\n")
        self.assertEqual(self.config.read_text(),
                         setup._config_text("vault.example.net", "admin@example.net", OFFLINE))
        self.assertTrue(self.marker.is_file())
        self.assertEqual(sorted(p.name for p in self.etc.iterdir()),
                         ["age-key.txt", "config.toml", "credentials-established", "secrets.sops.yaml"])

    def test_resumable_states_complete_without_replacing_an_existing_key(self):
        states = {
            "fresh": {},
            "both placeholders": {"config": install.CONFIG_TEMPLATE, "key": "", "encrypted": ""},
            "valid key, empty secrets": {"key": IDENTITY, "encrypted": ""},
            "valid key, absent secrets": {"key": IDENTITY},
        }
        for label, files in states.items():
            with self.subTest(state=label):
                for name, content in files.items():
                    self._seed(getattr(self, name), content)
                with mock.patch.object(setup.durability, "replace", wraps=setup.durability.replace) as publish:
                    code, output = self._main()
                self.assertEqual(code, 0, output)
                self._assert_complete()
                replaced_key = any(call.args[1] == self.key for call in publish.call_args_list)
                self.assertEqual(replaced_key, files.get("key", "") == "")
                for path in self.etc.iterdir():
                    path.unlink()

    def test_interruption_after_release_install_or_key_generation_resumes(self):
        for stage in ("release", "keygen", "encrypt"):
            with self.subTest(stage=stage):
                self.fail_at = stage
                self.assertEqual(self._main()[0], 1)
                self.assertFalse(self.marker.exists())
                if stage == "keygen":
                    self.assertEqual(self.key.read_text(), "", "partial identity must never be published")
                if stage == "encrypt":
                    self.assertEqual(self.key.read_text(), IDENTITY)
                    self.assertEqual(self.encrypted.read_text(), "")
                self.fail_at = None
                code, output = self._main()
                self.assertEqual(code, 0, output)
                self._assert_complete()
                for path in self.etc.iterdir():
                    path.unlink()

    def test_successful_rerun_is_idempotent_and_records_existing_custody(self):
        self.assertEqual(self._main()[0], 0)
        self.marker.unlink()
        before = self._snapshot()
        self.assertEqual(self._main()[0], 0)
        self.assertTrue(self.marker.is_file())
        self.marker.unlink()
        self.assertEqual(self._snapshot(), before)

    def test_refusals_happen_before_storage_mutation_and_change_nothing(self):
        operator_config = setup._config_text("vault.example.net", "admin@example.net", OFFLINE).replace(
            "signups_allowed = false", "signups_allowed = true")
        secrets_text = f"sops {OPERATIONAL} {OFFLINE}\n"
        cases = {
            "secrets without key": ({"key": "", "encrypted": secrets_text}, "without the operational identity"),
            "secrets with absent key": ({"encrypted": secrets_text}, "without the operational identity"),
            "corrupt key": ({"key": "truncated", "encrypted": ""}, "deriving Age recipient"),
            "corrupt secrets": ({"key": IDENTITY, "encrypted": "sops trunc"}, "validation failed"),
            "established, truncated secrets": (
                {"key": IDENTITY, "encrypted": "", "marker": "x"}, "refusing to regenerate"),
            "established, everything missing": ({"marker": "x"}, "refusing to regenerate"),
            "established, placeholders": (
                {"config": install.CONFIG_TEMPLATE, "key": "", "encrypted": "", "marker": "x"},
                "refusing to regenerate"),
            "operator config, truncated credentials": (
                {"config": operator_config, "key": "", "encrypted": ""}, "differs from requested"),
        }
        for label, (files, message) in cases.items():
            with self.subTest(case=label):
                for name, content in files.items():
                    self._seed(getattr(self, name), content)
                before = self._snapshot()
                code, output = self._main()
                self.assertEqual(code, 1)
                self.assertIn(message, output)
                self.provision.assert_not_called()
                self.assertEqual(self._snapshot(), before)
                for path in self.etc.iterdir():
                    path.unlink()

    def test_symlinked_or_wrong_mode_credentials_are_refused(self):
        for name in ("key", "encrypted"):
            for unsafe in ("symlink", "mode", "owner", "directory"):
                with self.subTest(name=name, unsafe=unsafe):
                    path = getattr(self, name)
                    self.etc.mkdir(exist_ok=True)
                    if unsafe == "symlink":
                        self._seed(self.etc / "target", "")
                        path.symlink_to(self.etc / "target")
                    elif unsafe == "directory":
                        path.mkdir()
                    else:
                        self._seed(path, "", 0o640 if unsafe == "mode" else 0o600)
                    owner = setup.CUSTODY_UID + 1 if unsafe == "owner" else setup.CUSTODY_UID
                    with mock.patch.object(setup, "CUSTODY_UID", owner):
                        code, output = self._main()
                    self.assertEqual(code, 1)
                    self.assertIn("mode 0600", output)
                    self.provision.assert_not_called()
                    for child in self.etc.iterdir():
                        child.rmdir() if child.is_dir() and not child.is_symlink() else child.unlink()

    def test_complete_credentials_with_missing_or_changed_config_refuse_before_storage(self):
        desired = setup._config_text("vault.example.net", "admin@example.net", OFFLINE)
        for config in (None, "", install.CONFIG_TEMPLATE,
                       desired.replace("signups_allowed = false", "signups_allowed = true")):
            with self.subTest(config=config):
                self._seed(self.key, IDENTITY)
                self._seed(self.encrypted, f"sops {OPERATIONAL} {OFFLINE}\n")
                self._seed(self.marker, "established")
                if config is not None:
                    self._seed(self.config, config)
                before = self._snapshot()
                code, output = self._main()
                self.assertEqual(code, 1, output)
                self.provision.assert_not_called()
                self.assertEqual(self._snapshot(), before)
                for path in self.etc.iterdir():
                    path.unlink()

    def test_unsafe_config_mode_refuses_before_storage(self):
        self._seed(self.config, install.CONFIG_TEMPLATE)
        self.config.chmod(0o644)
        before = self._snapshot()
        code, output = self._main()
        self.assertEqual(code, 1, output)
        self.assertIn("mode 0600", output)
        self.provision.assert_not_called()
        self.assertEqual(self._snapshot(), before)

    def test_modified_install_template_is_not_a_factory_placeholder(self):
        self._seed(self.config, install.CONFIG_TEMPLATE.replace("port = 587", "port = 465"))
        before = self._snapshot()
        code, output = self._main()
        self.assertEqual(code, 1, output)
        self.provision.assert_not_called()
        self.assertEqual(self._snapshot(), before)

    def test_existing_mutation_lock_refuses_setup_before_provisioning(self):
        with setup.cli.mutation_lock(self.lock):
            code, output = self._main()
        self.assertEqual(code, 1, output)
        self.assertIn("mutation", output)
        self.provision.assert_not_called()
        self.assertFalse(self.etc.exists())

    def test_frontend_generates_custody_only_while_first_run_is_unbound(self):
        setup_frontend._require_new_custody()
        for path, content in ((self.config, install.CONFIG_TEMPLATE), (self.encrypted, ""), (self.key, IDENTITY)):
            self._seed(path, content)
        setup_frontend._require_new_custody()
        operator_config = setup._config_text("vault.example.net", "admin@example.net", OFFLINE)
        for name, content in (("config", operator_config), ("encrypted", "sops x\n"), ("marker", "x")):
            with self.subTest(bound_by=name):
                path = getattr(self, name)
                previous = path.read_text() if path.exists() else None
                self._seed(path, content)
                with self.assertRaisesRegex(setup_frontend.SetupFrontendError, "--offline-recipient"):
                    setup_frontend._require_new_custody()
                path.unlink() if previous is None else self._seed(path, previous)


if __name__ == "__main__":
    unittest.main()
