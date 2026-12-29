#!/usr/bin/env bash
# Read-only comparison on the admitted original P appliance. No installed
# release changes, timer manipulation, provider requests beyond OCI IMDS,
# secret reads, or acceptance ledger mutations.
set -euo pipefail
umask 077
OLD=f9b6370458fda3193e87b235735c5526d626efb8
OLD_TREE=d0fa277bf7381bcd8ef300330f390561d86fc310
UUID=f35ba206-998a-4afc-9f03-9bea127ebce6
test "$#" = 2
CANDIDATE="$1"; TREE="$2"
[[ "$CANDIDATE" =~ ^[0-9a-f]{40}$ && "$TREE" =~ ^[0-9a-f]{40}$ ]]
test "$CANDIDATE" != "$OLD"
source_dir="$(cd "$(dirname "$0")/../../.." && pwd)"
test "$(git -C "$source_dir" rev-parse HEAD)" = "$CANDIDATE"
test "$(git -C "$source_dir" rev-parse HEAD^{tree})" = "$TREE"
test "$(git -C "$source_dir" rev-parse "$OLD^{tree}")" = "$OLD_TREE"
git -C "$source_dir" merge-base --is-ancestor "$OLD" "$CANDIDATE"
test -z "$(git -C "$source_dir" status --porcelain --untracked-files=all)"
test "$(hostname -s)" = vaultwarden-oci-2-vnic
. /etc/os-release
test "$ID:$VERSION_ID:$VERSION_CODENAME:$(uname -m)" = ubuntu:26.04:resolute:aarch64
sudo -n true
evidence="$(mktemp -d "$HOME/psm04i-vm2-probe.XXXXXX")"
stage="$(sudo -n mktemp -d /run/psm04i-vm2-probe.XXXXXX)"
finish() {
    rc=$?
    sudo -n rm -rf -- "$stage" || rc=2
    if (( rc != 0 )); then
        printf 'PSM04I_VM2=HOLD\nPARTIAL_EVIDENCE_DIR=%s\nEXIT=%s\nPUBLICATION=HOLD\n' "$evidence" "$rc"
    fi
    exit "$rc"
}
trap finish EXIT
unit=vaultwarden-oci-update-check.service
installed=/opt/vaultwarden-oci/current/vaultwarden_oci/storage.py
# Capture exact original source blobs, never secrets.
git -C "$source_dir" show "$OLD:vaultwarden_oci/storage.py" > "$evidence/original.py"
git -C "$source_dir" show "$CANDIDATE:vaultwarden_oci/storage.py" > "$evidence/corrected.py"
git -C "$source_dir" show "$OLD:systemd/$unit" > "$evidence/original.service"
old_hash="$(sha256sum "$evidence/original.py" | cut -d' ' -f1)"
unit_hash="$(sha256sum "$evidence/original.service" | cut -d' ' -f1)"
test "$(sudo -n sha256sum "$installed" | cut -d' ' -f1)" = "$old_hash"
test "$(sudo -n sha256sum "/etc/systemd/system/$unit" | cut -d' ' -f1)" = "$unit_hash"
# Local root-owned approval is corroborating evidence only, not a substitute
# for K's independently pinned approval or a new-candidate acceptance chain.
sudo -n /usr/bin/python3 -B -I - "$UUID" "$OLD" "$OLD_TREE" <<'PY' > "$evidence/host.txt"
import json, os, stat, sys, urllib.request
from pathlib import Path
uuid, candidate, tree = sys.argv[1:]
p = Path("/root/psm-approval.json")
info = p.lstat()
assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and stat.S_IMODE(info.st_mode) == 0o600
a = json.loads(p.read_text())
assert a["authorization"] == "DISPOSABLE-PSM-SINGLE-SLOT"
assert a["candidate"] == candidate and a["tree"] == tree
h = a["host"]
assert h["hostname"] == "vaultwarden-oci-2-vnic" and h["transport"] == "local"
assert h["machine_id"] == Path("/etc/machine-id").read_text().strip()
request = urllib.request.Request("http://169.254.169.254/opc/v2/instance/", headers={"Authorization": "Bearer Oracle"})
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as reply:
    assert json.loads(reply.read(1048576))["id"] == h["instance_id"]
