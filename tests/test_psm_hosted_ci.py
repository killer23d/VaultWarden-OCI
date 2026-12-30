"""Read-only hosted qualification parser fixtures; no GitHub requests."""
import json
import runpy
import unittest
from pathlib import Path

CI = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                        "development/modernization/qualify-hosted-ci.py"))
C, T, D = "a"*40, "b"*40, "c"*64


class HostedQualificationTests(unittest.TestCase):
    def setUp(self):
        self.run = dict(id=1, head_sha=C, head_branch="corrective", event="push",
                        name="CI", path=".github/workflows/ci.yml", run_attempt=1,
                        status="completed", conclusion="success")
        jobs = [dict(name=name, head_sha=C, run_id=1, run_attempt=1, id=i,
                     status="completed", conclusion="success")
                for i, name in enumerate(sorted(CI["JOBS"]), 10)]
        self.jobs = dict(total_count=len(jobs), jobs=jobs)
        self.record = dict(asset="vaultwarden-oci-source.tar.gz", commit=C, tree=T,
                           sha256=D, size=1234, files=305)

    def gate(self):
        return CI["gate"](self.run, self.jobs, C, "corrective", 1)

    def test_pending_and_success(self):
        self.assertIsInstance(self.gate(), int)
        self.run.update(status="queued", conclusion=None)
        self.assertIsNone(self.gate())

    def test_identity_job_inventory_and_failure_refuse(self):
        self.run["head_sha"] = T
        with self.assertRaises(ValueError):
            self.gate()
        self.run["head_sha"] = C
        j = self.jobs["jobs"][0]
        j["run_attempt"] = 2
        with self.assertRaises(ValueError):
            self.gate()
        j["run_attempt"] = 1
        j["conclusion"] = "failure"
        with self.assertRaises(ValueError):
            self.gate()
        self.jobs["jobs"].pop()
        with self.assertRaises(ValueError):
            self.gate()

    def test_artifact_records_require_two_exact_equal_receipts(self):
        log = "quality step\t" + json.dumps(self.record, sort_keys=True)
        self.assertEqual(CI["hosted_record"](log+"\n"+log, C,T), self.record)
        for bad in (log, log+"\n"+log.replace(D,"d"*64), log+"\n"+log.replace(T,C)):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                CI["hosted_record"](bad, C,T)
