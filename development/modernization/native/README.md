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
is one role example; repeat with distinct actual values for I only.
Use "local" for P and "iscsi" for I. Do not add replacements to the original
approval; they require the append-only E events below. Never reuse a protected resource.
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
constant across the evidence chain. Retain the original file and independently
record each printed manifest/event pin outside the evidence directory (for
example in the operator acceptance transcript). Never edit past approvals or
receipts. The same private evidence base is required throughout A–G.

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
KNOWN_SHA=$(sha256sum "$KNOWN_HOSTS" | cut -d' ' -f1)
run_psm A observe --begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA" --role P --mode blank --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS" --known-hosts-sha256 "$KNOWN_SHA"
run_psm A observe --begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA" --role I --mode blank --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS" --known-hosts-sha256 "$KNOWN_SHA"
```

Record every `PSM_OBSERVATION=PASS_SCOPED` receipt directory and manifest
digest. For B–G use `--mode installed --uuid REPLACE_WITH_RECORDED_UUID`
after restoring safe normal state, not during a fault. A–D require P/I.
E requires the sealed P/I and adoption/recovery observations plus new RP/RI
installed observations; F/G require only live RP/RI guards and the full E
chain. The installed guard verifies Linux/source/inventory, not provider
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
paths/digests. E has an additional ordered lifecycle described below; F/G
must supply the complete six-event pin list. Verify each returned directory with:
```bash
(cd REPLACE_WITH_EVIDENCE_DIR && sha256sum -c --strict SHA256SUMS)
```
PASS_SCOPED is a closed, scoped receipt; HOLD or incomplete evidence is a stop.
C2 alone UNKNOWN is REVIEW_REQUIRED, permitting later unrelated cases while
retaining G HOLD. Preserve every directory; do not overwrite or recalculate a
failed prior manifest. Do not blindly repeat a mutation. E has one begin and write-once event
directories in its evidence base; an incomplete ledger event or stale prefix
holds the chain for reconciliation, never automatic overwrite or rewind.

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

Use a separately trusted Linux custody environment: clean exact checkout,
instrument pins verified again, PyYAML, independently pinned Age/SOPS binaries,
only the designated private offline identity (0600), independently retrieved
encrypted archive and expected digest. No active swap; no persistent plaintext.

For disposable acceptance only, a managed Cloud Shell session is conditional:
the operator must explicitly trust the managed tenancy/session distinct from
both appliance instances. Verify 0700 private home/custody, tool checksums,
no active swap, private volatile identity/staging and adequate space/inodes
each session. Keep only encrypted recovery points and passphrase-encrypted
test identity custody persistently; verify encrypted identity recovery to
volatile storage before sealing a source. Do not store plaintext identities
in Cloud Shell home, expose them in the transcript or use production keys.
Session interruption can destroy volatile state: retain independently
recoverable encrypted custody and re-verify after restarting. A separate
operator-controlled disposable Linux test custody VM with enough RAM-backed
staging outside the OCI two-instance quota is the alternative when Cloud Shell
cannot qualify. Connect through its trusted console, preserve encrypted custody
and run the same verifier. Do not retire an original to free a slot before
independent verification. If no independent environment can qualify, HOLD.
No disk-backed plaintext staging, no oversized/sparse/compressed archive
expansion and no bypass of independent verification.

The verifier prints the pre-decryption budget and holds if unavailable:
for ciphertext size A and filesystem allocation block B, reserve
`2*A + 2*(floor(A/512)+1)*B + 8 MiB` bytes and
`2*(floor(A/512)+1)+32` free inodes. The source format is an uncompressed tar;
the conservative allocation includes simultaneous decrypted tar and extraction
plus member allocation and metadata. The actual archive size and current
space/inodes must be checked independently for each source. With 65,536,000
available bytes and 4096-byte blocks the largest admissible ciphertext is
approximately 3.0 MiB, assuming sufficient inodes. A larger point or active
swap means HOLD; increase approved volatile capacity, not persistent scratch.

```bash
python3 -B -I development/modernization/native/native-offhost.py \
  --candidate "$CANDIDATE" --tree "$TREE" --artifact "$ARTIFACT" --artifact-sha256 "$ARTIFACT_SHA" \
  --approval-sha256 "$APPROVAL_SHA" --begin-manifest-sha256 "$BEGIN_SHA" --source-role P \
  --archive "$ARCHIVE" --archive-sha256 "$ARCHIVE_SHA" --identity "$OFFLINE_IDENTITY" \
  --tools "$TOOLS_DIR" --volatile-root /dev/shm --custody managed-disposable-session --receipt "$PRIVATE_RECEIPT"
