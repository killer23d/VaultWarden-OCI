# PSM-04I — Storage namespace corrective review

**Publication HOLD. Corrected native acceptance NOT RUN.** The original
candidate, commit `f9b6370458fda3193e87b235735c5526d626efb8` and tree
`d0fa277bf7381bcd8ef300330f390561d86fc310`, is preserved. Branch
`release/0.1.0-psm` was independently read from Git and the full tree
verified. [Original CI 52443817742](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52443817742)
had 12 successful jobs; they do not qualify any descendant.

## PSM-04H-NATIVE-F01 — confirmed production defect

Operator receipts reported the natural update-check invocation on
2026-12-29 04:40:45 UTC and service retry at 05:03:58 UTC. Both exited 1:
`dedicated production storage is not ready: selected device is ambiguous, read-only, has child devices or is mounted elsewhere`.
Doctor in the administrator shell passed, both containers were healthy,
and UUID `f35ba206-998a-4afc-9f03-9bea127ebce6`, identity and marker were
unchanged. The original implementation's `_selected_device()` accepted only
the canonical root mount. The real hardened namespace exposed both
`/var/lib/vaultwarden-oci/state` and `/var/lib/vaultwarden-oci` in lsblk.
An exact JSON fixture reproduced the original rejection locally. The
subsequent original mount option check also required a read-write primary
mount, which is not a sufficient description of the hardened namespace.

The correction keeps selection, setup, verification and filesystem identity
in storage.py. For a mounted selected device, parse kernel mountinfo in
PID 1's host namespace and the actual caller's namespace. Independently
compare the selected block major/minor; require exactly one host mount at
the canonical root, a full ext4/xfs filesystem root, a writable mount and
writable superblock. Refuse additional host mounts, stacked or foreign-device
mounts under the root, inconsistent lsblk targets, missing or malformed
evidence. A runtime-only namespace alias is narrow: separate mount namespace,
exact /state filesystem root, exact state directory target, correct parent
mount ID, matching device and filesystem type, writable alias and
superblock, and same directory inode as seen through PID 1's root. The
primary may be mounted read-only only in this proven narrower writable
view. This is a topology equivalence check, not a claim that Linux records
the process that created each mount. A privileged process could construct
the exact equivalent private view; it cannot use this check to authorize
another host mount or a different filesystem/directory. Setup/adoption
never permits an extra mount. Boot lineage, disk sequence, direct blkid,
unique UUID, host identity, marker, transport/session, root fallback, and
existing recovery/format preconditions remain required. No unit or systemd
hardening relaxation, provider-specific runtime or updater-only bypass.

## Production caller audit

| Path | Owner | Storage topology |
| --- | --- | --- |
| Health, backup, maintenance | scheduling._preflight, recovery, alerts | Full dedicated root writable in each hardened unit; shared guard |
| DNS | update_cli routing, cli, automation | Full dedicated root writable; shared guard |
| Update-check | update_cli._require_storage, update_appliance | Writable state subdirectory; F01 applies directly |
| Startup and stop | runtime, update_cli, Docker ExecStartPre storage verifier | Full root writable in application unit; Docker guard shares verify |
| CrowdSec boot and notification | crowdsec_boot, alerts, CLI | Full root writable; shared guard |
| Setup, provisioning, inventory, ordinary restore, backup/update guides | setup, storage, recovery, recovery_ux, install, update_appliance | Host-side selection/admission remains strict; mutation uses verified identity |
| Doctor, diagnostics, readiness, dashboard | operations, diagnostics, operator_entrypoint | Read-only observation of the same verification result; no independent mount acceptance policy |

All eight production service fragments were inspected; only update-check
declares the nested writable path. Other hardened services may see a
distinct namespace but normally expose only the full writable root. No
second reproduction was reported, so do not characterize them as proven
native failures or successes. Unit contracts are unchanged. Real systemd
tests use an isolated loop-backed ext4 fixture on hosted Ubuntu runners,
not the production storage selection path; virtual loop devices remain
unsupported for appliance admission. Synthetic fixtures separately
exercise the full block selection boundary.

## Original acceptance evidence (operator-reported references)

VM2 is P (paravirtualized); VM3 is K (independent custody and coordinator).
P-A closed against the original candidate; P-B remains open. Retain all
original approval/event pins, directories and encrypted material unchanged.

