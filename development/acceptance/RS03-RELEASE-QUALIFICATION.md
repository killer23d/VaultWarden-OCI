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

## Qualification and limitations

RS-03 historical operational acceptance: rc.34
`911b03dc83fa39fe16c44e1ace29275b3a8b9e47` (PASS_SCOPED).
Corrective native qualification: rc.35
`826693a4c8a53c19094ff5694d3a55b1fa9d2d94`, integrated without source-tree
changes in `e2ae33906836a5b8f3b8e0a8717c4474964d3dae`.
See [PR #454](https://github.com/killer23d/VaultWarden-OCI/pull/454) for
independent review, reconciliation and integration evidence.

- rc.34: real ARM64 installation and operation, five natural scheduled jobs,
  independent scheduled Box recovery, 68 installed files/13 units and
  Doctor 23 PASS, zero WARN/FAIL. Public HTTPS and direct-origin denial
  observed in the test environment, not a certification of all network paths.
- rc.35: 1,065 native tests, fresh ARM64 installation, malformed recipient
  rejection, three historical controller fixtures, canonical installed
  inventory, dual custody decryption and wrong-key rejection, real Age/SOPS
  and isolated crypto/recovery-kit fixtures, stopped sanitized handover.
  Original instrument exit and reconciled cache/custody receipts retained.
- Shared recipient validation was requalified with actual cryptographic
  fixtures and installed custody. Live rc.35 security activation, HTTPS,
  application backup/restore and operational Doctor/readiness were not run:
  shared Cloudflare account resource isolation was not established.
  Unchanged orchestration relies on applicable historical rc.34 evidence.
- Off-host identity custody was verified; air-gapped storage was not
  established. Populated application restoration was not newly demonstrated
  in this scope. Positive live retention pruning and automatic failure-alert
  mailbox delivery were not run. Direct SMTP mailbox receipt was confirmed
  separately. Worker boot opt-in remained disabled; manual rearm was needed
  after reboot. Initial post-reboot health failure recovered; cause unproven.
- Ubuntu 26.04 AMD64 real-host acceptance and production site cutover were
  not run. Provider/account coexistence and site-specific packet filtering,
  private SSH, DNS, recovery custody and restore drills remain deployment
  responsibilities.

Refer to [Install](../../docs/INSTALL.md), [Operations](../../docs/OPERATIONS.md),
[Recovery](../../docs/RECOVERY.md) and [Security](../../docs/SECURITY.md).
