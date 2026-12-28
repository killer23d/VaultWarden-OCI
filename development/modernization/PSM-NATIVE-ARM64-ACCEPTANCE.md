# PSM — Native ARM64 acceptance runbook

**NOT RUN. Publication HOLD.** This is the consolidated PSM-04F handover,
not host acceptance. Start only after the exact remote commit and all required
CI jobs are verified and the operator separately authorizes disposable testing.
Use the [checksum-pinned OneShot instructions](native/README.md) with this
runbook. The detailed [storage cases](PSM-03-NATIVE-ACCEPTANCE.md) and
[transport cases](PSM-04-NATIVE-ACCEPTANCE.md) remain the case specifications.
The following order supersedes the earlier install-then-interrupt order.

## Before starting (Batch A)

- Record the exact candidate commit/tree, successful workflow run(s), source
  archive SHA-256 and the independently obtained instrument manifest SHA-256.
- VM-P: fresh Ubuntu 26.04 ARM64, paravirtualized separate blank data volume.
  VM-I: fresh Ubuntu 26.04 ARM64, standard single-path iSCSI separate blank
  data volume. Verify each instance, boot volume, attached approved data volume
  and persistent Linux device alias independently in OCI Console. Never infer
  an OCI volume ID from a Linux device name. Use private SSH and console access.
- For full recovery qualification, separately designate replacement VM-RP
  (paravirtualized) and VM-RI (iSCSI), their own boot/data volumes, and approved
  harmless existing, wrong, clone, delayed and read-only fixtures. No protected
  hosts or volumes may be reused. Record the resource allowlist privately before
  the first operation; if unavailable, affected cases remain HOLD.
- Use isolated non-production Cloudflare hostname(s), SMTP mailbox, CrowdSec
  integration and independent rclone test destination(s). Keep distinct source
  and restore test destinations so that restoration cannot overwrite originals.
  Keep all provider credentials and private SSH inputs out of case receipts.
