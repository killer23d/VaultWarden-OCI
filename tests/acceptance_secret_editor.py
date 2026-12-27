#!/usr/bin/env python3
"""Actual pinned SOPS edit, explicit development rename and dual custody.

All credentials and both identities are synthetic, private temporary fixtures.
No installed paths, real operator credentials, or provider APIs are used.
"""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vaultwarden_oci import secrets, setup, update_versions


def main():
    binary = secrets.SOPS_BINARY
    assert hashlib.sha256(binary.read_bytes()).hexdigest() == setup.SOPS_SHA256[update_versions.architecture_name()]
    with tempfile.TemporaryDirectory(prefix="vwoci-secret-edit-") as directory:
        root = Path(directory)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SOPS_", "AGE_"))}
        env.update(HOME=directory, XDG_CONFIG_HOME=directory, TMPDIR=directory)

        def run(argv, payload=None, **extra):
            proc = subprocess.run(argv, input=payload, env={**env, **extra}, cwd=root, capture_output=True, text=True, timeout=45)
            assert proc.returncode == 0, f"{argv[0]} failed: exit {proc.returncode}"
            return proc.stdout

        key, offline_key = root / "operational.key", root / "offline.key"
        for identity in (key, offline_key):
            run([str(secrets.AGE_KEYGEN_BINARY), "-o", str(identity)])
        operational, offline = (
            run([str(secrets.AGE_KEYGEN_BINARY), "-y", str(identity)]).strip()
            for identity in (key, offline_key)
        )
        doc = root / "secrets.sops.yaml"
        paths = secrets.SecretPaths(encrypted=doc, age_key=key, root=root / "run")
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(setup, "ENCRYPTED", doc), mock.patch.object(setup, "AGE_KEY", key):
            setup._ensure_secret_start(operational, offline)
        initial = json.loads(run([str(binary), "--decrypt", "--output-type", "json", str(doc)], SOPS_AGE_KEY_FILE=str(key)))
        assert set(initial) == set(secrets.REQUIRED + secrets.OPTIONAL + secrets.TRANSIENT_ONLY)
        assert all(isinstance(v, str) for v in initial.values())
        assert secrets.encrypted_recipients(doc) == {operational, offline}

        # Establish a pre-release legacy document to exercise explicit migration.
        values = dict(initial, smtp_username="fixture", smtp_password='special : # " \\ Unicode 日本語 😀')
        values["cloudflare_api_token"] = "A"*40
        del values["cloudflare_dns_token"]
        doc.write_text(run([str(binary), "--encrypt", "--age", f"{operational},{offline}", "--input-type", "json", "--output-type", "yaml", "/dev/stdin"], json.dumps(values)))
        doc.chmod(0o600)
        before = doc.read_bytes()

        editor = root / "editor.py"
        editor.write_text("""import sys, yaml
from pathlib import Path
p = Path(sys.argv[-1])
text = p.read_text()
node = yaml.compose(text)
assert all(v.style == '"' for _, v in node.value)
mode = sys.argv[1]
if mode == 'rename':
    text = text.replace('cloudflare_api_token:', 'cloudflare_dns_token:', 1)
elif mode == 'both':
    text += 'cloudflare_api_token: "' + 'B'*40 + '"\\n'
elif mode == 'invalid':
    text = text.replace('smtp_username: "fixture"', 'smtp_username: ""')
elif mode == 'cancel':
    pass
else:
    raise SystemExit(2)
p.write_text(text)
""", encoding="utf-8")

        def edit(mode, ok):
            with mock.patch.dict(os.environ, {**env, "SOPS_EDITOR": shlex.join([sys.executable, str(editor), mode])}, clear=True):
                failed = False
                try:
                    secrets.edit_encrypted(
                        offline,
                        paths=paths,
                        editor=(str(binary),),
                        lock_path=root/"lock",
                    )
                except secrets.SecretsError:
                    failed = True
                assert failed != ok, f"unexpected editor outcome: {mode}"

        edit("cancel", False)
        assert doc.read_bytes() == before
        edit("rename", True)
        values["cloudflare_dns_token"] = values.pop("cloudflare_api_token")
        for identity in (key, offline_key):
            decrypted = json.loads(run([str(binary), "--decrypt", "--output-type", "json", str(doc)], SOPS_AGE_KEY_FILE=str(identity)))
            assert decrypted == values, "credential values changed during rename"
        assert secrets.encrypted_recipients(doc) == {operational, offline}
        assert doc.stat().st_mode & 0o777 == 0o600
        after = doc.read_bytes()
        for mode in ("both", "invalid", "cancel"):
            edit(mode, False)
            assert doc.read_bytes() == after, "rejected edit modified original ciphertext"
        assert not list(root.glob(".secrets-edit-*"))
    print("PASS: actual pinned SOPS creation, quoting, special characters, explicit rename, dual custody and rejection/atomicity")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
