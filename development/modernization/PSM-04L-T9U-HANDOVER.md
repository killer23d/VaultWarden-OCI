# PSM-04L — T9U continuation boundary

**Engineering only. Publication HOLD. No native acceptance event.**

## Identity and evidence

Original PSM-04K accepted candidate:
`3da221b2fda40225d0e5cd7718e4b89bed687345`, tree
`b306b6966d93429aa9fd9529068acf7b66d6e6c8`, source artifact SHA-256
`40cdfe7fd587b6d0d74d1e0143187b25ec2afeeb472196d5e11d207e1f2e8e47`.
The first remote L corrective commit is
`6233ed948e4367224904ece2a5042fd738e864eb` (tree
`cc7611888cebd051aeacde1a314b1af363784738`), on
`corrective/psm-04l-crowdsec-storage`. Hosted push run
[52850842482](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52850842482)
must not be treated as qualification of its descendants. Read the exact
remote branch HEAD, commit/tree, hosted run conclusions and hosted artifact
SHA-256 from an independently retained final receipt; do not take expected
pins from the downloaded archive itself. No self-referential commit or
artifact checksum belongs in the candidate tree.

R5E on VM4: 1,263 source tests and 18 focused tests passed, tree
`7b334e9d8f23861ffff7dddc57fde812e0fe0893`, evidence
`/home/ubuntu/psm04l2-r5e.vY5LOA`. L3A:
`/home/ubuntu/psm04l3a.St9869`. See [review](PSM-04L-REVIEW.md) for
manifest pins, Cloud Shell baseline differences, and source-only scope.
T19B–T19F remain engineering/diagnostic evidence, not stage closures.
The operator reported P-A and P-B PASS_SCOPED, P-C REVIEW_REQUIRED,
P-D open. Verify actual private begin, event, observation and case index
files on K before using them. Do not synthesize missing pins from this
document. The private K ledger was not available in engineering.

## Root causes and correction boundaries

| Finding | Disposition and actual correction | Native verification still required |
|---|---|---|
| CrowdSec holds both dedicated web logs open | Product defect: host security logs move to separately verified private host filesystem; keep labels, journal acquisition, rotation and bouncers; no data fallback. | Observe live ingestion of Caddy and Vaultwarden, SSH/kernel ingestion, effective acquisition and rotation, zero CrowdSec dedicated-device FDs, host disk capacity. |
| Dedicated mount would not unmount | Product consequence of retained descriptors; historical mount Result=exit-code by itself is not evidence of a present failure; preserve Docker/mount dependencies. | Clean stop, unmount and next boot; no lazy/forced unmount. |
| Natural startup and lifecycle enablement | Product boot-policy defect plus acceptance configuration (lifecycle disabled): Vaultwarden on-failure only, Caddy no restart; lifecycle independently enableable, no forced automation. | Healthy explicit start, intentional enablement, natural reboot, stopped/disabled policy and deliberate Docker daemon restart. |
| Secure runtime directory | Expected security refusal when unsafe; service declares RuntimeDirectory= vaultwarden-oci, mode 0700, preserve=yes. Never repair arbitrary owner/mode. | Actual new boot and secure initialization with service owner; verify no stale/unsafe paths. |
| Direct vwctl start | Existing CLI must reject unsafe runtime or absent/unverified storage, recovery guard. Systemd start owns runtime directory; do not silently substitute unsafe mkdir/chmod. | Root-controlled direct start only with existing verified runtime custody; refusal on unsafe/missing storage, normal service start. |
| Worker reconciliation | Optional Worker boot-disabled/inactive expected for observed disabled policy; no forced enable; existing Fail Open and invocation-bound attestation unchanged. | Reconcile actual preexisting opt-in policy, invocation and decision filtering; if not opted in, stay disabled. |
| Doctor/diagnostics | Product detection gap corrected: exact acquisition and host-log custody checked read-only, not proof of live parsing. | Healthy and fault/unavailable status, redaction and no mutation. |
| Paravirtualized/iSCSI | Dedicated storage guards and authoritative systemd ordering unchanged; native shutdown/live reconnect not demonstrated by source tests. | N4–N8/N10 both transports, no root fallback, iSCSI mount before logout/network teardown. |

