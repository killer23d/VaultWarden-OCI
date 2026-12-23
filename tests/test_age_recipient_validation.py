"""Shared native-Age public-recipient and destructive-entry gate tests."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from vaultwarden_oci import secrets, setup

# Public X25519 fixture generated independently; no private counterpart retained.
VALID = "age1nkmahzycghknrkt6ckxutv27jdfxzncjktk7k88r0zrdzeqyh3fsasqs0y"
ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def encode(raw, *, padding=None, checksum_constant=1, hrp="age"):
    """Fixture encoder for structurally invalid but checksum-correct values."""
    bits = "".join(f"{byte:08b}" for byte in raw)
    bits += "0" * (-len(bits) % 5)
    groups = [int(bits[i:i+5], 2) for i in range(0, len(bits), 5)]
    if padding is not None:
        groups[-1] |= padding
    values = [ord(char) // 32 for char in hrp] + [0] + [ord(char) % 32 for char in hrp]
    chk = 1
    for digit in values + groups + [0] * 6:
        hi = chk >> 25
        chk = (chk & 0x1ffffff) * 32 ^ digit
        for bit, generator in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
            if hi & (1 << bit):
                chk ^= generator
    chk ^= checksum_constant
    return hrp + "1" + "".join(ALPHABET[n] for n in groups + [(chk >> i) & 31 for i in range(25, -1, -5)])


def invalid_recipients():
    raw = bytes(range(32))
    return [
        "", "age1" + "b" * 58, VALID[:-1] + "q", VALID[:-1],
        VALID + "q", VALID.upper(), " " + VALID, VALID + "\n",
        "AGE-SECRET-KEY-1FIXTURE", "ssh-ed25519 fixture", "age1plugin1fixture",
        encode(raw, padding=1), encode(raw, checksum_constant=0x2bc830a3),
        encode(raw, hrp="other"), encode(raw[:-1]), encode(raw + b"\0"),
        encode(bytes(32)), encode((1).to_bytes(32, "little")),
        encode((2**255 - 20).to_bytes(32, "little")),
        encode((2**255 - 19).to_bytes(32, "little")),
        encode(bytes.fromhex("e0eb7a7c3b41b8ae1656e3faf19fc46ada098deb9c32b1fd866205165f49b800")),
        encode(bytes.fromhex("5f9c95bca3508c24b1d0b1559c83ef5b04445cc4581c8e86d8224eddd09f1157")),
    ]


class RecipientTests(unittest.TestCase):
    def test_valid_and_malformed_values(self):
        self.assertEqual(secrets.validate_recipient(VALID), VALID)
        self.assertEqual(secrets.validate_recipient(encode(bytes(range(32)))), encode(bytes(range(32))))
        for index, value in enumerate([*invalid_recipients(), None, 123]):
            with self.subTest(case=index), self.assertRaisesRegex(secrets.SecretsError, "Age X25519"):
                secrets.validate_recipient(value)

    def test_all_invalid_inputs_fail_before_provision_even_without_dry_run(self):
        base = ["install", "--domain", "vault.example.net", "--url", "https://vault.example.net",
                "--email", "admin@example.net", "--data-device", "/dev/fixture", "--auto", "--confirm-format"]
        host = SimpleNamespace(version="26.04", codename="resolute", architecture="arm64")
        with (
            mock.patch.object(setup.os, "geteuid", return_value=0),
            mock.patch.object(setup.install, "validate_host", return_value=host),
            mock.patch.object(setup, "_select_storage", return_value="/dev/fixture"),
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
