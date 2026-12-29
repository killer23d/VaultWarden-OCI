# 07 — Troubleshooting by symptom

Use this when the dashboard, a user or a scheduled job reports trouble. Start with observations; do not guess at repairs.

## First safe checks

Connect to the Ubuntu server through your approved SSH path. If you cannot
connect, see the first symptom below. If installation is incomplete, see
[installation](02-INSTALLATION.md) and the setup issues below. On an installed
appliance, run:

```bash
sudo vwctl diagnose --mode quick
```

Review the Overall result, any WARN, FAIL or UNKNOWN checks, and their suggested
next steps. If you know which area is affected, choose it under
**Diagnose a problem** in the dashboard, or run a focused check. For example,
for a website problem:

```bash
sudo vwctl diagnose --subsystem website
```

For a backup problem:

```bash
sudo vwctl diagnose --subsystem backup
```

These commands default to Quick. If a website or backup problem needs external
checks from the server, use one of these Complete commands:

```bash
sudo vwctl diagnose --mode complete --subsystem website
```

```bash
sudo vwctl diagnose --mode complete --subsystem backup
```

The website check reads Cloudflare DNS and tests HTTPS; the backup check
tests access to the saved offsite destination if configured. Other areas have
no additional external checks. A timeout remains UNKNOWN, not PASS. A focused
report does not establish the health of unrelated areas.
The standalone launcher uses the same dashboard-style menu. b returns to the
shell, and e or q exits without starting a check.

For help with the next step:

```bash
sudo vwctl guide troubleshoot
```

Select a displayed issue to review its evidence, impact and prerequisites.
Continue to a suggested guide only when appropriate; that guide owns any
further consent and verification. If no issue is listed, the original symptom
may still require separate investigation. Do not bypass a reported safety guard.

