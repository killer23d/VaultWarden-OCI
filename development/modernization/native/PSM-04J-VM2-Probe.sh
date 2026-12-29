#!/usr/bin/env bash
# Read-only comparison on the admitted original P appliance. No installed
# release changes, timer manipulation, provider requests beyond OCI IMDS,
# secret reads, or acceptance ledger mutations.
set -euo pipefail
umask 077
OLD=f9b6370458fda3193e87b235735c5526d626efb8
OLD_TREE=d0fa277bf7381bcd8ef300330f390561d86fc310
PREVIOUS=75769a5ba0b6529b3fafde9b69650762c4087718
PREVIOUS_TREE=911827903bf3f637c918d679f505c5d7471a9678
PREVIOUS_EVIDENCE=156f0dc6ee98e778c37977d0d956e0dfd390205d645f66342f769dd8e8b44822
UUID=f35ba206-998a-4afc-9f03-9bea127ebce6
test "$#" = 2
CANDIDATE="$1"; TREE="$2"
[[ "$CANDIDATE" =~ ^[0-9a-f]{40}$ && "$TREE" =~ ^[0-9a-f]{40}$ ]]
test "$CANDIDATE" != "$OLD"
test "$CANDIDATE" != "$PREVIOUS"
source_dir="$(cd "$(dirname "$0")/../../.." && pwd)"
test "$(git -C "$source_dir" rev-parse HEAD)" = "$CANDIDATE"
test "$(git -C "$source_dir" rev-parse HEAD^{tree})" = "$TREE"
test "$(git -C "$source_dir" rev-parse "$OLD^{tree}")" = "$OLD_TREE"
git -C "$source_dir" merge-base --is-ancestor "$OLD" "$CANDIDATE"
test "$(git -C "$source_dir" rev-parse "$PREVIOUS^{tree}")" = "$PREVIOUS_TREE"
git -C "$source_dir" merge-base --is-ancestor "$PREVIOUS" "$CANDIDATE"
test -z "$(git -C "$source_dir" status --porcelain --untracked-files=all)"
test "$(hostname -s)" = vaultwarden-oci-2-vnic
. /etc/os-release
test "$ID:$VERSION_ID:$VERSION_CODENAME:$(uname -m)" = ubuntu:26.04:resolute:aarch64
sudo -n true
# The prior native evidence is independently pinned; never regenerate it.
(
    cd "$HOME/psm04i-vm2-probe.YaCpOr"
    printf '%s  %s\n' "$PREVIOUS_EVIDENCE" SHA256SUMS | sha256sum -c --strict
    sha256sum -c --strict SHA256SUMS
)
evidence="$(mktemp -d "$HOME/psm04j-vm2-probe.XXXXXX")"
stage=""
step=initialize
finish() {
    rc=$?
    trap - EXIT
    if [[ -n "$stage" ]]; then sudo -n rm -rf -- "$stage" || rc=2; fi
    printf 'candidate=%s\ntree=%s\nuuid=%s\nlast_step=%s\nexit=%s\n' \
        "$CANDIDATE" "$TREE" "$UUID" "$step" "$rc" > "$evidence/result.txt"
    # Seal even an incomplete result. Do not print raw command output or
    # untrusted records; probe-result.txt contains deliberately sanitized fields.
    if (cd "$evidence" && find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c --strict SHA256SUMS); then
        printf 'EVIDENCE_DIR=%s\nMANIFEST_SHA256=%s\n' "$evidence" "$(sha256sum "$evidence/SHA256SUMS" | cut -d' ' -f1)"
    else
        rc=2; step=evidence_integrity
        printf 'EVIDENCE_DIR=%s\nMANIFEST_SHA256=NOT_VERIFIED\n' "$evidence"
    fi
    cat "$evidence/result.txt"
    if [[ -f "$evidence/probe-result.txt" ]]; then cat "$evidence/probe-result.txt"; fi
    if (( rc == 0 )); then
        printf 'PSM04J_VM2=PASS_SCOPED_MATCHING_SANDBOX_ONLY\nINSTALLED_CANDIDATE=ORIGINAL_UNCHANGED\nNATURAL_TIMER_REQUALIFICATION=NOT_RUN\n'
    else
        printf 'PSM04J_VM2=HOLD\nFAILED_STEP=%s\nEXIT=%s\n' "$step" "$rc"
    fi
    printf 'PUBLICATION=HOLD\n'
    exit "$rc"
}
trap finish EXIT
stage="$(sudo -n mktemp -d /run/psm04j-vm2-probe.XXXXXX)"
step=source_and_installed_hashes
unit=vaultwarden-oci-update-check.service
installed=/opt/vaultwarden-oci/current/vaultwarden_oci/storage.py
# Capture exact original source blobs, never secrets.
git -C "$source_dir" show "$OLD:vaultwarden_oci/storage.py" > "$evidence/original.py"
git -C "$source_dir" show "$PREVIOUS:vaultwarden_oci/storage.py" > "$evidence/previous.py"
git -C "$source_dir" show "$CANDIDATE:vaultwarden_oci/storage.py" > "$evidence/corrected.py"
git -C "$source_dir" show "$CANDIDATE:development/modernization/native/native-storage-probe.py" > "$evidence/probe.py"
test "$(sha256sum "$evidence/previous.py" | cut -d' ' -f1)" = "$(sha256sum "$HOME/psm04i-vm2-probe.YaCpOr/corrected.py" | cut -d' ' -f1)"
git -C "$source_dir" show "$OLD:systemd/$unit" > "$evidence/original.service"
old_hash="$(sha256sum "$evidence/original.py" | cut -d' ' -f1)"
unit_hash="$(sha256sum "$evidence/original.service" | cut -d' ' -f1)"
test "$(sudo -n sha256sum "$installed" | cut -d' ' -f1)" = "$old_hash"
test "$(sudo -n sha256sum "/etc/systemd/system/$unit" | cut -d' ' -f1)" = "$unit_hash"
# Local root-owned approval is corroborating evidence only, not a substitute
# for K's independently pinned approval or a new-candidate acceptance chain.
step=host_admission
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
step=effective_unit_hardening
for pair in 'ProtectSystem=strict' 'ProtectHome=yes' 'PrivateTmp=yes' 'NoNewPrivileges=yes' \
    'User=root' 'Group=root' 'ReadWritePaths=/var/lib/vaultwarden-oci/state /run/vaultwarden-oci' \
    'DropInPaths=' 'FragmentPath=/etc/systemd/system/vaultwarden-oci-update-check.service'; do
    key="${pair%%=*}"; expected="${pair#*=}"
    actual="$(systemctl show "$unit" -p "$key" --value)"
    test "$actual" = "$expected"
