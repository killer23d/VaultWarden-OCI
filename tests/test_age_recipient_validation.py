"""Shared native-Age public-recipient and destructive-entry gate tests."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import secrets, setup
from hybrid_recipients import OFFLINE, encode

VALID = OFFLINE
CLASSICAL = "age1nkmahzycghknrkt6ckxutv27jdfxzncjktk7k88r0zrdzeqyh3fsasqs0y"
ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def invalid_recipients():
    return [
        "", "age1pq1" + "q" * 1952, VALID[:-1] + "q", VALID[:-1],
        VALID + "q", VALID.upper(), " " + VALID, VALID + "\n",
        "AGE-SECRET-KEY-PQ-1FIXTURE", "ssh-ed25519 fixture",
        "age1plugin1fixture", CLASSICAL,
        encode(bytes([0x11]) * 1215),
        encode(bytes([0x11]) * 1217),
        encode(bytes([0x11]) * 1216, hrp="other"),
    ]


class RecipientTests(unittest.TestCase):
    def test_valid_and_malformed_values(self):
        self.assertEqual(secrets.validate_recipient(VALID), VALID)
        for index, value in enumerate([*invalid_recipients(), None, 123]):
            with self.subTest(case=index), self.assertRaisesRegex(secrets.SecretsError, "ML-KEM-768"):
                secrets.validate_recipient(value)

    def test_all_invalid_inputs_fail_before_provision_even_without_dry_run(self):
        base = ["install", "--domain", "vault.example.net", "--url", "https://vault.example.net",
                "--email", "admin@example.net", "--data-device", "/dev/fixture", "--auto", "--confirm-format"]
        host = SimpleNamespace(version="26.04", codename="resolute", architecture="arm64")
        with (
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(setup.install, "validate_host", return_value=host),
            mock.patch.object(setup, "_select_storage", return_value=setup.storage.StorageSelection("/dev/fixture", "/dev/fixture", "local", None, 123)),
            mock.patch.object(setup.storage, "provision") as provision,
            mock.patch.object(setup, "_install_dependencies") as dependencies,
            mock.patch.object(setup, "_install_release") as install,
            mock.patch.object(setup, "_ensure_age_identity") as identity,
            mock.patch.object(setup, "ensure_recovery_custody_tooling") as tooling,
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            factory = mock.Mock(return_value=VALID)
            for index, invalid in enumerate(invalid_recipients()):
                for form in (["--offline-recipient", invalid], [f"--offline-recipient={invalid}"]):
                    for mode in ([], ["--dry-run"]):
                        with self.subTest(case=index, mode=mode):
                            self.assertEqual(setup.main(base + form + mode, offline_recipient_factory=factory), 1)
            self.assertEqual(setup.main(base + ["--offline-recipient", VALID, "--dry-run"]), 0)
            for action in (provision, dependencies, install, identity, tooling, factory):
                action.assert_not_called()
            self.assertNotIn("AGE-SECRET-KEY-1FIXTURE", output.getvalue())

    def test_malformed_metadata_and_secret_creation_fail_closed(self):
        with tempfile.TemporaryDirectory() as work:
            doc = Path(work) / "secrets.yaml"
            doc.write_text("sops: {age: [{recipient: " + ("age1" + "b"*58) + "}]}")
            with self.assertRaises(secrets.SecretsError):
                secrets.encrypted_recipients(doc)
            with mock.patch.object(setup, "_must") as encryption:
                with self.assertRaises(secrets.SecretsError):
                    setup._ensure_secret_start(VALID, "age1" + "b"*58)
                with self.assertRaises(secrets.SecretsError):
                    setup._ensure_secret_start("age1" + "b"*58, VALID)
                encryption.assert_not_called()


if __name__ == "__main__":
    unittest.main()
