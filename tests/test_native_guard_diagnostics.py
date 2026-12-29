"""Guard rejection receipts are actionable and never relay private command output."""
from __future__ import annotations

import contextlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

NATIVE = Path(__file__).resolve().parents[1] / "development/modernization/native"
CHECK = runpy.run_path(str(NATIVE / "native-checkpoint.py"))
GUARD = runpy.run_path(str(NATIVE / "native-host-guard.py"))


class GuardDiagnosticsTests(unittest.TestCase):
    def response(self, row, rc=2):
        return subprocess.CompletedProcess([], rc, json.dumps(row).encode(), b"PRIVATE-STDERR")

    def invoke(self, response):
        with patch.object(subprocess, "run", return_value=response) as runner:
            try:
                return CHECK["guard_command"](["ssh", "PRIVATE-ARGUMENT"], input_bytes=b"PRIVATE-INPUT")
            finally:
                self.assertEqual(runner.call_args.kwargs["stderr"], subprocess.DEVNULL)

    def test_storage_predicate_is_forwarded_without_raw_output(self):
        row = dict(verdict="HOLD", reason="StorageError", operation="storage_preflight",
                   predicate="mountpoints_targets")
        with self.assertRaisesRegex(CHECK["Hold"], r"operation=storage_preflight reason=StorageError predicate=mountpoints_targets") as ctx:
            self.invoke(self.response(row))
        self.assertNotIn("PRIVATE", str(ctx.exception))

    def test_unknown_or_malformed_remote_rejection_is_not_echoed(self):
        valid = dict(verdict="HOLD", reason="StorageError", operation="storage_preflight",
                     predicate="selected_read_only")
        for row in (dict(valid, operation="PRIVATE-OP"), dict(valid, predicate="PRIVATE-PRED"),
                    dict(valid, extra="PRIVATE-DATA"), dict(valid, predicate=[]),
                    dict(valid, operation="fresh_host"), ["PRIVATE-ARRAY"]):
            with self.subTest(row=row), self.assertRaisesRegex(CHECK["Hold"], "no recognized rejection receipt") as ctx:
                self.invoke(self.response(row))
            self.assertNotIn("PRIVATE", str(ctx.exception))
        with self.assertRaisesRegex(CHECK["Hold"], "reason=unclassified") as ctx:
            self.invoke(self.response(dict(valid, reason="PRIVATE-REASON")))
        self.assertNotIn("PRIVATE", str(ctx.exception))

    def test_transport_failure_and_oversized_response(self):
        with self.assertRaisesRegex(CHECK["Hold"], "exit=255"):
            self.invoke(self.response({"private": "PRIVATE"}, rc=255))
        with self.assertRaisesRegex(CHECK["Hold"], "response exceeded limit"):
            self.invoke(subprocess.CompletedProcess([], 2, b"x"*16385, b""))
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["PRIVATE"], 1)):
            with self.assertRaisesRegex(CHECK["Hold"], "transport unavailable or timed out") as ctx:
                CHECK["guard_command"](["ssh"], input_bytes=b"")
            self.assertNotIn("PRIVATE", str(ctx.exception))

    def test_success_bytes_unchanged(self):
        ok = self.response({"verdict": "PASS_SCOPED"}, rc=0)
        self.assertEqual(self.invoke(ok), ok.stdout)

    def test_actual_guard_reports_failed_operation_without_path(self):
        with tempfile.TemporaryDirectory(prefix="PRIVATE-GUARD-") as directory:
            argv = ["native-host-guard.py", "--host-json", json.dumps({"source": directory}),
                    "--candidate", "a"*40, "--tree", "b"*40, "--console-sha256", "c"*64, "--mode", "blank"]
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(GUARD["main"](), 2)
            self.assertEqual(json.loads(out.getvalue()), dict(verdict="HOLD", reason="FileNotFoundError",
                            operation="companion_integrity", predicate=None))
            self.assertNotIn("PRIVATE", out.getvalue())
