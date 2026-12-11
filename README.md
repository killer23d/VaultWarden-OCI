# VaultWarden-OCI

VaultWarden-OCI installs [Vaultwarden](https://github.com/dani-garcia/vaultwarden), a self-hosted password manager for a small team, with HTTPS, Cloudflare protection, encrypted recovery, and an administrator dashboard.

**Supported servers:** Ubuntu 24.04 LTS or 26.04 LTS, `amd64` or `arm64`. Ubuntu 24.04 has an earlier disposable real-host baseline; Ubuntu 26.04 **ARM64** now has recorded real OCI host acceptance for the frozen rc.11 operational/recovery gates and the corrected rc.12 setup/recovery-kit features. This is **not** proof of 26.04 AMD64 real-host acceptance or a production cutover. **Production data requires a separate ext4/xfs disk/filesystem**; the boot disk is not a supported fallback.

## New here? Follow this path

1. Prepare a fresh Ubuntu server, attach a **separate data disk**, and make sure you know which disk is the boot disk. For OCI, configure and verify **private-only SSH** before deploying; use [the Cloud Shell and private SSH guide](docs/OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md).
2. In Cloudflare, prepare **one Proxied (orange-cloud) A record** for your vault hostname (and no explicit AAAA record). Create **two separate API tokens** for DNS/certificates and CrowdSec. See [Cloudflare tokens](docs/CLOUDFLARE-TOKENS.md).
3. Have an authenticated SMTP account ready for invitations and other Vaultwarden emails.
4. Download the **source described by this guide**. The command uses
   the current **development** branch for evaluation; it is **not** a
   stable software release selection. A future production installation
   must use the separately approved immutable tag or reviewed commit,
   with the exact source/version pins confirmed under
   [software release readiness](docs/DEVELOPMENT.md#software-release-readiness-versus-site-deployment):

   ```bash
   sudo apt-get update
   sudo apt-get install -y git
   git clone --branch v3 --single-branch https://github.com/killer23d/VaultWarden-OCI.git
   cd VaultWarden-OCI
   ```

   For disposable development evaluation only: check out the exact reviewed commit (not just the moving branch) and compare `git rev-parse HEAD` with the approved SHA. The preserved baseline and default branch are not the current UX development source. For a real installation, follow the immutable source procedure in [Install](docs/INSTALL.md#3-download-the-correct-code-and-identify-the-disk).

5. Run setup, replacing the example names and email:

   ```bash
   sudo ./setup.sh install \
     --domain example.com \
     --url https://vault.example.com \
     --email admin@example.com
   ```

6. Follow setup's prompts to choose/confirm the disk, fill in SMTP and encrypted Cloudflare credentials, and hand off the verified **recovery-kit ZIP**. Keep that ZIP **off the server** and its passphrase separately.
7. Continue with `sudo vwctl guide setup` **before opening the vault**. The guided first-start path reviews credentials and custody, CrowdSec and current Worker Fail Open, trusted local HTTPS, explicit DNS publication, first verified backup and guarded automation activation. See the [advanced first-start checklist](docs/INSTALL.md#6-validate-and-activate-security). Do not enable scheduling before backup and post-start prerequisites pass.
8. Review `sudo vwctl handover`, then separately confirm site-specific public HTTPS, non-Cloudflare origin denial and private-only SSH. Establish off-host custody and a disposable restore drill; local readiness is not deployment approval.

**What changed?** The appliance can now keep the **existing Cloudflare-proxied IPv4 A record** in sync when your server's public IP changes. After timers are enabled, its DNS service runs alongside the five-minute health schedule. It never creates DNS records, disables the orange cloud, or updates IPv6.

**Email is not the same as automatic alerts.** Required SMTP settings enable Vaultwarden email and a direct SMTP test. Automatic emails about failed systemd services need an **optional built-in HTTPS notification provider**, its API token and a recipient; SMTP fallback is only for eligible temporary API failures. See [Configuration](docs/CONFIGURATION.md#optional-automatic-failure-alerts).

## Normal operation and occasional maintenance

After deliberate activation, the appliance normally runs unattended. Open the menu or handover when reviewing protection; use the guided operations for occasional maintenance and exception investigation. No automatic application update, Ubuntu upgrade or reboot is implied.

| Task | Command |
| --- | --- |
| Open the administrator console | `sudo vwctl menu` |
| Review a sanitized handover | `sudo vwctl handover` |
| Investigate observed exceptions | `sudo vwctl guide troubleshoot` |
| Review backup and restore choices | `sudo vwctl guide backup` / `sudo vwctl guide restore` |
| Choose an available guided operation | `sudo vwctl guide` |
| Continue first-run installation and safe activation | `sudo vwctl guide setup` |
| Review security and Worker reboot recovery | `sudo vwctl guide security` |
| Activate, resume or suspend scheduling | `sudo vwctl guide automation` |
| Configure and test email routes with separate consent | `sudo vwctl guide notifications` |
| Review and apply an application update | `sudo vwctl guide update` |
| Recover a guarded application update | `sudo vwctl guide update-recovery` |
| Review and separately apply Ubuntu package maintenance | `sudo vwctl guide host-maintenance` |
| Review before and after an administrator-chosen reboot | `sudo vwctl guide reboot` |
| Overall status | `sudo vwctl status` |
| Find failed checks | `sudo vwctl doctor --json` |
| Check Cloudflare DNS | `sudo vwctl dns status` |
| Preview DNS change (no write) | `sudo vwctl dns update --dry-run` |
| Test authenticated SMTP | `sudo vwctl notification test --smtp` |
| Check scheduled jobs | `sudo vwctl timers` |
| Assess local deployment foundations | `sudo vwctl readiness` |
| Create an encrypted recovery point | `sudo vwctl backup` |

The console puts actionable exceptions before the routine menus. It uses the
same operational evidence as `vwctl status --json`; local health does not prove
off-host recovery custody or external network protection. Existing installed and
source-checkout `dashboard.sh` launchers remain supported. See
[the console and available guides](docs/OPERATIONS.md#dashboard) for navigation,
cancellation, and recovery-required states.

## Backup and disaster-recovery essentials

**The daily backup runs automatically** at 03:15 server-local time (plus up to 15 minutes random delay) after timers are enabled. It always creates a local encrypted `.vwrec` in `/var/lib/vaultwarden-oci/backups/`.

To also send **every scheduled backup offsite**, configure your cloud provider in root's rclone, then select and save the destination:

```bash
sudo rclone config
sudo vwctl recovery offsite configure
sudo vwctl backup
sudo vwctl recovery offsite status
```

The guided setup lists root's existing rclone remotes, asks for a destination folder, checks access, and requires an explicit ENABLE confirmation. Once configured, **the same daily backup timer** produces and uploads a new encrypted backup, then downloads it and checks SHA-256. A failed upload or remote verification fails the scheduled job; the local recovery point remains intact. If that filename already exists remotely, publication fails without uploading: repeat-name conflicts are never silently treated as a successful backup. Without a saved destination, scheduled backups remain local-only. Optional `local_retention_days` and `remote_retention_days` settings in `[backup]` can prune `.vwrec` files by age after a successful run; both default to `0` (keep indefinitely). For automated configuration, use `sudo vwctl recovery offsite configure --remote 'offsite:Vaultwarden-OCI'`.

**Automatic local + cloud backup:** `sudo vwctl backup` and the existing daily systemd timer use the **same** backup job. Once you enable a validated destination with `sudo vwctl recovery offsite configure --remote 'REMOTE:folder'` (and type `ENABLE` when prompted), every local `.vwrec` is uploaded in that job and independently re-downloaded/SHA-256-verified. No second timer, separate upload job, or daily manual step is needed. A configured rclone credential alone does **not** authorize uploading to an arbitrary folder: `[backup] remote = ""` explicitly means local-only. Restores can reinstate an older disabled destination or aggressive retention policy; inspect `sudo vwctl recovery offsite status` before resuming scheduled backups.

For disaster recovery, start with `sudo vwctl guide restore`; the advanced `sudo vwctl restore` lists numbered local or remote backup choices and reuses the saved remote destination. Guided and explicit interactive restores show the selected recovery object and cryptographic preflight, then require the **exact final `RESTORE` confirmation** before live application state or services can be changed. Headless explicit restore instead requires the opt-in `--confirm RESTORE` argument. Independent offline-private-key verification, recovery-kit custody, and a disposable-host restore drill are still required. Automatic deletion remains disabled unless an administrator explicitly sets a positive retention-days value. The rclone configuration is not contained in a `.vwrec` or recovery-kit ZIP.

The [Recovery guide](docs/RECOVERY.md) covers root rclone setup, verification, guided restore, full server loss, and retention. Guided remote restore now searches all recovery subfolders under an entered rclone folder (for example, `bw-backup:bw-backup`) and lists each nested `.vwrec` with its exact location; the operator does not have to know the leaf folder or filename. Recursive discovery is read-only and does not broaden the automatic prune scope.

## Which guide should I read?

| Guide | Purpose |
| --- | --- |
| [Install](docs/INSTALL.md) | First install, first start, safe advanced options |
| [OCI Cloud Shell & private SSH](docs/OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md) | Public/Service/Private network modes, disabling public SSH22 safely, readback and recovery |
| [Cloudflare tokens](docs/CLOUDFLARE-TOKENS.md) | Exact scopes for the two credentials |
| [Configuration](docs/CONFIGURATION.md) | Editing settings, SMTP, optional notifications |
| [Operations](docs/OPERATIONS.md) | Dashboard, DNS sync, timers, security and updates |
| [Recovery](docs/RECOVERY.md) | `.vwrec` backups, offline identity, recovery kit and restore |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Diagnose a failed step safely |
| [Security](docs/SECURITY.md) | Security boundaries and practices to avoid |

Maintainers: [Project boundary](docs/PROJECT-BOUNDARY.md), [Decisions](docs/DECISIONS.md), [Development](docs/DEVELOPMENT.md), [Host acceptance](docs/HOST-ACCEPTANCE.md), [historical infrastructure and host evidence](docs/HISTORICAL-INFRASTRUCTURE-ACCEPTANCE.md), and [Test strategy](reports/TEST-STRATEGY.md).

## What is managed?

Vaultwarden and custom Caddy provide the application and HTTPS. Cloudflare and CrowdSec protect public traffic, with separate host-origin and web-client controls. SOPS + Age encrypts credentials and separates the server's normal key from your **off-server private recovery identity**. Encrypted `.vwrec` backups are **not** the same as the separate password-protected credential recovery-kit ZIP. systemd manages lifecycle, backup, maintenance, health/DNS and update checks; **applying** updates remains a manual decision.

If something fails, consult [Troubleshooting](docs/TROUBLESHOOTING.md). Never bypass the separate-disk guard, Cloudflare origin firewall, or recovery checks to make a status indicator green.
