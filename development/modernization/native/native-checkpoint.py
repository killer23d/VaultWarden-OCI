#!/usr/bin/env python3
"""PSM native acceptance coordinator; read-only guards, private evidence only.

No formatting, installation, provider mutation, reboot, restore, or automatic
acceptance verdict is performed here. A batch is closed only against named,
independently checksum-verified evidence files and operator case dispositions.
"""
from __future__ import annotations

import argparse
import hashlib
import fcntl
import json
import os
import re
import shutil
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OID = re.compile(r"[0-9a-f]{40}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}\Z")
CASES = {
    "A": ("source", "disposable-hosts", "boot-data-attachments", "blank-media", "hybrid-custody"),
    "B": ("N1", "N2", "R1", "R2", "R3", "R4", "headless-interactive", "kit", "inventory"),
    "C": ("application", "crowdsec", "C1", "C2", "C3", "C4-scope", "S1", "S2", "S3", "S4"),
    "D": ("N4", "N5", "N6", "N7", "N8", "N10"),
    "E": ("N3", "N9", "D1", "D2", "D3", "D4", "natural-backup", "retention"),
    "F": ("entrypoints", "interactive", "quick-complete", "subsystems", "json-export", "support-redaction",
          "nonmutation", "quick-network", "unavailable-evidence", "update-refusal"),
    "G": ("inventory", "doctor", "health", "manifests", "limitations"),
}


class Hold(RuntimeError):
    pass


