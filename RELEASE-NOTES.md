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

## Known limitations

- Fresh installation only; no supported public in-place upgrade predecessor.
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
