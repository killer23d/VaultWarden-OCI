#!/usr/bin/env python3
"""Actual native Age CLI and pinned SOPS interoperability, isolated fixture."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vaultwarden_oci import secrets, setup, update_versions
from vaultwarden_oci.cli import CommandResult
from test_age_recipient_validation import CLASSICAL


def main() -> int:
    sops = secrets.SOPS_BINARY
    arch = update_versions.architecture_name()
    assert hashlib.sha256(sops.read_bytes()).hexdigest() == setup.SOPS_SHA256[arch], "unexpected SOPS binary"
    expected_age = setup.AGE_ASSETS[arch]
    for name, binary in (
        ("age", secrets.AGE_BINARY),
        ("age-keygen", secrets.AGE_KEYGEN_BINARY),
        ("age-inspect", secrets.AGE_INSPECT_BINARY),
    ):
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == expected_age[name], (
            f"unexpected Age {name} binary"
        )
    with tempfile.TemporaryDirectory(prefix="vwoci-recipient-crypto-") as directory:
        root = Path(directory)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SOPS_", "AGE_"))}
        env["HOME"] = str(root)
        env["XDG_CONFIG_HOME"] = str(root)
        def run(argv, *, payload=None, ok=True, env_override=None):
            result = subprocess.run(argv, input=payload, env=env_override or env, cwd=root,
                                    capture_output=True, timeout=30)
            assert (result.returncode == 0) == ok, f"unexpected {argv[0]} outcome"
            return result.stdout
        operational_key = root / "operational.key"
        offline_key = root / "offline.key"
        wrong_key = root / "wrong.key"
        for key in (operational_key, offline_key, wrong_key):
            run([str(secrets.AGE_KEYGEN_BINARY), "-o", str(key)])
        operational = run([
            str(secrets.AGE_KEYGEN_BINARY), "-y", str(operational_key)
        ]).decode().strip()
        offline = run([
            str(secrets.AGE_KEYGEN_BINARY), "-y", str(offline_key)
        ]).decode().strip()
        assert operational != offline
        assert secrets.validate_recipient(operational) == operational
        assert secrets.validate_recipient(offline) == offline
        payload = b'{"fixture":"recipient-validation"}\n'
        encrypted = run([str(secrets.AGE_BINARY), "-r", offline], payload=payload)
        inspect = json.loads(run([
            str(secrets.AGE_INSPECT_BINARY), "--json", "-"
        ], payload=encrypted))
        assert inspect["postquantum"] == "yes"
        assert inspect["stanza_types"] == ["mlkem768x25519"]
        assert run([
            str(secrets.AGE_BINARY), "-d", "-i", str(offline_key)
        ], payload=encrypted) == payload
        run([
            str(secrets.AGE_BINARY), "-d", "-i", str(wrong_key)
        ], payload=encrypted, ok=False)
        wrong_checksum = offline[:-1] + ("q" if offline[-1] != "q" else "p")
        for invalid in (CLASSICAL, wrong_checksum, offline[:-1]):
            try:
                secrets.validate_recipient(invalid)
            except secrets.SecretsError:
                pass
            else:
                raise AssertionError("malformed public recipient accepted")
            if invalid != CLASSICAL:
                run([str(secrets.AGE_BINARY), "-r", invalid], payload=payload, ok=False)
                run([str(sops), "--encrypt", "--age", invalid, "--input-type", "json",
                     "--output-type", "yaml", "/dev/stdin"], payload=payload, ok=False)
        doc = root / "fixture.sops.yaml"
        doc.write_bytes(run([str(sops), "--encrypt", "--age", f"{operational},{offline}", "--input-type", "json",
                             "--output-type", "yaml", "/dev/stdin"], payload=payload))
        assert secrets.encrypted_recipients(doc) == {operational, offline}
        assert secrets.validate_hybrid_sops(
            doc,
            {operational, offline},
            runner=lambda argv, **_kwargs: (
                CommandResult(
                    tuple(argv), "success", 0,
                    run([str(secrets.AGE_INSPECT_BINARY), "--json", argv[-1]]).decode(),
                    "",
                )
            ),
        ) == {operational, offline}
        for key in (operational_key, offline_key):
            local = dict(env)
            local["SOPS_AGE_KEY_FILE"] = str(key)
            assert json.loads(
                run([str(sops), "--decrypt", "--output-type", "json", str(doc)], env_override=local)
            ) == json.loads(payload)
        classical_key = root / "classical.key"
        run([str(secrets.AGE_KEYGEN_BINARY), "-pq=false", "-o", str(classical_key)])
        classical = run([str(secrets.AGE_KEYGEN_BINARY), "-y", str(classical_key)]).decode().strip()
        classical_file = root / "classical.age"
        classical_file.write_bytes(run([str(secrets.AGE_BINARY), "-r", classical], payload=payload))
        try:
            secrets.inspect_hybrid_ciphertext(classical_file)
        except secrets.SecretsError:
            pass
        else:
            raise AssertionError("actual classical recovery ciphertext accepted")
        mixed = yaml.safe_load(run([str(sops), "--encrypt", "--age", f"{classical},{offline}",
                                   "--input-type", "json", "--output-type", "yaml", "/dev/stdin"],
                                   payload=payload))
        for entry in mixed["sops"]["age"]:
            if entry["recipient"] == classical:
                entry["recipient"] = operational
        mixed_path = root / "relabeled.sops.yaml"
        mixed_path.write_text(yaml.safe_dump(mixed), encoding="utf-8")
        try:
            secrets.validate_hybrid_sops(mixed_path, {operational, offline})
        except secrets.SecretsError:
            pass
        else:
            raise AssertionError("classical encrypted SOPS data key accepted under hybrid metadata")
        # A wrong explicitly selected identity cannot use ambient key-file/key-command sources.
        with mock.patch.dict(os.environ, {"SOPS_AGE_KEY_FILE": str(offline_key),
                                         "SOPS_AGE_KEY_CMD": "false"}, clear=False):
            with secrets.sops_environment(wrong_key) as isolated:
                wrong = secrets.run_crypto([str(sops), "--decrypt", "--output-type", "json", str(doc)],
                                           env=isolated)
                assert not wrong.ok, "ambient identity satisfied explicit wrong-key custody"
        wrong_env = dict(env)
        wrong_env["SOPS_AGE_KEY_FILE"] = str(wrong_key)
        run([str(sops), "--decrypt", "--output-type", "json", str(doc)],
            env_override=wrong_env, ok=False)
    print("PASS: actual Age 1.4 and pinned SOPS 3.13.3 hybrid custody")
    from acceptance_secret_editor import main as edit_acceptance
    return edit_acceptance()


if __name__ == "__main__":
    raise SystemExit(main())
