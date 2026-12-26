# 03 — Routine operations

Use this after installation is complete. Allow about five minutes to read; maintenance and backup times depend on the server.

## Connect and review the dashboard

Connect to the Ubuntu server using your approved SSH path (on OCI use [private Cloud Shell](01-OCI-SETUP.md#3-establish-private-ssh)). Then run:

```bash
sudo vwctl menu
```

Review exceptions first, then choose the task you need. The dashboard offers Setup and readiness, Backup and disaster recovery, Security and connectivity, Automation and alerts, Updates and maintenance, Configuration, Diagnose a problem and Advanced operations. It uses the same underlying commands as the terminal. Exit with q; Ctrl-C closes the console.

For a quick read-only review:

```bash
sudo vwctl status
sudo vwctl doctor
sudo vwctl timers
sudo vwctl handover
```

Check running/healthy application services, Doctor FAIL or WARN, backup freshness, notification status, and scheduled work. A WARN can be an intentionally disabled optional feature; investigate unexpected warnings. A PASS is local evidence, not proof of offsite access, key custody or security from outside the host.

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