```

Use `trusted-workstation` for an independently trusted workstation instead.
Expected: PSM_OFFHOST=PASS_SCOPED and RECEIPT_SHA256, bound to exact E begin,
candidate, archive and source role. Repeat for I with its own archive and
identity. The verifier checks the archive/manifest, hybrid offline SOPS
custody and SQLite integrity; actual populated restoration is separate.

## 5. Sequential replacement events (E only)

Keep the original approval and D closure pins unchanged. E uses a single begin
and six write-once events in this exact order:

| Event | Required secure evidence | Further operator action |
|---|---|---|
| retire-P | P terminal guard, retained encrypted point, independently pinned off-host and retirement receipts | Terminate only P after sealing |
| authorize-RI | Independent Console termination/readback, distinct RI host/volumes, role-specific SSH known-hosts pin | N3 existing guard, adoption, D4 restore P on RI |
| recover-RI | Existing and installed guard, populated client/attachment receipt | Proceed to I only after PASS |
| retire-I | I terminal guard, independently verified separate archive and offline recipient | Terminate only I after sealing |
| authorize-RP | Independent Console termination/readback, distinct RP host/volumes and SSH pin | N3 and D4 restore I on RP |
| recover-RP | Existing and installed guard; populated restored client receipt | Fresh RP/RI installed guards, then E close |

All commands use `"${CHAIN[@]}"` for D, `--begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA"`,
and `"${EVENTS[@]}"`, initially an empty Bash array. After each successful event
append its printed pin to the array, e.g. `EVENTS+=(--event-sha256 ACTUAL_PIN)`.
The independently pinned event list must exactly match the ledger; the tool
does not trust a recomputed manifest alone. Store all directories and separate
pins. Reuse these six pins for F/G. Every event receipt is private JSON; store
only sanitized operator-reviewed attestation, not credentials.

Each receipt contains these exact common fields from the command and prior
event output: `candidate`, `tree`, `artifact_sha256`, `approval_sha256`,
`batch` ("E"), `begin_manifest_sha256`, `sequence` (1 through 6),
`previous_event_sha256` (null for event 1, otherwise actual prior pin), and
`step` (table above).

- **retire:** also `source_role`, `instance_id`, `archive_sha256`,
  `authorization` ("SEAL-DISPOSABLE-SOURCE-ONLY"), and
  `scheduled_backup`, `independent_retrieval`, `retention`, `original_health`,
  `source_quiesced` (all actual PASS). Confirm preserved encrypted custody.
- **authorize:** also `authorization`
  ("AUTHORIZE-INDEPENDENT-DISPOSABLE-REPLACEMENT"), `role`, `host` (same exact
  fields as initial host), `retired_role`, `retired_instance_id`,
  `retired_state` ("TERMINATED"), `independent_review`
  ("INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED"), and `known_hosts_sha256` (pin of
  the independently verified **role-specific** known-hosts file). Keep the
  replacement's known-hosts file unchanged through G.
- **recover:** also `role`, `instance_id`, `archive_sha256`,
  `offline_recipient_sha256` (from respective off-host receipt), `uuid`,
  `attachment_source_sha256`, `attachment_restored_sha256` (must match), and
  `checks` object with exact keys `adoption_refusal`, `marker_preserved`,
  `adoption_rerun`, `account_login`, `folder_items`, `send`, `two_factor`,
  `destination_volume`, `local_operational_recipient`, `isolated_routing`
  (all actual PASS).

For each receipt compute its SHA-256 only after independently reviewing the
observations and schema. The operator supplies true evidence, not prefilled
PASS values. Example invocation using the actual P inputs:

```bash
EVENTS=()
EARGS=(--begin "$BEGIN" --begin-manifest-sha256 "$BEGIN_SHA")
run_psm E retire "${CHAIN[@]}" "${EARGS[@]}" "${EVENTS[@]}" --role P \
  --observation "$P_TERMINAL" "$P_TERMINAL_SHA" --archive "$ARCHIVE" --archive-sha256 "$ARCHIVE_SHA" \
  --offhost-receipt "$PRIVATE_RECEIPT" --offhost-receipt-sha256 "$OFFHOST_SHA" \
  --retirement-receipt "$RETIRE_RECEIPT" --retirement-receipt-sha256 "$RETIRE_SHA"
# Append the returned EVENT_SHA256 only after verifying the receipt.
run_psm E authorize "${CHAIN[@]}" "${EARGS[@]}" "${EVENTS[@]}" --role RI \
  --replacement-receipt "$REPLACEMENT_RECEIPT" --replacement-receipt-sha256 "$REPLACEMENT_SHA"
# Append event pin, then guard RI with mode existing before N3, and installed
# after D4. Use RI's specifically approved known-hosts file and its pin.
run_psm E recover "${CHAIN[@]}" "${EARGS[@]}" "${EVENTS[@]}" --role RI \
  --observation "$EXISTING_OBS" "$EXISTING_SHA" --observation "$INSTALLED_OBS" "$INSTALLED_SHA" \
  --restore-receipt "$RESTORE_RECEIPT" --restore-receipt-sha256 "$RESTORE_SHA"
```

Repeat in the specified order for I and RP. After event 6, close E using
fresh installed observation pins for RP and RI, the E case index, and all
event pins. F and G use their own begin/previous pins and the same EVENTS
array; no P/I SSH access after retirement. The complete historical closure
chain, terminal guards, event manifests, role approvals and retained archive
digests are reverified. The evidence base and independently retained pins are
the trust boundary; the coordinator cannot independently attest OCI control
plane operations or protect against an operator who deliberately replaces
all evidence and its external pins. No automatic retirement, provisioning,
restore, encryption change or release action is performed.
