# Native acceptance OneShot handover

**Prepared, NOT RUN; publication HOLD.** Exactly two OCI VMs total: one fixed
dedicated custody VM K and one appliance slot. Use the [case runbook](../PSM-NATIVE-ARM64-ACCEPTANCE.md).
Do not run the superseded dual-appliance CLI. All stages require exact hosted
CI-qualified candidate and independent source/instrument pins.

**PSM-04K continuity:** PSM-04J VM4 P-A is open and its verified begin
lives under the original nested evidence directory. Preserve it unchanged.
Read the [corrective review](../PSM-04K-REVIEW.md). No observation or receipt
from a different commit is a current candidate witness. K remains VM3;
VM4 can be considered for reuse only after read-only corrected admission
and independent provider/blank-state readback. Use a new approval and
evidence base for the corrected candidate. On each new original, B also
requires `storage-service-namespace` and `natural-update-check`.
A guard HOLD identifies a safe operation and predicate (if known); no
remote exception text, sensitive argv or stderr is relayed. Resolve the
reported operation before trying again; never create a closure from HOLD.

## 1. Prepare the exact checkout and private inputs

Cloud Shell coordinates provider readbacks; it must not hold private recovery
identity or decrypted material (active swap confirmed). Use the trusted K
console for custody and the acceptance coordinator. Proposed K is preliminary
VM3, only after independently verifying its fresh non-appliance status,
instance, hostname, machine, boot and all data volume IDs; leave its data
volume blank and unused. VM4 is the proposed P for the new chain after
corrective qualification. Do not install
VaultWarden-OCI on K. Ubuntu 26.04 Linux AMD64 or ARM64, nonroot administrator,
0700 home, verified no swap, private tmpfs, verified pinned Age/SOPS and
PyYAML; keep only passphrase-encrypted private identity custody persistently.

Prepare exact source checkout on K and independently admitted appliance
using authorized Git route; never accept a moving ref or generated digest as
the expected pin. Source, evidence, tools, encrypted archives, host-specific
known-hosts and private inputs must be separate. Reproduce the source archive
with the hosted artifact checksum, as in CI:

```bash
umask 077
cd "$SOURCE"
git checkout --detach "$CANDIDATE"
test "$(git rev-parse HEAD^{tree})" = "$TREE"
python3 -B .github/scripts/build-source-release.py --commit "$CANDIDATE" --tree "$TREE" --output "$ARTIFACT_DIR"
printf '%s  %s\n' "$ARTIFACT_SHA" "$ARTIFACT_DIR/vaultwarden-oci-source.tar.gz" | sha256sum -c --strict
NATIVE="$SOURCE/development/modernization/native"
(cd "$NATIVE" && printf '%s  %s\n' "$MANIFEST_SHA" INSTRUMENTS.sha256 | sha256sum -c --strict && sha256sum -c --strict INSTRUMENTS.sha256)
```

Confirm each instance, boot/data attachments, Linux alias, machine ID and
SSH fingerprint independently using Console. The coordinator verifies K
locally through OCI metadata, machine identity, root block lineage, no
appliance installation, no active swap and private volatile storage on every
invocation. It does not independently read provider attachment resource IDs.
The operator remains responsible for those readbacks and for termination;
the instruments do not perform provider mutations.

## 2. Initial approval and stages

Create a mode-0600 initial JSON with the following exact fields, using only
actual independently verified values. K data_volume_ids includes all its
attached data volumes (or an empty list if none). Host P has the approved
Ubuntu SSH hostname/address and source location, plus exact persistent data
alias and transport. Keep a separate host-specific mode-0600 known-hosts file
after independently comparing the console fingerprint; do not blindly trust
ssh-keyscan. Each later role requires its own new file and admission.

```json
{
  "authorization": "DISPOSABLE-PSM-SINGLE-SLOT",
  "slot_review": "ONLY-CUSTODY-AND-ONE-APPLIANCE",
  "independent_review": "CUSTODY-AND-P-INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED",
  "candidate": "EXACT_COMMIT",
  "tree": "EXACT_TREE",
  "artifact_sha256": "HOSTED_ARTIFACT_SHA",
  "custody": {
    "hostname": "REPLACE",
    "instance_id": "ocid1.instance.REPLACE",
    "boot_volume_id": "ocid1.bootvolume.REPLACE",
    "data_volume_ids": ["ocid1.volume.REPLACE"],
    "machine_id": "REPLACE_WITH_32_HEX",
    "boot_device": "/dev/REPLACE"
  },
  "host": {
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
  },
  "known_hosts_sha256": "PINNED_P_KNOWN_HOSTS_SHA"
}
```

