# VaultWarden-OCI 0.1.0 — first stable release preparation

This is the proposed first stable software release, not a published release
or approval to deploy any existing site. Publication requires a separate
operator decision and an immutable tag/release bound to the validated source
commit and exact uploaded source artifact.

## Scope

- Fresh installation on Ubuntu 26.04 LTS, ARM64 or AMD64, with a
  dedicated ext4/xfs data filesystem and exact component/image pins.
- Vaultwarden, Caddy HTTPS and Cloudflare-only origin protection, CrowdSec,
  authenticated SMTP, explicit administration and guided operational workflows.
- Encrypted Age/SOPS custody, local and optional offsite recovery points,
  independent recovery verification, recovery kit and scheduled lifecycle jobs.
- Initial stable update eligibility is intentionally empty. Historical
  controllers may offer a stable version without understanding its policy;
  candidate preparation and activation refuse such updates. This is not
  retroactive authentication. Use fresh installation and verified recovery.
- Strict canonical hybrid Age ML-KEM-768 + X25519 public recipient validation precedes destructive
  provisioning. Encoding checks do not prove possession of private custody.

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
Corrective development and native ARM64 qualification passed within their
recorded scope. The exact corrective source passed 1,097 regression tests
and ten hosted CI jobs; both corrected Caddy architecture scans reported
zero findings at the time of scanning. This does not imply that Vaultwarden
or the host is vulnerability-free.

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
- Ubuntu 26.04 ARM64 has scoped native qualification; Ubuntu 26.04 AMD64
  real-host acceptance was not performed.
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
