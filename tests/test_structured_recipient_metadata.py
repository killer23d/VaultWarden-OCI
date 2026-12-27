"""Local structured-parser experiment. No actual production credentials."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest import mock

from vaultwarden_oci.cli import CommandResult
from vaultwarden_oci import secrets
from test_recovery import OPERATIONAL, OFFLINE

class StructuredRecipientMetadataTests(TestCase):
    def read(self,text):
        with TemporaryDirectory() as td:
            p=Path(td)/"synthetic.sops.yaml";p.write_text(text)
            return secrets.encrypted_recipients(p)

    def test_plain_single_double_and_inline_valid_yaml(self):
        for quote in ("",'"',"'"):
            with self.subTest(quote=quote):
                self.assertEqual(self.read(f"sops:\n  age:\n    - recipient: {quote}{OPERATIONAL}{quote}\n    - recipient: {quote}{OFFLINE}{quote}\n"),{OPERATIONAL,OFFLINE})
        self.assertEqual(self.read(f"sops: {{age: [{{recipient: '{OPERATIONAL}'}}, {{recipient: '{OFFLINE}'}}]}}"),{OPERATIONAL,OFFLINE})

    def test_application_decoy_never_counts_as_custody(self):
        self.assertEqual(self.read(f"application:\n  recipient: {OFFLINE}\nsops:\n  age:\n    - recipient: {OPERATIONAL}\n"),{OPERATIONAL})

    def test_duplicate_metadata_or_recipient_rejected(self):
        for text in (f"sops:\n  age: [{{recipient: {OPERATIONAL}}}]\nsops:\n  age: [{{recipient: {OFFLINE}}}]",
                     f"sops: {{age: [{{recipient: {OPERATIONAL}, recipient: {OFFLINE}}}]}}",
                     f"sops: {{age: [{{recipient: {OPERATIONAL}}}, {{recipient: {OPERATIONAL}}}]}}"):
            with self.subTest(text=text),self.assertRaises(secrets.SecretsError):
                self.read(text)

    def test_malformed_or_non_age_metadata_fails_closed(self):
        for text in ("sops: [", "sops: {age: [false]}", "sops: {age: [{recipient: 123}]}", "sops: {age: [{recipient: wrong}]}", "sops: {}"):
            with self.subTest(text=text),self.assertRaises(secrets.SecretsError):
                self.read(text)

    def test_exact_hybrid_stanzas_are_required_and_inspected(self):
        evidence = json.dumps({
            "version": "age-encryption.org/v1",
            "postquantum": "yes",
            "stanza_types": ["mlkem768x25519"],
        })

        def runner(argv, **kwargs):
            del kwargs
            self.assertEqual(Path(argv[0]), secrets.AGE_INSPECT_BINARY)
            return CommandResult(tuple(argv), "success", 0, evidence, "")

        with TemporaryDirectory() as directory:
            path = Path(directory) / "secrets.sops.yaml"
            path.write_text(
                "sops:\n  age:\n"
                f"    - recipient: {OPERATIONAL}\n      enc: 'armored-operational'\n"
                f"    - recipient: {OFFLINE}\n      enc: 'armored-offline'\n",
                encoding="utf-8",
            )
            self.assertEqual(
                secrets.validate_hybrid_sops(
                    path, {OPERATIONAL, OFFLINE}, runner=runner
                ),
                {OPERATIONAL, OFFLINE},
            )
            with self.assertRaisesRegex(secrets.SecretsError, "exactly"):
                secrets.validate_hybrid_sops(path, {OPERATIONAL}, runner=runner)

            path.write_text(
                path.read_text(encoding="utf-8")
                + f"    - recipient: {OPERATIONAL}\n      enc: 'duplicate'\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(secrets.SecretsError, "duplicate"):
                secrets.validate_hybrid_sops(
                    path, {OPERATIONAL, OFFLINE}, runner=runner
                )

    def test_non_postquantum_stanza_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "secrets.sops.yaml"
            path.write_text(
                "sops:\n  age:\n"
                f"    - recipient: {OPERATIONAL}\n      enc: fixture\n"
                f"    - recipient: {OFFLINE}\n      enc: fixture\n",
                encoding="utf-8",
            )
            result = CommandResult(
                ("age-inspect",), "success", 0,
                '{"version":"age-encryption.org/v1","postquantum":"no",'
                '"stanza_types":["X25519"]}',
                "",
            )
            with self.assertRaisesRegex(secrets.SecretsError, "hybrid Age ciphertext"):
                secrets.validate_hybrid_sops(
                    path, {OPERATIONAL, OFFLINE}, runner=lambda *_args, **_kwargs: result
                )
