# PSM-04L — Local corrective engineering and qualification boundary

**Publication HOLD. Engineering only; no acceptance event.**

## Evidence and disposition

Original candidate commit: `3da221b2fda40225d0e5cd7718e4b89bed687345`.
Verified original source tree: `b306b6966d93429aa9fd9529068acf7b66d6e6c8`.
Historical source artifact SHA-256 (operator checkpoint):
`40cdfe7fd587b6d0d74d1e0143187b25ec2afeeb472196d5e11d207e1f2e8e47`.
The original T19F manifest reported
`fe54e508f5aa9789bc83f08cbb938764afc710bcfdca39bc3f196a0455ff8e59`.
The read-only operator receipt PSM04L1 reported
`c785d01dc36870e5b5a3e225f46b3f5ffc8d886f1f611d3f130a2ef1dee30ee2`;
five installed source pins, dedicated storage guard and runtime-root
custody passed. Both web containers were healthy. These are reported
historical observations, not newly executed acceptance cases.

| Finding | Local correction or disposition |
| --- | --- |
| L-F01: CrowdSec held both web logs on the dedicated device | Move only managed host security logs to private, distinct host storage. Keep existing acquisition labels, host SSH/kernel sources and log rotation. |
| L-F02: disabled lifecycle and automation permitted partial Docker boot | Configure Vaultwarden restart on container failure only, retain Caddy no-restart, and permit explicit lifecycle enablement independent of scheduled jobs. |
| L-F03: unsafe runtime root refused | Preserve the existing fail-closed lock and runtime custody checks. |
| L-F04: optional Worker disabled | Expected under the observed policy; do not enable or couple to vault storage. |
| L-F05: mounted unit with historical failure result | Do not infer a current mount failure solely from its historical result. |

The host log path is intentional and never a fallback for application data,
recovery, configuration or keys. Path preparation refuses unsafe existing
directories, links, ownership, permissions and dedicated-device aliases.
No existing logs are copied or rewritten. Installation is fresh-only.
Doctor checks acquisition configuration and path custody; it does not
claim that CrowdSec parsed an actual live event. Host log disk headroom
and rotation must be verified; logrotate maxsize is not a continuous quota.

## Qualification

The complete original Git tree was verified locally before editing. The
local parent commit metadata is synthetic, not the original remote commit.
Source-only regression, including the distinct-device descriptor fixture,
is the initial engineering gate. Exact hosted Ubuntu 26.04 AMD64/ARM64 CI,
pinned artifact reproduction, review and real native behavior are separate
gates. The initial remote corrective commit and subsequent epoch qualification
boundary are recorded in the [T9U handover](PSM-04L-T9U-HANDOVER.md).
No tag, publication or protected-appliance changes are authorized.

### Source qualification and retained receipts

The operator supplied the following scoped evidence, verified by subsequent
manifest checks on the witness; the engineering workspace is not an installed
corrected appliance.

| Receipt | Result | Manifest SHA-256 |
| --- | --- | --- |
| R2 Cloud Shell | 1,261/1,263; two systemd 239 generator subtest failures | `dfc21df99e359d42af0a51f0721a0187fc7ab0f8b1b585fa2c67a5a61e078435` |
| R4 baseline comparison | Both generator failures equally reproduced on unmodified K; not correction-induced | `f7b001fa9e97a4f6fb38f5ce8b67db6fb6264aff5030e6b7d45d83755597bf8f` |
| R5C-R4 VM4 | Generator 3/3, 1,260/1,263 full suite; three inherited fixture failures, observed state unchanged | `37c6e4ff5b97b612fb2846c674c4f37bb8361080d615edbd2bcfec8a0a672d13` |
| R5D VM4 | Same three failures in baseline and corrected source | `728763519339720f9ba494abe19340b3161e9111ecbd13fd5e9f70ca5b15a9e7` |
| R5E VM4 | 1,263/1,263, 18/18 focused, no skips; exact test-only correction and unchanged observed appliance | `2c313744d8dcf0c39c61937d0e773fb03a3503ae9f0346ed2326c791f792e47b` |
| L3A VM4 | 204 Python files, 11 shell files, exact reconstructed tree | `6f3e58f7e2fd31e06fc380d482b52a652887c10c6af7bbcf81b244ceecf8cf3e` |
| L3B VM4 | 318 timestamp-only differences, deterministic archive/tree verified | `dbbb5469f1da89b7880de62d08b0b0cefb2054b4c85c607d52456d8cadbac04f` |
| L3C VM4 | Lifecycle, host log, workflow and documentation inputs retained | `373e995297393fa2503f2caadb1fa6b352637add7b96b4c0f84c6cf24d4287cc` |

