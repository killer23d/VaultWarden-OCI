"""Focused security regressions for native hybrid Age/SOPS custody."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import recovery, secrets, setup
from vaultwarden_oci.cli import CommandResult
from test_recovery import FakeRunner, OFFLINE, OPERATIONAL, NEW_OPERATIONAL, make_paths, seed, sops_text


class HybridCustodyTests(unittest.TestCase):
    def test_alternate_or_ambiguous_key_providers_refused_before_inspection(self):
        with tempfile.TemporaryDirectory() as directory:
            document = Path(directory) / "secrets.yaml"
            for metadata in ("kms: [{arn: fixture}]", "pgp: [{fp: fixture}]",
                             "key_groups: [{age: []}]", "shamir_threshold: 1",
                             "hckms: [{key_id: fixture}]", "hc_vault: [{enc: fixture}]",
                             "azure_kv: [{enc: fixture}]", "KMS: [{enc: fixture}]"):
                with self.subTest(metadata=metadata):
                    document.write_text(sops_text(OPERATIONAL, OFFLINE) + f"  {metadata}\n")
                    inspector = mock.Mock()
                    with self.assertRaises(secrets.SecretsError):
                        secrets.validate_hybrid_sops(document, {OPERATIONAL, OFFLINE}, runner=inspector)
                    inspector.assert_not_called()
            document.write_text(sops_text(OPERATIONAL, OFFLINE, NEW_OPERATIONAL))
            with self.assertRaisesRegex(secrets.SecretsError, "exactly"):
                secrets.validate_hybrid_sops(document, {OPERATIONAL, OFFLINE}, runner=mock.Mock())

    def test_inspection_requires_exact_native_single_stanza_and_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "fixture.age"
            artifact.write_bytes(b"explicit-inspector-fixture")
            for observed in ("invalid", "[]",
                             json.dumps({"postquantum": "yes", "version": "age-encryption.org/v1"}),
                             json.dumps({"postquantum": "yes", "version": "age-encryption.org/v1",
                                         "stanza_types": ["mlkem768x25519", "mlkem768x25519"]}),
                             json.dumps({"postquantum": "no", "version": "age-encryption.org/v1",
                                         "stanza_types": ["X25519"]})):
                with self.subTest(observed=observed), self.assertRaises(secrets.SecretsError):
                    secrets.inspect_hybrid_ciphertext(artifact, runner=lambda argv: CommandResult(
                        tuple(argv), "success", 0, observed, ""))
            with self.assertRaises(secrets.SecretsError):
                secrets.inspect_hybrid_ciphertext(artifact, runner=lambda argv: CommandResult(
                    tuple(argv), "nonzero", 1, "", "private fixture"))

    def test_classical_artifact_refused_before_remote_contact(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "classical.vwrec"
            artifact.write_bytes(b"age-encryption.org/v1\n-> X25519 " + b"x" * 100)
            runner = FakeRunner()
            with self.assertRaisesRegex(recovery.RecoveryError, "hybrid"):
                recovery._verify_age_artifact(artifact, runner=runner)
            self.assertEqual(runner.calls, [(str(secrets.AGE_INSPECT_BINARY), "--json", str(artifact))])

    def test_invalid_generated_ciphertext_never_published(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = make_paths(Path(directory))
            seed(paths)

            class ClassicalEncryption(FakeRunner):
                def __call__(self, argv, **kwargs):
                    if tuple(argv[:2]) == (str(secrets.AGE_BINARY), "--encrypt"):
                        self.calls.append(tuple(argv))
                        out = Path(argv[argv.index("--output") + 1])
                        out.write_bytes(b"age-encryption.org/v1\n-> X25519 " + b"x" * 100)
                        return CommandResult(tuple(argv), "success", 0, "", "")
                    return super().__call__(argv, **kwargs)

            runner = ClassicalEncryption()
            with self.assertRaisesRegex(recovery.RecoveryError, "hybrid"):
                recovery.create_recovery(OFFLINE, paths=paths, runner=runner, remote="offsite:recovery")
            self.assertFalse(list(paths.backups.glob("*.vwrec")))
            self.assertFalse(list(paths.backups.glob("*.partial")))
            self.assertFalse(paths.state_file.exists())
            self.assertFalse(any(c[:2] == ("rclone", "copyto") for c in runner.calls))

    def test_sops_environment_disables_ambient_key_and_config_discovery(self):
        with mock.patch.dict(os.environ, {"SOPS_AGE_KEY": "private-fixture",
                                         "SOPS_AGE_KEY_CMD": "bad-command",
                                         "SOPS_AGE_SSH_PRIVATE_KEY_FILE": "/wrong",
                                         "SOPS_CONFIG": "/wrong", "AGE_PASSPHRASE": "fixture",
                                         "HOME": "/wrong", "XDG_CONFIG_HOME": "/wrong"}):
            with secrets.sops_environment(Path("/intended/key")) as env:
                self.assertEqual(env["SOPS_AGE_KEY_FILE"], "/intended/key")
                for key in ("SOPS_AGE_KEY", "SOPS_AGE_KEY_CMD", "SOPS_AGE_SSH_PRIVATE_KEY_FILE", "AGE_PASSPHRASE"):
                    self.assertNotIn(key, env)
                home = Path(env["HOME"])
                self.assertEqual(env["XDG_CONFIG_HOME"], str(home))
                self.assertEqual(home.stat().st_mode & 0o777, 0o700)
                self.assertEqual(Path(env["SOPS_CONFIG"]).read_text(), "{}\n")
            self.assertFalse(home.exists())

    def test_unverified_managed_tool_never_executes(self):
        with mock.patch.object(setup, "_verified_binary", return_value=False), \
                mock.patch.object(secrets, "run_command") as launch:
            result = secrets.run_crypto([str(secrets.AGE_BINARY), "--version"], runner=launch)
            self.assertFalse(result.ok)
            self.assertEqual(result.kind, "unverified_crypto_tool")
            launch.assert_not_called()

    def test_invalid_initial_encrypted_candidate_never_replaces_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "secrets.sops.yaml"
            with mock.patch.object(setup, "ENCRYPTED", target), \
                    mock.patch.object(secrets, "validate_recipient_with_tool"), \
                    mock.patch.object(setup, "_must", return_value=mock.Mock(stdout="invalid")), \
                    mock.patch.object(setup, "_validate_existing_secrets",
                                      side_effect=secrets.SecretsError("invalid hybrid custody")):
                with self.assertRaisesRegex(secrets.SecretsError, "invalid hybrid"):
                    setup._ensure_secret_start(OPERATIONAL, OFFLINE)
            self.assertFalse(target.exists())
            self.assertFalse(list(target.parent.iterdir()))