Keep initial approval and its independent checksum constant. Use a new
private evidence base on K; never combine previous candidate evidence.
Retain all stage and observation directories, encrypted archives, encrypted
identity custody and independently recorded pins throughout.

```bash
BASE=(--candidate "$CANDIDATE" --tree "$TREE" --artifact "$ARTIFACT_DIR/vaultwarden-oci-source.tar.gz" --artifact-sha256 "$ARTIFACT_SHA" --approval "$APPROVAL" --approval-sha256 "$APPROVAL_SHA" --evidence-base "$EVIDENCE")
EVENTS=()
run_psm() { bash "$NATIVE/PSM-Native-OneShot.sh" "$MANIFEST_SHA" "$@" "${BASE[@]}" "${EVENTS[@]}"; }
```

| Appliance | Stages in order | Slot transition |
|---|---|---|
| P | P-A, P-B, P-C, P-D, P-E | Seal original archive, terminate P only after seal |
| RI | RI-admit, RI-E, RI-F, RI-G | Recover P, diagnose/final health, seal new RI archive, terminate RI |
| I | I-admit, I-A, I-B, I-C, I-D, I-E | Seal independent I archive, terminate I |
| RP | RP-admit, RP-E, RP-F, RP-G | Recover I, diagnose/final health; keep RP |
| Final | FINAL | Reverify full ledger; publication remains HOLD |

Only one stage may progress at a time. Every begin returns exit 2
HOLD_OPERATOR_CASES; this is expected. Copy its actual BEGIN_SHA256.
Observe and close stages with the same pinned begin, then append the actual
EVENT_SHA256 to EVENTS. A second begin for the same stage is refused;
reuse the intact begin after reconciling any failed observation. A partial
closure or stale/missing pin is HOLD; never overwrite, truncate or recompute
history. K never becomes any appliance role.

```bash
run_psm P-A begin
# Set BEGIN_SHA to the actual printed pin.
run_psm P-A observe --begin-manifest-sha256 "$BEGIN_SHA" --mode blank --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS" --known-hosts-sha256 "$KNOWN_SHA"
# Use actual observation and case paths and independently recorded pins.
run_psm P-A close --begin-manifest-sha256 "$BEGIN_SHA" --cases "$CASES" --cases-sha256 "$CASES_SHA" --observation "$OBS" "$OBS_SHA"
# Append printed EVENT_SHA256, not a recomputed digest.
```

Use blank mode for each A, installed mode with `--uuid` from the recorded
filesystem for each B/C/D/source E/F/G. Destination E requires existing
and installed witnesses with the same UUID, and may use a blank guard
before preparing the existing fixture. No observation during admission
or FINAL. All live observations use the approved role-specific SSH pin.

## 3. Controlled interruption (each original B)

Use the exact candidate, tree, instrument and dashboard-console checksum.
Transfer only the private *approval JSON containing resource identifiers*
to the authorized original through its trusted access route; do not send
private recovery keys via Cloud Shell. Use the independently pinned original
approval for P, or the sealed I-admit admission.json and its exact content
digest for I, root-owned mode 0600 on the appliance. No fixture on an
already installed host. Use full approved site/device arguments:

```bash
# P: headless, supplied public recipient; use actual approval and pins.
sudo -n python3 -B -I development/modernization/native/native-interrupt.py --single-slot --scenario after-release --candidate "$CANDIDATE" --tree "$TREE" --approval /root/psm-approval.json --approval-sha256 "$HOST_APPROVAL_SHA" --role P --console-sha256 "$CONSOLE_SHA" --authorize DISPOSABLE-INTERRUPTED-SETUP -- install --auto --confirm-format --domain YOUR_TEST_DOMAIN --url https://YOUR_TEST_DOMAIN --email YOUR_TEST_EMAIL --data-device YOUR_APPROVED_DEVICE --offline-recipient YOUR_PUBLIC_RECIPIENT </dev/null
# I: interactive, no supplied recipient; use sealed I admission receipt.
sudo python3 -B -I development/modernization/native/native-interrupt.py --single-slot --scenario after-key --candidate "$CANDIDATE" --tree "$TREE" --approval /root/psm-approval.json --approval-sha256 "$HOST_APPROVAL_SHA" --role I --console-sha256 "$CONSOLE_SHA" --authorize DISPOSABLE-INTERRUPTED-SETUP -- install --confirm-format --domain YOUR_TEST_DOMAIN --url https://YOUR_TEST_DOMAIN --email YOUR_TEST_EMAIL --data-device YOUR_APPROVED_DEVICE
```