def require(value, message):
    if not value:
        raise Hold(message)


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def private_file(path: Path, digest: str | None = None) -> Path:
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
            and not stat.S_IMODE(info.st_mode) & 0o077, "input must be an owned private regular file")
    if digest is not None:
        require(DIGEST.fullmatch(digest) and sha(path) == digest, "input checksum mismatch")
    return path


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def read_json(path: Path, digest: str) -> dict:
    result = json.loads(private_file(path, digest).read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    require(isinstance(result, dict), "input JSON must be an object")
    return result


def command(argv: list[str], *, timeout=40, input_bytes=None) -> bytes:
    result = subprocess.run(argv, input=input_bytes, stdin=subprocess.DEVNULL if input_bytes is None else None,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    require(result.returncode == 0, "required command failed; inspect privately")
    return result.stdout


# Closed diagnostic protocol. Remote output is untrusted; do not echo arbitrary
# exception messages, arguments, stderr, or unrecognized fields.
_GUARD_OPERATIONS = frozenset(("approval_input", "companion_integrity", "native_host", "source_identity",
    "machine_identity", "provider_identity", "source_import", "boot_identity", "storage_preflight",
    "transport_identity", "fresh_host", "blank_signatures", "existing_signatures", "appliance_absent",
    "installed_storage", "installed_source", "receipt"))
_GUARD_PREDICATES = frozenset(("alias_resolution", "boot_lineage", "lsblk_command", "lsblk_schema",
    "selected_row_count", "selected_path", "selected_type", "selected_read_only", "selected_children",
    "mountpoints_schema", "mountpoints_targets", "mounted_topology", "required_mount_absent",
    "unmounted_namespace_evidence", "unmounted_namespace_conflict", "transport", "disk_sequence",
    "iscsi_persistence", "block_identity", "mountinfo.read_table", "mountinfo.namespace_identity",
    "mountinfo.empty_table", "mountinfo.record_fields", "mountinfo.separator", "mountinfo.mount_ids",
    "mountinfo.duplicate_mount_id", "mountinfo.device_number", "mountinfo.mount_access_mode",
    "mountinfo.superblock_access_mode", "mountinfo.filesystem_root", "mountinfo.mount_target",
    "topology.host.exclusive", "topology.host.mount_writable", "topology.self.filesystem",
    "topology.self.lsblk_targets", "topology.runtime_only", "topology.distinct_namespace", "topology.mount_count",
    "topology.alias.target", "topology.alias.root", "topology.alias.parent", "topology.alias.device",
    "topology.alias.filesystem", "topology.alias.mount_writable", "topology.alias.superblock_writable",
    "topology.alias.directory", "topology.alias.inode")) | frozenset(
    f"topology.{namespace}.{predicate}" for namespace in ("host", "self")
    for predicate in ("primary_count", "primary_device", "primary_root", "primary_filesystem",
                      "primary_superblock_writable"))
_GUARD_REASONS = frozenset(("StorageError", "RuntimeError", "Hold", "OSError", "FileNotFoundError",
    "PermissionError", "ValueError", "JSONDecodeError", "TypeError", "KeyError", "ImportError",
    "ModuleNotFoundError", "TimeoutExpired", "CalledProcessError", "URLError", "HTTPError"))


def guard_command(argv: list[str], *, timeout=240, input_bytes: bytes) -> bytes:
    try:
        result = subprocess.run(argv, input=input_bytes, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise Hold("native guard transport unavailable or timed out") from None
    require(len(result.stdout) <= 16384, "native guard response exceeded limit")
    if result.returncode == 0:
        return result.stdout
    # Only exit 2 plus the exact HOLD schema constitutes a guard rejection.
    if result.returncode == 2:
        try:
            row = json.loads(result.stdout, object_pairs_hook=unique_object)
            if (isinstance(row, dict) and set(row) == {"verdict", "reason", "operation", "predicate"}
                    and row["verdict"] == "HOLD" and row["operation"] in _GUARD_OPERATIONS
                    and (row["predicate"] is None or (row["operation"] in ("storage_preflight", "installed_storage")
                         and row["predicate"] in _GUARD_PREDICATES))):
                reason = row["reason"] if row["reason"] in _GUARD_REASONS else "unclassified"
                raise Hold(f"native guard rejected: operation={row['operation']} reason={reason}"
                           f" predicate={row['predicate'] or 'unclassified'}")
        except (TypeError, ValueError, KeyError):
            pass
    raise Hold(f"native guard failed: exit={result.returncode}; no recognized rejection receipt")


def source_guard(candidate: str, tree: str, artifact: Path, artifact_sha: str) -> None:
    require(OID.fullmatch(candidate) and OID.fullmatch(tree) and DIGEST.fullmatch(artifact_sha),
            "exact source and independent artifact pins are required")
    prefix = ["git", "--no-optional-locks", "-C", str(ROOT)]
    require(command(prefix + ["rev-parse", "HEAD"]).decode().strip() == candidate, "source SHA mismatch")
    require(command(prefix + ["rev-parse", "HEAD^{tree}"]).decode().strip() == tree, "source tree mismatch")
    require(not command(prefix + ["status", "--porcelain", "--untracked-files=all"]), "source checkout is dirty")
    require(artifact.is_file() and not artifact.is_symlink() and sha(artifact) == artifact_sha,
            "source artifact checksum mismatch")
    # Verify every tracked byte before importing the exact release owner.
    rows = command(prefix + ["ls-tree", "-r", "-t", "-z", candidate]).split(b"\0")
    entries = []
    for row in filter(None, rows):
        metadata, name = row.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        relative = name.decode()
        entries.append(dict(path=relative, mode=mode, type=kind, sha=oid))
        if kind == "blob":
            file = ROOT / relative
            require(file.is_file() and not file.is_symlink(), "unsafe tracked source")
            content = file.read_bytes()
            require(hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest() == oid
                    and bool(file.stat().st_mode & stat.S_IXUSR) == (mode == "100755"), "tracked source bytes or mode mismatch")
    require(not list((ROOT / "vaultwarden_oci").rglob("__pycache__")), "remove ignored bytecode caches from the reviewed source")
    sys.path.insert(0, str(ROOT))
    from vaultwarden_oci import release_artifact
    inventory = release_artifact.tree_inventory(dict(sha=tree, truncated=False, tree=entries), tree)
    release_artifact.verified_contents(artifact.read_bytes(), release_artifact.Proof(candidate, tree, artifact_sha, inventory))


def approved_hosts(approval: dict, *, historical=False) -> dict:
    require(set(approval) == {"authorization", "hosts"} and approval.get("authorization") == "DISPOSABLE-PSM-NATIVE-ONLY", "explicit disposable authorization required")
    hosts = approval.get("hosts")
    require(isinstance(hosts, dict) and ({"P", "I"} <= hosts.keys() <= {"P", "I", "RP", "RI"} if historical else set(hosts) == {"P", "I"}), "initial approval must contain only P/I; replacements require chained authorization")
    return validate_host_inventory(hosts)


def validate_host_inventory(hosts):
    require(isinstance(hosts, dict) and hosts and hosts.keys() <= {"P", "I", "RP", "RI"}, "invalid historical roles")
    ids, names, boot, data, machines = set(), set(), set(), set(), set()
    for role, host in hosts.items():
        require(isinstance(host, dict) and set(host) == {"hostname", "instance_id", "boot_volume_id", "data_volume_id",
                "machine_id", "data_device", "transport", "ssh_address", "source", "boot_device"}, "invalid host approval fields")
        require(all(isinstance(value, str) and value for value in host.values()), "all host fields must be explicit")
        require(HOST.fullmatch(host["hostname"]) and re.fullmatch(r"[0-9a-f]{32}", host["machine_id"]), "invalid host identity")
        require(host["instance_id"].startswith("ocid1.instance.") and host["boot_volume_id"].startswith("ocid1.bootvolume.")
                and host["data_volume_id"].startswith("ocid1.volume."), "invalid resource identifier")
        require(host["transport"] == ("local" if role in {"P", "RP"} else "iscsi"), "attachment type disagrees with host role")
        require(host["data_device"].startswith(("/dev/disk/by-id/", "/dev/disk/by-path/")) and host["boot_device"].startswith("/dev/"),
                "approved boot device and persistent data alias are required")
        require(host["source"].startswith("/") and host["ssh_address"].startswith("ubuntu@")
                and re.fullmatch(r"ubuntu@[A-Za-z0-9.:-]+", host["ssh_address"]), "invalid SSH/source input")
        for field, used in (("instance_id", ids), ("hostname", names), ("boot_volume_id", boot), ("data_volume_id", data), ("machine_id", machines)):
            value = host[field].lower() if field == "hostname" else host[field]
            require(value not in used, "duplicate resource in host approval")
            used.add(value)
    require(not boot & data, "boot and data resource IDs overlap")
    return hosts


def evidence_dir(base: Path, batch: str) -> Path:
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = base.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and not stat.S_IMODE(info.st_mode) & 0o077, "evidence base must be private and owned")
    return Path(tempfile.mkdtemp(prefix=f"PSM-{batch}-", dir=base))


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, sort_keys=True)
        out.write("\n")


def manifest(folder: Path) -> str:
    path = folder / "SHA256SUMS"
    with path.open("x", encoding="ascii") as out:
        for file in sorted(folder.iterdir()):
            if file != path:
                require(file.is_file() and not file.is_symlink(), "unexpected evidence entry")
                out.write(f"{sha(file)}  {file.name}\n")
    return sha(path)


def verify_manifest(folder: Path, expected: str) -> None:
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and not stat.S_IMODE(info.st_mode) & 0o077, "evidence directory must be private and owned")
    path = private_file(folder / "SHA256SUMS", expected)
    names = set()
    for line in path.read_text(encoding="ascii").splitlines():
        digest, sep, name = line.partition("  ")
        require(sep and re.fullmatch(r"[A-Za-z0-9_.-]+", name) and name not in {".", "..", "SHA256SUMS"}
                and name not in names, "unsafe or duplicate evidence manifest entry")
        private_file(folder / name, digest)
        names.add(name)
    require(names and names == {x.name for x in folder.iterdir()} - {"SHA256SUMS"}, "evidence manifest is incomplete")


