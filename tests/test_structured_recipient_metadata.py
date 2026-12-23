"""Local structured-parser experiment. No actual production credentials."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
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
