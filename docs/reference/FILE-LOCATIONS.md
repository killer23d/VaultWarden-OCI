# Managed file locations


Choose **Configuration → View managed file locations** or use the shortcut
in **Backup and disaster recovery**:

```bash
sudo vwctl config locations
```

The view lists the configured database, attachments, backups, configuration,
key and log paths, selected release, and saved remote destination. It does
not read secret contents or verify backups. Host paths are used at the Ubuntu
shell; container paths refer to files inside Docker containers. Remote
`REMOTE:folder` is an rclone destination, not a host directory. Off-host
recovery custody has no persistent server path.

The following advanced reference includes additional implementation paths.

| Purpose | Location |
| --- | --- |
| Operator config | `/etc/vaultwarden-oci/config.toml` |
| Encrypted secret authority | `/etc/vaultwarden-oci/secrets.sops.yaml` |
| Operational Age private identity | `/etc/vaultwarden-oci/age-key.txt` (root-only) |
| First-run credential marker (never delete) | `/etc/vaultwarden-oci/credentials-established` |
| Expected storage identity | `/etc/vaultwarden-oci/storage-identity.json` |
| Dedicated persistent data mount | `/var/lib/vaultwarden-oci` |
| Historical Vaultwarden Admin config during bounded reconciliation | `/var/lib/vaultwarden-oci/data/config.json` |
| Legacy Admin reconciliation marker | `/var/lib/vaultwarden-oci/state/legacy-admin-config-finalized.json` |
| Vaultwarden CrowdSec security log | `/var/log/vaultwarden-oci/vaultwarden/vaultwarden.log` |
| Caddy CrowdSec access log | `/var/log/vaultwarden-oci/caddy/access.log` |
| Project CrowdSec acquisition | `/etc/crowdsec/acquis.d/vaultwarden-oci.yaml` |
| CrowdSec firewall policy override | `/etc/crowdsec/bouncers/crowdsec-firewall-bouncer.yaml.local` |
| Cloudflare Worker runtime config | `/run/vaultwarden-oci/transient/crowdsec-cloudflare-worker-bouncer.yaml` |
| Cloudflare Worker local policy override | `/run/vaultwarden-oci/transient/crowdsec-cloudflare-worker-bouncer.yaml.local` |
| Cloudflare Worker invocation/policy attestation | `/var/lib/vaultwarden-oci/state/crowdsec-cloudflare-worker-policy.json` |
| Cloudflare Worker Fail Open confirmation | `/var/lib/vaultwarden-oci/state/crowdsec-cloudflare-fail-open.json` |
| Temporary supported update-controller handoff state | `/var/lib/vaultwarden-oci/state/update-controller-handoff.json` |
| Local `.vwrec` recovery points | `/var/lib/vaultwarden-oci/backups` |
| Volatile rendered/decrypted state | `/run/vaultwarden-oci` |
| Immutable installed releases | `/opt/vaultwarden-oci/releases/<version>` |
| Active release selector | `/opt/vaultwarden-oci/current` |
| Stable CLI | `/usr/local/bin/vwctl` |
| Installed diagnostics launcher | `/opt/vaultwarden-oci/current/diagnostics.sh` |
| Default support-bundle directory (volatile, root-only) | `/run/vaultwarden-oci/support` |
| Installed systemd units | `/etc/systemd/system/vaultwarden-oci*` |

The security logs are intentionally on the host logging filesystem, separate from the dedicated vault volume. This lets CrowdSec continue monitoring SSH and host firewall events when application storage is unavailable. Ordinary logs are not included in recovery points. Do not copy vault data, keys or backups to these paths. Existing file rotation limits apply; rotate-by-size checks run when logrotate executes, not continuously.

The offline recovery private identity and recovery-kit ZIP passphrase do **not** belong in persistent server paths. During terminal-driven first-run setup only, a generated offline identity may temporarily exist under root-only volatile `/run/vaultwarden-oci`; successful handoff must remove it.

An unresolved ordinary restore transaction is a recovery-required operational
boundary, not a routine warning. Runtime activation, scheduled work and backup
retention are inhibited. The existing readiness guard check also reflects this
state; it is not an instruction to use the failed-update rollback workflow.
Keep services stopped and use the explicitly consented reconciliation described
in [Recovery](../runbooks/06-DISASTER-RECOVERY.md#5-interrupted-ordinary-restore).
The command never automatically activates runtime or automation.
