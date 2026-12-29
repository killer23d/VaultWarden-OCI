#!/usr/bin/env bash
# Fresh hosted Linux runner only. Exercise real kernel mountinfo and systemd
# sandbox behavior on an isolated disposable loop-backed filesystem.
set -euo pipefail
test "$(id -u)" = 0
test "$(ps -p 1 -o comm=)" = systemd
source_dir="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d /run/vwoci-mount-fixture.XXXXXX)"
target="$(mktemp -d /var/lib/vwoci-mount-fixture.XXXXXX)"
loop=""
cleanup() {
    if mountpoint -q "$target/state"; then umount "$target/state" || return 1; fi
    if mountpoint -q "$target"; then umount "$target" || return 1; fi
    if [[ -n "$loop" ]]; then losetup -d "$loop" || return 1; fi
    rm -rf -- "$work" "$target"
}
trap cleanup EXIT
truncate -s 64M "$work/disk"
loop="$(losetup --find --show "$work/disk")"
mkfs.ext4 -q "$loop"
mount "$loop" "$target"
mkdir "$target/state"
cp -r "$source_dir/vaultwarden_oci" "$work/"
cat > "$work/probe.py" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from vaultwarden_oci import storage

storage.STATE_ROOT = Path(sys.argv[1])
device, scenario = sys.argv[2:]
row, = json.loads(subprocess.check_output(
    ["lsblk", "-J", "-p", "--tree", "-o", "PATH,TYPE,RO,MOUNTPOINTS", device]
))["blockdevices"]
assert row["ro"] is False
targets = set(row["mountpoints"])
root = str(storage.STATE_ROOT)
expected = {root, root + "/state"} if scenario == "sandbox" else {root}
if scenario == "unauthorized":
    try:
        storage._verify_mount_topology(device, targets, runtime=True)
    except storage.StorageError:
        print("REAL_HOST_BIND_REJECTED")
    else:
        raise AssertionError("host bind was accepted")
else:
    assert targets == expected, (scenario, targets)
    storage._verify_mount_topology(device, targets, runtime=True)
    print("REAL_MOUNT_TOPOLOGY=PASS", scenario)
PY
python3 -B -I "$work/probe.py" "$target" "$loop" host
systemd-run --quiet --wait --pipe --collect \
    -p ProtectSystem=strict -p ProtectHome=yes -p PrivateTmp=yes \
    -p NoNewPrivileges=yes -p "ReadWritePaths=$target/state $work" \
    /usr/bin/python3 -B -I "$work/probe.py" "$target" "$loop" sandbox
mount --bind "$target/state" "$target/state"
python3 -B -I "$work/probe.py" "$target" "$loop" unauthorized
umount "$target/state"
