# PSM — Native ARM64 acceptance runbook

**Corrected-candidate native acceptance NOT RUN. Publication HOLD.** The
PSM-04J VM4 P-A is open; preserve the old evidence as provenance. Read the
[PSM-04K corrective review](PSM-04K-REVIEW.md) before any new chain. Start
only after the exact remote commit and all required CI jobs are verified
and the operator separately authorizes disposable testing.
Use the [checksum-pinned OneShot instructions](native/README.md) with this
runbook. The detailed [storage cases](PSM-03-NATIVE-ACCEPTANCE.md) and
[transport cases](PSM-04-NATIVE-ACCEPTANCE.md) remain the case specifications.
The following order supersedes the earlier install-then-interrupt order.
For a populated original P with independently qualified supported corrective
update, see the [append-only candidate epoch](native/README.md#candidate-transition-before-original-p-retirement).
The current PSM-04L fresh-only blocker and retained P-D boundary are in the
[T9U handover](PSM-04L-T9U-HANDOVER.md). Do not use an epoch to authorize
an unsupported update, bypass the fresh-host guard or erase history.

## Before starting (Batch A)

- Record the exact candidate commit/tree, successful workflow run(s), source
  archive SHA-256 and the independently obtained instrument manifest SHA-256.
- Reserve one OCI slot for a dedicated custody VM K and exactly one for the
  appliance. Proposed reuse: VM3 as K (only if still blank and uninstalled),
  VM4 remains the original blocked P; consider reuse after verified blank
  state and read-only corrected qualification. Neither historical VM2 nor
  VM4 evidence admits a role to the new chain. K is never an appliance or recovery
  destination. Preserve its
  attached blank volume unused; independently record all custody resource IDs.
  Cloud Shell is coordination only: active swap was confirmed. Operate K
  directly through its trusted console; no plaintext private key through
  Cloud Shell. The custody VM must pass no-swap and volatile-capacity checks.
- The sole appliance slot follows P (paravirtualized), RI (iSCSI replacement),
  I (iSCSI original), RP (paravirtualized replacement). All roles have distinct
  instance, hostname, machine, boot and data identities, including K. Before
  provisioning a successor, verify the preceding appliance is sealed and
  TERMINATED. Keep original encrypted archives, boot/data volumes and provider
  evidence. Do not create a third concurrent instance.
- For each original, complete its A, B, C, D and source E checkpoints while
  live. For each destination, complete E recovery, F diagnostics and G final
  observations while live. No later guard connects to a retired role.
  Preserve approved harmless wrong, clone, delayed and read-only volume
  fixtures and independently reconcile them before every operation.
- Use isolated non-production Cloudflare hostname(s), SMTP mailbox, CrowdSec
  integration and independent rclone test destination(s). Keep distinct source
  and restore test destinations so that restoration cannot overwrite originals.
  Keep all provider credentials and private SSH inputs out of case receipts.
- Prepare K with exact source, pinned Age 1.4.0 and SOPS 3.13.3, sufficient
  private volatile scratch, no active swap and protected encrypted offline
  storage. The [custody checks](native/README.md#4-independent-off-host-recovery)
  run on K, not Cloud Shell. Generate P's separate offline identity on K
  in volatile storage; preserve verified passphrase-encrypted custody.
  I receives a distinct setup-generated identity in its B stage. Never use
  production keys. Do not persist plaintext recovery private material.
- Observe each original with its own A blank guard and independently attest
  provider attachment IDs, OS/architecture, root/boot exclusion and custody
  readiness. Close that role's A before B. The guard cannot independently
  prove provider attachment OCIDs; maintain independent Console readback.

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
5. For the live original, installed guard, exact immutable inventory, Doctor, healthy
   service startup and kit receipts; close its B. P proves R1/headless, I proves
   N2/R2/R3/interactive; both prove N1/R4, kit, inventory and their respective
   headless/interactive path. The union retains every original B case. N3 remains mandatory on both distinct
   replacements during E, before any restore. It is not a B prerequisite.
6. For each new original, record the actual installed unit, hardening,
   canonical host mount and matching sandbox storage check as
   `storage-service-namespace`. Let the real update-check timer execute
   naturally; record timer trigger, manager completion, successful current
   update-check receipt and unchanged storage identity as
   `natural-update-check`. Do not start the service manually to satisfy this
   case. A pending first run is HOLD, not FAIL or PASS; a failed invocation
   is FAIL. See the corrective review for the evidence scope.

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
working private session. Use installed observation on the live original to close its C.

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
cannot be verified, stop. Close each role’s D only when fault cases and restored state
are reconciled. N3 is deliberately earlier to avoid destructive repetition.

## Batch E — Independent populated recovery (one appliance slot)

For P then I, N9/D1 (natural systemd timer receipt, retention, local encrypted
point and storage-fault refusals), D2 independent retrieval from isolated rclone
on K matching the original digest, D3 independent off-host hybrid archive,
SOPS and SQLite verification with only that source's offline identity. Record
health, quiesce, obtain installed terminal witness and close P-E or I-E
with the retained encrypted archive, scoped verifier receipt and retirement
receipt. Only after the seal may the operator terminate the approved source.
Retain original boot/data volumes and provider objects.

After P-E, read back termination and provision RI. After I-E, read back
termination and provision RP. Each admission is independently pinned to its
predecessor termination, exact candidate, role-specific SSH fingerprint and
new resource identities. No fixture preparation, installation or restore
before approval. If initially blank, first use the blank guard before preparing
the harmless existing filesystem fixture. Never format an existing fixture.

N3 on each destination: existing UUID guard, refusal without adoption consent,
preservation of marker/UUID, same installed identity and one fstab entry after
consent and identical rerun. Never format the adopted volume. Use P's exact
offline recipient on RI and I's exact recipient on RP. D4:
[replacement-host recovery](../../docs/runbooks/06-DISASTER-RECOVERY.md#3-replacement-host-after-total-loss).
Verify local operational and original offline recipients, actual populated
client login, folder/items, attachment digest, Send and two-factor login,
storage identity, healthy service and isolated routing. Close the destination
E with both existing and installed guards and the structured recovery receipt.

Complete RI-F then RI-G before freeing its slot for I. RI-G additionally seals
a new independently retrieved/verifiable encrypted RI point using P's offline
recipient; do not reuse the original P archive as the RI archive. Preserve
RI terminal health, all prior observations, both archives and custody.
Only then terminate RI and independently admit fresh I. Repeat through RP-G,
keeping RP live at FINAL. No original or recovered host is contacted after its
seal. The complete pinned chain carries both original and replacement cases.
A C2 UNKNOWN remains explicit REVIEW_REQUIRED until FINAL HOLD.

Keep independent source and restore provider destinations. Use an isolated
reversible cutover if original routing is required; no simultaneous writers
or overwrites. Never substitute same-attachment recovery. See the
[OneShot handover](native/README.md#5-stage-ledger-and-receipts).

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
force a real upgrade or rollback to unsupported code. Run this complete case set
on RP and RI, both exact-candidate populated recovered installations, covering
both transports. Use a fresh installed observation on the live destination and close its F,
retaining the sealed original observations. Do not contact retired originals.

## Batch G — Reconcile, do not publish

Record exact candidate/artifact, final immutable files/units, Doctor, storage,
host and app health, verified evidence manifests and each actual completion
receipt. Every required case must PASS for a scoped native acceptance; FAIL,
NOT RUN or UNKNOWN is explicitly held, not waived. Fresh installed observation on the live destination at each G, archived P/I
terminal evidence, independently verified archives and all sequential stage
closures are mandatory. RI-G also requires an independent RI archive before
retirement. FINAL reconciles both G closures without contacting RI.
No connection to retired sources is expected. Earlier C2 UNKNOWN is a final HOLD pending separate
review of the real provider limitation. Record additional native limitations
(e.g. AMD64 real-host not qualified, no production risk acceptance) rather
than promoting historical scope. Do not merge, tag, publish, deploy or start
PSM-05; each is a separate authorization.