## Case-level impact review (provisional until K receipts are read)

Classification below applies **only** if a supported populated candidate
transition has been independently qualified on the same P and original
filesystem UUID. RETAIN means original evidence stays original; focused
or repeat requires a *new* scoped receipt, while REUSE_SUPPORTING requires
a new attestation informed by original evidence. No classification is a
PASS by itself. If the supported transition cannot be performed, historical
P cases stay evidence of K and new candidate fresh-host acceptance is
required; do not relabel old closures.

| Stage/case | Classification | Basis |
|---|---|---|
| P-A/source | REQUALIFY_FOCUSED | Independently verify new commit/tree, artifact and hosted CI. |
| P-A/disposable-hosts | RETAIN | Same verified P and K resources; independent current identity recheck required at transition. |
| P-A/boot-data-attachments | RETAIN | Same actual boot/data OCIDs and block identity, recheck at transition. |
| P-A/blank-media | RETAIN | Historical original blank observation; do not format or re-run blank guard on populated P. |
| P-A/hybrid-custody | RETAIN | Same crypto pins/schema/custody; verify existing identity preserved, no new key. |
| P-B/N1 | REQUALIFY_FOCUSED | Dedicated UUID/marker/fstab unchanged; demonstrate current storage and lifecycle integrity. |
| P-B/R1 | RETAIN | Historical interrupted setup path, unchanged owner; never re-run on populated P. |
| P-B/R4 | REUSE_SUPPORTING | Unchanged credential refusal guards and prior exact restoration; review current custody and regression without deliberately damaging populated state. |
| P-B/headless-interactive | RETAIN | Original headless P setup contract; interactive I not completed. |
| P-B/kit | RETAIN | Existing independently verified custody kit remains valid for preserved identity; do not obtain plaintext key on appliance. |
| P-B/inventory | REQUALIFY_FOCUSED | Corrected installed bytes, owner/modes, units and pins must be verified. |
| P-B/storage-service-namespace | REQUALIFY_FOCUSED | Changed lifecycle sandbox/log paths; prove canonical storage and exact current service sandbox. |
| P-B/natural-update-check | REQUALIFY_FOCUSED | New installed runtime and changed boot policy; actual naturally triggered manager receipt, not manual start. |
| P-C/application | REQUALIFY_FOCUSED | Existing populated client fixtures, login/items/folder/attachment/Send/2FA; prove current service/client recovery without regenerating fixtures. |
| P-C/crowdsec | REPEAT_REQUIRED | Acquisition location/security ownership changed; actual web + SSH/kernel ingestion and host firewall/Worker boundaries. |
| P-C/C1 | REQUALIFY_FOCUSED | Current Full (strict) mode and origin chain; same binary pins no substitute for actual current HTTPS. |
| P-C/C2 | RETAIN | UNKNOWN, no current provider KEX telemetry; REVIEW_REQUIRED sticky. |
| P-C/C3 | REQUALIFY_FOCUSED | Actual public HTTPS and direct-origin denial after activation. |
| P-C/C4-scope | RETAIN | AOP remains deferred; no policy expansion. |
| P-C/S1 | RETAIN | OS/SSH configuration unchanged, verify same host package/policy. |
| P-C/S2 | REUSE_SUPPORTING | Prior real hybrid SSH negotiation; current private authenticated connection and unchanged host fingerprint, no new KEX claims. |
| P-C/S3 | RETAIN | Same clients/SSH policy and historical compatibility limits; do not change SSH policy. |
| P-C/S4 | RETAIN | Same verified host/user auth keys; hybrid KEX is not PQ authentication. |
| P-D/N4,N8 | REPEAT_REQUIRED | Startup/shutdown ordering and descriptors directly affected; P-D is open. |
| P-D/N5,N6,N7,N10 | REQUALIFY_FOCUSED | Reuse verified T19 diagnostic facts, but finish actual open cases under corrected installed guard. Never copy historical diagnostics to P-D closure. |
| P-E, RI-admit/E/F/G, I-admit/A/B/C/D/E, RP-admit/E/F/G, FINAL | REPEAT_REQUIRED (not yet formally completed) | Execute outstanding formal cases once, sequential slots. Historical recovery/security/diagnostics support preparation, not current closure. |

