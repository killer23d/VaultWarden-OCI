#!/usr/bin/env python3
"""PSM native acceptance coordinator; read-only guards, private evidence only.

No formatting, installation, provider mutation, reboot, restore, or automatic
acceptance verdict is performed here. A batch is closed only against named,
independently checksum-verified evidence files and operator case dispositions.
"""
from __future__ import annotations

import argparse
import hashlib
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
    "B": ("N1", "N2", "N3", "R1", "R2", "R3", "R4", "headless-interactive", "kit", "inventory"),
    "C": ("application", "crowdsec", "C1", "C2", "C3", "C4-scope", "S1", "S2", "S3", "S4"),
    "D": ("N4", "N5", "N6", "N7", "N8", "N10"),
    "E": ("N9", "D1", "D2", "D3", "D4", "natural-backup", "retention"),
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


def read_json(path: Path, digest: str) -> dict:
    result = json.loads(private_file(path, digest).read_text(encoding="utf-8"))
    require(isinstance(result, dict), "input JSON must be an object")
    return result


def command(argv: list[str], *, timeout=40, input_bytes=None) -> bytes:
    result = subprocess.run(argv, input=input_bytes, stdin=subprocess.DEVNULL if input_bytes is None else None,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    require(result.returncode == 0, "required command failed; inspect privately")
    return result.stdout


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


def approved_hosts(approval: dict) -> dict:
    require(approval.get("authorization") == "DISPOSABLE-PSM-NATIVE-ONLY", "explicit disposable authorization required")
    hosts = approval.get("hosts")
    require(isinstance(hosts, dict) and {"P", "I"} <= hosts.keys() <= {"P", "I", "RP", "RI"}, "explicit P/I and optional replacement host definitions required")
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
            require(host[field] not in used, "duplicate resource in host approval")
            used.add(host[field])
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


def reconcile(batch: str, case_rows: dict, begin: dict, evidence: Path) -> dict:
    require(set(case_rows) == set(CASES[batch]), "case evidence set differs from the required batch")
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


def main() -> int:
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch", choices=tuple(CASES))
    p.add_argument("phase", choices=("begin", "observe", "close"))
    p.add_argument("--candidate", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--artifact", required=True, type=Path)
    p.add_argument("--artifact-sha256", required=True)
    p.add_argument("--approval", required=True, type=Path)
    p.add_argument("--approval-sha256", required=True)
    p.add_argument("--evidence-base", required=True, type=Path)
    p.add_argument("--previous", type=Path)
    p.add_argument("--previous-manifest-sha256")
    p.add_argument("--begin", type=Path)
    p.add_argument("--begin-manifest-sha256")
    p.add_argument("--cases", type=Path)
    p.add_argument("--cases-sha256")
    p.add_argument("--role", choices=("P", "I", "RP", "RI"))
    p.add_argument("--ssh-key", type=Path)
    p.add_argument("--known-hosts", type=Path)
    p.add_argument("--mode", choices=("blank", "existing", "installed"))
    p.add_argument("--uuid")
    p.add_argument("--observation", nargs=2, metavar=("DIR", "MANIFEST_SHA256"), action="append", default=[])
    args = p.parse_args()
    folder = None
    try:
        source_guard(args.candidate, args.tree, args.artifact, args.artifact_sha256)
        approval = read_json(args.approval, args.approval_sha256)
        hosts = approved_hosts(approval)
        prior = None
        if args.previous is not None:
            require(args.previous_manifest_sha256, "previous manifest pin is required")
            verify_manifest(args.previous, args.previous_manifest_sha256)
            prior = json.loads((args.previous / "completion.json").read_text())
        next_batch(args.batch, prior, args.candidate, args.approval_sha256)
        require(prior is None or (prior.get("tree") == args.tree and prior.get("artifact_sha256") == args.artifact_sha256), "previous source artifact scope mismatch")
        folder = evidence_dir(args.evidence_base, args.batch)
        record = {"batch": args.batch, "candidate": args.candidate, "tree": args.tree,
                  "artifact_sha256": args.artifact_sha256, "approval_sha256": args.approval_sha256,
                  "previous_manifest_sha256": args.previous_manifest_sha256,
                  "prior_limitation": bool(prior and prior.get("prior_limitation"))}
        if args.phase == "begin":
            record.update(disposition="HOLD_OPERATOR_CASES", required_cases=list(CASES[args.batch]), approved_roles=sorted(hosts))
            write_json(folder / "begin.json", record)
            outcome = "HOLD_OPERATOR_CASES"
        elif args.phase == "observe":
            require(args.role in hosts and args.ssh_key and args.known_hosts and args.mode, "explicit role, SSH key, known-hosts pin and guard mode required")
            private_file(args.ssh_key)
            private_file(args.known_hosts)
            require(args.begin and args.begin_manifest_sha256, "batch begin manifest required")
            verify_manifest(args.begin, args.begin_manifest_sha256)
            start = json.loads((args.begin / "begin.json").read_text())
            require(all(start.get(key) == record[key] for key in record), "begin scope mismatch")
            host = hosts[args.role]
            argv = ["sudo", "-n", "/usr/bin/python3", "-B", "-I", "-", "--host-json", json.dumps(host),
                    "--candidate", args.candidate, "--tree", args.tree, "--mode", args.mode,
                    "--console-sha256", sha(ROOT / "tests/host-acceptance/dashboard-console.py")]
            if args.uuid:
                argv += ["--uuid", args.uuid]
            output = command(["ssh", "-F", "/dev/null", "-o", "ClearAllForwardings=yes", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
                              "-o", f"UserKnownHostsFile={args.known_hosts.resolve()}", "-o", "GlobalKnownHostsFile=/dev/null",
                              "-o", "ConnectTimeout=12", "-i", str(args.ssh_key.resolve()), host["ssh_address"], shlex.join(argv)],
                             input_bytes=(HERE / "native-host-guard.py").read_bytes(), timeout=240)
            observed = json.loads(output)
            require(observed.get("verdict") == "PASS_SCOPED" and observed.get("candidate") == args.candidate
                    and observed.get("tree") == args.tree and observed.get("mode") == args.mode, "remote guard did not pass")
            record.update(role=args.role, observation=observed, disposition="PASS_SCOPED", begin_manifest_sha256=args.begin_manifest_sha256)
            write_json(folder / "observation.json", record)
            outcome = "PASS_SCOPED"
        else:
            require(args.begin and args.begin_manifest_sha256 and args.cases and args.cases_sha256,
                    "closing requires independently pinned begin manifest and case index")
            verify_manifest(args.begin, args.begin_manifest_sha256)
            start = json.loads((args.begin / "begin.json").read_text())
            require(all(start.get(key) == record[key] for key in record) and start.get("disposition") == "HOLD_OPERATOR_CASES", "begin scope mismatch")
            needed = {"P", "I"} if args.batch != "E" else {"P", "I", "RP", "RI"}
            require(needed <= hosts.keys(), "replacement hosts must be approved explicitly before recovery acceptance")
            seen = set()
            for directory, pin in args.observation:
                location = Path(directory)
                verify_manifest(location, pin)
                witness = json.loads((location / "observation.json").read_text())
                role = witness.get("role")
                require(role in needed and role not in seen and all(witness.get(key) == record[key] for key in record)
                        and witness.get("begin_manifest_sha256") == args.begin_manifest_sha256
                        and witness.get("disposition") == "PASS_SCOPED"
                        and witness.get("observation", {}).get("mode") == ("blank" if args.batch == "A" else "installed"),
                        "required native host guard scope differs")
                seen.add(role)
                shutil.copyfile(location / "observation.json", folder / ("host-" + role + ".json"))
            require(seen == needed, "missing required guarded host observations")
            case_rows = read_json(args.cases, args.cases_sha256)
            completed = reconcile(args.batch, case_rows, start, args.cases.parent)
            # Preserve the sanitized operator evidence without copying any private
            # identity, raw credentials, plaintext archives or provider tokens.
            for name in sorted({row["file"] for row in completed["cases"].values()}):
                shutil.copyfile(args.cases.parent / name, folder / ("case-" + name))
            write_json(folder / "completion.json", completed)
            outcome = completed["disposition"]
        write_json(folder / "exit.json", {"exit_code": 0 if outcome == "PASS_SCOPED" else 2, "disposition": outcome})
        digest = manifest(folder)
        print(f"PSM_BATCH_{args.batch}={outcome}\nEVIDENCE_DIR={folder}\nMANIFEST_SHA256={digest}")
        return 0 if outcome == "PASS_SCOPED" else 2
    except (Hold, OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        # Only fixed Hold messages are safe for operator output.
        print("HOLD: " + (str(error) if isinstance(error, Hold) else type(error).__name__), file=sys.stderr)
        if folder:
            print(f"INCOMPLETE_EVIDENCE_DIR={folder}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
