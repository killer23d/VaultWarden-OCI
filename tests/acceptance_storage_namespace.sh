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
    if mountpoint -q "$target/state/foreign-netns"; then umount "$target/state/foreign-netns" || return 1; fi
    if mountpoint -q "$work/netns"; then umount "$work/netns" || return 1; fi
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
# A real namespace-file bind is present on busy container hosts. Do not
# rely on the hosted runner happening to have running application networks.
touch "$work/netns"
mount --bind /proc/self/ns/net "$work/netns"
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
# Require the actual kernel record (not a fabricated row), in both views.
nsfs = [m for m in storage._mountinfo("self")
        if m.target == str(Path(__file__).parent / "netns")]
assert nsfs and all(m.fs_type == "nsfs" for m in nsfs), "namespace bind missing"
assert all(storage._NSFS_ROOT.fullmatch(m.root) for m in nsfs), "expected a namespace handle root"
print("REAL_NSFS_HANDLE=PASS", scenario)
row, = json.loads(subprocess.check_output(
    ["lsblk", "-J", "-p", "--tree", "-o", "PATH,TYPE,RO,MOUNTPOINTS", device]
))["blockdevices"]
assert row["ro"] is False
if scenario == "unmounted":
    assert row["mountpoints"] in ([], [None]), "unexpected unmounted lsblk representation"
    storage._verify_unmounted(device)
    print("REAL_UNMOUNTED_TOPOLOGY=PASS")
    sys.exit(0)
try:
    storage._verify_unmounted(device)
except storage.StorageError as error:
    assert error.predicate == "unmounted_namespace_conflict", str(error)
else:
    raise AssertionError("real mounted device accepted as unmounted")
targets = set(row["mountpoints"])
root = str(storage.STATE_ROOT)
expected = {root, root + "/state"} if scenario == "sandbox" else {root}
if scenario in {"unauthorized", "foreign"}:
    try:
        storage._verify_mount_topology(device, targets, runtime=True)
    except storage.StorageError as error:
        assert "host.exclusive" in str(error), str(error)
        print("REAL_HOST_BIND_REJECTED" if scenario == "unauthorized" else "REAL_FOREIGN_NSFS_REJECTED")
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
touch "$target/state/foreign-netns"
mount --bind /proc/self/ns/net "$target/state/foreign-netns"
python3 -B -I "$work/probe.py" "$target" "$loop" foreign
umount "$target/state/foreign-netns"
umount "$target"
python3 -B -I "$work/probe.py" "$target" "$loop" unmounted
