#!/usr/bin/env python3
"""Offline parser of retained exact-CI API/quality-job log receipts; no reruns."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

JOBS = {
    "quality-unit", "admin-image-integration", "ubuntu-26-04-compatibility",
    "ubuntu-26-04-arm64-compatibility", "ubuntu-26-04-security-integration",
    "crowdsec-package-integration", "edge-packet-integration", "recovery-kit-arm64-integration",
    "caddy-config-integration (ubuntu-26.04)", "caddy-config-integration (ubuntu-26.04-arm)",
    'recovery-crypto-integration (ubuntu-26.04, amd64, e5bec3346a873ae91d871550f3e698c1aad962aff462a08...',
    'recovery-crypto-integration (ubuntu-26.04-arm, arm64, 53b0abacd38ef1b12a66d6c100956691b9cefce018d...',
}
DIGEST = re.compile(r"[a-f0-9]{64}")


def gate(run, payload, commit, branch, run_id):
    if (run.get("id"), run.get("head_sha"), run.get("head_branch"), run.get("event"), run.get("name"),
            run.get("path")) != (run_id, commit, branch, "push", "CI", ".github/workflows/ci.yml"):
        raise ValueError("wrong CI run")
    jobs = payload["jobs"]
    names = [j["name"] for j in jobs]
    if (payload["total_count"] != len(names) or len(names) != len(set(names))
            or not set(names) <= JOBS or any(j.get("head_sha") != commit or j.get("run_id") != run_id
                                             or j.get("run_attempt") != run.get("run_attempt") for j in jobs)):
        raise ValueError("wrong or incomplete CI inventory")
    if run.get("status") != "completed":
        return None
    if set(names) != JOBS or run.get("conclusion") != "success" or any(
            j.get("status") != "completed" or j.get("conclusion") != "success" for j in jobs):
        raise ValueError("hosted gate failed")
    return next(j["id"] for j in jobs if j["name"] == "quality-unit")


def hosted_record(log, commit, tree):
    rows = []
    for line in log.splitlines():
        start = line.find('{"asset": "vaultwarden-oci-source.tar.gz"')
        if start >= 0:
            row, _ = json.JSONDecoder().raw_decode(line[start:])
            rows.append(row)
    if (len(rows) != 2 or rows[0] != rows[1] or
            (rows[0].get("commit"), rows[0].get("tree")) != (commit, tree) or
            not DIGEST.fullmatch(rows[0].get("sha256", "")) or
            type(rows[0].get("files")) is not int or rows[0]["files"] <= 0 or
            type(rows[0].get("size")) is not int or rows[0]["size"] <= 0):
        raise ValueError("hosted source rehearsal evidence missing or differs")
    return rows[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-json", type=Path, required=True)
    p.add_argument("--jobs-json", type=Path, required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--run-id", type=int, required=True)
    p.add_argument("--quality-log", type=Path)
    p.add_argument("--independent-archive", type=Path)
    a = p.parse_args()
    try:
        if not all(re.fullmatch(r"[a-f0-9]{40}", v) for v in (a.commit, a.tree)):
            raise ValueError("invalid source pin")
        job = gate(json.loads(a.run_json.read_text()), json.loads(a.jobs_json.read_text()),
                   a.commit, a.branch, a.run_id)
        if job is None:
            print("HOSTED_CI=PENDING_EXTERNAL_SERVICE_OR_RUNNING")
            return 2
        print("HOSTED_CI_JOBS=PASS_12_OF_12")
        print("QUALITY_JOB=" + str(job))
        if a.quality_log is None:
            print("HOSTED_ARTIFACT=NOT_RECONCILED")
            return 0
        row = hosted_record(a.quality_log.read_text(), a.commit, a.tree)
        print("HOSTED_ARTIFACT_SHA256=" + row["sha256"])
        if a.independent_archive is None:
            print("INDEPENDENT_HOSTED_BYTE_MATCH=PENDING")
            return 2
        if not a.independent_archive.is_file() or a.independent_archive.is_symlink():
            raise ValueError("independent artifact not a regular file")
        with a.independent_archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                raise ValueError("independent artifact bytes differ")
        print("INDEPENDENT_HOSTED_BYTE_MATCH=PASS")
        return 0
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        print("HOSTED_CI_RECONCILIATION=HOLD", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
