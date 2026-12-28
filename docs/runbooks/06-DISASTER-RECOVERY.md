# 06 — Disaster recovery

Use this to recover application data, not to repair Ubuntu itself. **Restore replaces live application state and may cause downtime.** Preserve original archives, credentials and any surviving data. Do not experiment with your only copy.

## 1. Decide what survived

| Situation | Path |
| --- | --- |
| Server and dedicated storage identity intact | Same-host restore below |
| Server or data volume lost | Replacement host below |
| Interrupted ordinary restore | Reconcile the recorded transaction below |
| Failed guarded application update | [Update recovery](04-UPDATES.md#3-apply-a-supported-vaultwarden-oci-release), not ordinary restore |

For either restore you need a compatible, selected .vwrec, its matching offline hybrid Age ML-KEM-768 + X25519 identity (or kit and passphrase), and independent provider access if retrieving from offsite. The first stable release is fresh-install-only; earlier development archives with the old secret schema require the matching reviewed implementation. Never edit a historical archive to make it pass.

## 2. Same-host restore

Use an exclusive interactive Ubuntu administrator session. Verify dedicated storage and preserve the current state. Before restore, isolate recurring jobs and future Worker boot reconciliation:

```bash
sudo vwctl guide automation
```

Choose suspension, review its impact and wait for in-flight jobs to finish. If suspension is incomplete, stop. Do not kill jobs or remove locks. The guided restore checks isolation again; explicit CLI callers must establish the same safety conditions.

```bash
sudo vwctl guide restore
```

1. Choose local or remote. For remote, enter the saved location or safe parent folder; the picker recursively lists .vwrec files and their exact paths.
2. Choose the exact recovery point. Supply the matching private identity through the secure chooser (hidden paste, existing secure file or encrypted recovery-kit ZIP). The chooser can accept an explicit absolute path to a regular ZIP owned by root or the invoking user, mode 0600, up to 16 MiB. Do not weaken these checks.
3. Review preflight (storage, decrypted manifest, checksums and secrets custody). Confirm the exact source. If you selected the wrong point, cancel.
4. **Type RESTORE only to replace live data.** Remaining staging, space, SQLite and ownership checks precede the stop/promotion. By default the restored services remain stopped.

An explicit interactive local restore is also supported; replace the path, keep the default stopped result and review typed confirmation:

```bash
sudo vwctl restore --file /secure/recovery.vwrec
```

## 3. Replacement host after total loss

Retrieve the archive independently through your provider or trusted workstation; host-mediated rclone retrieval on the lost server is unavailable. Keep provider credentials separately, since neither archive nor kit contains root's rclone configuration.

1. Prepare a fresh supported Ubuntu host with separate data disk using [OCI setup](01-OCI-SETUP.md) if applicable. Obtain the matching approved immutable source using [installation](02-INSTALLATION.md#2-get-the-approved-source).
2. On the trusted **off-host workstation** holding the existing identity, derive its public recipient:

```bash
./age/age-keygen -y /secure/offline-age-key.txt
```

Use the reviewed Age 1.4.0 tool on the trusted workstation ([obtain and verify it](02-INSTALLATION.md#create-an-offline-recovery-identity)). Replace the path and copy only the full public recipient beginning with `age1pq1`. Keep the matching private identity off-host; do not generate a replacement or paste a private key into setup. A classical `age1` recipient is not supported by this candidate.

3. On the **new Ubuntu server**, from the approved source, run setup with your actual site arguments and existing public recipient. Replace placeholders before running:

```bash
sudo ./setup.sh install --domain YOUR_DOMAIN --url YOUR_HTTPS_URL --email YOUR_EMAIL --offline-recipient YOUR_EXISTING_PUBLIC_AGE_RECIPIENT
```

Choose and confirm only the new dedicated disk. Keep the application stopped and DNS unchanged. Check the backup directory is root-owned mode 0700 on the verified dedicated mount:

```bash
sudo stat -c '%u:%a' /var/lib/vaultwarden-oci/backups
```

Expected value: 0:700. If missing or different, stop and investigate storage; do not manually initialize it to bypass verification.

4. Securely transfer the desired .vwrec to the new server, or retrieve with independently re-established root rclone access. Verify before restoring (replace the example path):

```bash
sudo vwctl recovery verify --file /secure/recovery.vwrec
```

5. After verified preflight and isolated automation, restore the selected local archive with the same interactive explicit command shown in Step 2. Do not request automatic start. The restore rekeys operational secrets as needed; it does not restore the OS, host security services or rclone credentials.

## 4. Validate and restart recovered service

Perform these checks on either host while services remain stopped:

```bash
sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
sudo vwctl secrets validate
sudo vwctl dns update --dry-run
```

Review restored hostname, intended offsite path and both retention settings. Re-establish provider authentication if needed. Do not assume a historical offsite setting or positive retention is still appropriate; inspect it before backup or activation.

Use the security guide to review the foundations. On a replacement host with absent containers and inactive Worker, choose **4) Configure CrowdSec prerequisites on a stopped appliance** if required, with SECURITY consent. Then return to the guide and choose **1) Re-arm or verify Worker**; approve START-WORKER only as appropriate. Review the current managed Cloudflare Route and manually set Fail Open, then follow the guide's manual confirmation. API assistance is experimental and opt-in. Do not replay setup on an active or uncertain appliance.

```bash
sudo vwctl guide security
```

Refresh and verify the separate Cloudflare origin policy before starting (this changes host firewall policy):

```bash
sudo vwctl edge refresh
```

Stop if security prerequisites or restore guards remain unresolved.

```bash
sudo vwctl start
sudo vwctl doctor
sudo vwctl status
```

Check trusted HTTPS and current app health. From the matching approved source checkout, run the bounded local probe with your actual installed hostname:

```bash
python3 -B tests/host-acceptance/https_readiness.py --hostname YOUR_VAULT_HOSTNAME --timeout-seconds 180
```

It uses trusted loopback TLS, requires HTTP 200 on / and /api/config and HTTP 401 on unauthenticated /admin/. Wait for first ACME issuance if necessary. Check recovered known vault items/attachments and correct admin access. A local healthy container is not proof of trusted TLS or external origin denial. For replacement cutover, wait for trusted local HTTPS, independently verify the proposed public destination, then explicitly approve DNS publication; never move an active hostname accidentally:

```bash
sudo vwctl dns status
sudo vwctl dns update --dry-run
```

Only after the authorized review, use `sudo vwctl dns update` to move the existing proxied A record if required. Confirm public HTTPS and external non-Cloudflare origin denial. Re-establish appropriate offsite protection using [backup](05-BACKUP.md), create a verified backup and review Doctor before deliberately enabling automation with `sudo vwctl guide automation`. Review actual scheduled jobs.

## 5. Interrupted ordinary restore

An unresolved restore transaction inhibits normal activation and scheduled work. Preserve journal, archives and original data. Keep services stopped and collect `sudo vwctl handover`. When the recorded transaction has been reviewed and you expressly intend reconciliation, use this advanced command:

```bash
sudo vwctl recovery reconcile --confirm RECONCILE
```

Reconciliation operates on the recorded restore namespace and leaves services stopped; it does not authorize start or automation. If the record is uncertain or reconciliation fails, seek maintainer assistance. Never manually promote directories, clear the guard or use failed-update rollback for ordinary restore.

## Completion checklist

- [ ] Correct recovery point and independently held key verified.
- [ ] Known recovered vault contents and app functions checked.
- [ ] Trusted HTTPS, security, DNS, provider access and intended scheduled policy verified.
- [ ] New recovery point and actual scheduled backup confirmed; originals retained.

If unable to complete any check, stop at the safest boundary and use [troubleshooting](07-TROUBLESHOOTING.md). Do not claim full recovery based only on an archive check.
