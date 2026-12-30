"""Private, independently pinned candidate epoch handover before source retirement.

Loaded by the single-slot coordinator. No provider or appliance mutation.
The predecessor ledger remains in its original directory and is replayed,
not copied, relabelled, or reconstructed.
"""
from __future__ import annotations

from pathlib import Path
import re
import os
import stat

DISPOSITIONS = {"RETAIN", "REUSE_SUPPORTING", "REQUALIFY_FOCUSED", "REPEAT_REQUIRED"}
AUTH = "AUTHORIZE-CORRECTIVE-CANDIDATE-EPOCH"
QUALIFICATION_CHECKS = (
    "independent_provider_identity", "supported_update_and_rollback",
    "populated_data_preserved", "credentials_and_custody_preserved", "recovery_verified",
    "boot_and_automation_policy_reconciled", "exact_candidate_ci_and_artifact",
)


def verify_review(row, folder, base, scope, approval, owner, *, replay_stack):
    require = owner["require"]
    require(set(row) == {"authorization", "new_scope", "prior_scope", "prior_base",
                         "prior_approval", "prior_artifact", "prior_transition_sha256", "prior_event_sha256",
                         "prior_open_begin_sha256", "impact", "qualification"}
            and row["authorization"] == AUTH and row["new_scope"] == scope,
            "candidate transition review scope differs")
    old = row["prior_scope"]
    require(isinstance(old, dict) and all(owner["COMMON"]["OID"].fullmatch(old.get(k, "")) for k in ("candidate", "tree"))
            and all(owner["DIGEST"].fullmatch(old.get(k, "")) for k in ("artifact_sha256", "approval_sha256")),
            "invalid prior candidate identity")
    require(set(old) == set(owner["SCOPE"]) and old["candidate"] != scope["candidate"]
            and old["tree"] != scope["tree"], "transition must name a distinct candidate and tree")
    prior = Path(row["prior_base"])
    require(prior.is_absolute() and prior.resolve() == prior and prior != base
            and prior not in replay_stack and len(replay_stack) < 16,
            "unsafe or cyclic prior evidence epoch")
    info = prior.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and not stat.S_IMODE(info.st_mode) & 0o077, "prior epoch must remain private")
    owner["verify_ancestry"](old, scope, Path(row["prior_artifact"]))
    old_path = Path(row["prior_approval"])
    require(old_path.is_absolute(), "prior approval must be independently pinned")
    old_approval = owner["validate_approval"](owner["read_json"](old_path, old["approval_sha256"]), old)
    require(all(old_approval[k] == approval[k] for k in ("custody", "host", "known_hosts_sha256")),
            "candidate transition cannot change custody, host or SSH identity")
    pins = row["prior_event_sha256"]
    require(isinstance(pins, list) and 2 <= len(pins) < owner["STAGES"].index("P-E")+1,
            "transition requires a populated, unsealed original P; no retired roles")
    inherited = owner["replay"](prior, pins, old, old_approval,
                                transition_pin=row["prior_transition_sha256"],
                                replay_stack=(*replay_stack, base))
    require(set(inherited[0]) == {"P"} and not inherited[2] and inherited[4].get("P"),
            "transition requires a verified installed original")
    step = owner["STAGES"][len(pins)]
    opened = owner["paths"](prior, step)[0]
    open_pin = row["prior_open_begin_sha256"]
    if opened.exists() or opened.is_symlink():
        owner["verify_manifest"](opened, open_pin)
        expected = owner["begin_record"](old, pins, step, row["prior_transition_sha256"])
        require(owner["load_record"](opened, "begin.json") == expected, "old open begin differs")
    else:
        require(open_pin is None, "missing old open begin")
    # Resolve each inherited closure at the epoch which actually owns it.
    historical = owner["historical_cases"](prior, pins, row["prior_transition_sha256"])
    require(set(row["impact"]) == set(historical), "impact review must cover every completed case")
    for case, previous in historical.items():
        item = row["impact"][case]
        require(set(item) == {"classification", "prior_receipt_sha256", "rationale", "receipt"}
                and item["classification"] in DISPOSITIONS
                and item["prior_receipt_sha256"] == previous["sha256"]
                and isinstance(item["rationale"], str) and bool(item["rationale"].strip()),
                "missing or incorrect historical case disposition")
        # Source admission and immutable inventory cannot be inherited as
        # candidate-specific PASS even if all implementation bytes match.
        if case in {"P-A/source", "P-B/inventory"}:
            require(item["classification"] != "RETAIN", "candidate-specific source case must be requalified")
        receipt = item["receipt"]
        if item["classification"] == "RETAIN":
            require(receipt is None, "retained case cannot replace its historical receipt")
        else:
            verify_receipt(receipt, folder, owner, scope, case, previous["status"])
    qualification = verify_receipt(row["qualification"], folder, owner, scope, "candidate-transition", "PASS")
    qualification_review = qualification["review"]
    require(set(qualification_review) == {"prior_scope", "prior_event_sha256", "uuid", *QUALIFICATION_CHECKS}
            and all(qualification_review.get(k) == v for k,v in {
        "prior_scope": old, "prior_event_sha256": pins, "uuid": inherited[4]["P"],
    }.items()), "candidate transition qualification lacks required independent attestations")
    for check in QUALIFICATION_CHECKS:
        verify_receipt(qualification_review[check], folder, owner, scope, check, "PASS")
    return inherited, pins


