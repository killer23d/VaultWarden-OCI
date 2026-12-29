"""Read-only comparison of exact storage verifiers in one hardened service.

This acceptance-only instrument emits bounded structural evidence. It never
prints unrelated mount paths, sources, option values, raw exceptions or
identity files. The production verifier is the authority for each result.
"""
from __future__ import annotations

import json
import os
import re
import runpy
import stat
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = "/var/lib/vaultwarden-oci"
ALIAS = ROOT + "/state"
ORIGINAL_ERROR = "selected device is ambiguous, read-only, has child devices or is mounted elsewhere"
PREVIOUS_ERROR = "mount namespace evidence is malformed or ambiguous"
HANDLE = re.compile(r"[a-z][a-z0-9_]*:\[[1-9][0-9]*\]\Z")
SAFE_PREDICATE = re.compile(r"(?:1|self|fixture), row [0-9]+: [a-z_]+\Z")
SAFE_TOPOLOGY = re.compile(r"(?:host|self|alias)\.[a-z_]+|runtime_only|distinct_namespace|mount_count")


def safe_error(exc: Exception, filename: str) -> str:
    """No interpolated command stderr, arbitrary path, or option values."""
    msg = str(exc)
    if msg in {ORIGINAL_ERROR, PREVIOUS_ERROR}:
        return msg
    if msg.startswith(PREVIOUS_ERROR + " (") and msg.endswith(")"):
        predicate = msg[len(PREVIOUS_ERROR) + 2:-1]
        if SAFE_PREDICATE.fullmatch(predicate):
            return msg
    if msg.endswith(")") and " (" in msg:
        _, predicate = msg.rsplit(" (", 1)
        if SAFE_TOPOLOGY.fullmatch(predicate[:-1]):
            return "storage_topology_predicate=" + predicate[:-1]
    frames = [f"{f.name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__)
              if f.filename == filename]
    return f"{type(exc).__name__} verifier_frames={','.join(frames) or 'none'}"


def read_tables(number: tuple[int, int]) -> dict[str, str]:
    tables = {}
    for pid in ("1", "self"):
        raw = Path(f"/proc/{pid}/mountinfo").read_bytes().decode("utf-8", "surrogateescape")
        tables[pid] = raw
        count = handles = other = malformed = 0
        for line in raw.removesuffix("\n").split("\n"):
            count += 1
            fields = line.split(" ")
            if len(fields) < 10 or "-" not in fields[6:]:
                malformed += 1
                continue
            divider = fields.index("-", 6)
            if len(fields) != divider + 4:
                malformed += 1
                continue
            fs = fields[divider + 1]
            if fs == "nsfs":
                if HANDLE.fullmatch(fields[3]):
                    handles += 1
                else:
                    other += 1
            target = fields[4]
            if target == ROOT or target.startswith(ROOT + "/") or fields[2] == f"{number[0]}:{number[1]}":
                label = "root" if target == ROOT else "state" if target == ALIAS else "other"
                root_shape = "full" if fields[3] == "/" else "state" if fields[3] == "/state" else "other"
                ids = fields[:3] if (re.fullmatch(r"[0-9]+", fields[0]) and re.fullmatch(r"[0-9]+", fields[1])
                                      and re.fullmatch(r"[0-9]+:[0-9]+", fields[2])) else ["redacted"] * 3
                mode = lambda value: ",".join(x for x in value.split(",") if x in {"ro", "rw"}) or "unknown"
                print(f"MOUNT table={pid} target={label} id={ids[0]} parent={ids[1]} dev={ids[2]} "
                      f"root={root_shape} fs={fs if fs in {'ext4','xfs','nsfs'} else 'other'} "
                      f"mount_mode={mode(fields[5])} super_mode={mode(fields[divider+3])}", flush=True)
        print(f"TABLE table={pid} records={count} nsfs_handles={handles} nsfs_other={other} malformed_shape={malformed}", flush=True)
    return tables