def next_batch(batch: str, prior: dict | None, candidate: str, approval_sha: str) -> None:
    if batch == "A":
        require(prior is None, "batch A starts a fresh evidence chain")
    else:
        require(isinstance(prior, dict) and prior.get("batch") == chr(ord(batch) - 1)
                and prior.get("candidate") == candidate and prior.get("approval_sha256") == approval_sha
                and prior.get("disposition") in {"PASS_SCOPED", "REVIEW_REQUIRED"}, "previous batch did not close for this candidate/approval")


def reconcile(batch: str, case_rows: dict, begin: dict, evidence: Path, *, required_cases=None) -> dict:
    require(set(case_rows) == set(CASES[batch] if required_cases is None else required_cases), "case evidence set differs from the required batch")
    rows = {}
    for case, row in case_rows.items():
        require(isinstance(row, dict) and set(row) == {"status", "file", "sha256"}, "invalid case receipt")
        status, name = row["status"], row["file"]
        require(status in ("PASS", "FAIL", "UNKNOWN", "NOT RUN") and isinstance(name, str)
                and re.fullmatch(r"[A-Za-z0-9_.-]+", name) and name not in {".", ".."}, "invalid case status or evidence filename")
        require(name.endswith((".json", ".txt")) and name != "SHA256SUMS", "only sanitized JSON or text case evidence is accepted")
        source = private_file(evidence / name, row["sha256"])
        require(0 < source.stat().st_size <= 1024 * 1024, "case evidence must be a bounded nonempty sanitized receipt")
        # Only operator-reviewed sanitized evidence, not arbitrary raw host logs.
        rows[case] = {"status": status, "evidence_sha256": sha(source), "file": name}
    failed = [key for key, row in rows.items() if row["status"] != "PASS"]
    disposition = "PASS_SCOPED" if not failed else "REVIEW_REQUIRED" if batch == "C" and failed == ["C2"] and rows["C2"]["status"] == "UNKNOWN" else "HOLD"
    if batch == "G" and begin.get("prior_limitation"):
        disposition = "HOLD"
    return {"batch": batch, "candidate": begin["candidate"], "tree": begin["tree"], "approval_sha256": begin["approval_sha256"],
            "artifact_sha256": begin["artifact_sha256"], "disposition": disposition, "cases": rows,
            "prior_limitation": bool(begin.get("prior_limitation") or disposition == "REVIEW_REQUIRED"),
            "scope": "operator-attested case results and verified evidence bytes; not automated proof of the reported human observations"}


# The two-slot lifecycle is deliberately fixed: P -> RI, then I -> RP.
# Each source is sealed while still online; its retirement and the independently
# admitted destination are authorized in a separate, write-once event.
STEPS = ("retire-P", "authorize-RI", "recover-RI", "retire-I", "authorize-RP", "recover-RP")
PAIRS = {"P": "RI", "I": "RP"}
SCOPE = ("candidate", "tree", "artifact_sha256", "approval_sha256")


def load_record(directory, name):
    path = private_file(directory / name)
    return read_json(path, sha(path))


def same_scope(left, right):
    return all(left.get(key) == right[key] for key in SCOPE)


def within_base(base, directory):
    require(directory.parent.resolve() == base.resolve() and directory.name not in {".", ".."},
            "evidence must remain in the same private evidence base")
    return directory


def verify_history(base, directory, pin, scope, expected_batch):
    """Reverify every historical closure, not just its immediate successor."""
    while directory is not None:
        within_base(base, directory)
        verify_manifest(directory, pin)
        row = load_record(directory, "completion.json")
        require(same_scope(row, scope) and row.get("batch") == expected_batch
                and row.get("disposition") in {"PASS_SCOPED", "REVIEW_REQUIRED"},
                "previous closure scope or disposition differs")
        name = row.get("previous_directory")
        pin = row.get("previous_manifest_sha256")
        if expected_batch == "A":
            require(name is None and pin is None, "unexpected predecessor of A")
            return
        require(isinstance(name, str) and Path(name).name == name and isinstance(pin, str),
                "missing prior closure link")
        directory = base / name
        expected_batch = chr(ord(expected_batch) - 1)


def recovery_begin(base, previous_pin):
    require(isinstance(previous_pin, str) and DIGEST.fullmatch(previous_pin), "E requires pinned D closure")
    return base / ("PSM-E-begin-" + previous_pin)


