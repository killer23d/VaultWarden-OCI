# PSM native acceptance OneShot handover

**Prepared only, NOT RUN.** Start only after exact-candidate CI qualification
and separate disposable-host authorization. This coordinator verifies source,
inputs, prior evidence and read-only host observations. It does not automate
provider changes or certify human observations merely from a file checksum.
Run the [batch runbook](../PSM-NATIVE-ARM64-ACCEPTANCE.md) for the actual case
tests. A reviewed, sanitized receipt for each case is mandatory.

## 1. Prepare the exact checkout and private inputs

Use Cloud Shell (Linux, Bash, Python with PyYAML, Git and SSH). Get the final
commit, tree, exact workflow artifact SHA-256, launcher and manifest SHA-256
from the verified handover. Do not compute a hash from an untrusted download
and treat it as the expected value. Checkout the exact reviewed commit via
your authorized Git route, not just the branch tip. Keep evidence, archive,
SSH and approval files outside the clean checkout.

```bash
umask 077
cd "$HOME"
# Set these to the independently verified handover values.
CANDIDATE=REPLACE_WITH_EXACT_COMMIT
TREE=REPLACE_WITH_EXACT_TREE
ARTIFACT_SHA=REPLACE_WITH_ARTIFACT_SHA256
MANIFEST_SHA=REPLACE_WITH_INSTRUMENT_MANIFEST_SHA256
LAUNCHER_SHA=REPLACE_WITH_LAUNCHER_SHA256
SOURCE="$HOME/VaultWarden-OCI-psm"
ARTIFACT="$HOME/REPLACE_WITH_EXACT_SOURCE_ARCHIVE"
APPROVAL="$HOME/psm-approval.json"
EVIDENCE="$HOME/psm-native-evidence"
SSH_KEY="$HOME/REPLACE_WITH_APPROVED_KEY"
KNOWN_HOSTS="$HOME/psm-known-hosts"
cd "$SOURCE"
git checkout --detach "$CANDIDATE"
test "$(git rev-parse HEAD^{tree})" = "$TREE"
printf '%s  %s\n' "$ARTIFACT_SHA" "$ARTIFACT" | sha256sum -c --strict
NATIVE="$SOURCE/development/modernization/native"
printf '%s  %s\n' "$LAUNCHER_SHA" "$NATIVE/PSM-Native-OneShot.sh" | sha256sum -c --strict
(cd "$NATIVE" && printf '%s  %s\n' "$MANIFEST_SHA" INSTRUMENTS.sha256 | sha256sum -c --strict && sha256sum -c --strict INSTRUMENTS.sha256)
mkdir -m 700 -p "$EVIDENCE"
```

Use the exact source artifact and digest recorded in the CI quality job. If
the rehearsal did not upload the bytes, reproduce the artifact in the same
reviewed Ubuntu 26.04/Python 3.14 environment using
`python3 -B .github/scripts/build-source-release.py --commit "$CANDIDATE" --tree "$TREE" --output /PRIVATE/NEW/DIRECTORY`.
Match the independently recorded CI digest; do not invent a trusted digest.
Verify the SSH host fingerprints independently via Console, not blind
`ssh-keyscan` trust. Install the same clean exact source checkout on the
approved hosts through their authorized access route. Keep private SSH files
at mode 0600. No native command is authorized by the preparation itself.

Create the approval JSON with `chmod 600` and a private editor. The following
is one role example; repeat with distinct actual values for I, RP and RI.
Use "local" for P/RP and "iscsi" for I/RI. Preapprove all four roles if
cross-attachment recovery is to be performed. Never reuse a protected resource.
Record additional wrong/clone/other fixtures in a private approved inventory
and verify Console IDs at each change.

```json
{
  "authorization": "DISPOSABLE-PSM-NATIVE-ONLY",
  "hosts": {
    "P": {
      "hostname": "REPLACE",
      "instance_id": "ocid1.instance.REPLACE",
      "boot_volume_id": "ocid1.bootvolume.REPLACE",
      "data_volume_id": "ocid1.volume.REPLACE",
      "machine_id": "REPLACE_WITH_32_HEX",
      "data_device": "/dev/disk/by-id/REPLACE",
      "boot_device": "/dev/REPLACE",
      "transport": "local",
      "ssh_address": "ubuntu@REPLACE",
      "source": "/home/ubuntu/VaultWarden-OCI-psm"
    }
  }
}
```

