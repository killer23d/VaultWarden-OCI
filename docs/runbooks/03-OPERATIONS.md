# 03 — Routine operations

Use this after installation is complete. Allow about five minutes to read; maintenance and backup times depend on the server.

## Connect and review the dashboard

Connect to the Ubuntu server using your approved SSH path (on OCI use [private Cloud Shell](01-OCI-SETUP.md#3-establish-private-ssh)). Then run:

```bash
sudo vwctl menu
```

Review exceptions first, then choose the task you need. The dashboard offers
Setup and readiness, Backup and disaster recovery, Security and connectivity,
Automation and alerts, Updates and maintenance, Configuration, Diagnostics and
Advanced operations. It uses the same underlying commands as the terminal. Exit
with q; Ctrl-C closes the console.

For a quick read-only review:

```bash
sudo vwctl status
sudo vwctl doctor
sudo vwctl timers
sudo vwctl handover
```

Check running/healthy application services, Doctor FAIL or WARN, backup freshness, notification status, and scheduled work. A WARN can be an intentionally disabled optional feature; investigate unexpected warnings. A PASS is local evidence, not proof of offsite access, key custody or security from outside the host.

## Operator diagnostics

For the junior-administrator workflow, start here:

```bash
sudo vwctl diagnose
```

On a terminal this opens an interactive menu. On scripts, automation or a
noninteractive terminal it performs Quick diagnostics without waiting for
input. You can choose the mode explicitly:

```bash
sudo vwctl diagnose --mode quick
sudo vwctl diagnose --mode complete
```

Quick diagnostics is fast and local-only. It reuses installed release, Doctor,
container, storage, backup receipt, notification, timer, recovery-guard and
update evidence. It does not contact DNS, the website, provider APIs or an
offsite backend.

Complete diagnostics performs the Quick checks first, then bounded supported
observations of the configured Cloudflare DNS state, HTTPS from this appliance,
and a configured offsite destination. Provider timeouts do not stop independent
local checks. These observations describe the appliance's view; they do not
independently prove public ingress, mailbox receipt, off-host custody or
offline decryption.

To inspect one subsystem without running unrelated external observations:

```bash
sudo vwctl diagnose --mode quick --subsystem website
sudo vwctl diagnose --mode quick --subsystem backup
```

Subsystems are `website`, `application`, `storage`, `backup`, `email`,
`automation` and `update`. Selection prevents unrelated additional local
collectors and external probes. The authoritative shared local status snapshot
is still collected because storage, release, recovery and update-guard evidence
is required to keep the selected observation safe and truthful.

For automation, JSON and explicit exit behavior:

```bash
sudo vwctl diagnose --mode complete --json
```

Exit 0 means no FAIL was established (PASS or WARN). Exit 1 means at least one
FAIL. Exit 2 means unavailable or invalid evidence needs review. UNKNOWN is
never converted to PASS.

| Result | Meaning |
| --- | --- |
| `PASS` | The applicable observation succeeded. |
| `WARN` | Attention is recommended; no mandatory failure was established. |
| `FAIL` | An applicable operational requirement failed. |
| `SKIP` | The observation is not applicable, such as intentionally local-only offsite policy. |
| `UNKNOWN` | Evidence was missing, unavailable, malformed or timed out. |

The result explains what was observed, why it matters and a next step. Follow a
named existing guide separately; entering a guide does not authorize its
mutating operation. Diagnostics never starts, stops, restores, updates, sends
email, changes DNS or changes timers.

To create one protected sanitized text report:

```bash
sudo vwctl diagnose --mode quick --output /root/vw-diagnostics.txt
```

The path must not already exist and the parent must already be a real directory.
Terminal, JSON and exported text reports use the same timezone-aware collection
timestamp. Review the report before sharing. For the existing broader evidence
archive, use:

```bash
sudo vwctl diagnose --support-bundle
```

Never attach decrypted secrets, private identities, recovery credentials or
unsanitized provider configuration. The installed
`/opt/vaultwarden-oci/current/diagnostics.sh` launcher accepts the same options.

## Weekly checklist

- [ ] Open dashboard; address unexpected failures and warnings.
- [ ] Check the latest local and configured offsite backup and scheduled runs. See [backup](05-BACKUP.md).
- [ ] Review package updates and reboot requirement; follow [updates](04-UPDATES.md).
- [ ] Review available appliance updates; only apply a supported release.
- [ ] Confirm you can still recover using independently held keys and provider access; periodically verify an archive and practice a disposable restore.

Jobs normally run unattended only after deliberate automation activation. The target can activate a timer even when its individual enablement reads disabled; inspect actual timer and service state.

| Scheduled job | Timing |
| --- | --- |
| Health and separate DNS sync | Five minutes after boot and every five minutes after activation |
| Local/optional offsite backup | Daily 03:15 server-local time, up to 15 minutes random delay |
| Edge/maintenance checks | Daily 04:10 server-local time, up to 30 minutes random delay |
| Release availability check | 20 minutes after boot, then every 24 hours after activation, up to two hours random delay |

Backup and maintenance are persistent calendar timers; health and update checks are monotonic timers, not persistent calendar jobs. Actual timer accuracy and elapsed time can vary.  Scheduled application checks do not apply updates. Ubuntu package installation and reboot are administrator decisions.

## When you need to start, stop or restart

Use a maintenance window and the supported lifecycle commands. Choose just the action needed, not all three:

```bash
sudo vwctl start
```

```bash
sudo vwctl stop
```

```bash
sudo vwctl restart
```

Stopping affects users. Stopping the application is not the same as suspending scheduled jobs; use the automation guide when you need to isolate work. Before starting after a recovery guard, follow [disaster recovery](06-DISASTER-RECOVERY.md) instead. Verify status and Doctor after any change.

## If something needs attention

Choose the symptom in [troubleshooting](07-TROUBLESHOOTING.md). Do not manually update containers, alter protected runtime files, remove mutation locks, or flush firewall rules. The project maintainer manages component versions, security assessment and qualification.

For occasional tasks: [updates](04-UPDATES.md) · [backup](05-BACKUP.md) · [configuration](../reference/CONFIGURATION.md) · [commands](../reference/COMMANDS.md).
