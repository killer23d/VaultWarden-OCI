# PSM — Native ARM64 acceptance runbook

**NOT RUN. Publication HOLD.** This is the consolidated PSM-04G handover,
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
- Approve only P and I initially. Never keep more than two disposable instances
  concurrently. Prepare independently approved harmless wrong, clone, delayed
  and read-only volume fixtures before the applicable operation. Batch E seals P,
  retires it and admits RI; after recovery of P on RI it seals I, retires it and
  admits RP. Each replacement needs distinct historical instance, hostname,
  machine, boot and data identities and independent Console/SSH review. Never
  reuse a protected resource or an original volume. Missing resources hold E.
- Use isolated non-production Cloudflare hostname(s), SMTP mailbox, CrowdSec
  integration and independent rclone test destination(s). Keep distinct source
  and restore test destinations so that restoration cannot overwrite originals.
  Keep all provider credentials and private SSH inputs out of case receipts.
- Prepare a separately trusted Linux custody environment with pinned Age 1.4.0
  and SOPS 3.13.3, independently verified binaries, sufficient private volatile
  scratch, no active swap and protected offline storage. For disposable test
  credentials only, operator-approved OCI Cloud Shell may be considered if it
  passes the [managed custody checks](native/README.md#4-independent-off-host-recovery-e-only).
  This is not a qualification of Cloud Shell for production offline keys. Follow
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
5. P/I installed guard, exact immutable inventory, Doctor, healthy service
   startup and kit receipts; close B. N3 remains mandatory on both distinct
   replacements during E, before any restore. It is not a B prerequisite.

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

## Batch E — Independent populated recovery (two-slot sequence)

Open E after D closes. Use one immutable E begin and six chained events; retain
every event manifest, encrypted point and original guard. A successful event is
not a batch closure. The operator, not the coordinator, controls OCI resources.

1. P: N9/D1 (natural systemd timer receipt, retention, local encrypted point,
   storage-fault refusals); D2 independent retrieval from isolated rclone,
   matching original digest; D3 independent off-host hybrid archive, SOPS and
   SQLite verification with only P's offline identity. Record health and
   quiesce P. Obtain the installed terminal witness. Seal P with `E retire`.
   Verify the seal and retain the original encrypted archive and protected
   offline identity before terminating the **approved disposable P instance**.
   Preserve original data/boot volumes and provider objects; do not delete
   original test data or archives. Read back TERMINATED in Console.
2. Create and independently inspect fresh RI with distinct boot/data resources
   and persistent iSCSI. Verify its identity, attachment and SSH fingerprint.
   Approve RI using `E authorize` linked to P's seal. No fixture preparation,
   installation or restore before approval. If the approved disposable
   data volume is initially blank, first use its blank guard before deliberately
   preparing the harmless existing filesystem fixture. Do not format a volume
   already containing the adoption fixture or original data.
3. N3 on RI: existing UUID guard, refusal without adoption consent, preservation
   of recorded marker/UUID, same installed identity and one fstab entry after
   consent and identical rerun. Never format the adopted volume. Use P's exact
   offline public recipient and distinct isolated temporary site values. D4:
   [restore P on RI](../../docs/runbooks/06-DISASTER-RECOVERY.md#3-replacement-host-after-total-loss).
   Verify local operational and original offline recipients, actual populated
   client login, folder/items, attachment digest, Send and two-factor login,
   storage identity, healthy service and isolated test routing. Record both
   existing and installed witnesses and close `E recover` for RI. Only then
   proceed to I; a failed RI recovery stops the chain.
4. Repeat N9/D1–D3 on I; quiesce and observe it, then seal I. Independently read
   back termination before creating and approving fresh RP (paravirtualized).
   Use I's own independent archive and offline identity, N3 adoption, D4
   populated recovery and `E recover` for RP. No reused host or volume.
5. Observe the two live recovered replacements against the complete event chain
   and close E with all required case receipts. The sealed terminal P/I
   observations and both adoption/restore checkpoints are preserved and
   reverified; they are not new live observations. Original archives remain
   private, encrypted and independently hash-verified throughout F/G.
   Missing evidence, failed restore or archive tampering holds the chain.

Retain separate source and restore provider destinations. If original site
routing is needed, use an isolated reversible cutover with the original source
quiesced/retired and no simultaneous writers. Do not overwrite original provider
state. Never replace independent cross-attachment restoration with same-attachment
recovery. For full event receipt schemas and commands see
[OneShot handover](native/README.md#5-sequential-replacement-events-e-only).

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
both transports. Use fresh installed observations for RP/RI, retaining the
sealed original P/I observations. Do not contact retired originals. Close F.

## Batch G — Reconcile, do not publish

Record exact candidate/artifact, final immutable files/units, Doctor, storage,
host and app health, verified evidence manifests and each actual completion
receipt. Every required case must PASS for a scoped native acceptance; FAIL,
NOT RUN or UNKNOWN is explicitly held, not waived. Fresh RP/RI installed observations and the archived P/I terminal evidence,
independently verified archives and complete six-event chain are mandatory.
No connection to retired sources is expected. Earlier C2 UNKNOWN is a final HOLD pending separate
review of the real provider limitation. Record additional native limitations
(e.g. AMD64 real-host not qualified, no production risk acceptance) rather
than promoting historical scope. Do not merge, tag, publish, deploy or start
PSM-05; each is a separate authorization.
