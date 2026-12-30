# VaultWarden-OCI 0.1.0 — first stable release preparation

This is the proposed first stable software release, not a published release
or approval to deploy any existing site. Publication requires a separate
operator decision and an immutable tag/release bound to the validated source
commit and exact uploaded source artifact.

## Scope

- Fresh installation on Ubuntu 26.04 LTS, ARM64 or AMD64, with a
  dedicated ext4/xfs data filesystem and exact component/image pins.
  Paravirtualized block attachment is recommended on OCI; a standard Linux
  single-path iSCSI attachment is also supported. Ubuntu manages connectivity;
  the appliance verifies filesystem UUID, marker, mount and safe lifecycle.
  Hardened service storage checks recognize the exact namespace-local
  writable state-directory view without allowing additional host mounts
  or relaxing the read-only, UUID, marker and device checks. The storage
  verifier also recognizes Linux namespace-handle roots in unrelated
  mounts without accepting unauthorized nested mounts. Unmounted device
  admission accepts the two observed empty mountpoint lists only when
  kernel device identity and both host/caller mount tables agree.
- Host security logs have an explicit private logging directory distinct
  from the vault filesystem. CrowdSec keeps its web, SSH and kernel
  acquisition sources without holding web-log descriptors on the vault disk.
  Web containers do not independently auto-start after a Docker daemon
  restart; the lifecycle service can be enabled separately from schedules.
  These corrections require fresh native qualification.
- Vaultwarden, Caddy HTTPS and Cloudflare-only origin protection, CrowdSec,
  authenticated SMTP, explicit administration and guided operational workflows.
- Encrypted Age/SOPS custody, local and optional offsite recovery points,
  independent recovery verification, recovery kit and scheduled lifecycle jobs.
- Initial stable update eligibility is intentionally empty. Historical
  controllers may offer a stable version without understanding its policy;
  candidate preparation and activation refuse such updates. This is not
  retroactive authentication. Use fresh installation and verified recovery.
- Native Age 1.4.0 hybrid ML-KEM-768 + X25519 and SOPS 3.13.3 use pinned
  upstream tools. Strict public recipient validation precedes provisioning.
  Operational and offline recovery identities are distinct; encoding checks
  do not prove possession of independent private custody.
- Exact custom Caddy supports hybrid TLS 1.3, classical TLS 1.3 and applicable
  TLS 1.2 fallback. Capability is not evidence of Cloudflare origin hybrid
  negotiation, visitor behavior or post-quantum certificate authentication.
  Cloudflare Full (strict) and origin restrictions remain mandatory; native
  OpenSSH retains Ubuntu policy and compatible fallback.

## Operator diagnostics

The integrated candidate includes read-only Quick diagnostics (local only)
from the dashboard **Diagnose a problem** menu, `sudo vwctl diagnose`, and
`diagnostics.sh`. Complete diagnostics add bounded observations of applicable
configured DNS, HTTPS and offsite access from the appliance. Focused checks
cover website, application, storage, backup, email, automation and update;
human and JSON reports, protected report export and a separate support
bundle are supported. See [Operations](docs/runbooks/03-OPERATIONS.md#operator-diagnostics)
and [Troubleshooting](docs/runbooks/07-TROUBLESHOOTING.md).

Standalone source and scoped ARM64 witness qualification are historical
results. Fresh installation and exact integrated release acceptance,
including diagnostic safety and the normal security and recovery gates,
remain required before publication. See the
[integration record](development/diagnostics/DXI-INTEGRATION-STATUS.md).

## Current candidate refinement

Credential editing presents double-quoted YAML values. The Cloudflare DNS
credential is named `cloudflare_dns_token`, covering DNS-01 and DDNS;
remediation credentials remain separate. The read-only managed-location
view is available in Configuration and Backup and disaster recovery.
Vaultwarden 1.38.0 and Caddy 2.11.9 use exact reviewed image, Go module
and Alpine runtime package pins. Host maintenance permits new dependencies
but forbids removals, with a recovery safeguard and a separate reboot decision.
Historical pre-modernization corrective development and native ARM64
qualification passed within their recorded scope (1,097 tests and ten hosted
CI jobs). Both corrected Caddy architecture scans reported zero findings at
that historical scan time; this does not imply vulnerability-free software.

For the modernization line, the PSM-04R implementation and its documentation
closure passed 1,205 regression tests without skips and 12 required CI jobs
per exact checkpoint. See [current PSM status](development/modernization/PSM-STATUS.md)
for the PSM-04F delta and final-candidate gate, and the
[integrated review](development/modernization/PSM-04F-REVIEW.md). Prior CI
cannot qualify changes made after that checkpoint. Native ARM64 acceptance
of this integrated candidate is NOT RUN; AMD64 build and CI are maintained
but real-host AMD64 acceptance is not established.

See the [final readiness disposition](development/reports/RELEASE-REFINEMENT.md#j2c--j2d-final-readiness-disposition-2026-12-26)
for historical scope and the [focused publication-risk review](development/reports/PUBLICATION-RISK-REVIEW.md)
for the current decision and exact advisory evidence. Integration is not
publication or permission to deploy. Public release remains on HOLD pending
explicit acceptance of the documented residual risks.

## Known limitations

- Fresh installation only; no supported public in-place upgrade predecessor.
  Archives with the earlier development secret schema are not qualified for
  direct restoration into this candidate. Use their matching reviewed recovery
  implementation; preserve original artifacts.
- The current candidate requires native Age 1.4 hybrid ML-KEM-768 + X25519
  custody and new hybrid-encrypted recovery points. Earlier classical
  development archives are not supported; preserve the matching reviewed
  recovery implementation and identity. No automatic migration is offered.
- Vaultwarden 1.38.0 requires updated clients for account encryption version 2.
  Corrected Caddy builds and native ARM64 checks passed within scope; full
  native/CI image byte equality was not established. Official Vaultwarden
  image scans recorded the same 24 distinct HIGH CVE IDs on both architectures
  (11 Debian source families), with no fixed Debian Trixie package identified
  at review time. Some fixes exist in newer Debian branches; this is not a
  claim of remote exploitability or absence of upstream fixes. Maintainers
  monitor supported image fixes; release risk acceptance remains separate.
- Earlier Ubuntu 26.04 ARM64 native results are historical and scoped. Exact
  modernization native acceptance is still required for both attachment paths.
  Real-host Ubuntu 26.04 AMD64 acceptance was not performed.
- Cloudflare account resource coexistence is not established. Verify the
  actual deployment's HTTPS, origin denial, private SSH, Worker Fail Open,
  recovery custody and restore drill. Worker boot activation is opt-in.
- Optional automatic failure-alert mailbox delivery and positive live retention
  pruning were not exercised in final qualification; SMTP transport passed; independent mailbox receipt was not established
  for this candidate. Do not treat off-host custody as air-gapped custody.

Detailed qualification, inherited evidence and remaining coverage are recorded
in [maintainer acceptance evidence](development/acceptance/RS03-RELEASE-QUALIFICATION.md).

See [Installation](docs/runbooks/02-INSTALLATION.md), [Operations](docs/runbooks/03-OPERATIONS.md),
[Disaster recovery](docs/runbooks/06-DISASTER-RECOVERY.md) and [Security](docs/reference/SECURITY.md).
