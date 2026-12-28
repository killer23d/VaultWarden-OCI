# Administrator commands

Use these on the installed Ubuntu server with sudo. The installed `vwctl --help` and subcommand help are the authoritative grammar. Guided operations require an interactive terminal and may request explicit consent. Do not use internal service-only options. Consult the relevant runbook before making a change.

## Review and diagnose

| Command | Purpose |
| --- | --- |
| `sudo vwctl menu` | Interactive dashboard |
| `sudo vwctl guide` | Select guided workflow |
| `sudo vwctl status` | Runtime and locally recorded status; optional --json |
| `sudo vwctl doctor` | Checks with PASS/WARN/FAIL/SKIP; optional --json |
| `sudo vwctl diagnose` | Select one diagnostic check; defaults to Quick without an interactive terminal |
| `sudo vwctl diagnose --mode quick` | Fast, read-only local diagnostics; no external probes |
| `sudo vwctl diagnose --mode complete` | Quick checks plus configured DNS, HTTPS and offsite checks from the server |
| `sudo vwctl diagnose --subsystem backup` | Quick check of one area (backup in this example) |
| `sudo vwctl diagnose --mode quick --output /root/vw-diagnostics.txt` | Protected, sanitized plain-text export without overwriting a file |
| `sudo vwctl diagnose --support-bundle` | Create a separate sanitized local support archive |
| `sudo vwctl readiness` | Local foundation and evidence limits; optional --json |
| `sudo vwctl handover` | Sanitized local handover |
| `sudo vwctl timers` | Actual schedule/triggered-service state; optional --json |
| `sudo vwctl versions` | Manifest versions |
| `sudo vwctl config locations` | Configured locations only |
| `sudo vwctl logs --tail 100` | Recent logs; optional vaultwarden or caddy service |
| `sudo vwctl support-bundle` | Same support archive; optional --output PATH |
| `sudo vwctl dns status` | Inspect real public IPv4 and saved A record |
| `sudo vwctl dns update --dry-run` | Inspect planned DNS change without writing record |
| `sudo vwctl recovery protection` | Backup policy and local evidence |
| `sudo vwctl recovery list` | List recovery points; optional --remote |
| `sudo vwctl recovery offsite status` | Check offsite configuration and readiness |
| `sudo vwctl automation status` | Target, timer and service state |
| `sudo vwctl crowdsec status` | Security/Worker status |
| `sudo vwctl crowdsec decisions` | Active decisions |
| `sudo vwctl update check` | Check stable release availability (not apply) |

## Diagnostics options and results

Use `--mode quick` for local checks or `--mode complete` to add supported
external checks. Use `--subsystem` with one of: `website`, `application`,
`storage`, `backup`, `email`, `automation` or `update`. Without a mode,
an explicit subsystem, output path or JSON request defaults to Quick.
Complete adds external checks only for website and backup; without a
subsystem, it runs all applicable checks.

The installed launcher accepts the same diagnostic options:

```bash
sudo /opt/vaultwarden-oci/current/diagnostics.sh --mode quick
```

The interactive launcher presents the same dashboard-style header and
navigation as the operations console, scoped to Quick, Complete, Subsystem
diagnostics and Sanitized support reporting. Use b to return without a check,
or e/q to exit.

For machine-readable output without interactive input:

```bash
sudo vwctl diagnose --mode quick --json
```

| Diagnostic report exit code | Meaning |
| --- | --- |
| 0 | Overall PASS or WARN |
| 1 | Overall FAIL |
| 2 | Overall UNKNOWN |

FAIL takes precedence over UNKNOWN, then WARN. Invalid input can also
return 2; cancelling the menu returns 0 and an export failure returns 1.
Always read the result, not just the exit code. Exit 0 is not proof of
readiness.

Use `--output PATH` for a protected text report (mode 0600, readable and
writable by its owner only). It refuses existing paths. Request JSON output
and text export together with `--json --output PATH`; both use the same
collection timestamp for that report.

Run `--support-bundle` by itself to create the separate support archive.
It does not collect the selected diagnostic mode or subsystem. It cannot
be combined with `--json` or `--output`. Its exit code describes archive
creation, not diagnostic health. To choose a path for the archive, use the
existing support-bundle command:

```bash
sudo vwctl support-bundle --output /root/vw-support.tar.gz
```