def event_root(base, begin_pin):
    require(isinstance(begin_pin, str) and DIGEST.fullmatch(begin_pin), "invalid E begin pin")
    return base / ("PSM-E-events-" + begin_pin)


def event_scope(scope, begin_pin, pins, step):
    return {**{key: scope[key] for key in SCOPE}, "batch": "E",
            "begin_manifest_sha256": begin_pin, "sequence": len(pins) + 1,
            "previous_event_sha256": pins[-1] if pins else None, "step": step}


def offhost_verified(row, scope, begin_pin, role, archive_sha):
    require(same_scope(row, scope) and row.get("begin_manifest_sha256") == begin_pin
            and row.get("source_role") == role and row.get("archive_sha256") == archive_sha
            and row.get("verdict") == "PASS_SCOPED"
            and all(row.get(key) == "PASS" for key in ("hybrid_archive", "offline_sops", "sqlite_integrity"))
            and row.get("operational_identity_supplied") is False
            and row.get("custody") in {"trusted-workstation", "managed-disposable-session"}
            and row.get("volatile_staging_and_swap_guard") == "PASS"
            and type(row.get("staging_required_bytes")) is int and row["staging_required_bytes"] > 0
            and type(row.get("manifest_file_count")) is int and row["manifest_file_count"] > 0
            and isinstance(row.get("offline_recipient_sha256"), str)
            and DIGEST.fullmatch(row["offline_recipient_sha256"]),
            "independent off-host recovery receipt is absent, incomplete or mismatched")


def guard_witness(row, scope, begin_pin, role, host, mode, pins):
    observed = row.get("observation", {})
    require(same_scope(row, scope) and row.get("batch") == scope["batch"]
            and row.get("begin_manifest_sha256") == begin_pin
            and row.get("event_sha256") == pins and row.get("role") == role
            and isinstance(row.get("known_hosts_sha256"), str) and DIGEST.fullmatch(row["known_hosts_sha256"])
            and row.get("disposition") == "PASS_SCOPED" and row.get("approved_host") == host
            and observed.get("verdict") == "PASS_SCOPED" and observed.get("candidate") == scope["candidate"]
            and observed.get("tree") == scope["tree"] and observed.get("mode") == mode
            and observed.get("transport") == host["transport"]
            and (mode == "blank" or isinstance(observed.get("uuid"), str) and bool(observed["uuid"])),
            "required native host guard scope differs")


def retirement_receipt(row, scope, role, host, archive_sha):
    require(set(row) == set(scope) | {"source_role", "instance_id", "archive_sha256", "scheduled_backup",
                         "independent_retrieval", "retention", "original_health", "source_quiesced",
                         "authorization"}
            and all(row.get(k) == v for k, v in scope.items())
            and row["source_role"] == role and row["instance_id"] == host["instance_id"]
            and row["archive_sha256"] == archive_sha
            and row["authorization"] == "SEAL-DISPOSABLE-SOURCE-ONLY"
            and all(row[k] == "PASS" for k in ("scheduled_backup", "independent_retrieval", "retention",
                                                "original_health", "source_quiesced")),
            "source retirement requires explicit reviewed recovery and quiescence evidence")


def replacement_receipt(row, scope, role, original, hosts):
    require(set(row) == set(scope) | {"authorization", "role", "host", "retired_role",
                                     "retired_instance_id", "retired_state", "independent_review", "known_hosts_sha256"}
            and all(row.get(k) == v for k, v in scope.items())
            and row["authorization"] == "AUTHORIZE-INDEPENDENT-DISPOSABLE-REPLACEMENT"
            and row["role"] == role and row["retired_role"] == original
            and row["retired_instance_id"] == hosts[original]["instance_id"]
            and row["retired_state"] == "TERMINATED"
            and row["independent_review"] == "INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED"
            and isinstance(row["known_hosts_sha256"], str) and DIGEST.fullmatch(row["known_hosts_sha256"]),
            "replacement requires explicit independent identity and retirement authorization")
    return approved_hosts({"authorization": "DISPOSABLE-PSM-NATIVE-ONLY",
                           "hosts": {**hosts, role: row["host"]}}, historical=True)


def restore_receipt(row, scope, role, host, offhost, uuid):
    checks = {"adoption_refusal", "marker_preserved", "adoption_rerun", "account_login", "folder_items",
              "send", "two_factor", "destination_volume", "local_operational_recipient", "isolated_routing"}
    require(set(row) == set(scope) | {"role", "instance_id", "archive_sha256", "offline_recipient_sha256",
                                     "uuid", "checks", "attachment_source_sha256", "attachment_restored_sha256"}
            and all(row.get(k) == v for k, v in scope.items())
            and row["role"] == role and row["instance_id"] == host["instance_id"] and row["uuid"] == uuid
            and row["archive_sha256"] == offhost["archive_sha256"]
            and row["offline_recipient_sha256"] == offhost["offline_recipient_sha256"]
            and isinstance(row["checks"], dict) and set(row["checks"]) == checks
            and all(v == "PASS" for v in row["checks"].values())
            and DIGEST.fullmatch(row["attachment_source_sha256"])
            and row["attachment_source_sha256"] == row["attachment_restored_sha256"],
            "replacement adoption or populated cross-attachment recovery evidence incomplete")


