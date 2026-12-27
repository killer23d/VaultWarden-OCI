# 07 — Troubleshooting by symptom

Use this when the dashboard, a user or a scheduled job reports trouble. Start with observations; do not guess at repairs.

## First safe checks

On the Ubuntu server, run:

```bash
sudo vwctl diagnose --mode quick
```

Read the failed or unknown check, its reason and suggested next step.
If you know which area is affected, choose it in the diagnostics menu or
run a focused check. For example, for a website problem:

```bash
sudo vwctl diagnose --mode quick --subsystem website
```

For a backup problem:

```bash
sudo vwctl diagnose --mode quick --subsystem backup
```

Choose Complete for a focused website or backup check only when you need
external observations from the server. For example:

```bash
sudo vwctl diagnose --mode complete --subsystem website
```

A focused check still reads shared local safety and status evidence.
It avoids unrelated additional collectors and external probes.
A timeout or unavailable response remains UNKNOWN; do not treat it as PASS.

Use the guided troubleshooting workflow for the next step:

```bash
sudo vwctl guide troubleshoot
```

See [operations](03-OPERATIONS.md#operator-diagnostics) for result meanings.

| Symptom | First action | Next step and stop point |
| --- | --- | --- |
| Cannot connect to the server | Check Cloud Shell private network selection, region and expected private address | Verify key fingerprint and approved source rules using Console fallback; never open public SSH or accept a changed key. See [OCI setup](01-OCI-SETUP.md). |
| Website unavailable | Status, Doctor, DNS status | If unhealthy, follow reported runtime/security issue; check logs. If locally healthy, check trusted TLS, Cloudflare A/Route and external origin policy. Do not publish DNS before healthy trusted local HTTPS or bypass Cloudflare. |
| Cannot sign in | Test website and supported client, then verify credentials locally | Vaultwarden account master password is separate from admin credentials; do not alter the database or force account recovery. Check [release notes](../../RELEASE-NOTES.md) for client compatibility. |
| Admin page inaccessible | Check site health and both admin login stages | Caddy Basic Auth username admin plus its password, then original Vaultwarden admin token. See [configuration](../reference/CONFIGURATION.md#which-password-opens-admin). Do not remove outer authentication. |
| Dashboard WARN/FAIL | Read the exact Doctor check and handover limits | Investigate unexpected failures; optional unconfigured services can WARN. Never relabel or bypass FAIL. |
| Backup failed or stale | Check protection/status, dedicated volume and actual timer result | Follow [backup](05-BACKUP.md); remote failure can leave a local point. Preserve existing files; inspect provider authentication and space, not prune first. |
| Notification failed | Review the saved notification policy and use the notifications guide | SMTP transport and optional HTTPS operational delivery are separate; confirm mailbox receipt. Do not paste token into a log. |
| Update failed | Preserve guard and reported candidate | Use [update recovery](04-UPDATES.md); never change selector or delete lock/guard. |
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

If setup cannot identify storage, compare `lsblk` and `findmnt` against the actual dedicated volume. Never format to clear an error. If config or secrets validation fails, use the validated editors; preserve the original encrypted file and matching custody. If setup stops during recovery handoff, secure the retained private identity before reboot and resume with it.

If another mutation owns the lock, wait for it to finish, review state and retry only if no partial operation remains. Do not kill the owner or delete the lock. If an ordinary restore is interrupted, see [restore reconciliation](06-DISASTER-RECOVERY.md#5-interrupted-ordinary-restore).

## Ask for help

Save a protected text report first:

```bash
sudo vwctl diagnose --mode quick --output /root/vw-diagnostics.txt
```

The file must not already exist. Choose a new filename for another report.
The parent directory must exist and must not be a symbolic link.
Use Complete instead of Quick only if external observations are needed.

If more evidence is requested, create a support bundle:

```bash
sudo vwctl diagnose --support-bundle
```

Review the report or archive before sharing. Sanitized output is not a
guarantee that every sensitive detail has been removed. Never share secrets,
private identities, passphrases, provider credentials or sensitive logs.
Record the symptom, exact result, selected version and whether an operation
was interrupted. A report is not proof of recoverability.

**Completion:** recheck the original symptom and actual status after supported correction; if the cause remains unknown or involves a guard, minimize further changes and escalate. Return to [operations](03-OPERATIONS.md).
