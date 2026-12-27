# 05 — Back up and verify recovery

Use this after first start, when changing backup protection, and when reviewing recovery health. A backup is useful only if you can retrieve and decrypt it.

## Before you begin

Use the installed appliance on its verified dedicated volume. Keep separate custody of these items:

| Item | What it does | Where to keep it |
| --- | --- | --- |
| Local .vwrec | Encrypted application recovery point | Dedicated data disk |
| Offsite .vwrec | Copy of the same encrypted artifact | Independent cloud storage |
| Offline Age identity | Private key that unlocks recovery | Protected off-host custody |
| Recovery-kit ZIP | AES-256 credential/identity handoff | Off-host; separate passphrase |
| Provider login/rclone access | Allows retrieval when the server is gone | Independently protected credentials |

A .vwrec contains non-secret config, encrypted SOPS secrets, consistent SQLite and Vaultwarden data, required persistent Caddy state, and a manifest with member sizes/checksums. It excludes the operational private key, offline private key, volatile runtime state, ordinary logs, recovery-kit ZIP and rclone config. It is not an Ubuntu or disk snapshot. The kit contains config, credentials and both identities, not your vault database or provider configuration.

## 1. Review protection

On the Ubuntu server:

```bash
sudo vwctl recovery protection
sudo vwctl guide backup
```

The protection view reports saved policy and recorded evidence. After activation, the backup timer runs daily at 03:15 server-local time plus up to 15 minutes random delay, subject to systemd timing. It creates an encrypted local backup; remote publication is optional. Backup briefly pauses running application containers for consistent data, resumes them and checks health.

A fresh local receipt is not offsite protection. A remote upload/download checksum receipt is historical, not proof the cloud file still exists today. An independent decrypt and a real restore drill are separate checks.
Routine Quick diagnostics can confirm the reviewed Age/SOPS tools, the two
hybrid public-recipient stanzas and storage readiness without reading the
offline private identity. It does not prove an archive is currently
decryptable or that a restore will recover populated data.

## 2. Enable automatic offsite protection (recommended)

Use an independent cloud account/location available even after total loss of this server. For Box, consult [rclone's Box setup](https://rclone.org/box/) and [Box authentication](https://developer.box.com/guides/authentication/index). Browser OAuth authorizes access on behalf of the signing-in user; retain independent account recovery/access rather than relying on a server-side token alone. For any provider follow its supported authentication flow. Do not use the offline Age identity as a provider credential.

```bash
sudo rclone config
```

Create or configure a remote in root's rclone configuration. When rclone asks for browser authentication on a headless server, follow its current instructions on a trusted computer using [rclone authorize](https://rclone.org/commands/rclone_authorize/). Do not publish the returned token.

Open the supported destination chooser:

```bash
sudo vwctl recovery offsite configure
```

Choose the root remote and safe relative folder. Verify the exact destination, then type ENABLE to save it. Root rclone authentication alone does not enable offsite publishing. The same daily backup job now uses the saved destination. Verify with:

```bash
sudo vwctl recovery offsite status
```

Use a folder exclusively controlled for this appliance. Do not reuse a production folder during tests. Offsite authentication is outside both recovery artifacts; keep a separate way to retrieve from the provider after total server loss.

## 3. Create a manual backup and verify it

```bash
sudo vwctl recovery backup
```

Review the saved destination and retention, then type BACKUP only when intended. The guide requires healthy running services. A successful remote publication downloads the encrypted bytes and compares SHA-256; a failed remote verification fails the job but preserves its local recovery point. Do not assume existing remote filenames indicate success.

```bash
sudo vwctl recovery list
sudo vwctl guide verify
```

Choose the actual recovery object and use your matching independently held private identity through the secure chooser. Remote discovery may search the entered folder and its subfolders; review the exact selected object. Guided verification does not restore or stop the app. For a specific local file:

```bash
sudo vwctl recovery verify --file /secure/recovery.vwrec
```

Replace the example path. The verification proves the selected archive decrypts and passes manifest/SOPS checks. Secure temporary private material is cleaned by the chooser; do not copy the key to a persistent server directory. Off-host retrieval and a disposable restore with known data establish more than this alone.

## 4. Review retention

```bash
sudo vwctl guide retention
```

Both local and remote retention default to 0 (no automatic age deletion). A positive whole number sets a retention limit in days. Review a preview and approve only the desired policy. Automatic pruning occurs only after a successful backup/publication, preserves the current backup and applies remote retention only to the saved destination, not a temporary override. Do not turn on pruning to solve an unexplained failed backup.

## 5. Maintain credential recovery custody

The initial setup kit contains README.txt, config.toml, credentials.txt, operational-age-identity.txt and offline-recovery-identity.txt, not application data. To retrieve contents, use a trusted workstation and an up-to-date AES-capable ZIP tool such as 7-Zip, entering the passphrase interactively. Avoid cloud extraction or writing decrypted material to unprotected storage. To export a new kit:

```bash
sudo vwctl recovery-kit export
```

Supply the matching existing offline identity, choose an independent passphrase of at least 16 characters, and verify receipt of the AES-256 kit off-host. Store its passphrase separately. This interactive operation verifies the archive before any optional SMTP delivery and does not make a new offline identity. Do not confuse a kit password with an account master password or admin token.

## Completion checklist

- [ ] Current local backup and desired offsite receipt.
- [ ] An offsite object can be independently retrieved and verified with the matching private key.
- [ ] Separate kit, passphrase, identity and provider recovery access available off-host.
- [ ] Retention reviewed; disposable recovery drill planned/performed.

If any check fails, keep originals and see [troubleshooting](07-TROUBLESHOOTING.md). For an actual restore, use [disaster recovery](06-DISASTER-RECOVERY.md).