Expected scoped interruption, not installation completion. Resume normal
setup with same site/device/recipient, verify retained identity/UUID and
kit, then separately perform all applicable B cases. Secure I's exact
retained recovery identity before reboot; never generate a replacement key
to repair interrupted setup.

## 4. Independent off-host recovery

On K retain only encrypted recovery points and independently recoverable
passphrase-encrypted custody. Real private recovery identities and all
plaintext staging must be in private volatile directories, never Cloud Shell
or persistent home. Check no active swap every session. Use actual
independently retrieved archive digest and correct identity; original P and
I must have distinct offline recipients, RI must preserve P's recipient
and retain its own newly verified archive before retirement.

The required pre-decryption bound for ciphertext size A and allocation
block B is `2*A + 2*(floor(A/512)+1)*B + 8 MiB` bytes and
`2*(floor(A/512)+1)+32` free inodes. Larger points/active swap HOLD.
Do not switch to disk plaintext staging. Use K's pinned tools and exact
approval on P-E, RI-G and I-E, with the respective stage begin pin and role.

```bash
python3 -B -I development/modernization/native/native-offhost.py --candidate "$CANDIDATE" --tree "$TREE" --artifact "$ARTIFACT_DIR/vaultwarden-oci-source.tar.gz" --artifact-sha256 "$ARTIFACT_SHA" --approval-sha256 "$APPROVAL_SHA" --single-slot-approval "$APPROVAL" --begin-manifest-sha256 "$BEGIN_SHA" --source-role P --archive "$ARCHIVE" --archive-sha256 "$ARCHIVE_SHA" --identity "$OFFLINE_IDENTITY" --tools "$TOOLS_DIR" --volatile-root /dev/shm --custody managed-disposable-session --receipt "$PRIVATE_RECEIPT"
```

Expected PSM_OFFHOST=PASS_SCOPED and RECEIPT_SHA256 with exact custody
instance/machine identity. The verifier checks archive manifest, hybrid
offline SOPS custody and SQLite integrity; actual populated client recovery
is separate. Preserve both original archives and RI archive with their
independent pins, no operational private key supplied.

## 5. Stage ledger and receipts

Each stage begin.json lists the required case names. Create a private case
index mapping every exact case to its independently reviewed sanitized
receipt `{"status":"PASS","file":"case.txt","sha256":"ACTUAL_SHA"}`.
Use honest status; C2 UNKNOWN alone receives REVIEW_REQUIRED and propagates
to FINAL HOLD. Any other missing/failed case stops progress. A case status
is operator attestation, not inferred from a checksum. Each case file must
be private bounded nonempty text or JSON; do not submit secret material.

Special receipts for admission, retirement and populated recovery contain
exact common fields: candidate, tree, artifact_sha256, approval_sha256,
batch (A–G or "admit"), step (stage name), begin_manifest_sha256, sequence
(1 through 20), previous_event_sha256 (null only for first stage).
Use actual independently reviewed values and no extra fields.

- Admission (RI-admit, I-admit, RP-admit): authorization
  "AUTHORIZE-SINGLE-SLOT-APPLIANCE", role, host (same fields as initial P),
  retired_role, retired_instance_id, retired_state "TERMINATED",
  independent_review "INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED",
  known_hosts_sha256 (new role-specific file pin), slot_review
  "ONLY-CUSTODY-AND-ONE-APPLIANCE". Independently confirm
  preceding termination before provisioning successor. No third running VM.
- P-E, I-E, RI-G retirement: also source_role, instance_id, archive_sha256,
  authorization "SEAL-DISPOSABLE-SOURCE-ONLY", scheduled_backup,
  independent_retrieval, retention, original_health, source_quiesced
  (actual PASS). Retain separate archive on K and scoped off-host receipt.
- RI-E, RP-E populated recovery: also role, instance_id, archive_sha256,
  offline_recipient_sha256 (source offhost receipt), uuid,
  attachment_source_sha256, attachment_restored_sha256 (matching),
  checks object with exact keys adoption_refusal, marker_preserved,
  adoption_rerun, account_login, folder_items, send, two_factor,
  destination_volume, local_operational_recipient, isolated_routing (PASS
  only after actual checks).

