"""Offline synthetic guards only; never open SSH or touch native resources."""
import hashlib
import json
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "development/modernization/native"
CHECK = runpy.run_path(str(NATIVE / "native-checkpoint.py"))
Hold = CHECK["Hold"]


def host(role, n):
    return dict(hostname=f"test-{n}", instance_id=f"ocid1.instance.test{n}",
                boot_volume_id=f"ocid1.bootvolume.test{n}", data_volume_id=f"ocid1.volume.test{n}",
                machine_id=f"{n:032x}", data_device=f"/dev/disk/by-id/test{n}",
                boot_device="/dev/test-root", transport="local" if role in {"P", "RP"} else "iscsi",
                ssh_address=f"ubuntu@test-{n}", source="/home/ubuntu/test")


class NativePreparationTests(unittest.TestCase):
    def test_approval_identity_transport_and_duplicates(self):
        approval = dict(authorization="DISPOSABLE-PSM-NATIVE-ONLY",
                        hosts={role: host(role, n) for n, role in enumerate(("P", "I", "RP", "RI"), 1)})
        self.assertEqual(set(CHECK["approved_hosts"](approval, historical=True)), {"P", "I", "RP", "RI"})
        with self.assertRaises(Hold):
            CHECK["approved_hosts"](approval)
        self.assertEqual(set(CHECK["approved_hosts"]({**approval, "hosts": {k: approval["hosts"][k] for k in ("P", "I")}})), {"P", "I"})
        for field in ("data_volume_id", "boot_volume_id", "instance_id", "machine_id", "hostname", "transport"):
            with self.subTest(field=field):
                original = approval["hosts"]["I"][field]
                approval["hosts"]["I"][field] = approval["hosts"]["P"][field]
                with self.assertRaises(Hold):
                    CHECK["approved_hosts"](approval, historical=True)
                approval["hosts"]["I"][field] = original

    def test_prior_scope_and_no_unclosed_advance(self):
        prior = dict(batch="A", candidate="a", approval_sha256="b", disposition="PASS_SCOPED")
        CHECK["next_batch"]("B", prior, "a", "b")
        for field, value in (("candidate", "c"), ("approval_sha256", "c"), ("batch", "C"),
                             ("disposition", "HOLD"), ("disposition", "HOLD_OPERATOR_CASES")):
            with self.subTest(field=field, value=value):
                with self.assertRaises(Hold):
                    CHECK["next_batch"]("B", {**prior, field: value}, "a", "b")

    def test_evidence_checksum_and_unlisted_entry_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            entry = folder / "receipt.txt"
            entry.write_text("synthetic only\n")
            entry.chmod(0o600)
            pin = CHECK["manifest"](folder)
            (folder / "SHA256SUMS").chmod(0o600)
            CHECK["verify_manifest"](folder, pin)
            extra = folder / "unlisted.txt"
            extra.touch(mode=0o600)
            with self.assertRaises(Hold):
                CHECK["verify_manifest"](folder, pin)
            extra.unlink()
            entry.write_text("changed\n")
            with self.assertRaises(Hold):
                CHECK["verify_manifest"](folder, pin)

    def test_case_reconciliation_never_promotes_unknown_to_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            receipt = folder / "fixture.json"
            receipt.write_text(json.dumps({"synthetic": True}) + "\n")
            receipt.chmod(0o600)
            pin = hashlib.sha256(receipt.read_bytes()).hexdigest()
            begin = dict(candidate="a", tree="b", approval_sha256="c", artifact_sha256="d")
            rows = {name: dict(status="PASS", file=receipt.name, sha256=pin) for name in CHECK["CASES"]["C"]}
            self.assertEqual(CHECK["reconcile"]("C", rows, begin, folder)["disposition"], "PASS_SCOPED")
            rows["C2"]["status"] = "UNKNOWN"
            result = CHECK["reconcile"]("C", rows, begin, folder)
            self.assertEqual(result["disposition"], "REVIEW_REQUIRED")
            self.assertTrue(result["prior_limitation"])
            rows["S2"]["status"] = "NOT RUN"
            self.assertEqual(CHECK["reconcile"]("C", rows, begin, folder)["disposition"], "HOLD")
            rows["S2"]["status"] = "PASS"
            rows["C2"]["sha256"] = "0" * 64
            with self.assertRaises(Hold):
                CHECK["reconcile"]("C", rows, begin, folder)
            final = {name: dict(status="PASS", file=receipt.name, sha256=pin) for name in CHECK["CASES"]["G"]}
            self.assertEqual(CHECK["reconcile"]("G", final, {**begin, "prior_limitation": True}, folder)["disposition"], "HOLD")

    def test_manifest_pins_all_instruments(self):
        actual = {}
        for line in (NATIVE / "INSTRUMENTS.sha256").read_text().splitlines():
            digest, name = line.split("  ")
            actual[name] = digest
        expected = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in NATIVE.iterdir() if p.suffix in {".sh", ".py"}}
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
