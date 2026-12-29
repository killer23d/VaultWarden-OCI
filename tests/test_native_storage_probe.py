"""Tests for sanitized native probe output and truthful comparison verdicts."""
import contextlib
import io
import json
import os
import runpy
import stat
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROBE = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                           "development/modernization/native/native-storage-probe.py"))
G = PROBE["main"].__globals__
ROOT = PROBE["ROOT"]
ALIAS = PROBE["ALIAS"]
UUID = "f35ba206-998a-4afc-9f03-9bea127ebce6"


class NativeStorageProbeTests(unittest.TestCase):
    def test_error_redaction(self):
        error = RuntimeError("unexpected command stderr PRIVATE-CREDENTIAL=/private/path")
        self.assertNotIn("PRIVATE-CREDENTIAL", PROBE["safe_error"](error, "/x"))
        self.assertNotIn("/private/path", PROBE["safe_error"](error, "/x"))
        for message in (PROBE["ORIGINAL_ERROR"], PROBE["PREVIOUS_ERROR"],
                        PROBE["PREVIOUS_ERROR"] + " (self, row 5: filesystem_root)"):
            self.assertEqual(PROBE["safe_error"](RuntimeError(message), "/x"), message)
        self.assertEqual(PROBE["safe_error"](RuntimeError("mismatch (alias.inode)"), "/x"),
                         "storage_topology_predicate=alias.inode")

    def compare(self, results, targets=None):
        if targets is None:
            targets = [ROOT, ALIAS]
        row = {"blockdevices": [{"path": "/dev/fixture", "ro": False, "mountpoints": targets}]}
        fake_stat = SimpleNamespace(st_mode=stat.S_IFBLK, st_rdev=os.makedev(8, 16))
        with (
            patch.object(sys, "argv", ["probe", "original", "previous", "corrected", UUID]),
            patch.object(os, "stat", return_value=fake_stat),
            patch.dict(G, {"read_tables": lambda _: {"1": "fixture", "self": "fixture"},
                           "diagnose_stats": lambda: None, "run_verifier": lambda label, *_: results[label]}),
            patch.object(PROBE["subprocess"], "check_output", side_effect=["/dev/fixture", json.dumps(row).encode()]),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            rc = PROBE["main"]()
        return rc, output.getvalue()

    def test_pass_requires_all_three_exact_verdicts(self):
        results = {"original": (1, PROBE["ORIGINAL_ERROR"]),
                   "psm04i": (1, PROBE["PREVIOUS_ERROR"]),
                   "corrected": (0, "verified_identity_match")}
        rc, log = self.compare(results)
        self.assertEqual(rc, 0)
        self.assertIn("PROBE_PREDICATE=PASS", log)
        for label in ("original", "psm04i", "corrected"):
            mutated = dict(results, **{label: (1, "different_error")})
            rc, log = self.compare(mutated)
            self.assertNotEqual(rc, 0)
            self.assertNotIn("PROBE_PREDICATE=PASS", log)

    def test_unexpected_mount_shape_stops_before_verifiers(self):
        rc, log = self.compare({}, [ROOT])
        self.assertEqual(rc, 2)
        self.assertIn("PROBE_PREDICATE=native_lsblk_shape", log)

    def test_structural_diagnostics_hide_unrelated_paths_and_options(self):
        host = ("1 2 8:16 / " + ROOT + " rw shared:1 - ext4 /dev/sdb rw\n"
                "3 2 0:4 net:[1234] /private/secret-name rw - nsfs nsfs rw,private-secret-option\n")
        with patch.object(Path, "read_bytes", return_value=host.encode()), contextlib.redirect_stdout(io.StringIO()) as out:
            PROBE["read_tables"]((8, 16))
        self.assertIn("nsfs_handles=1", out.getvalue())
        self.assertNotIn("secret-name", out.getvalue())
        self.assertNotIn("private-secret-option", out.getvalue())
        self.assertNotIn("/dev/sdb", out.getvalue())


if __name__ == "__main__":
    unittest.main()