Record the approval file digest after independent resource review. Keep it
constant across the evidence chain; changing approved resources requires
reconciliation and a new chain, not editing a past receipt.

```bash
chmod 600 "$APPROVAL" "$SSH_KEY" "$KNOWN_HOSTS"
APPROVAL_SHA=$(sha256sum "$APPROVAL" | cut -d' ' -f1)
BASE=(--candidate "$CANDIDATE" --tree "$TREE" --artifact "$ARTIFACT" --artifact-sha256 "$ARTIFACT_SHA" --approval "$APPROVAL" --approval-sha256 "$APPROVAL_SHA" --evidence-base "$EVIDENCE")
run_psm() { bash "$NATIVE/PSM-Native-OneShot.sh" "$MANIFEST_SHA" "$@" "${BASE[@]}"; }
```

## 2. Open, observe and close each batch

Example A. An opened batch deliberately returns exit 2 with
`PSM_BATCH_A=HOLD_OPERATOR_CASES`; this is not acceptance. Copy its actual
evidence directory and manifest digest, then collect the approved observations.
Do not set shell-wide `set -e` when expecting this marker.

```bash
run_psm A begin
BEGIN=REPLACE_WITH_PRINTED_EVIDENCE_DIR
BEGIN_SHA=REPLACE_WITH_PRINTED_MANIFEST_SHA256
run_psm A observe --begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA" --role P --mode blank --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS"
run_psm A observe --begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA" --role I --mode blank --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS"
```

Record each printed observation directory and manifest digest. For B–G use
`--mode installed --uuid REPLACE_WITH_RECORDED_UUID` after restoring safe
normal state, not during a fault. On N3 before adoption, an additional
`--mode existing --uuid ...` guard can observe the approved replacement.
E requires installed observations for all four roles; other batches require
P and I. The installed guard verifies Linux/source/inventory, not a provider
attachment readback or the reported test itself.

Read `$BEGIN/begin.json` privately for the exact required case names. Create a
mode-0700 case directory and separate mode-0600 sanitized JSON/text files with
case, action, observed result, relevant bound IDs/checksums and limitations.
Never store raw provider credentials, identities, plaintext secrets or
unreviewed raw logs. Create a private `cases.json` mapping every required
case name to its actual status and receipt (example only):

```json
{"source":{"status":"PASS","file":"source.json","sha256":"REPLACE_WITH_RECEIPT_SHA256"}}
```

Use PASS, FAIL, UNKNOWN or NOT RUN honestly; status is an operator-reviewed
attestation, not inferred from a checksum. Verify receipt hashes before closing.

```bash
P_OBS=REPLACE_WITH_P_OBSERVATION_DIR
P_SHA=REPLACE_WITH_P_OBSERVATION_MANIFEST_SHA256
I_OBS=REPLACE_WITH_I_OBSERVATION_DIR
I_SHA=REPLACE_WITH_I_OBSERVATION_MANIFEST_SHA256
CASES="$HOME/psm-case-receipts/A/cases.json"
chmod 600 "$CASES"
CASES_SHA=$(sha256sum "$CASES" | cut -d' ' -f1)
run_psm A close --begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA" --observation "$P_OBS" "$P_SHA" --observation "$I_OBS" "$I_SHA" --cases "$CASES" --cases-sha256 "$CASES_SHA"
```