Examples use actual stage variables and pins, not placeholders to execute:

```bash
run_psm P-E close --begin-manifest-sha256 "$BEGIN_SHA" --cases "$CASES" --cases-sha256 "$CASES_SHA" --observation "$OBS" "$OBS_SHA" --archive "$ARCHIVE" --archive-sha256 "$ARCHIVE_SHA" --offhost-receipt "$PRIVATE_RECEIPT" --offhost-receipt-sha256 "$OFFHOST_SHA" --retirement-receipt "$RETIRE_RECEIPT" --retirement-receipt-sha256 "$RETIRE_SHA"
run_psm RI-admit close --begin-manifest-sha256 "$BEGIN_SHA" --admission "$ADMISSION" --admission-sha256 "$ADMISSION_SHA"
run_psm RI-E close --begin-manifest-sha256 "$BEGIN_SHA" --cases "$CASES" --cases-sha256 "$CASES_SHA" --observation "$EXISTING_OBS" "$EXISTING_SHA" --observation "$INSTALLED_OBS" "$INSTALLED_SHA" --restore-receipt "$RESTORE_RECEIPT" --restore-receipt-sha256 "$RESTORE_SHA"
run_psm FINAL begin
run_psm FINAL close --begin-manifest-sha256 "$BEGIN_SHA"
```

Complete each intervening stage with its own begin/observation/receipt.
Append each printed event pin and keep it independently in the operator
transcript. FINAL re-verifies the entire ledger, historical observations,
all archive digests and cross-attachment recoveries; no SSH to a retired
host. It is scoped operator-attested qualification, not automated proof
of provider resource actions or permission to publish. No merge, tag or
release.

## Candidate transition before original P retirement

For an independently qualified supported populated update, a new evidence
epoch can retain/requalify completed original P cases without altering old
files. The scope is deliberately limited to P after B and before P-E has
closed. There is no provider mutation, update execution, automatic case
approval or receipt relabeling in this protocol. Read
[PSM-04L T9U handover](../PSM-04L-T9U-HANDOVER.md) for the current
fresh-only product limitation; do not use this process to bypass it.

Keep the old private evidence base, exact prior artifact, approval, ordered
event pins, and any open next-stage begin unchanged. On K use the new
exact source checkout with complete Git ancestry and hosted artifact proof.
Create a new private approval with exactly the same custody and original P
host fields/known-host pin, but new candidate/tree/artifact. Put reviewed
transition inputs in a separate private directory. All JSON files mode 0600.
The transition review JSON has exactly these fields:

- authorization: `AUTHORIZE-CORRECTIVE-CANDIDATE-EPOCH`.
- new_scope, prior_scope: each exact candidate, tree, artifact_sha256,
  approval_sha256.
- prior_base, prior_approval, prior_artifact: absolute paths to retained original
  inputs. prior_transition_sha256: actual previous transition manifest
  digest, or null for the first epoch.
- prior_event_sha256: complete ordered original stage closure pins;
  prior_open_begin_sha256: actual retained next-stage begin pin or null
  only if none exists.
- impact: keys `P-A/source`, `P-A/disposable-hosts`, etc., covering every
  completed case. Each row has classification (RETAIN, REUSE_SUPPORTING,
  REQUALIFY_FOCUSED or REPEAT_REQUIRED), prior_receipt_sha256 (from the
  original case index), nonempty rationale, receipt (null for RETAIN,
  otherwise a new independently pinned JSON {file, sha256}). Source and
  inventory cannot be retained without new receipts. The new case receipt
  has exact new scope, case (full key), status (matching the originally
  recorded disposition; C2 UNKNOWN is preserved), and nonempty reviewed
  sanitized evidence string. Never make a PASS from a checksum.
- qualification: {file, sha256} referring to a JSON receipt with exact new
  scope, case `candidate-transition`, status PASS and review object.
  Review contains prior_scope, prior_event_sha256, uuid (original recorded
  installed UUID), and seven independent {file, sha256} receipts named
  independent_provider_identity, supported_update_and_rollback,
  populated_data_preserved, credentials_and_custody_preserved, recovery_verified,
  boot_and_automation_policy_reconciled, exact_candidate_ci_and_artifact.
  Each check JSON has exact new scope, case (check name), status PASS and
  nonempty sanitized evidence review. Do not create these attestations
  until the underlying work is actually verified.