sys.path.insert(0, "/opt/vaultwarden-oci/current")
from vaultwarden_oci import storage
identity = storage.verify()
assert identity.uuid == uuid and identity.transport == "local"
assert storage._real_device(h["boot_device"]) in storage.device_family(storage.root_source())
assert storage._real_device(h["data_device"]) == identity.source
print("VM2_ADMISSION=PASS_SCOPED_READ_ONLY")
PY
# Refuse effective configuration drift. Match the real service sandbox
# properties, but do not run its updater or touch its timer/receipt.
for pair in 'ProtectSystem=strict' 'ProtectHome=yes' 'PrivateTmp=yes' 'NoNewPrivileges=yes' \
    'User=root' 'Group=root' 'ReadWritePaths=/var/lib/vaultwarden-oci/state /run/vaultwarden-oci' \
    'DropInPaths=' 'FragmentPath=/etc/systemd/system/vaultwarden-oci-update-check.service'; do
    key="${pair%%=*}"; expected="${pair#*=}"
    actual="$(systemctl show "$unit" -p "$key" --value)"
    test "$actual" = "$expected"
done
sudo -n install -m 0400 "$evidence/corrected.py" "$stage/storage.py"
test "$(sha256sum "$evidence/corrected.py" | cut -d' ' -f1)" = "$(sudo -n sha256sum "$stage/storage.py" | cut -d' ' -f1)"
cat > "$evidence/probe.py" <<'PY'
import json, runpy, subprocess, sys
from pathlib import Path
root = "/var/lib/vaultwarden-oci"
dev = subprocess.check_output(["findmnt", "-n", "-o", "SOURCE", "--mountpoint", root], text=True).strip()
row, = json.loads(subprocess.check_output(
    ["lsblk", "-J", "-p", "--tree", "-o", "PATH,TYPE,RO,MOUNTPOINTS", dev]
))["blockdevices"]
assert row["ro"] is False and set(row["mountpoints"]) == {root, root + "/state"}
print("LSBLK=" + json.dumps(row, sort_keys=True), flush=True)
for line in Path("/proc/self/mountinfo").read_text().splitlines():
    fields = line.split()
    if fields[4] in {root, root + "/state"}:
        print("MOUNTINFO=" + line, flush=True)
runpy.run_path(sys.argv[1], run_name="__main__")
PY
sudo -n install -m 0400 "$evidence/probe.py" "$stage/probe.py"
hash_state() {
    sudo -n sha256sum /etc/vaultwarden-oci/storage-identity.json /var/lib/vaultwarden-oci/.vaultwarden-oci-volume.json "$installed" "/etc/systemd/system/$unit"
}
hash_state > "$evidence/before.txt"
probe() {
    sudo -n systemd-run --quiet --wait --pipe --collect \
        -p ProtectSystem=strict -p ProtectHome=yes -p PrivateTmp=yes \
        -p NoNewPrivileges=yes -p User=root -p Group=root \
        -p 'ReadWritePaths=/var/lib/vaultwarden-oci/state /run/vaultwarden-oci' \
        /usr/bin/python3 -B -I "$stage/probe.py" "$1"
}
set +e
probe "$installed" > "$evidence/original-result.txt" 2>&1
old_rc=$?
set -e
printf '%s\n' "$old_rc" > "$evidence/original-exit.txt"
test "$old_rc" = 1
grep -Fxq 'FAIL: selected device is ambiguous, read-only, has child devices or is mounted elsewhere' "$evidence/original-result.txt"
set +e
probe "$stage/storage.py" > "$evidence/corrected-result.txt" 2>&1
new_rc=$?
set -e
printf '%s\n' "$new_rc" > "$evidence/corrected-exit.txt"
hash_state > "$evidence/after.txt"
cmp "$evidence/before.txt" "$evidence/after.txt"
printf 'candidate=%s\ntree=%s\noriginal_exit=%s\ncorrected_exit=%s\nuuid=%s\n' "$CANDIDATE" "$TREE" "$old_rc" "$new_rc" "$UUID" > "$evidence/result.txt"
(cd "$evidence" && sha256sum ./*.txt ./*.py ./*.service > SHA256SUMS && sha256sum -c --strict SHA256SUMS)
printf 'EVIDENCE_DIR=%s\nMANIFEST_SHA256=%s\n' "$evidence" "$(sha256sum "$evidence/SHA256SUMS" | cut -d' ' -f1)"
cat "$evidence/result.txt"
test "$new_rc" = 0
printf 'PSM04I_VM2=PASS_SCOPED_MATCHING_SANDBOX_ONLY\nINSTALLED_CANDIDATE=ORIGINAL_UNCHANGED\nNATURAL_TIMER_REQUALIFICATION=NOT_RUN\nPUBLICATION=HOLD\n'