See [operations](../runbooks/03-OPERATIONS.md#operator-diagnostics) for
result meanings and [troubleshooting](../runbooks/07-TROUBLESHOOTING.md#ask-for-help)
for safe sharing.

## Guided operations

| Command | Runbook |
| --- | --- |
| `sudo vwctl guide setup` | [Installation](../runbooks/02-INSTALLATION.md) |
| `sudo vwctl guide security` | [Security](SECURITY.md) |
| `sudo vwctl guide automation` | [Installation](../runbooks/02-INSTALLATION.md) / [Recovery](../runbooks/06-DISASTER-RECOVERY.md) |
| `sudo vwctl guide notifications` | [Configuration](CONFIGURATION.md#optional-automatic-failure-alerts) |
| `sudo vwctl guide backup` | [Backup](../runbooks/05-BACKUP.md) |
| `sudo vwctl guide verify` | [Backup](../runbooks/05-BACKUP.md) |
| `sudo vwctl guide offsite` | [Backup](../runbooks/05-BACKUP.md) |
| `sudo vwctl guide retention` | [Backup](../runbooks/05-BACKUP.md) |
| `sudo vwctl guide recovery-kit` | [Backup](../runbooks/05-BACKUP.md) |
| `sudo vwctl guide restore` | [Disaster recovery](../runbooks/06-DISASTER-RECOVERY.md) (destructive after RESTORE) |
| `sudo vwctl guide host-maintenance` | [Updates](../runbooks/04-UPDATES.md) |
| `sudo vwctl guide reboot` | [Updates](../runbooks/04-UPDATES.md) (review, not reboot) |
| `sudo vwctl guide update` | [Updates](../runbooks/04-UPDATES.md) |
| `sudo vwctl guide update-recovery` | [Updates](../runbooks/04-UPDATES.md) |
| `sudo vwctl guide troubleshoot` | [Troubleshooting](../runbooks/07-TROUBLESHOOTING.md) |

## Configuration, lifecycle and advanced actions

- `sudo vwctl config edit`, `sudo vwctl secrets edit`: validated editors; see [configuration](CONFIGURATION.md). `sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml`, `sudo vwctl secrets validate`: validation only.
- `sudo vwctl start`, `sudo vwctl stop`, `sudo vwctl restart`: change runtime state; stop/restart interrupt service.
- `sudo vwctl notification test --smtp`: sends a real SMTP test; without --smtp uses the optional operational notification route.
- `sudo vwctl backup`: creates verified local recovery and applies saved publication/retention policy. `--remote` temporarily overrides publication. The guided manual command `sudo vwctl recovery backup` reviews policy before BACKUP.
- `sudo vwctl recovery offsite configure`: interactive save; `--remote REMOTE:folder` supports explicit configuration. `sudo vwctl recovery offsite disable`: stops publication without deleting objects; headless use requires --confirm.
- `sudo vwctl recovery verify`: interactive verification; --file or --from-remote selects a specific source, --identity specifies the matching identity file. `sudo vwctl recovery-kit export`: interactive kit export; --offline-identity specifies an existing identity, --no-email suppresses email offer.
- `sudo vwctl restore`: guided destructive restore; --file or --from-remote selects one source, --identity identifies the matching key, --start expressly requests start. Headless explicit restore requires --confirm RESTORE. See recovery runbook; no automatic schedule enable.
- `sudo vwctl recovery reconcile --confirm RECONCILE`: advanced reconciliation of interrupted ordinary restore only; leaves stopped.
- `sudo vwctl automation enable --yes` and `sudo vwctl automation suspend --yes`: explicit advanced alternatives after reviewing impact; enable permits recurring DNS writes.
- `sudo vwctl edge refresh`, `sudo vwctl dns update`, `sudo vwctl crowdsec setup`, `sudo vwctl crowdsec remediation-start`, `sudo vwctl crowdsec confirm-fail-open`, `sudo vwctl crowdsec remediation-stop`: security and traffic mutations; prefer security guide and [security reference](SECURITY.md). Experimental `sudo vwctl crowdsec ensure-fail-open` uses an undocumented provider field, not a routine requirement.
- `sudo vwctl host-upgrade check` and `sudo vwctl host-upgrade apply`: refresh/simulate or apply Ubuntu packages with separate safeguards; use the interactive guide.
- `sudo vwctl update apply`: advanced candidate application; no supported predecessor for first stable release. `sudo vwctl update recover`: guarded update recovery; do not guess explicit rollback bindings.
- `sudo vwctl recovery prune`: destructive only with --confirm; requires --remote and --keep-last. Prefer retention review; a plan alone does not authorize deletion.

## Advanced installer options

The recommended source-checkout command is `sudo ./setup.sh install`. Interactive setup prompts for missing site values. Explicit options include --domain, --url, --email, --data-device, --offline-recipient, --confirm-format (blank disk) or --accept-existing-filesystem (approved ext4/xfs), --auto and --dry-run. Headless --auto needs the existing canonical public recipient ([how to create one](../runbooks/02-INSTALLATION.md#create-an-offline-recovery-identity)), --data-device, a storage consent flag and mandatory site inputs. Terminal --auto still requires recovery custody interaction if no recipient is supplied. --use-latest is a separate developer override, not recommended for stable deployment. Never assume dry run validates possession of the offline private key.

## Other explicit interfaces for an experienced administrator

These routes remain supported but are not required for routine tasks. Use
the command's own help for the exact argument grammar. Do not copy a partial
call or guess its operands.

| Command route | Relevant options and effect |
| --- | --- |
| `sudo vwctl recovery configure` | Interactive local-only or offsite policy review |
| `sudo vwctl recovery retention` | Interactive preview and retention review |
| `sudo vwctl support-bundle` | Optional --output PATH; protected diagnostic output |
| `sudo vwctl crowdsec unban` | Requires one IP; removes decisions for the specified address |
| `sudo vwctl crowdsec boot-enable` | Requires explicit --yes; optional future Worker boot reconciliation, no current invocation start |
| `sudo vwctl crowdsec boot-disable` | Requires explicit --yes; disables future boot reconciliation only |
| `sudo vwctl crowdsec remediation-start` | Optional --auto-fail-open is experimental, not routine |
| `sudo vwctl update guide` | Guided review of exact supported candidate |
| `sudo vwctl update rollback` | Requires --recovery-artifact PATH, --recovery-sha256 DIGEST, --previous-release PREDECESSOR, --candidate-release CANDIDATE, --identity PATH; optional --yes and --json. Use update recovery guide to obtain exact recorded bindings, never guess. |
| `sudo vwctl update apply` | Optional --yes, --json, --rollback-identity PATH; explicit rollback custody and candidate safeguards still apply |
| `sudo vwctl host-upgrade check` | Optional --json |
| `sudo vwctl host-upgrade apply` | Optional --yes, --json; actual package change |
| `sudo vwctl --version` | Selected project version |

The installer accepts --data-mount only for the canonical production mount
`/var/lib/vaultwarden-oci`; this is not an alternate storage path.