For every B–G phase use the previous **closed** directory and pinned digest:
```bash
PREVIOUS=REPLACE_WITH_PREVIOUS_CLOSED_EVIDENCE_DIR
PREVIOUS_SHA=REPLACE_WITH_PREVIOUS_MANIFEST_SHA256
CHAIN=(--previous "$PREVIOUS" --previous-manifest-sha256 "$PREVIOUS_SHA")
run_psm B begin "${CHAIN[@]}"
```
Use the new begin and observation pins for B; append `"${CHAIN[@]}"` to B's
observe/close commands. Repeat through G, updating the batch letter and all
paths/digests. E close needs additional `--observation DIR SHA256` for RP
and RI. Verify each returned directory with:
```bash
(cd REPLACE_WITH_EVIDENCE_DIR && sha256sum -c --strict SHA256SUMS)
```
PASS_SCOPED is a closed, scoped receipt; HOLD or incomplete evidence is a stop.
C2 alone UNKNOWN is REVIEW_REQUIRED, permitting later unrelated cases while
retaining G HOLD. Preserve every directory; do not overwrite or recalculate a
failed prior manifest. Reopen a fresh scoped batch only after investigating and
reconciling state; do not blindly repeat a mutation.

## 3. Controlled interruption (B only, on the authorized native host)

Verify the same instrument pins on the host before execution, copy the reviewed
approval JSON privately to the host with root ownership and mode 0600 (it
contains identifiers, not private recovery keys), independently verify its
hash. Run only after A and Console resource readback, **before** any first
install. Use full site/device arguments from the installation runbook.
```bash
# In the exact host checkout, after verifying the instrument checksums:
CONSOLE_SHA=$(sha256sum tests/host-acceptance/dashboard-console.py | cut -d' ' -f1)
# P: headless explicit public recipient; exact approved device only.
sudo -n /usr/bin/python3 -B -I development/modernization/native/native-interrupt.py --scenario after-release --candidate "$CANDIDATE" --tree "$TREE" --approval /root/psm-approval.json --approval-sha256 "$APPROVAL_SHA" --role P --console-sha256 "$CONSOLE_SHA" --authorize DISPOSABLE-INTERRUPTED-SETUP -- install --auto --confirm-format --domain YOUR_TEST_DOMAIN --url https://YOUR_TEST_DOMAIN --email YOUR_TEST_EMAIL --data-device YOUR_APPROVED_DEVICE --offline-recipient YOUR_PUBLIC_RECIPIENT </dev/null
# I: interactive generated custody; no --auto or supplied recipient.
sudo /usr/bin/python3 -B -I development/modernization/native/native-interrupt.py --scenario after-key --candidate "$CANDIDATE" --tree "$TREE" --approval /root/psm-approval.json --approval-sha256 "$APPROVAL_SHA" --role I --console-sha256 "$CONSOLE_SHA" --authorize DISPOSABLE-INTERRUPTED-SETUP -- install --confirm-format --domain YOUR_TEST_DOMAIN --url https://YOUR_TEST_DOMAIN --email YOUR_TEST_EMAIL --data-device YOUR_APPROVED_DEVICE
```
The expected marker is PSM_EXPECTED_INTERRUPTION=PASS_SCOPED, not setup
completion. Run just the command for that role. Resume through normal setup
using the same recipient/values, never rerun the interruption instrument on
partially installed state. Before reboot of I, secure its exact retained
offline identity following the runbook. Actual kit acknowledgement remains
an operator action.

## 4. Independent off-host recovery (E only)

On the separately trusted Linux workstation: clean exact checkout, instrument
pins verified again, PyYAML, independently verified pinned `age`, `age-keygen`,
`age-inspect` and `sops` executables in TOOLS_DIR, only the correct private
offline identity (0600), independently retrieved encrypted archive and expected
archive digest. Use private volatile scratch with sufficient capacity, no
unencrypted swap. Run as the non-root identity owner. Keep the archive and
identity; omit all credentials/operational keys from evidence.

```bash
python3 -B -I development/modernization/native/native-offhost.py --candidate "$CANDIDATE" --archive "$ARCHIVE" --archive-sha256 "$ARCHIVE_SHA" --identity "$OFFLINE_IDENTITY" --tools "$TOOLS_DIR" --volatile-root /dev/shm --receipt "$PRIVATE_RECEIPT"
```

Expected: PSM_OFFHOST=PASS_SCOPED and RECEIPT_SHA256. The verifier checks the
archive and internal manifest, matching hybrid offline SOPS custody and SQLite
integrity, not populated client behavior; separately prove that on the
cross-attachment replacement host. Preserve original encrypted sources,
private identities and provider data. Native qualification and publication are
separate gates.