def preserved_witness(base, directory, name, pin, scope, begin_pin, role, host, mode, pins):
    witness = load_record(directory, name)
    guard_witness(witness, {**scope, "batch": "E"}, begin_pin, role, host, mode, pins)
    observation = within_base(base, base / witness["evidence_directory"])
    verify_manifest(observation, pin)
    require(sha(observation / "observation.json") == sha(directory / name), "preserved observation changed")
    return witness


def replacement_ssh_pin(events, role):
    n = 1 if role == "RI" else 4
    require(role in PAIRS.values() and len(events) > n, "replacement SSH pin not authorized")
    return load_record(events[n], "replacement.json")["known_hosts_sha256"]


def replay_events(base, begin_pin, pins, scope, original_hosts):
    """Only the complete, independently pinned prefix in this evidence base is usable."""
    root = event_root(base, begin_pin)
    require(len(pins) <= len(STEPS) and len(set(pins)) == len(pins), "invalid or repeated event pin")
    expected = {f"{n+1:02d}-{step}" for n, step in enumerate(STEPS[:len(pins)])}
    if root.exists() or root.is_symlink():
        info = root.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not stat.S_IMODE(info.st_mode) & 0o077, "unsafe authorization ledger")
        require({x.name for x in root.iterdir()} == expected, "missing, stale or unpinned authorization event")
    else:
        require(not pins, "authorization ledger missing")
    hosts, retired, records = dict(original_hosts), {}, []
    archive_shas, recipients = set(), set()
    for n, pin in enumerate(pins):
        step = STEPS[n]
        directory = root / f"{n+1:02d}-{step}"
        verify_manifest(directory, pin)
        row = load_record(directory, "event.json")
        expected_scope = event_scope(scope, begin_pin, pins[:n], step)
        require(all(row.get(k) == v for k, v in expected_scope.items()), "authorization chain scope mismatch")
        role = step.split("-")[1]
        if step.startswith("retire"):
            require(set(row) == set(expected_scope) | {"archive", "archive_sha256", "terminal_manifest_sha256",
                                                       "offhost_receipt_sha256", "retirement_receipt_sha256"},
                    "invalid retirement event")
            archive = Path(row["archive"])
            require(archive.is_absolute() and archive.suffix == ".vwrec", "retain a private encrypted recovery point")
            private_file(archive, row["archive_sha256"])
            preserved_witness(base, directory, "terminal.json", row["terminal_manifest_sha256"], scope,
                              begin_pin, role, hosts[role], "installed", pins[:n])
            offhost = read_json(directory / "offhost.json", row["offhost_receipt_sha256"])
            offhost_verified(offhost, scope, begin_pin, role, row["archive_sha256"])
            retirement_receipt(read_json(directory / "retirement.json", row["retirement_receipt_sha256"]),
                               expected_scope, role, hosts[role], row["archive_sha256"])
            recipient = offhost["offline_recipient_sha256"]
            require(row["archive_sha256"] not in archive_shas and recipient not in recipients,
                    "reused archive or offline recipient across source hosts")
            archive_shas.add(row["archive_sha256"])
            recipients.add(recipient)
            retired[role] = directory
        elif step.startswith("authorize"):
            original = next(k for k, v in PAIRS.items() if v == role)
            require(original in retired and role not in hosts
                    and set(row) == set(expected_scope) | {"approval_receipt_sha256"}, "replacement event is out of order")
            hosts = replacement_receipt(read_json(directory / "replacement.json", row["approval_receipt_sha256"]),
                                        expected_scope, role, original, hosts)
        else:
            original = next(k for k, v in PAIRS.items() if v == role)
            require(set(row) == set(expected_scope) | {"existing_manifest_sha256", "installed_manifest_sha256",
                                                        "restore_receipt_sha256"}, "invalid recovery event")
            existing = preserved_witness(base, directory, "existing.json", row["existing_manifest_sha256"],
                                         scope, begin_pin, role, hosts[role], "existing", pins[:n])
            installed = preserved_witness(base, directory, "installed.json", row["installed_manifest_sha256"],
                                          scope, begin_pin, role, hosts[role], "installed", pins[:n])
            require(existing["known_hosts_sha256"] == installed["known_hosts_sha256"] ==
                    replacement_ssh_pin(records, role), "replacement SSH pin changed")
            uuid = existing["observation"]["uuid"]
            require(uuid == installed["observation"]["uuid"], "replacement adopted filesystem identity changed")
            restore_receipt(read_json(directory / "restore.json", row["restore_receipt_sha256"]), expected_scope,
                            role, hosts[role], load_record(retired[original], "offhost.json"), uuid)
        records.append(directory)
    return hosts, retired, records