done
step=stage_verified_sources
for name in previous.py corrected.py probe.py; do
    sudo -n install -m 0400 "$evidence/$name" "$stage/$name"
    test "$(sha256sum "$evidence/$name" | cut -d' ' -f1)" = "$(sudo -n sha256sum "$stage/$name" | cut -d' ' -f1)"
done
hash_state() {
    sudo -n sha256sum /etc/vaultwarden-oci/storage-identity.json /var/lib/vaultwarden-oci/.vaultwarden-oci-volume.json "$installed" "/etc/systemd/system/$unit"
}
step=before_identity
hash_state > "$evidence/before.txt"
step=matching_systemd_sandbox
set +e
sudo -n systemd-run --quiet --wait --pipe --collect \
    -p ProtectSystem=strict -p ProtectHome=yes -p PrivateTmp=yes \
    -p NoNewPrivileges=yes -p User=root -p Group=root \
    -p 'ReadWritePaths=/var/lib/vaultwarden-oci/state /run/vaultwarden-oci' \
    /usr/bin/python3 -B -I "$stage/probe.py" "$installed" "$stage/previous.py" "$stage/corrected.py" "$UUID" \
    > "$evidence/probe-result.txt" 2>&1
probe_rc=$?
set -e
printf '%s\n' "$probe_rc" > "$evidence/probe-exit.txt"
step=after_identity
hash_state > "$evidence/after.txt"
cmp "$evidence/before.txt" "$evidence/after.txt"
step=verifier_comparison
test "$probe_rc" = 0
grep -Fxq 'original_exit=1' "$evidence/probe-result.txt"
grep -Fxq 'psm04i_exit=1' "$evidence/probe-result.txt"
grep -Fxq 'corrected_exit=0' "$evidence/probe-result.txt"
grep -Fxq 'PROBE_PREDICATE=PASS' "$evidence/probe-result.txt"
step=complete