R5E tree: `7b334e9d8f23861ffff7dddc57fde812e0fe0893`.
Original tested source bundle SHA-256:
`1d4a1acf49f1c692390879604df9eedb29bb9b28b13f80bc598b637d00f42958`.
Deterministic rehearsal bundle SHA-256:
`b597d40da62f4e680defc4fb7af7c49ca901759e3cd37b06ad1df849385addc1`.
The two test changes isolate the established credential marker and the state
root in existing temporary fixtures; production guards and assertions were
not relaxed. The final documentation delta does not change runtime or tests.
Record the exact final remote commit, artifact and hosted CI in a separate
receipt, not as if R5E ran on the documentation descendant.

### Acceptance evidence impact

| Scope | Carry forward as provenance | Required before corrected acceptance |
| --- | --- | --- |
| A/B admission, UUID, marker, custody, interruptions, natural update check | Unchanged storage/crypto source and prior case evidence | New independently pinned admission/installation and installed guard; repeat affected startup, recovery and service namespace cases on correct candidate. |
| C application, edge and CrowdSec | Historical populated client, origin, parser and bouncer observations; C2 transport UNKNOWN | Verify real Caddy/Vaultwarden ingestion and rotation, SSH/kernel acquisition and firewall ownership while storage is absent; preserve Worker opt-in/Fail Open; repeat application health and origin controls. C2 stays REVIEW_REQUIRED unless actual telemetry resolves it. |
| D storage faults and reboot | Old device and failed-stop observations, not closure | Both attachment paths; clean stop/unmount with zero CrowdSec dedicated-device FDs; delayed/missing/wrong/read-only storage; no fallback, forced/lazy unmount or unsafe lock repair. Test both disabled/enabled boot policies and deliberate Docker restart with lifecycle recovery. |
| E recovery / F diagnostics / G final | Verified prior encrypted receipts as historical evidence | Fresh independent custody/recovery, populated restore and current diagnostics; validate changed log paths and absence of vault material on host log filesystem. Close new candidate-bound cases only by existing protocol. |
| Security, crypto, build and CI | Exact previous version pins and historical receipts | Exact final required hosted jobs, architecture image/build and advisory reconciliation; no waiver of residual risks. |

No case receipt may be relabeled for the corrected candidate. Scope review
does not waive the new epoch or new-chain requirements in the native runbook.
See the [T9U handover](PSM-04L-T9U-HANDOVER.md) for the case-level matrix,
reusable transition protocol and current product update blocker. Retain the
qualified artifact and original evidence separately from any new release
archive. Check actual native host log parent permissions and available disk
headroom; verify rotation, open descriptors, live parsing and restart
ordering on disposable installations, not through privileges on VM4.

A fresh authorized disposable appliance is required for native qualification.
Verify its independently pinned source and artifact before installation;
exercise both attachment paths, web acquisition and rotation, real host
SSH/kernel acquisition, firewall and optional Worker policy, clean storage
stop/unmount (no forced or lazy unmount), wrong/missing storage denial,
boot policies, runtime custody and Docker daemon restart. Check healthy
web containers and no dedicated-device descriptors from CrowdSec on
corrected storage. Prove recovery and preserve prior receipts. Do not
overlay VM4 or retire it or repurpose VM3 without separate authorization.
The existing two-instance ceiling remains in effect.

P-C edge-to-origin transport remains REVIEW_REQUIRED (unknown telemetry);
P-D is open. Prior native evidence cannot be relabeled. Vaultwarden
advisory reconciliation and all publication gates remain outstanding.