- Prepare a trusted off-host Linux workstation with the pinned Age 1.4.0,
  SOPS 3.13.3 and their independently verified binaries, sufficient private
  volatile scratch and protected offline storage. Follow
  [installation custody preparation](../../docs/runbooks/02-INSTALLATION.md#create-an-offline-recovery-identity).
  Generate P's offline identity there; prove actual hybrid encryption/decryption
  and SOPS independently. Keep its private key off the appliance. I receives
  a distinct setup-generated identity in Batch B. Never use a production key.
- Observe P/I with the OneShot blank guard and separately attest provider
  attachment IDs, OS/architecture, root/boot exclusion and custody readiness.
  Preserve evidence; close A before B. The guard is read-only and does not check
  OCI attachment OCIDs independently of Console.

## Batch B — Installation, interruption and adoption

1. On P, use the authorized interruption fixture **after release installation,
   before operational key generation** (R1). Use headless install arguments
   with the workstation's exact public recipient. Record the UUID, marker,
   installed inventory and absence of the key. Resume normal setup with the
   same source, site and recipient; verify unchanged UUID and no reformat.
2. On I, use the fixture **after operational key generation, before secrets**
   (R2/R3), through an interactive terminal and without a supplied recipient.
   Confirm native iSCSI prerequisites (N2) before any formatting. Record only
   the operational public recipient. Before reboot, derive the retained offline
   public recipient via the pinned age-keygen and follow
   [resume an interrupted setup](../../docs/runbooks/02-INSTALLATION.md#resume-an-interrupted-setup).
   Complete and verify recovery-kit handoff independently; same operational
   recipient, no second identity, transient key removed only after verified
   handoff. No interruption fixture may be used on an already installed host.
3. N1 on P/I: confirm root/boot exclusion, ext4 UUID, identity and volume
   marker, single fstab entry, guard, persistent iSCSI connection where applicable.
   Before starting, complete the existing guide, confirm intended non-production
   configuration and secrets. Use normal start path and initial Doctor/health.
4. R4, only with stopped disposable installations: take verified recovery,
   record relevant protected file hashes, temporarily move one established
   credential file aside (secrets then operational key separately); rerun exact
   setup and verify refusal before storage mutation. Restore the original at
   once even on error; verify hashes, UUID, marker, config and services. Never
   delete the established marker, recreate custody or move both files together.
   Exercise changed/missing configuration refusal using the same preservation
   rules. If any file cannot be restored exactly, stop.
5. N3: on RP/RI, use only a separately approved dedicated existing ext4/xfs
   volume containing a recorded harmless marker. Guard the existing UUID
   before adoption. Verify refusal without adoption consent and preservation
   after consent and identical rerun. Never format this volume. If these will
   be the recovery destinations, deliberately use the **source** offline public
   recipient for the later restore (P to RI, I to RP); keep destinations stopped,
   unpopulated except the adoption fixture and isolated. Use distinct isolated
   temporary site values; do not point them at active source/provider state.
6. P/I installed guard, exact immutable inventory, Doctor, healthy service
   startup and kit receipts; close B. Record N3 fixture-specific evidence.

## Batch C — Populated application, protection and transport

On both original witnesses use a supported client to create a disposable user,
items, folder, attachment, Send and two-factor enrollment. Verify actual
login/access and CrowdSec integration. Run C1–C4 and S1–S4 in the transport
specification. Independently test public HTTPS vs direct-origin denial; check
Cloudflare Full (strict). Record only actual origin key-exchange telemetry: C2
is UNKNOWN if unavailable, not PASS from Caddy capability. That sole UNKNOWN
can be carried as REVIEW_REQUIRED so unrelated tests continue; G remains HOLD.
C4 is a scope decision (AOP deferred), not a claim of live AOP. Record actual
native SSH negotiation/fallback without changing policies; keep console and
working private session. Use installed observations on P/I to close C.

## Batch D — Storage fault and lifecycle

After verified backup, stop the application and use the documented storage
procedures. Run N4, N5, N6, N7, N8 and N10 for both transports. Before each
provider action read back instance, approved volume, attachment and boot
exclusion in Console; never detach a live/mounted volume or log out a mounted
iSCSI session. Observe reboot IDs, natural reconnection and orderly shutdown;
test delayed/missing storage, wrong UUID/missing marker, duplicate UUID and
read-only/unavailable evidence with separately approved fixtures. No root
fallback, formatting, deletion or successful mutation receipt under failed
storage identity. Restore only the original approved volumes and verify data,
UUID, marker, health and installed guard before resuming. If an original volume
cannot be verified, stop. Close D only when fault cases and restored state
are reconciled. N3 is deliberately earlier to avoid destructive repetition.

## Batch E — Independent populated recovery

- N9/D1: use C's data; allow normal scheduled backup on both witnesses (actual
  systemd timer receipt, not a manual invocation described as scheduled).
  Verify local encrypted points and retention policy. Record storage fault
  refusal for backup, prune, update and restore reconciliation as applicable.
- D2: publish selected points to the isolated rclone destination; independent
  workstation retrieval without either server, match recorded SHA-256. Preserve
  copies of the original encrypted archive and relevant manifest.
- D3: run the off-host verifier in [OneShot instructions](native/README.md)
  separately for each archive with only its own offline identity. Prove archive
  format/internal manifest, independent SOPS decryption and SQLite integrity.
  Do not transfer operational identity to the workstation verifier, log
  plaintext or submit offline keys in evidence. No archive is rewritten.
- D4: use [replacement-host recovery](../../docs/runbooks/06-DISASTER-RECOVERY.md#3-replacement-host-after-total-loss)
  with P's archive/identity on RI and I's on RP. Verify new destination volume
  identities, correct local operational recipient and original offline recipient.
  Verify both populated accounts, folder/items, downloaded attachment hash,
  Send and applicable two-factor login. Use only approved isolated test site
  configuration; if the restore requires a source hostname, arrange a guarded
  isolated cutover with original source stopped and a reversible plan, not
  simultaneous writers or production DNS changes. Preserve originals, archives,
  identity and provider objects. Restore the original test routing if changed.
- Observe all four installed hosts and close E. Missing replacement resources,
  independent readback/decryption, or populated cross-attachment restoration
  holds the batch; never substitute a same-attachment restore.

## Batch F — Installed diagnostics and updater safety

Use [Operations diagnostics](../../docs/runbooks/03-OPERATIONS.md#operator-diagnostics)
and the actual installed CLI help. Exercise `sudo vwctl diagnose`, dashboard
Diagnose a problem, installed `diagnostics.sh`, actual terminal interaction
(back/exit and selections), Quick/Complete, all seven subsystem choices,
JSON/export, separate sanitized support reporting and actual exit codes. Test
healthy, unavailable and faulty applicable observations; unavailable must not
appear PASS. Record report permissions/structure and redaction using disposable
sentinels without recording their secrets. Take before/after hashes of config,
encrypted secrets, custody/markers, relevant state/receipts, systemd and
firewall policy (exclude dynamic counters); no service/storage/provider
mutation. Use independently approved connection observation to show Quick
makes no external requests; Complete may make only its documented bounded
requests. Use installed diagnostic console acceptance companion as applicable.
Check empty public predecessor manifest and updater refusal; exercise applicable
transaction/recovery guards without inventing an eligible predecessor. Do not
force a real upgrade or rollback to unsupported code. P/I installed guard;
close F.

## Batch G — Reconcile, do not publish

Record exact candidate/artifact, final immutable files/units, Doctor, storage,
host and app health, verified evidence manifests and each actual completion
receipt. Every required case must PASS for a scoped native acceptance; FAIL,
NOT RUN or UNKNOWN is explicitly held, not waived. P/I and recovery destination
evidence must be preserved. Earlier C2 UNKNOWN is a final HOLD pending separate
review of the real provider limitation. Record additional native limitations
(e.g. AMD64 real-host not qualified, no production risk acceptance) rather
than promoting historical scope. Do not merge, tag, publish, deploy or start
PSM-05; each is a separate authorization.
