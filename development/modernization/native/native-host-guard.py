#!/usr/bin/env python3
"""Read-only disposable host guard, sent over the explicitly pinned SSH session."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import runpy
import subprocess
import sys
import urllib.request
from pathlib import Path


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host-json", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--console-sha256", required=True)
    p.add_argument("--mode", choices=("blank", "existing", "installed"), required=True)
    p.add_argument("--uuid")
    p.add_argument("--transition-installed", action="store_true")
    args = p.parse_args()
    operation = "approval_input"
    try:
        check(not args.transition_installed or args.mode == "installed", "transition guard is installed-only")
        host = json.loads(args.host_json)
        source = Path(host["source"])
        operation = "companion_integrity"
        companion = source / "tests/host-acceptance/dashboard-console.py"
        check(not companion.is_symlink() and hashlib.sha256(companion.read_bytes()).hexdigest() == args.console_sha256,
              "companion source checksum mismatch")
        console = runpy.run_path(str(companion))
        operation = "native_host"
        account = console["native_host"](host["hostname"])
        operation = "source_identity"
        console["verified_source"](source, args.candidate, account)
        tree = console["read_command"](["/usr/sbin/runuser", "-u", account.pw_name, "--", "/usr/bin/git", "-C", str(source), "rev-parse", "HEAD^{tree}"])
        check(tree.returncode == 0 and tree.stdout.strip() == args.tree, "source tree mismatch")
        operation = "machine_identity"
        check(Path("/etc/machine-id").read_text().strip() == host["machine_id"], "machine identity mismatch")
        operation = "provider_identity"
        request = urllib.request.Request("http://169.254.169.254/opc/v2/instance/", headers={"Authorization": "Bearer Oracle"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as response:
            check(json.loads(response.read(1048576)).get("id") == host["instance_id"], "OCI instance identity mismatch")
        operation = "source_import"
        sys.path.insert(0, str(source))
        from vaultwarden_oci import install, storage, update_versions
        operation = "boot_identity"
        check(storage._real_device(host["boot_device"]) in storage.device_family(storage.root_source()), "approved boot block lineage differs")
        operation = "storage_preflight"
        selection = storage.preflight(host["data_device"])
        operation = "transport_identity"
        check(selection.transport == host["transport"], "storage transport mismatch")
        if args.mode in {"blank", "existing"}:
            operation = "fresh_host"
            check(not storage.STATE_ROOT.is_mount() and not storage.HOST_IDENTITY_FILE.exists(), "state is not a fresh host")
            if args.mode == "blank":
                operation = "blank_signatures"
                check(not args.uuid and not storage._blkid(selection.resolved, "TYPE", runner=storage.run) and not storage._signature_types(selection.resolved, runner=storage.run), "approved volume is not proven blank")
            else:
                operation = "existing_signatures"
                check(args.uuid and storage._blkid(selection.resolved, "UUID", runner=storage.run) == args.uuid and storage._blkid(selection.resolved, "TYPE", runner=storage.run) in {"ext4", "xfs"}, "approved existing filesystem identity differs")
            operation = "appliance_absent"
            for path in (Path("/etc/vaultwarden-oci"), Path("/opt/vaultwarden-oci")):
                check(not path.exists() and not path.is_symlink(), "appliance already exists")
        else:
            operation = "installed_storage"
            check(args.uuid, "recorded installed filesystem UUID is required")
            identity = storage.verify()
            check(identity.uuid == args.uuid and identity.source == selection.resolved and identity.transport == selection.transport,
                  "installed data identity differs")
            operation = "installed_source"
            installed, kind, _ = console["verify_installation"](source, install, update_versions)
            allowed = {"exact_source_manifest"}
            if args.transition_installed:
                # The ordinary updater freezes exact architecture pins. The
                # companion checks every installed byte, unit, owner and mode.
                allowed.add("canonical_arm64_frozen_manifest")
            check(installed.is_dir() and kind in allowed, "installed manifest differs from exact reviewed source")
        operation = "receipt"
        print(json.dumps({**({"installed_manifest": kind} if args.mode == "installed" else {}),
                          "verdict": "PASS_SCOPED", "mode": args.mode, "candidate": args.candidate,
                          "tree": args.tree, "transport": selection.transport, "uuid": args.uuid, "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                          "volume_identity": "verified Linux block lineage; OCI volume resource IDs require separate console readback",
                          "host_identity": "approved hostname, machine ID, instance ID, OS, ARM64 and SSH pin"}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, ImportError, subprocess.SubprocessError) as error:
        # Only the fixed storage predicate and operation are transmitted.
        # Never include exception messages, command stdout/stderr or argv.
        predicate = getattr(error, "predicate", None) if operation in ("storage_preflight", "installed_storage") else None
        print(json.dumps({"verdict": "HOLD", "reason": type(error).__name__,
                          "operation": operation, "predicate": predicate}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
