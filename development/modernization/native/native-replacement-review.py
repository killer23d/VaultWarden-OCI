#!/usr/bin/env python3
"""Read-only prior-chain and independent recovery review; never authorizes retirement."""
from __future__ import annotations

import argparse
import os
import pathlib
import runpy
import stat
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
H = runpy.run_path(str(HERE / "native-single-slot.py"))
C = H["COMMON"]
require = H["require"]


def review(row, artifact, output, *, h=H):
    c = h["COMMON"]
    require(set(row) == {
        "purpose", "prior_scope", "prior_approval", "prior_base", "prior_artifact",
        "prior_event_sha256", "prior_transition_sha256", "prior_open_begin_sha256",
        "prior_uuid", "candidate", "tree", "artifact_sha256", "archive",
        "archive_sha256", "offhost_receipt", "offhost_receipt_sha256",
    } and row["purpose"] == "REVIEW-RECOVERY-BEFORE-SEPARATE-REPLACEMENT",
        "unexpected or unauthorized replacement review schema")
    old = row["prior_scope"]
    require(set(old) == set(h["SCOPE"]) and all(c["OID"].fullmatch(old[k]) for k in ("candidate", "tree"))
            and all(c["DIGEST"].fullmatch(old[k]) for k in ("artifact_sha256", "approval_sha256")),
            "invalid prior identity")
    new = {k: row[k] for k in ("candidate", "tree", "artifact_sha256")}
    require(new["candidate"] != old["candidate"], "replacement candidate must differ")
    c["source_guard"](new["candidate"], new["tree"], artifact, new["artifact_sha256"])
    prior = pathlib.Path(row["prior_base"])
    require(prior.is_absolute() and prior == prior.resolve(strict=True), "noncanonical prior evidence directory")
    info = prior.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and not stat.S_IMODE(info.st_mode) & 0o077, "prior evidence directory must be private")
    old_approval = h["validate_approval"](c["read_json"](pathlib.Path(row["prior_approval"]), old["approval_sha256"]), old)
    custody = h["verify_custody"](old_approval)
    h["verify_ancestry"](old, new, pathlib.Path(row["prior_artifact"]))
    pins = row["prior_event_sha256"]
    epoch = row["prior_transition_sha256"]
    require(isinstance(pins, list) and 2 <= len(pins) <= 4
            and all(c["DIGEST"].fullmatch(pin) for pin in pins), "prior P must be installed and unsealed")
    hosts, _, sealed, recovered, uuids, limitation = h["replay"](prior, pins, old, old_approval, transition_pin=epoch)
    require(set(hosts) == {"P"} and not sealed and not recovered and uuids.get("P") == row["prior_uuid"]
            and bool(row["prior_uuid"]), "prior P identity differs or already sealed")
    stage = h["STAGES"][len(pins)]
    begin, _ = h["paths"](prior, stage)
    bp = row["prior_open_begin_sha256"]
    c["verify_manifest"](begin, bp)
    start = h["begin_record"](old, pins, stage, epoch)
    require(c["load_record"](begin, "begin.json") == start, "prior open begin differs")
    archive = pathlib.Path(row["archive"])
    require(archive.is_absolute() and archive.suffix == ".vwrec", "independent encrypted archive required")
    c["private_file"](archive, row["archive_sha256"])
    offhost = c["read_json"](pathlib.Path(row["offhost_receipt"]), row["offhost_receipt_sha256"])
    c["offhost_verified"](offhost, old, bp, "P", row["archive_sha256"])
    require(offhost.get("custody") == "managed-disposable-session"
            and all(offhost.get(k) == v for k, v in custody.items()), "independent custody receipt differs")
    # Never mint a native event or write into the prior ledger. The review is
    # evidence of archive readiness, not a live provider/capacity/host proof.
    output = output.absolute()
    parent = output.parent
    require(parent == parent.resolve(strict=True) and not parent.is_relative_to(prior),
            "review output must be outside the prior ledger")
    info = parent.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o700 and not any(parent.iterdir()),
            "new empty private review output directory required")
    return {**new, "purpose": row["purpose"], "prior_scope": old,
            "prior_event_sha256": pins, "prior_transition_sha256": epoch,
            "prior_open_begin_sha256": bp, "prior_open_stage": stage,
            "prior_uuid": row["prior_uuid"], "archive_sha256": row["archive_sha256"],
            "offhost_receipt_sha256": row["offhost_receipt_sha256"], **custody,
            "prior_limitation": limitation, "scope": "PRIOR_CHAIN_AND_ARCHIVE_ONLY",
            "provider_retention_and_capacity": "NOT_VERIFIED", "retirement_authorization": "NONE",
            "native_acceptance": "NOT_RUN", "publication": "HOLD"}


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("review", "artifact", "receipt"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--review-sha256", required=True)
    args = p.parse_args()
    try:
        require(sys.flags.isolated and os.geteuid() != 0, "isolated nonroot custody required")
        row = C["read_json"](args.review, args.review_sha256)
        result = review(row, args.artifact, args.receipt)
        C["write_json"](args.receipt, {**result, "review_sha256": args.review_sha256})
        print("PRESERVATION_REVIEW=PASS_SCOPED")
        print("RECEIPT_SHA256=" + C["sha"](args.receipt))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        print("PRESERVATION_REVIEW=HOLD (preserve all original resources)", file=sys.stderr)
        return 2
    finally:
        print("PROVIDER_RETENTION_CAPACITY=NOT_VERIFIED\nRETIREMENT_AUTHORIZATION=NONE\nNATIVE_ACCEPTANCE=NOT_RUN\nPUBLICATION=HOLD")


if __name__ == "__main__":
    raise SystemExit(main())