def verify_receipt(receipt, folder, owner, scope, case, status):
    require = owner["require"]
    require(isinstance(receipt, dict) and set(receipt) == {"file", "sha256"}
            and isinstance(receipt["file"], str) and re.fullmatch(
                r"[A-Za-z0-9_.-]+", receipt["file"])
            and receipt["file"] not in {".", "..", "SHA256SUMS", "review.json", "guard.json"},
            "invalid new candidate receipt reference")
    path = owner["private_file"](folder / receipt["file"], receipt["sha256"])
    require(0 < path.stat().st_size <= 1024 * 1024, "transition receipt size invalid")
    record = owner["read_json"](path, receipt["sha256"])
    require(set(record) == set(scope) | {"case", "status", "review"}
            and all(record[k] == v for k, v in scope.items())
            and record["case"] == case and record["status"] == status
            and (isinstance(record["review"], dict) if case == "candidate-transition" else
                 isinstance(record["review"], str) and bool(record["review"].strip())),
            "new receipt lacks explicit candidate-bound case attestation")
    return record


def copy_review(review, pin, draft, owner):
    """Copy only the independently pinned inputs; no arbitrary directory import."""
    row = owner["read_json"](review, pin)
    owner["copy_pinned"](review, pin, draft / "review.json")
    refs = [row["qualification"]] + [item["receipt"] for item in row["impact"].values()
                                      if item["receipt"] is not None]
    # The qualification index itself is pinned by the transition review;
    # each independently reviewed check also names its own sealed receipt.
    qual_name = row["qualification"]["file"]
    owner["require"](isinstance(qual_name, str) and Path(qual_name).name == qual_name
                     and qual_name not in {".", "..", "SHA256SUMS", "review.json", "guard.json"},
                     "unsafe qualification receipt name")
    q = owner["read_json"](review.parent / qual_name, row["qualification"]["sha256"])
    refs.extend(q["review"][key] for key in QUALIFICATION_CHECKS)
    for ref in refs:
        name = ref["file"]
        owner["require"](isinstance(name, str) and Path(name).name == name
                         and name not in {".", "..", "SHA256SUMS", "review.json", "guard.json"},
                         "unsafe transition receipt name")
        target = draft / name
        if target.exists():
            owner["private_file"](target, ref["sha256"])
        else:
            owner["copy_pinned"](review.parent / name, ref["sha256"], target)
    return row


def verify_guard(folder, scope, approval, uuid, owner):
    observed = owner["load_record"](folder, "guard.json")
    owner["require"](observed.get("verdict") == "PASS_SCOPED"
                     and observed.get("candidate") == scope["candidate"]
                     and observed.get("tree") == scope["tree"]
                     and observed.get("mode") == "installed"
                     and observed.get("installed_manifest") in {"exact_source_manifest", "canonical_arm64_frozen_manifest"}
                     and observed.get("transport") == approval["host"]["transport"]
                     and observed.get("uuid") == uuid,
                     "corrected installed guard or original filesystem identity differs")