| Evidence | Manifest SHA-256 |
| --- | --- |
| P-B1 controlled interruption | `f6c31832947554438c468402c1fe68c25a0233c7ab37bca818452a951a20a405` |
| P-B2A installation resumption | `94deb564ed965306906c348896fa6ebbfeea438796fa57fa4428c6d774bd02ab` |
| P-B2B activation | `fe55b076c6ce30f7484b61a036e88ff066a06486dd74cdae3ef485243e3724da` |
| P-B2C runtime and automation | `be4436114f8b63a5ab42d9b91014447119bc4e44db831c19e0848f02faef91b2` |
| P-B2D failure diagnosis | `68d50bd516fae98cb6714af8106369b5be7caf471a03723fbb388b0e926b13fb` |
| P-B2E failed retry | `3c5d9aa8797cc19c512eb7355620b36b28a7d946fefe0b3240ebca6e202f7e81` |

These are references, not new byte-level verification of VM receipts.
The engineering environment did not contact either VM.

## Acceptance continuity decision: new chain required

The original approval and event chain bind exact candidate, tree,
source artifact and independently pinned receipts. A changed candidate
cannot reuse them. The installer also rejects different contents at an
existing immutable release/version path, and the public predecessor list
is empty. Do not overlay the installed module, bypass that refusal, repoint
current, or rerun setup as an unsupported development upgrade.

1. After exact corrected CI qualification, run
   `native/PSM-04I-VM2-Probe.sh` from the pinned corrected checkout on VM2.
   This compares original installed storage verification and corrected
   storage verification in transient systemd units with the actual
   installed update-check hardening properties. It does not change
   installed bytes, timers, receipts, storage identity, or the ledger.
   The root-owned original approval, original module and unit SHA-256,
   hostname, OCI identity, machine, boot lineage, transport and UUID are
   required. This is scoped diagnostic evidence only; K's independent
   approval remains authoritative. If the original error is not reproduced
   or the corrected verifier fails, HOLD and preserve results.
2. Keep VM2 and VM3 until the operator separately decides how to preserve
   and retire the abandoned original candidate. Do not fabricate a P-E seal
   or use its retirement gate before its cases pass. Retain boot/data volumes,
   original approvals, hashes, evidence, and independent encrypted custody.
   Record explicit abandonment/provenance disposition and provider readback;
   no successful original retirement is implied.
3. Within the two-slot ceiling, a fresh, separately authorized P with
   distinct instance/boot/data/machine/hostname and exact corrected source
   is required. K remains the same non-appliance, with existing encrypted
   custody retained separately. Verify it afresh, including no swap and
   bounded volatile capacity. Use a new approval with independent pin,
   new private evidence base, new SSH pin and empty event list. Re-run
   every A and B case including controlled interruption/resumption and
   original inventory; all later C–G/FINAL cases remain required. Do not
   copy old case files to the new chain.
4. For P and I, B now requires explicit namespace and natural update-check
   cases before closure. Compare exact installed source/units and actual
   sandbox storage verification; let the real installed timer run. Observe
   timer LastTriggerUSec, service invocation/start/exit, manager result and
   a current successful update-check receipt. Do not manually start or alter
   the timer to obtain this evidence. A no-stable-release result is valid
   discovery, not a failed update. If trigger provenance cannot be
   independently established, HOLD. The current updater does not emit
   the generic scheduled-job trigger marker; a manager success alone is
   not proof of timer dispatch. Record independent natural observation.
   Reconcile all existing B cases, including R4 and kit; then follow the
   single-slot P → RI → I → RP runbook. No PSM-05.

## Validation and limitations

Exact-head remote qualification must include all required hosted jobs,
both architecture Caddy builds and the new real kernel/systemd test on
both Ubuntu 26.04 runners. The local executor is Debian 13, Python 3.12.16,
non-root, PID 1 is not systemd, no Docker or sudo; local systemd/architecture
qualification cannot run. Local unit results are supplementary. VM2 probe,
new-candidate actual installed unit and natural timer evidence, full native
ARM64 OCI acceptance, provider/custody observations and AMD64 real-host
acceptance remain separately scoped. No production mutation, v3 merge,
tag, release or publication.