See [operations](03-OPERATIONS.md#operator-diagnostics) for result meanings.

| Symptom | First action | Next step and stop point |
| --- | --- | --- |
| Cannot connect to the server | Check Cloud Shell private network selection, region and expected private address | Verify key fingerprint and approved source rules using Console fallback; never open public SSH or accept a changed key. See [OCI setup](01-OCI-SETUP.md). |
| SSH connects but does not show the expected hybrid KEX | Record client/server OpenSSH versions and the exact `kex: algorithm:` line from the approved `-vvv` connection | Keep Ubuntu OpenSSH defaults. Do not install a custom build or force `KexAlgorithms` on a live server; first preserve a working administration session and verify the client capability. |
| Website unavailable | Website and connectivity diagnostics | If unhealthy, follow reported runtime/security issue; check logs. If locally healthy, check trusted TLS, Cloudflare A/Route and external origin policy. Do not publish DNS before healthy trusted local HTTPS or bypass Cloudflare. |
| Cannot sign in | Test website and supported client, then verify credentials locally | Vaultwarden account master password is separate from admin credentials; do not alter the database or force account recovery. Check [release notes](../../RELEASE-NOTES.md) for client compatibility. |
| Admin page inaccessible | Check site health and both admin login stages | Caddy Basic Auth username admin plus its password, then original Vaultwarden admin token. See [configuration](../reference/CONFIGURATION.md#which-password-opens-admin). Do not remove outer authentication. |
| Dashboard WARN/FAIL | Quick diagnostics; review the relevant Doctor check and handover limits | Investigate unexpected failures; optional unconfigured services can WARN. Never relabel or bypass FAIL. |
| Backup failed or stale | Backup and recovery diagnostics; check dedicated storage and timer result | Follow [backup](05-BACKUP.md); remote failure can leave a local point. Preserve existing files; inspect provider authentication and space, not prune first. |
| Notification failed | Email and notifications diagnostics; review the saved policy | SMTP transport and optional HTTPS operational delivery are separate; confirm mailbox receipt. Do not paste token into a log. |
| Update failed | Update and release status diagnostics; preserve guard and reported candidate | Use [update recovery](04-UPDATES.md); never change selector or delete lock/guard. |
| Server did not recover after reboot | Use reboot guide; check new boot identity, storage, runtime, Worker and scheduled work | Review security and automation guides if needed; missing current-boot jobs may mean wait. Do not start against missing data disk. |
| Archive cannot be verified | Check selected source, matching offline identity and preserved archive | Keep original copies, verify compatible release and independent retrieval. Never restore an unverified archive or rewrite manifest/ciphertext. |

## Obtain focused read-only details

```bash
sudo vwctl logs --tail 100
sudo vwctl dns status
sudo vwctl timers
sudo vwctl recovery protection
```

Use `sudo vwctl guide security`, `sudo vwctl guide notifications`, or `sudo vwctl guide reboot` only after reviewing their stated scope and consent prompts. Not every guided operation is read-only.

At the stopped first-start checkpoint, CrowdSec can create one required log directory before the other runtime paths exist. A partial runtime.paths FAIL is a real prestart condition; do not suppress it or manually create missing directories. Complete the supported first-start guide with verified storage, custody, current Worker and origin policy. If runtime.paths still fails after supported start, stop before DNS publication.

### Dedicated storage unavailable

A hardened scheduled service may see an additional writable mount at
`/var/lib/vaultwarden-oci/state`. The appliance checks the host mount and
kernel mount relationships before allowing that exact namespace-local view.
Do not create bind mounts, edit service hardening or disable storage checks
to clear an error. A genuine wrong, read-only or unavailable volume still
blocks operations.

On the Ubuntu server, check the expected attachment and mounted source:

```bash
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID
findmnt --mountpoint /var/lib/vaultwarden-oci
sudo vwctl diagnose --subsystem storage
```

If iSCSI is in use, additionally check Ubuntu's session and service:

```bash
sudo systemctl is-enabled open-iscsi.service
sudo systemctl is-active open-iscsi.service
sudo iscsiadm -m session
```

Do not display persistent node records or credentials in a support report.
A current logged-in session is not proof of successful future reboot recovery.
When the expected device is missing, Ubuntu can remain accessible for
administration while Docker and Vaultwarden startup are blocked. If the
filesystem appeared late, first verify its identity against the host's
`/etc/vaultwarden-oci/storage-identity.json` and authorized attachment.
Once the correct volume is connected, retry its existing UUID mount:

```bash
sudo systemctl start 'var-lib-vaultwarden\x2doci.mount'
sudo vwctl diagnose --subsystem storage
```

Only after the dedicated storage check passes, start Docker if required and
follow the existing first-start or reboot guide. Do not restart or log out
iSCSI while a mounted volume is in use. If the UUID or volume marker is wrong
or missing, stop and follow the [recovery runbook](06-DISASTER-RECOVERY.md).
Do not format to clear an error, copy markers, edit the identity, or use the
root filesystem as temporary application storage.

### Configuration and custody

If config or secrets validation fails, use the validated editors; preserve the original encrypted file and matching custody. If setup stops during recovery handoff, secure the retained private identity before reboot and [resume the interrupted setup](02-INSTALLATION.md#resume-an-interrupted-setup).

If another mutation owns the lock, wait for it to finish, review state and retry only if no partial operation remains. Do not kill the owner or delete the lock. If an ordinary restore is interrupted, see [restore reconciliation](06-DISASTER-RECOVERY.md#5-interrupted-ordinary-restore).

## Ask for help

Save a protected text report first:

```bash
sudo vwctl diagnose --mode quick --output /root/vw-diagnostics.txt
```

The report is saved to the path shown by the command with root-only
permissions. The file must not already exist. Choose a new filename for
another report; the parent directory must exist and must not be a symbolic
link. A successful export message confirms file creation, not health; the
report can contain FAIL or UNKNOWN checks. Use Complete instead of Quick
only if external checks are needed.

Review the saved report on the server:

```bash
sudo cat /root/vw-diagnostics.txt
```

Use the new path instead if you chose a different filename.

If more evidence is requested, create a support bundle (a separate archive
of local status and other troubleshooting information, which may include logs):

```bash
sudo vwctl diagnose --support-bundle
```

Record the archive path printed by the command. By default it is stored in
the protected runtime directory `/run/vaultwarden-oci/support/` and may be
lost on reboot. Keep a protected copy if needed for later investigation.
Creating the archive successfully does not establish system health.

Review the report or archive before sharing. Sanitized output is not a
guarantee that every sensitive detail has been removed. Never share secrets,
private identities, passphrases, provider credentials or sensitive logs.
Record the symptom, exact result, selected version and whether an operation
was interrupted. A report is not proof of recoverability.

**Completion:** recheck the original symptom and actual status after supported correction; if the cause remains unknown or involves a guard, minimize further changes and escalate. Return to [operations](03-OPERATIONS.md).