P-B excludes N2/R2/R3, which remain I-B requirements. P-C C2 remains
UNKNOWN even if other cases pass. A new actual C2 telemetry disposition
requires explicit separately reviewed evidence; the transition does not
erase the old limitation. The 24 distinct historical HIGH Vaultwarden
advisory identities remain open for publication review; see
[publication risk](../reports/PUBLICATION-RISK-REVIEW.md). Exact final
hosted security/build qualification is separate from native test evidence.

## Candidate transition mechanism and current product block

The [native epoch protocol](native/README.md#candidate-transition-before-original-p-retirement)
is reusable for corrective descendants **while the populated P is unsealed**.
Original stage dirs, manifests, old approval, open begin, original artifact
and events are read and preserved; the new epoch uses separate evidence
base, approval and independently recorded transition manifest. Replays
verify ancestry, prior artifact/tree, all prior observations, cases and
manifest pins, prior open begin, complete per-case impact, new supporting
receipts, exact installed guard and original UUID, and unchanged K/P
identity. It fails closed if missing/tampered, stale, cyclic, wrong UUID,
unreviewed case, or a role already sealed. Current scope permits canonical
ARM64 architecture-frozen installed manifests only through the transition
guard after the exact installed-byte comparison; ordinary unchanged
fresh-install guard remains exact-source-only. Future schema changes must
be compatible with replays or fail closed. A second corrective epoch is
supported; no transition after P seals or across a replaced role.

**This mechanism does not install or authorize a product upgrade.**
The current appliance and corrected source both declare 0.1.0. Existing
`update.plan_update` rejects different bytes under the same immutable release
identity; `install.stage_release` refuses overwriting a release;
`update_candidate._require_candidate_admission` explicitly refuses stable
candidate updates, including legacy-controller invocation; the public
`release-predecessors.json` is intentionally empty. Further, update
activation does not migrate the exact managed CrowdSec acquisition and
logrotate config for this log-path change, and the public transaction starts
the update-check timer (which was disabled in the observed policy).
An ordinary `VWOCI_SOURCE_OVERRIDE=1` is NOT a supported bypass; do not
edit versions.toml, overwrite immutable release, change the selector by hand,
re-run CrowdSec setup over a populated host, rekey secrets, or disable guards.
Existing unit/rollback/refusal tests exercise the transaction owner, not a
successful K→L populated update. Technically a supported fresh deployment and
independent recovery is currently necessary unless a distinct, explicitly
qualified migration design is implemented, including durable reversible
host acquisition, unit, boot/automation and recovery state. No such
success path is claimed. With two occupied VMs, no additional host or
retirement is authorized. Both VMs and original evidence stay intact.
Do NOT seal an epoch or create PASS transition attestations until this
block is actually resolved. Returning HOLD is a required safe behavior.

## Consolidated future native work

1. Engineering gate: verify final remote HEAD and all required CI/build
   jobs, exact hosted artifact independent local reconstruction, actual K
   ledger and independent provider identities. Resolve supported populated
   migration or separately approve a fresh/recovery replacement strategy
   that is consistent with the two-VM ceiling and evidence contract.
2. Once a real approved populated update exists: independently verify
   recovery/credentials/UUID before action; exact immutable transaction
   and health; preserve original volume and archives; verify after state
   and old/new security/boot/automation. Collect all focused receipts and
   case reviews, seal new epoch, start new P-D on corrected candidate.
   Group N4/N8 and zero-FD lifecycle, natural startup, worker/Doctor,
   populated recovery and remaining N5/N6/N7/N10. Do not detach an active
   filesystem, disable a guard, or test an unapproved provider resource.
3. P-E independent natural backup/retrieval/verification and source seal;
   never terminate without actual independent archive/custody and approval.
   Then RI admission E/F/G (cross-transport populated restore, diagnostics,
   new archive) before retirement; I admission A–E on iSCSI; RP admission
   E/F/G on paravirtualized; FINAL ledger readback. Keep original role
   volumes and encrypted custody; no third VM. C2 UNKNOWN means FINAL HOLD.
   A fresh-only strategy cannot use the same-host epoch and requires
   separate native plan and new approval; original evidence is supporting.

## Definitive T9U prompt (conditional gate)

Resume PSM-04K at the retained P-A/P-B/P-C closures and open P-D. Read
PSM-04L-REVIEW.md, this handover, PSM-STATUS.md, PSM-NATIVE-ARM64-ACCEPTANCE.md
and native/README.md. Verify exact corrective branch HEAD and final CI/
artifact receipt; verify original private approval, ordered event pins,
open P-D begin, case/observation manifests, K/P identity and custody. Do
not rerun unaffected historical tests merely for new receipts. Use the
candidate transition only after a supported and qualified populated update
actually exists; do not assert a migration success, edit an immutable
release or close a case from source tests. If first-release fresh-only
block persists, report HOLD and preserve VM3/VM4; no destructive action.
When the gate is genuinely resolved, execute the consolidated packages
above in the two-slot sequence. Keep C2 UNKNOWN absent actual provider
telemetry, all advisory risk gates, and publication HOLD. No merge to v3
or release authorization follows from a source qualification.

## Bounded migration decision — supported replacement, not an in-place migration

This section supersedes the conditional same-host execution plan above for
the first stable release. The append-only epoch remains available for a future
candidate pair with an actual supported populated update. Do not weaken it.

The exact K-to-L pair has the same release version. In isolated fixtures,
planning refuses changed same-version bytes; staging refuses an immutable
release collision; stable candidate admission refuses the legacy internal
activation path; the public predecessor policy is empty. A commit-addressed
alternate directory would still need a new durable update/recovery controller:
the existing guarded start and rollback both use release admission, the
production update-check expects a release-version selector, and the current
transaction has no general CrowdSec acquisition/rotation migration or policy
preservation for this pair. Clearing its recovery guard to start/rollback or
overlaying files is not transactional. A second host-level updater is not
reasonably bounded for this first-release correction. **No supported populated
in-place migration exists.** Keep every production refusal unchanged.

Use the existing [replacement recovery runbook](../../docs/runbooks/06-DISASTER-RECOVERY.md)
and single-slot contract. A fresh host necessarily has a **new** filesystem UUID,
boot/machine/SSH identity and operational Age identity. The original UUID,
boot/data volumes, operational credentials and evidence remain in their
original custody, not reassigned. The restored application items, attachments,
configuration, secret values, offline recipient and recoverable Caddy state
are carried by the verified archive; the replacement rekeys operational SOPS
custody. Host firewall rules, CrowdSec acquisitions/bouncers, Worker policy,
rclone access and timers are not supplied by the archive: establish the
corrected fresh-host configuration using supported owners, compare explicit
old policy, preserve firewall protection, and do not change public DNS during
qualification. Do not initialize a new installation on the original data disk.

### Preservation gate on K (no formal acceptance or provider mutation)

Use the original clean K candidate and exact original archive/approval pins
to run the existing independent off-host verifier for the open P-D begin
(or reuse an actual receipt for that exact open begin, archive and custody).
This is an engineering review receipt, **not** P-E, source seal, retirement
permission or a new candidate event. Verify old chain on the corrected
checkout with the [replacement review](native/README.md#separate-replacement-preservation-review).
It replays the private chain, checks old ancestry/artifact, same original UUID,
exact new artifact, open begin and independent encrypted archive/off-host
receipt, on the authorized K; it writes only a separate review receipt. No
contact with the appliance. The operator-reported P-A/B/C and open D are
not substituted for actual private ledger bytes.

Independently inspect actual OCI instance, boot/data attachment and volume
OCIDs, UUID and machine/SSH identity in the existing approval, read-only
provider capacity and volume retention behavior. Confirm sufficient boot
and data capacity, custody volatile staging and retention of original boot
and data volumes plus the new volumes, within the two-instance ceiling.
If quota/capacity or preserved-volume identities cannot be established, **HOLD**;
do not release storage, destroy either VM, reuse/format the disk, detach
active storage or remove historical recovery evidence to make capacity.
No action in this engineering session authorizes retirement. T9U needs
the existing independent resource-disposition authorization before any
later retirement. The old open P-D remains open; do not fabricate P-E.

### Exact-pair engineering fixture and coverage boundary

`python3 -B development/modernization/qualify-replacement.py --prior-commit
3da221b2fda40225d0e5cd7718e4b89bed687345 --prior-tree
b306b6966d93429aa9fd9529068acf7b66d6e6c8` (one command) generates
the archive using the exact original Git object in a separate interpreter,
then tests the current recovery implementation on independent temporary
paths. Actual SQLite/attachment and Caddy state, new operational recipient,
original offline recipient, wrong identity refusal, insufficient space,
unsafe targets, SIGKILL before/after partial promotion, rollback/reconciliation
and unchanged original file hashes are checked. External crypto and Docker
commands are simulated by existing repository fixtures; no live crypto,
provider, service, boot, storage or native result is implied. Existing
restore safety coverage tests split boot/data capacity, every target rename,
commit interruption and rollback failure. Native review tests exercise
prior UUID, missing/mismatched pins, wrong candidate/custody and refusal to
write into the old ledger. Real Git lineage and exact archive validation
are covered separately by the existing epoch tests. All production
update and recovery owners are unchanged from the prior L checkpoint.

### Evidence impact if separately authorized replacement is necessary

No old closure is assigned to the replacement candidate. The table above
remains the same-host contract, not this alternative. The fresh-host chain
requires candidate-bound observations and case indexes as implemented; use
historical results to avoid repeating *engineering* qualification outside
the mandated native cases. Individual replacement classifications refer
to the required current chain; the original case receipts stay intact.

| Original case | Replacement disposition and minimum verification |
|---|---|
| P-A/source | REQUALIFY_FOCUSED: exact new commit/tree/artifact and instruments. |
| P-A/disposable-hosts | REPEAT_REQUIRED: new actual host/Machine/SSH/OCI admission. |
| P-A/boot-data-attachments | REPEAT_REQUIRED: new boot/data OCIDs and device lineage; no reuse. |
| P-A/blank-media | REPEAT_REQUIRED: actual new blank media only; old remains populated. |
| P-A/hybrid-custody | REQUALIFY_FOCUSED: retained independent offline custody, new installation approval. |
| P-B/N1 | REPEAT_REQUIRED: new filesystem UUID, mount/fstab/marker and guard. |
| P-B/R1 | REPEAT_REQUIRED: approved blank-host interrupted setup per B; prior receipt supporting. |
| P-B/R4 | REPEAT_REQUIRED: required custody refusal/adoption on new candidate, before populated restore; historical source fixes supporting. |
| P-B/headless-interactive | REPEAT_REQUIRED: actual new P headless setup; I remains interactive. |
| P-B/kit | REQUALIFY_FOCUSED: actual new setup handoff and independent retained kit/recipient; never invent a new offline identity to repair custody. |
| P-B/inventory | REPEAT_REQUIRED: actual installed source, units, modes and pins. |
| P-B/storage-service-namespace | REPEAT_REQUIRED: real current sandbox on new device. |
| P-B/natural-update-check | REPEAT_REQUIRED: real timer dispatch, not manual invocation. |
| P-C/application | REQUALIFY_FOCUSED: restored known items/attachments/account/Send/2FA, do not regenerate unaffected fixtures. |
| P-C/crowdsec | REPEAT_REQUIRED: corrected acquisition/rotation, actual web and host signal, firewall and Worker policy. |
| P-C/C1 | REPEAT_REQUIRED: actual Full (strict), origin chain and trusted HTTPS. |
| P-C/C2 | REUSE_SUPPORTING: UNKNOWN; retain limitation, produce truthful current UNKNOWN case absent provider telemetry. |
| P-C/C3 | REPEAT_REQUIRED: intended public HTTPS and direct-origin denial on new host; no premature DNS move. |
| P-C/C4-scope | REUSE_SUPPORTING: unchanged AOP deferral; confirm same scope in current case. |
| P-C/S1 | REPEAT_REQUIRED: actual new OS/SSH policy. |
| P-C/S2 | REPEAT_REQUIRED: new host SSH negotiation; old negotiated evidence only historical. |
| P-C/S3 | REQUALIFY_FOCUSED: current client compatibility and unchanged policy constraints. |
| P-C/S4 | REPEAT_REQUIRED: distinct host identity and approved user authentication, no PQ authentication claim. |
| P-D/N4, N5, N6, N7, N8, N10 | REPEAT_REQUIRED: still open; group current natural boot, shutdown, clean unmount, zero CrowdSec device FDs and storage faults with authoritative safety gates. |
| T19B–T19F; R5E; L3A; prior security/advisory/recovery work | REUSE_SUPPORTING: historical diagnosis, pinned component/crypto and source regression evidence; not a current native closure. Exact candidate CI gates still required. |
| P-E; RI-admit/E/F/G; I-admit/A/B/C/D/E; RP-admit/E/F/G; FINAL | REPEAT_REQUIRED (not completed): existing supported sequential arrangement; no additional VM slot. |

### Consolidated T9U execution after hosted CI

1. One engineering-only custody package: exact completed CI and independent
   source artifact, old private chain, approved host/provider resource
   identities, capacity/volume preservation, recovery archive and review.
   If no safe available capacity/approved resource disposition, stop here.
   Do not assign the new candidate to P-D using the epoch mechanism.
2. Once separately authorized, preserve original VM4 boot and data volumes
   and independent old archive; use a new approved P on blank storage and
   a separate evidence base; K is unchanged. P-A/B (all required actual
   cases) precede the supported stopped independent restore before P-C.
   Do not re-run already passed historical source scans or rebuilds solely
   to create fresh receipts. Install corrected CrowdSec ownership/rotation
   and firewall; retain intended Worker, automation and DNS policy.
   Group P-C with P-D reboot, orderly shutdown/unmount, natural lifecycle,
   secure runtime directory, direct-start refusals, actual restored client
   data, Worker/Doctor and approved storage-fault checks. C2 UNKNOWN unless
   actual provider telemetry establishes otherwise.
3. P-E natural backup/retrieval, independent custody and source seal;
   RI admission/E/F/G before retirement; I admission/A/B/C/D/E; RP
   admission/E/F/G; FINAL. Group recovery/diagnostics and use the existing
   native instruments and case indexes. No third instance and no retirement
   without the existing independent seal/authorization. Keep the historical
   old chain separately pinned indefinitely; preserve advisory risk gates.

### Hosted CI incident / artifact qualification resume

Incident status: PENDING_EXTERNAL_SERVICE. Do not cancel/rerun or make
empty commits to trigger CI; local results do not satisfy hosted AMD64
or ARM64 build/security/crypto jobs. Record the exact final remote commit,
tree, native manifest, local reproducible artifact and actual run ID from
the independent final receipt (not embedded self-referentially here).
Once the service recovers, query that run once: exact branch/HEAD, push
event, CI, all 12 required jobs completed successfully; inspect the
quality-unit source rehearsal's two matching JSON records for the exact
commit/tree/digest and preserve the hosted digest. Reproduce independently
with the official builder in matching Ubuntu 26.04 Python 3.14/Git/zlib
environment, compare byte digest and verified contents; do not repin to a
locally different archive. Python 3.12 gzip header/encoder may differ;
local exact-tree and byte reproducibility on that toolchain is evidence,
not hosted byte equivalence. Preserve actual Caddy security reports on
both architectures and reconcile distinct Vaultwarden advisory identities
against the outstanding risk baseline; no risk acceptance by this handover.

The reconciliation parser is `development/modernization/qualify-hosted-ci.py`.
Use authenticated read-only GH CLI or the GitHub connector to retain the raw
run and jobs JSON; the latter is not the shortened job summary. When the
service recovers, with the final receipt's RUN/CANDIDATE/TREE/BRANCH pinned,
from a verified checkout in a non-appliance engineering workspace:

```bash
(
set -euo pipefail
umask 077
repo=killer23d/VaultWarden-OCI
e=$(mktemp -d "$HOME/psm-ci-reconcile.XXXXXX")
timeout 40 gh api "repos/$repo/actions/runs/$RUN" > "$e/run.json"
timeout 40 gh api "repos/$repo/actions/runs/$RUN/jobs?per_page=100" > "$e/jobs.json"
args=(--run-json "$e/run.json" --jobs-json "$e/jobs.json" --commit "$CANDIDATE"
      --tree "$TREE" --branch "$BRANCH" --run-id "$RUN")
python3 -B development/modernization/qualify-hosted-ci.py "${args[@]}" > "$e/jobs-result.txt" || {
  cat "$e/jobs-result.txt"; printf 'EVIDENCE=%s\n' "$e"; exit 2;
}
cat "$e/jobs-result.txt"
job=$(sed -n 's/^QUALITY_JOB=//p' "$e/jobs-result.txt")
[[ "$job" =~ ^[0-9]+$ ]]
timeout 90 gh run view --repo "$repo" --job "$job" --log > "$e/quality.log"
python3 -B development/modernization/qualify-hosted-ci.py "${args[@]}" \
  --quality-log "$e/quality.log" --independent-archive "$INDEPENDENT_ARCHIVE" > "$e/artifact-result.txt" || {
  cat "$e/artifact-result.txt"; printf 'EVIDENCE=%s\n' "$e"; exit 2;
}
cat "$e/artifact-result.txt"
(cd "$e"; sha256sum run.json jobs.json jobs-result.txt quality.log artifact-result.txt > SHA256SUMS)
printf 'EVIDENCE=%s\n' "$e"
sha256sum "$e/SHA256SUMS"
)
```

The independent archive must first be built and verified twice with the
official builder on the exact clean Git commit/tree; the parser only compares
the resulting byte hash against the two hosted quality log records. Keep
the detailed receipts private. If queued, stop after the first query; if
byte hashes differ, debug toolchain differences without changing pins.

### Definitive T9U prompt — replacement route

Resume only after the final exact candidate CI and source-artifact gates
are reconciled. Read this document (bounded migration decision), PSM-STATUS,
PSM-04L-REVIEW, the native README and native acceptance plan. Replay and
preserve original K evidence (P-A/B PASS_SCOPED, P-C REVIEW_REQUIRED, P-D
open) and independently verify the original selected encrypted recovery
point on unchanged VM3; use the separate preservation review rather than
the same-host candidate epoch. Do not mutate VM4 unless separately
authorized under the existing resource-disposition contract; no provider
identity, storage quota, or preservation may be inferred. If the two-slot
capacity/volume retention condition does not permit a separately approved
fresh replacement, HOLD both hosts. If it does, use supported fresh
installation plus independent stopped recovery and a new exact-candidate
chain, with the grouped sequence above. Never overlay or modify the
immutable release, change version, bypass update or restore guards, move
DNS prematurely, delete prior evidence or substitute old receipts for
new formal cases. Prior C2 UNKNOWN and outstanding advisory risk remain
HOLD; no merge into v3, no publication. Report concise manifest receipts.