Use the exact new source and independently pinned inputs. The transition
phase is the next open stage, not an additional formal case:

```bash
# BASE names the new approval, exact source/artifact, and NEW evidence base;
# EVENTS contains every independently recorded prior event pin in order.
run_psm "$NEXT_STAGE" transition --transition-review "$REVIEW" --transition-review-sha256 "$REVIEW_SHA" --ssh-key "$SSH_KEY" --known-hosts "$KNOWN_HOSTS" --known-hosts-sha256 "$KNOWN_SHA"
# Only after actual PSM_TRANSITION=PASS_SCOPED; record the printed pin.
BASE+=(--transition-sha256 "$TRANSITION_SHA")
run_psm "$NEXT_STAGE" begin
```

The new epoch has a separate pinned H-candidate-transition manifest.
The old open begin is never modified; the new begin and subsequent events
bind the transition pin. Retain old directories and approvals at their
original paths. Every future call replays the historical chain and verifies
its archive/tree, impact and transition guard. Missing or stale pin,
mismatched approval/identity/UUID, unsupported qualification, tampering or
attempted transition after retirement is HOLD. Later corrective descendants
may create another epoch using the immediately preceding transition pin.
Do not attempt concurrent operations or edit a previous epoch. The
operator independently records the newly issued manifest pin, as for
existing closure and begin pins.

## Separate replacement preservation review

When immutable same-version production admission refuses a corrective
populated update, do **not** use the same-host epoch or fabricate a seal.
A separately authorized fresh installation/recovery uses new P identity
and new ledger. Keep the old chain and original volumes intact. This
read-only custody review is only archive and historical-chain readiness;
it never proves capacity, retirement, a new installed identity or a
native result.

On the original approved K, use the exact old source checkout and
`native-offhost.py` as above with the **actual open P begin** pin, in a
separate engineering directory, only if an exact matching independent
receipt is not already retained. Keep all the ciphertext and prior manifest
pins. With a clean full-history corrected checkout, prepare a mode-0600
JSON review and independently approve/pin its exact bytes (no secrets).
Fields, using actual retained values:

- `purpose`: `REVIEW-RECOVERY-BEFORE-SEPARATE-REPLACEMENT`;
- `prior_scope`: candidate, tree, artifact_sha256, approval_sha256;
  `prior_approval`, `prior_base`, `prior_artifact`: absolute retained paths;
- `prior_event_sha256`: ordered prior event manifest pins;
  `prior_transition_sha256`: prior epoch pin or JSON null;
  `prior_open_begin_sha256`: actual current open begin manifest pin;
  `prior_uuid`: actual original P storage UUID;
- `candidate`, `tree`, `artifact_sha256`: exact independently qualified new identity;
- `archive`, `archive_sha256`, `offhost_receipt`, `offhost_receipt_sha256`:
  actual retained encrypted archive and independent old-scope receipt.

The following is the whole review operation, executed only when the
independent inputs and final hosted qualification are available:

```bash
(
set -euo pipefail
umask 077
cd "$CORRECTED_CHECKOUT"
test "$(git rev-parse HEAD)" = "$CANDIDATE"
test "$(git rev-parse 'HEAD^{tree}')" = "$TREE"
(cd development/modernization/native
 printf '%s  INSTRUMENTS.sha256\n' "$INSTRUMENTS_SHA" | sha256sum -c --strict
 sha256sum -c --strict INSTRUMENTS.sha256 >/dev/null)
out=$(mktemp -d "$HOME/psm-replacement-review.XXXXXX")
python3 -B -I development/modernization/native/native-replacement-review.py \
  --review "$REVIEW" --review-sha256 "$REVIEW_SHA" --artifact "$ARTIFACT" \
  --receipt "$out/review-result.json"
printf 'EVIDENCE=%s\n' "$out"
)
```

Expected `PRESERVATION_REVIEW=PASS_SCOPED` plus receipt hash;
`RETIREMENT_AUTHORIZATION=NONE` and `PROVIDER_RETENTION_CAPACITY=NOT_VERIFIED`
are intentional. No SSH or provider mutation; no formal stage close.
Missing/invalid evidence HOLD. Separately verify actual provider resource
identity, preserved volumes, capacity, approved resource disposition and
fresh-host admission before any destructive action. See
[PSM-04L bounded migration decision](../PSM-04L-T9U-HANDOVER.md#bounded-migration-decision--supported-replacement-not-an-in-place-migration).