def diagnose_stats() -> None:
    for label, path in (("root", ROOT), ("state", ALIAS), ("host_state", "/proc/1/root" + ALIAS)):
        try:
            info = os.stat(path)
            print(f"STAT target={label} dev={os.major(info.st_dev)}:{os.minor(info.st_dev)} inode={info.st_ino}", flush=True)
        except OSError as exc:
            print(f"STAT target={label} errno={exc.errno}", flush=True)
    try:
        first, current = (os.stat(f"/proc/{pid}/ns/mnt") for pid in ("1", "self"))
        print(f"DISTINCT_NAMESPACE={int(not os.path.samestat(first, current))}", flush=True)
    except OSError as exc:
        print(f"NAMESPACE_STAT_ERRNO={exc.errno}", flush=True)


def run_verifier(label: str, filename: str, uuid: str, tables: dict[str, str]) -> tuple[int, str]:
    try:
        module = runpy.run_path(filename)
        if "_parse_mountinfo" in module:
            for pid, table in tables.items():
                try:
                    parsed = (module["_parse_mountinfo"](table, namespace=pid) if label == "corrected"
                              else module["_parse_mountinfo"](table))
                    print(f"PARSER verifier={label} table={pid} rows={len(parsed)} result=PASS", flush=True)
                except Exception as exc:
                    print(f"PARSER verifier={label} table={pid} result=FAIL reason={safe_error(exc, filename)}", flush=True)
        identity = module["verify"]()
        if identity.uuid != uuid or identity.transport != "local" or identity.mount != ROOT:
            return 1, "verified_identity_mismatch"
        return 0, "verified_identity_match"
    except Exception as exc:
        return 1, safe_error(exc, filename)


def main() -> int:
    original, previous, corrected, uuid = sys.argv[1:]
    try:
        # Query only the dedicated mounted device; no provider or credential data.
        device = subprocess.check_output(["findmnt", "-n", "-o", "SOURCE", "--mountpoint", ROOT],
                                         text=True, stderr=subprocess.PIPE, timeout=20).strip()
        info = os.stat(device)
        if not stat.S_ISBLK(info.st_mode):
            print("PROBE_PREDICATE=selected_block_device")
            return 2
        number = (os.major(info.st_rdev), os.minor(info.st_rdev))
        tables = read_tables(number)
        diagnose_stats()
        row, = json.loads(subprocess.check_output(
            ["lsblk", "-J", "-p", "--tree", "-o", "PATH,TYPE,RO,MOUNTPOINTS", device],
            stderr=subprocess.PIPE, timeout=20))["blockdevices"]
        targets = row["mountpoints"]
        alias_shape = isinstance(targets, list) and len(targets) == 2 and set(targets) == {ROOT, ALIAS}
        print(f"LSBLK alias_shape={int(alias_shape)} block_readonly={row['ro'] is not False}", flush=True)
        if not alias_shape or row["ro"] is not False:
            print("PROBE_PREDICATE=native_lsblk_shape")
            return 2
        results = {}
        for label, filename in (("original", original), ("psm04i", previous), ("corrected", corrected)):
            code, reason = run_verifier(label, filename, uuid, tables)
            results[label] = (code, reason)
            print(f"{label}_exit={code}", flush=True)
            print(f"{label}_reason={reason}", flush=True)
        if results["original"] != (1, ORIGINAL_ERROR):
            print("PROBE_PREDICATE=original_defect_reproduction")
            return 2
        if results["psm04i"] != (1, PREVIOUS_ERROR):
            print("PROBE_PREDICATE=prior_parser_defect_reproduction")
            return 2
        if results["corrected"][0] != 0:
            print("PROBE_PREDICATE=corrected_storage_verify")
            return 1
        print("PROBE_PREDICATE=PASS")
        return 0
    except Exception as exc:
        print(f"PROBE_ERROR={type(exc).__name__}", flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
