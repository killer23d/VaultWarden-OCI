# 03 — Routine operations

Use this after installation is complete. Allow about five minutes to read; maintenance and backup times depend on the server.

## Connect and review the dashboard

Connect to the Ubuntu server using your approved SSH path (on OCI use [private Cloud Shell](01-OCI-SETUP.md#3-establish-private-ssh)). Then run:

```bash
sudo vwctl menu
```

Review exceptions first, then choose the task you need. The dashboard offers
Setup and readiness, Backup and disaster recovery, Security and connectivity,
Automation and alerts, Updates and maintenance, Configuration, Diagnose a problem
and Advanced operations. It uses the same underlying commands as the terminal.
Use b to return from a submenu and q to exit; Ctrl-C closes the console.

For individual status, Doctor, timer and handover details:

```bash
sudo vwctl status
sudo vwctl doctor
sudo vwctl timers
sudo vwctl handover
```

Check running/healthy application services, Doctor FAIL or WARN, backup freshness, notification status, and scheduled work. A WARN can be an intentionally disabled optional feature; investigate unexpected warnings. A PASS is local evidence, not proof of offsite access, key custody or security from outside the host.
A newly enabled timer may be waiting for its first execution. A failed
service is different: check the reported job and troubleshoot rather than
assuming its next run will fix the problem.

## Operator diagnostics

Start with Quick diagnostics when the dashboard shows a warning or a user
reports a problem. It checks local information without contacting external
services. It does not make repairs.

1. Open the dashboard with `sudo vwctl menu`.
2. Choose **7/d — Diagnose a problem**, then **1 — Quick diagnostics**.
3. Review the mode, scope, collection time, Overall result and the next steps
   for any warnings, failures or unknown checks.
4. Press Enter to return to the diagnostics submenu. Use b to return to the
   main dashboard.

You can also run the installed diagnostics command directly:

```bash
sudo vwctl diagnose
```

In an interactive terminal, the standalone menu uses the dashboard's
headings, status colors, spacing and action wording. Select Quick, Complete,
Subsystem diagnostics, or Sanitized support reporting. Use b to return to
the shell without running a check; e or q exits. The command displays a
selected result and then returns to the shell. Run it again for another
selection. Without an interactive terminal, this command runs Quick
diagnostics without asking for input.

### Choose the right check

| If you need to… | Choose |
| --- | --- |
| Review overall health without external requests | Quick diagnostics |
| Investigate one area | The affected area, such as Website and connectivity or Backup and recovery |
| Check configured DNS, HTTPS or offsite access from the server | Complete diagnostics |

The seven individual areas in the menu use Quick diagnostics. A focused
check still reads shared local status and safety information. A PASS for
one area does not establish the health of the whole system.
Quick and Complete include the authoritative OS-support, reviewed Age/SOPS
tool and hybrid-custody, storage attachment, mount and recovery-receipt
observations that are safe to read locally. They never require the offline
private identity. A receipt is not an archive-decryption or populated-restore
proof.

For a direct Quick check:

```bash
sudo vwctl diagnose --mode quick
```

For Complete diagnostics, which can take longer while waiting for providers:

```bash
sudo vwctl diagnose --mode complete
```

Complete adds checks of configured Cloudflare DNS, HTTPS from this server
and configured offsite access. A provider timeout does not stop independent
local checks. These checks do not prove public access from another network,
mailbox receipt, independent recovery-key custody or offline decryption.
They do not replace the separate verification steps in the relevant runbooks.

### Understand the result

| Result | What to do |
| --- | --- |
| `PASS` | The applicable check succeeded. Continue reviewing other results. |
| `WARN` | Review the reason; an optional feature or stale check may need attention. |
| `FAIL` | Investigate the reported requirement before proceeding. |
| `SKIP` | The check does not apply, for example an offsite check when offsite backup is disabled. |
| `UNKNOWN` | Information is missing, invalid or unavailable. Do not assume the service is healthy. |

Review all results, including skipped checks and the evidence limitations.
An Overall PASS does not prove that every possible check ran or that the
appliance is ready for changes.

Diagnostics does not start or stop services, create backups, restore data,
apply updates, send test email, change DNS or change timers. Saving a report
or creating a support bundle writes a protected local file. Follow a suggested
guide separately and review its prerequisites and consent prompts before
making changes.

For focused checks and saving a report, see
[troubleshooting](07-TROUBLESHOOTING.md). For all area names, scripting
options, exit codes and the installed launcher, see
[commands](../reference/COMMANDS.md#diagnostics-options-and-results).

## Weekly checklist

- [ ] Open the dashboard; use Quick diagnostics for unexpected warnings or failures.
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

For a deliberately approved boot policy **without** enabling scheduled jobs, after a healthy first start use:

```bash
sudo systemctl enable --now vaultwarden-oci.service
```

This enables the appliance lifecycle at boot, not scheduled jobs or the optional
Worker. If both the lifecycle service and automation target are disabled, the
web application does not start automatically after reboot. Vaultwarden can
retry a container error, but Docker will not independently start either web
container after a daemon or host restart.

After deliberate Docker maintenance, if the application should be running,
check status and confirm the dedicated data disk is ready. In a maintenance
window, with Docker available and no unresolved recovery guard, use:

```bash
sudo systemctl restart vaultwarden-oci.service
sudo vwctl status
sudo vwctl doctor
```

Restarting the lifecycle explicitly runs the guarded startup, even if systemd
previously reported the service as active (exited). It does not enable
schedules or change the optional Worker policy. If storage or recovery checks
fail, stop and follow the relevant recovery guide; do not bypass them.

Stopping affects users. Stopping the application is not the same as suspending scheduled jobs; use the automation guide when you need to isolate work. Before starting after a recovery guard, follow [disaster recovery](06-DISASTER-RECOVERY.md) instead. Verify status and Doctor after any change.

## If something needs attention

Choose the symptom in [troubleshooting](07-TROUBLESHOOTING.md). Do not manually update containers, alter protected runtime files, remove mutation locks, or flush firewall rules. The project maintainer manages component versions, security assessment and qualification.

For occasional tasks: [updates](04-UPDATES.md) · [backup](05-BACKUP.md) · [configuration](../reference/CONFIGURATION.md) · [commands](../reference/COMMANDS.md).
