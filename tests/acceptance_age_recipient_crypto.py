#!/usr/bin/env python3
"""Actual native Age CLI and pinned SOPS interoperability, isolated fixture."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vaultwarden_oci import secrets, setup, update_versions
from test_age_recipient_validation import VALID, encode


def main() -> int:
    sops = Path(shutil.which("sops") or "/nonexistent")
    arch = update_versions.architecture_name()
    assert hashlib.sha256(sops.read_bytes()).hexdigest() == setup.SOPS_SHA256[arch], "unexpected SOPS binary"
    with tempfile.TemporaryDirectory(prefix="vwoci-recipient-crypto-") as directory:
        root = Path(directory)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SOPS_", "AGE_"))}
        env["HOME"] = str(root)
        env["XDG_CONFIG_HOME"] = str(root)
        def run(argv, *, payload=None, ok=True):
            result = subprocess.run(argv, input=payload, env=env, cwd=root,
                                    capture_output=True, timeout=30)
            assert (result.returncode == 0) == ok, f"unexpected {argv[0]} outcome"
            return result.stdout
        key = root / "fixture.key"
        run(["age-keygen", "-o", str(key)])
        recipient = run(["age-keygen", "-y", str(key)]).decode().strip()
        assert secrets.validate_recipient(recipient) == recipient
        payload = b'{"fixture":"recipient-validation"}\n'
        encrypted = run(["age", "-r", recipient], payload=payload)
        assert run(["age", "-d", "-i", str(key)], payload=encrypted) == payload
        # The static fixture key is valid for both actual implementations.
        run(["age", "-r", VALID], payload=payload)
        run(["sops", "--encrypt", "--age", VALID, "--input-type", "json",
             "--output-type", "yaml", "/dev/stdin"], payload=payload)
        wrong_checksum = recipient[:-1] + ("q" if recipient[-1] != "q" else "p")
        for invalid in ("age1" + "b"*58, wrong_checksum, recipient[:-1], encode(bytes(32))):
            try:
                secrets.validate_recipient(invalid)
            except secrets.SecretsError:
                pass
            else:
                raise AssertionError("malformed public recipient accepted")
            run(["age", "-r", invalid], payload=payload, ok=False)
            run(["sops", "--encrypt", "--age", invalid, "--input-type", "json",
                 "--output-type", "yaml", "/dev/stdin"], payload=payload, ok=False)
        env["SOPS_AGE_KEY_FILE"] = str(key)
        doc = root / "fixture.sops.yaml"
        doc.write_bytes(run(["sops", "--encrypt", "--age", recipient, "--input-type", "json",
                             "--output-type", "yaml", "/dev/stdin"], payload=payload))
        assert secrets.encrypted_recipients(doc) == {recipient}
        import json
        assert json.loads(run(["sops", "--decrypt", "--output-type", "json", str(doc)])) == json.loads(payload)
    print("PASS: actual Age and pinned SOPS X25519 recipient validation and encryption/decryption")
    from acceptance_secret_editor import main as edit_acceptance
    return edit_acceptance()


if __name__ == "__main__":
    raise SystemExit(main())
