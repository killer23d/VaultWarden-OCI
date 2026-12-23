"""Focused credential display, schema admission and editor redaction tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import yaml

from vaultwarden_oci import cli, secrets


class CredentialEditorTests(unittest.TestCase):
    def test_flat_strings_quote_without_changing_values_or_comments(self):
        source = 'smtp_username: user # comment\nsmtp_password: \'a: # " \\\\ 日本語 😀\'\ncloudflare_dns_token: ""\nemail_api_token: "false"\n'
        rendered = secrets._quoted_credential_yaml(source)
        self.assertEqual(yaml.safe_load(rendered), yaml.safe_load(source))
        self.assertIn('# comment', rendered)
        self.assertTrue(all(value.style == '"' for _, value in yaml.compose(rendered).value))

    def test_rejects_ciphertext_metadata_duplicates_ambiguous_keys_and_non_strings(self):
        cases = (
            'smtp_password: "sensitive-fixture"\nsmtp_password: "other"\n',
            'cloudflare_api_token: "sensitive-fixture"\ncloudflare_dns_token: "other"\n',
            'smtp_password: sensitive-fixture\nsops: {}\n',
            'smtp_password: false\n',
            'smtp_password: &secret "sensitive-fixture"\nsmtp_username: *secret\n',
            'smtp_password: "sensitive-fixture\n',
        )
        for raw in cases:
            with self.subTest(case=cases.index(raw)), self.assertRaises(secrets.SecretsError) as error:
                secrets._quoted_credential_yaml(raw)
            self.assertNotIn("sensitive-fixture", str(error.exception))

    def test_legacy_requires_explicit_rename_and_both_keys_are_rejected(self):
        values = {"smtp_username": "user", "smtp_password": "password", "cloudflare_api_token": "A"*40}
        for mixed in (False, True):
            if mixed:
                values["cloudflare_dns_token"] = "B"*40
            def runner(argv, **kwargs):
                return cli.CommandResult(tuple(argv), "success", 0, json.dumps(values), "")
            with self.assertRaisesRegex(secrets.SecretsError, "ambiguous" if mixed else "rename"):
                secrets.decrypt(runner=runner)

    def test_decrypt_rejects_duplicate_json_keys_without_echo(self):
        def runner(argv, **kwargs):
            return cli.CommandResult(tuple(argv), "success", 0,
                                     '{"smtp_password":"sensitive-fixture","smtp_password":"other"}', "")
        with self.assertRaisesRegex(secrets.SecretsError, "ambiguous") as error:
            secrets.decrypt(runner=runner)
        self.assertNotIn("sensitive-fixture", str(error.exception))

    def test_read_only_editor_result_is_cancellation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "plain.yaml"
            path.write_text("smtp_username: user\n", encoding="utf-8")
            path.chmod(0o600)
            with mock.patch.object(secrets.subprocess, "run", return_value=mock.Mock(returncode=0)):
                self.assertEqual(secrets._run_plaintext_editor(path, ["editor"]), 1)
            self.assertEqual(path.read_text(), 'smtp_username: "user"\n')
