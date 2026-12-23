# VaultWarden-OCI 0.1.0 — first stable release preparation

This is the proposed first stable software release, not a published release
or approval to deploy any existing site. Publication requires a separate
operator decision and an immutable tag/release bound to the validated source
commit and exact uploaded source artifact.

## Scope

- Fresh installation on Ubuntu 24.04 LTS or 26.04 LTS, ARM64 or AMD64, with a
  dedicated ext4/xfs data filesystem and exact component/image pins.
- Vaultwarden, Caddy HTTPS and Cloudflare-only origin protection, CrowdSec,
  authenticated SMTP, explicit administration and guided operational workflows.
- Encrypted Age/SOPS custody, local and optional offsite recovery points,
  independent recovery verification, recovery kit and scheduled lifecycle jobs.
- Initial stable update eligibility is intentionally empty. Historical
  controllers may offer a stable version without understanding its policy;
  candidate preparation and activation refuse such updates. This is not
  retroactive authentication. Use fresh installation and verified recovery.
- Strict canonical Age X25519 public recipient validation precedes destructive
  provisioning. Encoding checks do not prove possession of private custody.

## Current candidate refinement

Credential editing presents double-quoted YAML values. The Cloudflare DNS
credential is named `cloudflare_dns_token`, covering DNS-01 and DDNS;
remediation credentials remain separate. The read-only managed-location
view is available in Configuration and Backup and disaster recovery.
Vaultwarden 1.38.0, refreshed Caddy builder digests and two exact Caddy
linked-library security replacements are proposed; the
upstream account recovery policy and client compatibility change must be
qualified. The exact manifest and outstanding release gates are explained
in the [current refinement review](development/reports/RELEASE-REFINEMENT.md).
This candidate is on **HOLD**, not an authorization to install or publish.

## Known limitations

- Fresh installation only; no supported public in-place upgrade predecessor.
  Archives with the earlier development secret schema are not qualified for
  direct restoration into this candidate. Use their matching reviewed recovery
  implementation; preserve original artifacts.
- The current recovery contract uses canonical Age X25519 identities, not the
  post-quantum identities that newer upstream Age now generates by default.
  This limitation requires a future explicitly designed custody/archive
  transition; do not rotate an existing matching identity casually.
- Vaultwarden 1.38.0 requires updated clients for account encryption version 2.
  Newly changed runtime images and custom Caddy's linked dependency security
  require fresh native and CI evidence before release.
- Ubuntu 26.04 ARM64 has scoped native qualification; Ubuntu 26.04 AMD64
  real-host acceptance was not performed.
- Cloudflare account resource coexistence is not established. Verify the
  actual deployment's HTTPS, origin denial, private SSH, Worker Fail Open,
  recovery custody and restore drill. Worker boot activation is opt-in.
- Optional automatic failure-alert mailbox delivery and positive live retention
  pruning were not exercised in final qualification; direct SMTP receipt was
  verified separately. Do not treat off-host custody as air-gapped custody.

Detailed qualification, inherited evidence and remaining coverage are recorded
in [maintainer acceptance evidence](development/acceptance/RS03-RELEASE-QUALIFICATION.md).

See [Install](docs/INSTALL.md), [Operations](docs/OPERATIONS.md),
[Recovery](docs/RECOVERY.md) and [Security](docs/SECURITY.md).
