# VaultWarden-OCI

VaultWarden-OCI is a self-hosted Vaultwarden password management appliance for a small team. It brings together HTTPS through Caddy, Cloudflare edge protection, CrowdSec, encrypted recovery and a guided administrator console. Designed for an administrator with basic Ubuntu knowledge, it normally operates unattended after deliberate setup and automation activation.

Project-managed recovery uses Age 1.4 hybrid ML-KEM-768 + X25519
recipients, while the separate credential handoff ZIP uses AES-256 encryption.
Origin TLS accepts TLS 1.2/1.3 and supports hybrid key exchange for capable
peers without changing Vaultwarden's client encryption protocol. These are
bounded protections, not a claim of complete end-to-end quantum safety.

**Release status:** check [GitHub Releases](https://github.com/killer23d/VaultWarden-OCI/releases) for an immutable published stable release. If none is available, do not install unless validating an explicitly reviewed immutable source commit. The first stable release (0.1.0) supports fresh installation, not in-place updates from earlier development snapshots.

## Requirements

- Ubuntu 26.04 LTS on ARM64 or AMD64; sudo and Internet access.
- Dedicated separate ext4/xfs data volume; root-only storage is unsupported.
- Cloudflare zone, one existing proxied IPv4 A record (no explicit AAAA), separate DNS and remediation tokens.
- Authenticated SMTP and independent protected recovery custody.
- For OCI, private SSH and reviewed network access; public HTTPS transport alone is not origin protection.

Supported platform does not mean every OS/architecture combination has identical native qualification. Read [release notes](RELEASE-NOTES.md) before deployment.

## Get started

Begin with the runbooks below. Install from the approved immutable source using the installation runbook, then continue the guided first start with `sudo vwctl guide setup`. Review `sudo vwctl handover` and independently verify public HTTPS, private SSH, direct-origin denial and recovery.

| If you need to… | Runbook |
| --- | --- |
| Prepare OCI network, server, storage and private access | [01 — OCI setup](docs/runbooks/01-OCI-SETUP.md) |
| Install and activate the appliance | [02 — Installation](docs/runbooks/02-INSTALLATION.md) |
| Check health and perform routine tasks | [03 — Operations](docs/runbooks/03-OPERATIONS.md) |
| Apply Ubuntu or supported appliance updates, reboot | [04 — Updates](docs/runbooks/04-UPDATES.md) |
| Configure and verify backups | [05 — Backup](docs/runbooks/05-BACKUP.md) |
| Recover application state | [06 — Disaster recovery](docs/runbooks/06-DISASTER-RECOVERY.md) |
| Investigate an exception | [07 — Troubleshooting](docs/runbooks/07-TROUBLESHOOTING.md) |

## Normal maintenance

Use the dashboard:

```bash
sudo vwctl menu
```

Review health and protection weekly, perform guided Ubuntu maintenance, reboot deliberately when required, and apply supported project releases. Daily local encrypted backups and optional configured offsite copies run after automation is enabled. Application updates are checked but not automatically applied. Maintain separate key/kit and provider custody, and periodically verify recovery material and practice restoring to a disposable host.

For a problem or warning, choose **Diagnose a problem** in the dashboard or run
`sudo vwctl diagnose`. Start with Quick diagnostics; use Complete diagnostics
when you need to check DNS, HTTPS or configured offsite access from the server.
See [operations](docs/runbooks/03-OPERATIONS.md#operator-diagnostics) for result
meanings and [troubleshooting](docs/runbooks/07-TROUBLESHOOTING.md) for next steps.

The project maintainer owns container pins, dependencies, builds, security assessment and release qualification. Administrators should not manually patch individual container libraries or bypass protected controls.

## Reference

- [Configuration](docs/reference/CONFIGURATION.md)
- [Cloudflare tokens](docs/reference/CLOUDFLARE-TOKENS.md)
- [Security](docs/reference/SECURITY.md)
- [Commands](docs/reference/COMMANDS.md)
- [File locations](docs/reference/FILE-LOCATIONS.md)

See [release notes](RELEASE-NOTES.md), [development records](development/README.md) and [license](LICENSE). Local checks are not universal security, external reachability or disaster-recovery proof.
