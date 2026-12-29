#!/usr/bin/env python3
"""Authorized native first-run interruption fixture; never run on existing hosts.

Only the two named phase boundaries are interrupted. All actual setup actions
before the selected boundary, and every production guard, remain unmodified.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scenario", choices=("after-release", "after-key"), required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--approval", required=True, type=Path)
    p.add_argument("--approval-sha256", required=True)
    p.add_argument("--role", choices=("P", "I"), required=True)
    p.add_argument("--single-slot", action="store_true", help="approval is the initial H approval for P or the sealed I admission receipt")
    p.add_argument("--console-sha256", required=True)
    p.add_argument("--authorize", required=True, choices=("DISPOSABLE-INTERRUPTED-SETUP",))
    p.add_argument("setup", nargs=argparse.REMAINDER)
    args = p.parse_args()
    try:
        if os.geteuid() != 0 or not sys.flags.isolated or args.approval.is_symlink():
            raise RuntimeError("guard")
        checkpoint = runpy.run_path(str(HERE / "native-checkpoint.py"))
        checkpoint["private_file"](args.approval, args.approval_sha256)
        raw = args.approval.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.approval_sha256:
            raise RuntimeError("approval")
        if not args.single_slot:
            raise RuntimeError("single-slot approval is mandatory for the current candidate")
        if args.single_slot:
            row = checkpoint["read_json"](args.approval, args.approval_sha256)
            if row.get("candidate") != args.candidate or row.get("tree") != args.tree:
                raise RuntimeError("single slot candidate scope")
            if args.role == "P":
                single = runpy.run_path(str(HERE / "native-single-slot.py"))
                single["validate_approval"](row, {"candidate": args.candidate, "tree": args.tree,
                                                 "artifact_sha256": row["artifact_sha256"]})
            elif (row.get("authorization") != "AUTHORIZE-SINGLE-SLOT-APPLIANCE"
                  or row.get("role") != "I" or row.get("step") != "I-admit"
                  or row.get("batch") != "admit" or row.get("sequence") != 10
                  or row.get("slot_review") != "ONLY-CUSTODY-AND-ONE-APPLIANCE"
                  or not all(checkpoint["DIGEST"].fullmatch(row.get(k, "")) for k in ("artifact_sha256", "approval_sha256", "begin_manifest_sha256", "previous_event_sha256", "known_hosts_sha256"))
                  or row.get("retired_role") != "RI" or row.get("retired_state") != "TERMINATED"
                  or row.get("independent_review") != "INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED"):
                raise RuntimeError("single slot admission")
            host = checkpoint["validate_host_inventory"]({args.role: row["host"]})[args.role]
        if Path(host["source"]) != ROOT:
            raise RuntimeError("source")
        guard = subprocess.run([sys.executable, "-B", "-I", str(HERE / "native-host-guard.py"), "--host-json", json.dumps(host),
                                "--candidate", args.candidate, "--tree", args.tree, "--console-sha256", args.console_sha256,
                                "--mode", "blank"], check=False)
        if guard.returncode != 0:
            raise RuntimeError("host guard")
        sys.path.insert(0, str(ROOT))
        from vaultwarden_oci import setup, setup_frontend
        argv = args.setup[1:] if args.setup[:1] == ["--"] else args.setup
        parsed = setup._parser(collect_site=False).parse_args(argv)
        if parsed.data_device != host["data_device"] or parsed.dry_run or parsed.use_latest or parsed.accept_existing_filesystem:
            raise RuntimeError("unexpected setup arguments")
        if not parsed.confirm_format or (args.role == "P" and not (args.scenario == "after-release" and parsed.auto and parsed.offline_recipient and not sys.stdin.isatty())) or (args.role == "I" and not (args.scenario == "after-key" and not parsed.auto and not parsed.offline_recipient and sys.stdin.isatty())):
            raise RuntimeError("scenario and custody scope")
        reached = False
        def interrupt(*unused_args, **unused_kwargs):
            nonlocal reached
            reached = True
            raise setup.SetupError("AUTHORIZED_ACCEPTANCE_INTERRUPTION: " + args.scenario)
        if args.scenario == "after-release":
            setup._ensure_age_identity = interrupt
        else:
            setup._ensure_secret_start = interrupt
        code = setup_frontend.main(argv)
        if not reached or code == 0:
            raise RuntimeError("injection was not reached or unexpectedly succeeded")
        print("PSM_EXPECTED_INTERRUPTION=PASS_SCOPED")
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, ImportError):
        print("PSM_EXPECTED_INTERRUPTION=HOLD; preserve current state and inspect privately", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