def save_event(base, begin_pin, pins, record, inputs):
    root = event_root(base, begin_pin)
    root.mkdir(mode=0o700, exist_ok=True)
    directory = root / f"{len(pins)+1:02d}-{record['step']}"
    directory.mkdir(mode=0o700)  # never overwrite a previous or incomplete event
    for name, source in inputs.items():
        shutil.copyfile(source, directory / name)
    write_json(directory / "event.json", record)
    return directory, manifest(directory)


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch", choices=tuple(CASES))
    p.add_argument("phase", choices=("begin", "observe", "close", "retire", "authorize", "recover"))
    for name in ("candidate", "tree", "artifact-sha256", "approval-sha256"):
        p.add_argument("--" + name, required=True)
    for name in ("artifact", "approval", "evidence-base"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("previous", "begin", "cases", "ssh-key", "known-hosts", "archive", "offhost-receipt",
                 "retirement-receipt", "replacement-receipt", "restore-receipt"):
        p.add_argument("--" + name, type=Path)
    for name in ("previous-manifest-sha256", "begin-manifest-sha256", "cases-sha256",
                 "known-hosts-sha256", "archive-sha256", "offhost-receipt-sha256",
                 "retirement-receipt-sha256", "replacement-receipt-sha256", "restore-receipt-sha256", "uuid"):
        p.add_argument("--" + name)
    p.add_argument("--role", choices=("P", "I", "RP", "RI"))
    p.add_argument("--mode", choices=("blank", "existing", "installed"))
    p.add_argument("--event-sha256", action="append", default=[])
    p.add_argument("--observation", nargs=2, metavar=("DIR", "MANIFEST_SHA256"), action="append", default=[])
    return p.parse_args()


def emit(batch, outcome, folder, pin):
    print(f"PSM_BATCH_{batch}={outcome}\nEVIDENCE_DIR={folder}\nMANIFEST_SHA256={pin}")
    return 0 if outcome == "PASS_SCOPED" else 2


def run(args):
    source_guard(args.candidate, args.tree, args.artifact, args.artifact_sha256)
    original_hosts = approved_hosts(read_json(args.approval, args.approval_sha256))
    scope = {"batch": args.batch, "candidate": args.candidate, "tree": args.tree,
             "artifact_sha256": args.artifact_sha256, "approval_sha256": args.approval_sha256}
    base = args.evidence_base.resolve()
    prior = None
    require(bool(args.previous) == bool(args.previous_manifest_sha256), "previous closure and pin must be paired")
    if args.previous:
        previous = within_base(base, args.previous.absolute())
        verify_history(base, previous, args.previous_manifest_sha256, scope, chr(ord(args.batch)-1))
        prior = load_record(previous, "completion.json")
    next_batch(args.batch, prior, args.candidate, args.approval_sha256)
    record = {**scope, "previous_directory": args.previous.name if args.previous else None,
              "previous_manifest_sha256": args.previous_manifest_sha256,
              "prior_limitation": bool(prior and prior.get("prior_limitation"))}
    pins = args.event_sha256
    e_pin = None
    e_start = None
    if args.batch == "E":
        e_start = recovery_begin(base, args.previous_manifest_sha256)
        if args.phase != "begin":
            require(args.begin and args.begin.resolve() == e_start and args.begin_manifest_sha256,
                    "E requires its unique pinned begin")
            e_pin = args.begin_manifest_sha256
    elif args.batch in ("F", "G"):
        e_start = base / prior["recovery_begin_directory"]
        within_base(base, e_start)
        e_pin = prior["recovery_begin_sha256"]
        require(pins == prior.get("event_sha256") and len(pins) == len(STEPS), "closed replacement chain required")
    else:
        require(not pins, "replacement events are only applicable to E-G")
    if e_pin:
        verify_manifest(e_start, e_pin)
        e_record = load_record(e_start, "begin.json")
        require(same_scope(e_record, scope) and e_record.get("batch") == "E"
                and e_record.get("disposition") == "HOLD_OPERATOR_CASES", "invalid E begin scope")
        hosts, retired, events = replay_events(base, e_pin, pins, scope, original_hosts)
    else:
        require(not pins, "events require an existing pinned E begin")
        hosts, retired, events = original_hosts, {}, []
    if args.batch in ("F", "G"):
        record.update(recovery_begin_directory=e_start.name, recovery_begin_sha256=e_pin, event_sha256=pins)
    if args.phase == "begin":
        require(not args.begin and not args.begin_manifest_sha256, "unexpected begin input")
        if args.batch == "E":
            require(not any(base.glob("PSM-E-begin-*")) and not any(base.glob("PSM-E-events-*")),
                    "E already started in this evidence base; preserve and reconcile its chain")
            folder = e_start
            folder.mkdir(mode=0o700)  # a second begin for the same D closure is a replay
        else:
            folder = evidence_dir(base, args.batch)
        write_json(folder / "begin.json", {**record, "disposition": "HOLD_OPERATOR_CASES",
                   "required_cases": list(CASES[args.batch]), "approved_roles": sorted(hosts)})
        write_json(folder / "exit.json", {"exit_code": 2, "disposition": "HOLD_OPERATOR_CASES"})
        return emit(args.batch, "HOLD_OPERATOR_CASES", folder, manifest(folder))
    require(args.begin and args.begin_manifest_sha256, "batch begin manifest required")
    verify_manifest(within_base(base, args.begin.absolute()), args.begin_manifest_sha256)
    start = load_record(args.begin, "begin.json")
    require(all(start.get(k) == v for k, v in record.items()) and start.get("disposition") == "HOLD_OPERATOR_CASES",
            "begin scope mismatch")
    if args.phase in ("retire", "authorize", "recover"):
        require(args.batch == "E" and len(pins) < len(STEPS), "replacement transition is outside E or already complete")
        step = STEPS[len(pins)]
        require(step == args.phase + "-" + str(args.role), "replacement transition is out of order")
        transition = event_scope(scope, e_pin, pins, step)
        if args.phase == "retire":
            require(len(args.observation) == 1 and args.archive and args.archive_sha256 and args.offhost_receipt
                    and args.offhost_receipt_sha256 and args.retirement_receipt and args.retirement_receipt_sha256,
                    "retirement requires terminal guard, retained encrypted archive and independent recovery receipts")
            directory, pin = args.observation[0]
            directory = within_base(base, Path(directory).absolute())
            verify_manifest(directory, pin)
            witness = load_record(directory, "observation.json")
            guard_witness(witness, scope, e_pin, args.role, hosts[args.role], "installed", pins)
            require(witness.get("evidence_directory") == directory.name, "observation location differs")
            archive = args.archive.absolute()
            require(archive.suffix == ".vwrec", "retain a private encrypted recovery point")
            private_file(archive, args.archive_sha256)
            offhost = read_json(args.offhost_receipt, args.offhost_receipt_sha256)
            offhost_verified(offhost, scope, e_pin, args.role, args.archive_sha256)
            retirement_receipt(read_json(args.retirement_receipt, args.retirement_receipt_sha256),
                               transition, args.role, hosts[args.role], args.archive_sha256)
            for previous_role, old in retired.items():
                old_event = load_record(old, "event.json")
                old_offhost = load_record(old, "offhost.json")
                require(old_event["archive_sha256"] != args.archive_sha256
                        and old_offhost["offline_recipient_sha256"] != offhost["offline_recipient_sha256"],
                        "reused archive or offline recipient across source hosts")
            transition.update(archive=str(archive), archive_sha256=args.archive_sha256,
                              terminal_manifest_sha256=pin, offhost_receipt_sha256=args.offhost_receipt_sha256,
                              retirement_receipt_sha256=args.retirement_receipt_sha256)
            inputs = {"terminal.json": directory / "observation.json", "offhost.json": args.offhost_receipt,
                      "retirement.json": args.retirement_receipt}
        elif args.phase == "authorize":
            require(args.replacement_receipt and args.replacement_receipt_sha256, "explicit replacement receipt and independent pin required")
            original = next(k for k, v in PAIRS.items() if v == args.role)
            replacement_receipt(read_json(args.replacement_receipt, args.replacement_receipt_sha256),
                                transition, args.role, original, hosts)
            transition.update(approval_receipt_sha256=args.replacement_receipt_sha256)
            inputs = {"replacement.json": args.replacement_receipt}
        else:
            require(len(args.observation) == 2 and args.restore_receipt and args.restore_receipt_sha256,
                    "recovery checkpoint requires adoption and installed guards and a populated restore receipt")
            inputs = {}
            uuids = {}
            for directory, pin in args.observation:
                directory = within_base(base, Path(directory).absolute())
                verify_manifest(directory, pin)
                witness = load_record(directory, "observation.json")
                mode = witness["observation"]["mode"]
                require(mode in {"existing", "installed"} and mode + ".json" not in inputs, "duplicate recovery observation")
                guard_witness(witness, scope, e_pin, args.role, hosts[args.role], mode, pins)
                require(witness.get("evidence_directory") == directory.name and
                        witness["known_hosts_sha256"] == replacement_ssh_pin(events, args.role),
                        "observation location or replacement SSH pin differs")
                inputs[mode + ".json"] = directory / "observation.json"
                uuids[mode] = witness["observation"]["uuid"]
                transition[mode + "_manifest_sha256"] = pin
            require(uuids.keys() == {"existing", "installed"} and uuids["existing"] == uuids["installed"],
                    "replacement adopted filesystem identity changed")
            original = next(k for k, v in PAIRS.items() if v == args.role)
            restore_receipt(read_json(args.restore_receipt, args.restore_receipt_sha256),
                            event_scope(scope, e_pin, pins, step), args.role, hosts[args.role],
                            load_record(retired[original], "offhost.json"), uuids["installed"])
            transition.update(restore_receipt_sha256=args.restore_receipt_sha256)
            inputs["restore.json"] = args.restore_receipt
        folder, digest = save_event(base, e_pin, pins, transition, inputs)
        replay_events(base, e_pin, [*pins, digest], scope, original_hosts)
        print(f"PSM_REPLACEMENT_EVENT={step}\nEVENT_STATUS=PASS_SCOPED\nEVIDENCE_DIR={folder}\nEVENT_SHA256={digest}")
        return 0
    folder = evidence_dir(base, args.batch)
    if args.phase == "observe":
        require(args.role in hosts and args.role not in retired and args.ssh_key and args.known_hosts
                and args.known_hosts_sha256 and args.mode, "explicit live role, SSH key, known-hosts pin and guard mode required")
        allowed = {"RP", "RI"} if args.batch in ("F", "G") else {"P", "I"} if args.batch != "E" else set(hosts) - set(retired)
        require(args.role in allowed and args.mode in ({"blank"} if args.batch == "A" else
                {"blank", "existing", "installed"} if args.batch == "E" and args.role in PAIRS.values() else {"installed"}),
                "role or guard mode is not authorized at this stage")
        private_file(args.ssh_key)
        private_file(args.known_hosts, args.known_hosts_sha256)
        if args.role in PAIRS.values():
            require(args.known_hosts_sha256 == replacement_ssh_pin(events, args.role), "replacement SSH pin differs")
        host = hosts[args.role]
        argv = ["sudo", "-n", "/usr/bin/python3", "-B", "-I", "-", "--host-json", json.dumps(host),
                "--candidate", args.candidate, "--tree", args.tree, "--mode", args.mode,
                "--console-sha256", sha(ROOT / "tests/host-acceptance/dashboard-console.py")]
        if args.uuid:
            argv += ["--uuid", args.uuid]
        output = guard_command(["ssh", "-F", "/dev/null", "-o", "ClearAllForwardings=yes", "-o", "BatchMode=yes",
                          "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
                          "-o", f"UserKnownHostsFile={args.known_hosts.resolve()}", "-o", "GlobalKnownHostsFile=/dev/null",
                          "-o", "ConnectTimeout=12", "-i", str(args.ssh_key.resolve()), host["ssh_address"], shlex.join(argv)],
                         input_bytes=(HERE / "native-host-guard.py").read_bytes(), timeout=240)
        observed = json.loads(output)
        witness = {**record, "event_sha256": pins, "role": args.role, "approved_host": host,
                   "observation": observed, "disposition": "PASS_SCOPED", "evidence_directory": folder.name,
                   "known_hosts_sha256": args.known_hosts_sha256,
                   "begin_manifest_sha256": args.begin_manifest_sha256}
        guard_witness(witness, scope, args.begin_manifest_sha256, args.role, host, args.mode, pins)
        write_json(folder / "observation.json", witness)
        outcome = "PASS_SCOPED"
    else:
        require(args.cases and args.cases_sha256, "closing requires pinned case index")
        needed = {("P", "blank"), ("I", "blank")} if args.batch == "A" else (
            {("RP", "installed"), ("RI", "installed")} if args.batch in ("E", "F", "G") else {("P", "installed"), ("I", "installed")})
        if args.batch == "E":
            require(len(pins) == len(STEPS) and set(retired) == {"P", "I"}, "both sealed originals and authorized replacements required")
            for role, directory in retired.items():
                shutil.copyfile(directory / "terminal.json", folder / ("host-" + role + ".json"))
            for n, role in ((2, "RI"), (5, "RP")):
                for mode in ("existing", "installed"):
                    shutil.copyfile(events[n] / (mode + ".json"), folder / f"recovery-{role}-{mode}.json")
        seen = {}
        for directory, pin in args.observation:
            location = within_base(base, Path(directory).absolute())
            verify_manifest(location, pin)
            witness = load_record(location, "observation.json")
            role, mode = witness.get("role"), witness.get("observation", {}).get("mode")
            require((role, mode) in needed and (role, mode) not in seen, "unexpected or duplicate host observation")
            observed_pins = witness.get("event_sha256")
            require(observed_pins == pins, "observation authorization scope differs")
            guard_witness(witness, scope, args.begin_manifest_sha256, role, hosts[role], mode, observed_pins)
            require(all(witness.get(k) == v for k, v in record.items()), "observation predecessor scope differs")
            if role in PAIRS.values():
                require(witness["known_hosts_sha256"] == replacement_ssh_pin(events, role), "replacement SSH pin changed")
            seen[role, mode] = witness["observation"].get("uuid")
            shutil.copyfile(location / "observation.json", folder / f"host-{role}-{mode}.json")
        require(seen.keys() == needed, "missing required guarded host observations")
        if args.batch == "E":
            for n, role in ((2, "RI"), (5, "RP")):
                require(seen[role, "installed"] == load_record(events[n], "installed.json")["observation"]["uuid"],
                        "recovered destination filesystem identity changed")
            record.update(recovery_begin_directory=e_start.name, recovery_begin_sha256=e_pin, event_sha256=pins)
        completed = {**record, **reconcile(args.batch, read_json(args.cases, args.cases_sha256), start, args.cases.parent),
                     "begin_manifest_sha256": args.begin_manifest_sha256}
        for name in sorted({row["file"] for row in completed["cases"].values()}):
            destination = folder / ("case-" + name)
            shutil.copyfile(args.cases.parent / name, destination)
            require(all(sha(destination) == row["evidence_sha256"] for row in completed["cases"].values()
                        if row["file"] == name), "case receipt changed while copying")
        write_json(folder / "completion.json", completed)
        outcome = completed["disposition"]
    write_json(folder / "exit.json", {"exit_code": 0 if outcome == "PASS_SCOPED" else 2, "disposition": outcome})
    pin = manifest(folder)
    if args.phase == "observe":
        print(f"PSM_OBSERVATION=PASS_SCOPED\nEVIDENCE_DIR={folder}\nMANIFEST_SHA256={pin}")
        return 0
    return emit(args.batch, outcome, folder, pin)


def main():
    os.umask(0o077)
    args = parse()
    try:
        args.evidence_base.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = args.evidence_base.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not stat.S_IMODE(info.st_mode) & 0o077, "evidence base must be private and owned")
        # Serialize all ledger reads and writes. A partial event is a HOLD, not
        # permission to overwrite history or retry against an earlier prefix.
        descriptor = os.open(args.evidence_base / ".native-lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "rb") as lock:
            info = os.fstat(lock.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and not stat.S_IMODE(info.st_mode) & 0o077, "unsafe evidence lock")
            fcntl.flock(lock, fcntl.LOCK_EX)
            return run(args)
    except (Hold, OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print("HOLD: " + (str(error) if isinstance(error, Hold) else type(error).__name__), file=sys.stderr)
        return 2


if __name__ == "__main__":
    print("HOLD: superseded multi-appliance CLI; use PSM-Native-OneShot.sh", file=sys.stderr)
    raise SystemExit(2)
