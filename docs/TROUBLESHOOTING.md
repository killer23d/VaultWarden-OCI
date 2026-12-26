# Troubleshooting

This guide applies to supported Ubuntu 24.04 LTS Noble and Ubuntu 26.04 LTS Resolute hosts. When collecting host evidence, record the Ubuntu version/codename and architecture; do not assume a failure on one LTS proves the same behavior on the other.

Use this guide when the appliance is installed or being installed but a supported workflow does not reach its expected result. Start with the symptom; use the narrow diagnostics shown here before changing state.

The normal rule is:

**Symptom -> safe diagnostics -> interpretation -> supported correction -> verification**

Do not use broad Docker cleanup, delete appliance state, bypass the dedicated-storage guard, disable the Cloudflare origin filter, hand-edit generated runtime files, or repoint `/opt/vaultwarden-oci/current` to make a check green.

## Find your symptom

| Symptom | Go to |
| --- | --- |
| OCI Cloud Shell cannot clone / private SSH unavailable / public SSH accidentally exposed | [Cloud Shell modes, private-only SSH and recovery](OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md) |
| Setup cannot use the data disk | [Setup cannot find or accept storage](#setup-cannot-find-or-accept-storage) |
| Setup stopped while handing off the recovery identity/kit | [Setup stops during recovery custody](#setup-stops-during-recovery-custody) |
| Setup stops at SOPS with `[Errno 18]` | [SOPS install fails with cross-device link](#sops-install-fails-with-cross-device-link) |
| Config or SOPS validation fails | [Config validation fails](#config-validation-fails) / [Secrets validation fails](#secrets-validation-fails) |
| Stack or container will not start | [Stack will not start](#stack-will-not-start) / [A container is unhealthy](#a-container-is-unhealthy) |
| Doctor, timer, or systemd failure | [`vwctl doctor` reports FAIL](#vwctl-doctor-reports-fail) / [A systemd unit or timer failed](#a-systemd-unit-or-timer-failed) |
| DNS, origin, or real-client-IP issue | [DNS is wrong](#dns-is-wrong-or-the-dns-update-fails) / [Cloudflare origin policy](#cloudflare-origin-policy-is-stale-or-fails) / [Real client IP](#real-client-ip-is-wrong) |
| `/admin` or Admin SMTP-test problem | [`/admin` access fails](#admin-access-fails) |
| CrowdSec problem | [CrowdSec engine, Hub, or host firewall fails](#crowdsec-engine-hub-or-host-firewall-fails) / [Cloudflare remediation is not armed](#cloudflare-crowdsec-remediation-is-not-armed) |
| Notification or SMTP delivery fails | [Notification or SMTP test fails](#notification-or-smtp-test-fails) |
| Backup, rclone, verify, or restore problem | [Local backup fails](#local-backup-fails) / [Offsite/rclone recovery fails](#offsiterclone-recovery-fails) / [Recovery artifact cannot be verified](#a-recovery-artifact-cannot-be-verified) |
| Update stopped, rolled back, or requires recovery | [Update check/candidate failure](#update-check-or-candidate-preparation-fails) / [Update health gate/recovery required](#update-health-gate-rolled-back-or-recovery-is-required) |
| Reboot leaves Worker unarmed | [Reboot leaves CrowdSec Worker unarmed](#reboot-leaves-crowdsec-worker-unarmed) |

## First response: collect the appliance view

Use `sudo vwctl handover` for a sanitized local summary; it may return nonzero when it reports an exception or incomplete evidence. For investigation, use the existing guide and Doctor rather than interpreting report generation as a repair. Manual update discovery does not refresh scheduled history; a stale previous-release receipt or absence of a published stable candidate is not by itself a discovery failure. If a recovery guard is present, follow the printed installed-owner recovery path and never manually switch the release symlink or delete the guard.

For an interactive starting point, run:

```bash
sudo vwctl guide troubleshoot
```

The guide lists current exceptions in priority order, including simultaneous
problems. Each entry explains the evidence, impact, prerequisites and supported
next action. It uses structured observations and stable diagnostic identifiers;
an unfamiliar check leads to diagnostics rather than a guessed repair.
Opening it and cancelling do not authorize changes or notification delivery.
After you select an issue, it reads the current observations again before
opening the relevant existing guide or diagnostic. A changed release requires
a fresh session. Unverified storage restricts follow-up to diagnosis; a recovery
guard directs you to the recorded recovery workflow. Each existing owner keeps
its own checks and explicit consent.

These commands are safe first checks on an installed host:

```bash
sudo vwctl status
sudo vwctl doctor --json
sudo vwctl timers
systemctl --failed --no-pager
```

For recent application logs:

```bash
sudo vwctl logs --tail 200
```

For lifecycle failures that occur before containers are available:

```bash
systemctl status vaultwarden-oci.service --no-pager
journalctl -u vaultwarden-oci.service --no-pager --lines=200
```

A `doctor` **FAIL** is an unresolved appliance problem. A `WARN` is not automatically ignorable; read the named check. During first-run, `recovery.local` is expected to remain WARN until you create the first verified `.vwrec` with `sudo vwctl backup`. Offsite recovery is separately optional: `recovery.offsite` / `recovery.rclone` can remain warning/unconfigured until an offsite target is deliberately configured.

If you need to hand diagnostics to another administrator, create the bounded sanitized bundle:

```bash
sudo vwctl support-bundle
```

Review the archive before sharing it. The command omits config/secrets and omits journal collection if loaded secrets cannot be safely prepared for fail-closed redaction.

## Setup cannot find or accept storage

**Symptom:** setup reports no acceptable storage, refuses the selected device, or rejects a root-related device.

**Diagnose:**

```bash
findmnt -n -o SOURCE,FSTYPE,TARGET --target /
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID,MODEL
```

**Interpretation:** production state must live on a dedicated ext4/xfs filesystem that is not the boot/root block-device family. `/var/lib/vaultwarden-oci` is the canonical state mount; root-only production is unsupported.

**Correction:** attach/select the intended separate volume. For an existing ext4/xfs filesystem use the explicit existing-filesystem acknowledgement. For a blank device that setup is allowed to format use the explicit format confirmation. Do not switch to the boot disk just to continue.

Before mutation, you can re-run setup with the same arguments plus `--dry-run`.

**Verify:** setup should identify the selected device and later record the dedicated mount/identity without a root fallback.

## SOPS install fails with cross-device link

**Symptom:** on a fresh Ubuntu 26.04 host, setup stops during **Dependencies** with `[Errno 18] Invalid cross-device link` while publishing `/usr/local/bin/sops` from a temporary download directory. A separate `/tmp` tmpfs mount can cause this.

**Interpretation:** an `os.replace()` cannot atomically rename a file between different filesystems. The SOPS binary can be downloaded and its pinned SHA-256 can match correctly, yet publication still fails. This is not evidence that the selected Vaultwarden data disk is unhealthy.

**Correction:** the installer now copies the checksum-verified SOPS download into a temporary **root-owned directory inside the destination filesystem**, verifies the staged copy a second time, and atomically replaces `/usr/local/bin/sops` from that same filesystem. Existing installed SOPS is preserved if download/copy/checksum verification fails.

If setup already formatted/mounted a dedicated volume and exited partway through, **do not blindly rerun with `--confirm-format` or erase that volume**. First prove its identity with the existing host identity and volume marker (`storage.verify()` or the supported acceptance diagnostics) and audit the incomplete appliance paths. Only after the same previously authorized disk is verified should an operator run the supported setup with `--accept-existing-filesystem`, passing the same offline **public** Age recipient and site settings. Do not generate a replacement offline recovery identity for an existing encrypted backup. Continue recovery verification separately; a completed installation alone does not prove an older remote `.vwrec` can be decrypted.

**Verify:** `sops --version` succeeds, the installed `/usr/local/bin/sops` SHA-256 matches the pinned architecture-specific checksum, the dedicated volume remains mounted by identity, and no app or DNS/timer activation occurs before the recovery gate.

**Interrupted installation:** Python/subprocess buffering can leave a private installer log empty while dependency operations are active; do not equate an empty log with completion or failure. A Linux process state `T` means stopped, not merely slow. Before intervening, inspect the exact parent chain, state, package audit, original storage markers and private logs. Do not signal an arbitrary PID or repeat a formatting command.

## Setup stops during recovery custody

**Symptom:** setup generated an offline Age identity but recovery-kit handoff or email delivery did not complete.

**Interpretation:** the generated offline private identity is intentionally temporary root-owned state under `/run/vaultwarden-oci`. If setup reports that it remains after a failed/unacknowledged handoff, that exact identity may already correspond to config/secrets encrypted for its public recipient.

**Correction:** follow the exact `ACTION` printed by setup. Secure the reported identity off-host **before rebooting**. Do not delete it and do not casually rerun setup in a way that creates a different offline identity.

**Verify:** successful custody ends with a verified encrypted recovery-kit handoff and removal of the transient offline identity from the appliance.

For a fully headless `--auto` install, provide an existing public `--offline-recipient`; headless setup is expected to refuse missing custody before storage provisioning.

## Config validation fails

**Diagnose:**

```bash
sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
sudo vwctl config edit
```

**Interpretation:** `config.toml` is the only operator-editable non-secret configuration authority. Unknown keys, invalid types/ranges, reserved/invalid hostnames, or invalid provider options are rejected.

**Correction:** edit through `vwctl config edit`, which validates a protected candidate before replacement. Do not edit rendered Compose/Caddy/runtime files to bypass config validation.

**Verify:**

```bash
sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
```

If the stack is running, accept the supported restart prompt or restart later with `sudo vwctl restart`.

## Secrets validation fails

If you just edited credentials, use the [validated editor instructions](CONFIGURATION.md#editing-and-applying-changes).
Keep every YAML value double-quoted, and keep only the documented field names.
An invalid edit preserves the previous encrypted document. Do not paste the
decrypted file into a support request. For an older development document,
see the [bounded DNS credential rename](CONFIGURATION.md#development-only-dns-credential-rename).

**Diagnose:**

```bash
sudo vwctl secrets validate
sudo vwctl secrets edit
```

**Interpretation:** the SOPS document must remain decryptable by the operational Age identity and addressed to the configured offline recipient. The common required values are `cloudflare_dns_token`, `smtp_username`, and `smtp_password`; admin protection requires both admin secrets together. CrowdSec setup separately requires the remediation token.

**Correction:** use `vwctl secrets edit`. Do not decrypt the file into a persistent plaintext copy or place secrets in shell arguments/config.toml.

**Verify:**

```bash
sudo vwctl secrets validate
```

## Stack will not start

**Diagnose:**

```bash
sudo vwctl doctor --json
systemctl status vaultwarden-oci.service --no-pager
journalctl -u vaultwarden-oci.service --no-pager --lines=200
sudo vwctl logs --tail 200
```

If `vwctl start` has not successfully materialized runtime state yet, some runtime/edge doctor checks can be unavailable; use the start error and journal first.

**Interpretation:** fix the named storage, config, secret, runtime, Caddy, edge, or CrowdSec prerequisite. Do not run generic Docker cleanup and do not create persistent application paths on `/`.

**Correction:** repair the specific prerequisite through its supported owner, then retry:

```bash
sudo vwctl start
```

**Verify:** start returns `PASS`, then create/verify the first backup and run the post-start doctor as described in [Install](INSTALL.md).

## `vwctl doctor` reports FAIL

Run the human form once if you need the check names inline:

```bash
sudo vwctl doctor
```

Use the failing stable check ID to choose the subsystem. Common groups are:

| Check prefix | Owner / next diagnostic |
| --- | --- |
| `storage.dedicated` | dedicated mount/identity; inspect `findmnt` |
| `config.*` / `secrets.*` | `vwctl config validate`, `vwctl secrets validate` |
| `runtime.*` | lifecycle service and `vwctl logs` |
| `edge.*` | Caddy, admin protection, Cloudflare origin policy |
| `crowdsec.*` | CrowdSec engine/Hub/firewall/Worker |
| `recovery.*` | local/offsite recovery state and rclone |
| `notification.*` | provider/SMTP configuration and last delivery |

A successful command in another subsystem does not cancel a doctor `FAIL`. Correct the named owner and rerun doctor.

**Prestart `runtime.paths=FAIL` with CrowdSec running:** A newly
installed, still-stopped appliance can have the CrowdSec-managed
`vaultwarden/log/vaultwarden.log` acquisition file but no initialized
application/Caddy data, rendered Compose/Caddy files, or volatile
secrets yet. This can cause "runtime paths are only
partially materialized" before the first start. The
diagnostic does **not** mean the running application is unhealthy
before it has been started; however, the check is correctly
fail-closed for that actual partial state. Verify the correct
dedicated mount, config/secrets and CrowdSec/Cloudflare protections,
then use the supported `sudo vwctl start` once. It should
materialize the remaining paths; `runtime.paths` must report PASS
afterward. Do not patch the doctor, `chmod` around failed paths,
create substitute directories manually, or classify a continuing
post-start FAIL as harmless.

**Recovery/automation warnings:** After the first verified
`vwctl backup`, `recovery.local` should be PASS. With
no configured cloud destination, `recovery.offsite` and
`recovery.rclone` warnings can remain, and scheduled timers may
still be inactive by design. A doctor WARN alone is not production
authorization; document the exact check IDs and remaining controls.

## A systemd unit or timer failed

Scheduled health/maintenance wait up to 180 seconds for a running mutation;
backup waits up to 600 seconds. A timeout is a failed observation or required
job, not a successful skip. Inspect the service journal and concurrent lifecycle,
backup and maintenance work. Do not retry an operation while its first invocation
is still active. Health checks run after the mutation boundary; a remaining
paused container, unhealthy service or invalid origin filter still fails.

`sudo vwctl status --json` separates enablement, active timers and execution
evidence. Unloaded oneshot properties may be reconciled from bounded journal
history. Check the invocation, boot scope, source relevance and freshness rather
than creating another backup merely to populate properties. A newer failure or
DNS deferral cannot be replaced by an older PASS. Missing/rotated journal evidence
remains unknown; never clear failures to make readiness green.

**Diagnose:**

```bash
systemctl --failed --no-pager
sudo vwctl timers
```

Then inspect only the failed unit, for example:

```bash
systemctl status vaultwarden-oci-backup.service --no-pager
journalctl -u vaultwarden-oci-backup.service --no-pager --lines=200
```

The managed one-shot services are:

- `vaultwarden-oci-health.service` — local Vaultwarden/Caddy/security status; DNS failure does not fail this unit;
- `vaultwarden-oci-dns.service` — Cloudflare DNS synchronization, independently started on each five-minute health interval;
- `vaultwarden-oci-backup.service` — local verified `.vwrec`;
- `vaultwarden-oci-maintenance.service` — Cloudflare origin refresh followed by doctor;
- `vaultwarden-oci-update-check.service` — project update availability check.

For `vaultwarden-oci-dns.service`, a single transient external HTTPS failure is retried and then deferred; it should not generate OnFailure until three consecutive timer intervals fail transiently. A hard DNS invariant failure still alerts immediately. If the DNS service fails while `vaultwarden-oci-health.service` remains successful, inspect the DNS journal rather than treating the event as a Vaultwarden/Caddy outage. DNS runs after a queued health service and waits at most 60 seconds for unrelated mutations. A lock deferral after that bound is not provider success; inspect active backup, maintenance or update work before retrying. Do not reset failures or bypass the lock.

**Correction:** repair the underlying appliance check; do not merely reset a failed unit and call the appliance healthy.

**Verify:** rerun the relevant service when appropriate, then `sudo vwctl timers`. A healthy target has all four managed timer/service pairs healthy.

## A container is unhealthy

**Diagnose:**

```bash
sudo vwctl status
sudo vwctl logs vaultwarden --tail 200
sudo vwctl logs caddy --tail 200
sudo vwctl doctor --json
```

**Interpretation:** distinguish a Vaultwarden health failure from Caddy/edge failure. If the lifecycle systemd unit failed before Compose completed, use the lifecycle journal instead.

**Correction:** fix the named config/secrets/storage/edge cause and use `sudo vwctl restart`. Do not delete volumes or recreate containers manually as a repair shortcut.

**Verify:** both managed services are running/healthy and doctor has no `FAIL`.

## DNS is wrong or the DNS update fails

**First check without changing Cloudflare:**

```bash
sudo vwctl dns status
sudo vwctl dns update --dry-run
journalctl -u vaultwarden-oci-dns.service --no-pager --lines=100
```

| What you see | What to do |
| --- | --- |
| `in_sync=false` | The server public IPv4 and existing A record differ. `dns status` deliberately exits nonzero for drift. |
| `PLAN: DNS update required` | Dry run passed; an IPv4 update would be made, but **nothing has changed yet**. |
| `expected exactly one existing Cloudflare A record` | Create the missing A record or remove duplicates **in Cloudflare**. The updater cannot create a record. |
| `DNS-only` or `AAAA` | Set the single A record to **Proxied** (orange cloud); resolve explicit AAAA records. The updater does not manage IPv6. |
| Token/zone/permission error | Check `cloudflare_dns_token` and its zone scope using [Cloudflare tokens](CLOUDFLARE-TOKENS.md). Edit through `sudo vwctl secrets edit`. |
| Temporary HTTPS/network error | Check outbound access. The timed service defers the first two consecutive temporary failures, then fails on the third. |
| Read-back mismatch | Inspect the exact record in Cloudflare; do not force an update or disable proxying. |

**Only after the intended new vault has started and trusted local HTTPS is
verified**, review the exact dry-run plan and separately authorize the public
DNS change before synchronizing the record:

```bash
sudo vwctl dns update
sudo vwctl dns status
sudo vwctl doctor --json
```

DNS runs independently of local health: a failing DNS unit does not automatically mean Vaultwarden containers are down. DNS failures only generate operational failure emails when the optional HTTPS notification route is configured.

## Cloudflare origin policy is stale or fails

**Diagnose:**

```bash
sudo vwctl doctor --json
journalctl -u vaultwarden-oci-maintenance.service --no-pager --lines=100
```

**Interpretation:** Caddy trusted-proxy handling and the host `DOCKER-USER` Cloudflare-only origin filter are separate controls. A failed origin-policy refresh is not permission to expose origin TCP/443 directly.

**Correction:** restore network access/current Cloudflare ranges or the bounded
safe last-known-good path. After reviewing that scope, explicitly authorize
`sudo vwctl edge refresh` to fetch validated ranges and update the host filter.
That command is a mutation, not a read-only diagnostic. Do not remove the
fail-closed filter.

**Verify:** `edge.cloudflare.cidrs` and `edge.cloudflare.iptables` pass.

## Site works at the origin but not through Cloudflare

Do not disable the origin filter to test around Cloudflare.

**Diagnose:**

```bash
sudo vwctl dns status
sudo vwctl doctor --json
sudo vwctl logs caddy --tail 200
```

Check the DNS, Caddy, trusted-proxy, origin-filter, and CrowdSec doctor IDs separately. Confirm the public hostname is proxied in Cloudflare.

**Correction:** fix the failing boundary rather than exposing the origin.

**Verify:** the proxied public hostname works and the edge/Caddy doctor checks pass.

## Real client IP is wrong

**Diagnose:**

```bash
sudo vwctl doctor --json
sudo vwctl logs caddy --tail 200
```

Look specifically at `edge.caddy.trusted_proxy`.

**Interpretation:** Caddy's Cloudflare trusted-proxy module is the request-layer owner of real-client-IP trust. The host origin filter only restricts who may reach public 443; it does not replace trusted-proxy handling.

**Correction:** repair the supported Caddy/runtime configuration. Do not add a second static Cloudflare trusted-proxy CIDR block.

**Verify:** the trusted-proxy doctor check passes and application/security logs attribute proxied requests to the expected client IPs.

## `/admin` access fails

**Diagnose:**

```bash
sudo vwctl doctor --json
sudo vwctl secrets validate
sudo vwctl logs caddy --tail 200
```

A deliberate disabled/closed admin route is healthy when the live Caddy policy is verified. If Doctor reports ineffective or unverifiable admin routing, inspect the supported runtime and configuration and restart only through the supported appliance workflow; do not bypass the edge or expose the raw management endpoint. Explicit readiness checks real trusted HTTPS responses independently. When enabled, both `vaultwarden_admin_token` and `admin_basic_auth_password` must be present.

If the browser Admin SMTP test returns HTTP `429` followed by a JSON parse error, test SMTP independently:

```bash
sudo vwctl notification test --smtp
```

That symptom can be the Caddy outer rate limit rather than SMTP rejection.

**Correction:** rotate/enable/disable the paired admin secrets only through `sudo vwctl secrets edit`, then use the supported restart path. Do not remove only one admin secret.

**Verify:** `edge.admin.protection` reports either protected or deliberately disabled/closed.

## Original emailed recovery-kit ZIP not found in chooser

**Symptom:** the recovery identity chooser's option 3 reports `no local recovery-kit ZIPs found under /root/vaultwarden-recovery`, although the encrypted emailed ZIP is available elsewhere on the recovered host.

**Correction:** Use **option 4, encrypted recovery-kit ZIP at an explicit file path**, and enter its full absolute pathname. On a temporary recovery host, protect the copy with `chmod 600 /path/to/kit.zip`, using the actual trusted owner; do not print, paste, or place the offline private Age key in a shell history or log. The product copies **only the encrypted ZIP** to mode-0700 protected volatile staging, verifies its AES-256 contents and matching offline recipient, then deletes the temporary kit copy and private identity on exit. Do not use a symlink or a ZIP in a group/world-readable location. The source ZIP remains the operator's responsibility and is not deleted.

**Security boundary:** On a fresh production host, keep the ZIP and private identity off-host until recovery is required; using an encrypted ZIP located on an emergency temporary restore host is a deliberate break-glass action, not a reason to retain the offline identity on a running appliance.

## CrowdSec engine, Hub, or host firewall fails

**Diagnose:**

```bash
sudo vwctl crowdsec status
sudo vwctl doctor --json
systemctl status crowdsec.service --no-pager
systemctl status crowdsec-firewall-bouncer.service --no-pager
```

Look separately at `crowdsec.engine`, `crowdsec.hub`, and `crowdsec.firewall`.

**Correction:** for an incomplete first setup or deliberate reconfiguration, use:

```bash
sudo vwctl crowdsec setup
```

Do not move the firewall bouncer into Docker `FORWARD` or `DOCKER-USER`; it is intentionally host-INPUT-only.

**Verify:** the three foundational CrowdSec checks pass before diagnosing Worker remediation separately.

## Cloudflare CrowdSec remediation is not armed

**Symptom:** `crowdsec.cloudflare` fails while engine/Hub/firewall are healthy, commonly after reboot or Worker recreation.

**Diagnose:**

```bash
sudo vwctl crowdsec status
systemctl status crowdsec-cloudflare-worker-bouncer.service --no-pager
```

**Correction:** use `sudo vwctl guide security` to distinguish a clean inactive
Worker from an active attested invocation and from failed or unattested state.
Only a clean inactive Worker may be deliberately started through the supported
owner after explicit consent:

```bash
sudo vwctl crowdsec remediation-start
```

For the newly started or already active **policy-attested** invocation, set
**every bouncer-created Worker Route for that invocation to Fail Open in
Cloudflare** and attest that exact invocation. An active Worker does not need
another start just to verify Fail Open:

```bash
sudo vwctl crowdsec confirm-fail-open
```

Failed or active-but-unattested state requires diagnosis; confirmation cannot
substitute for missing source-policy attestation. Do not reuse an old confirmation,
reset a failure to bypass the guide, or rerun the entire CrowdSec setup merely to
re-arm a boot-disabled Worker.

**Verify:** `sudo vwctl crowdsec status` and doctor show `crowdsec.cloudflare` PASS.

## Notification or SMTP test fails

These commands test **two different routes** and may send real messages:

```bash
sudo vwctl notification test
sudo vwctl notification test --smtp
sudo vwctl doctor --json
journalctl -u 'vaultwarden-oci-notify@*' --no-pager --lines=100
```

| Symptom | What to check |
| --- | --- |
| Operational notification route not configured | Add `[notifications]` with `provider` and `to_email` plus encrypted `email_api_token`. SMTP alone does **not** enable failure alerts. |
| Direct SMTP test fails | Check `[smtp]` host, port, TLS mode and sender, plus encrypted `smtp_username` and `smtp_password`. Direct SMTP always validates TLS. |
| Provider API rejects the message | Check the provider API token, verified sender/domain, recipient and provider-specific options. Permanent/authentication/TLS errors do not qualify for SMTP fallback. |
| Service failed but no email arrived | Inspect its journal and the notification service. Without `[notifications]`, the `OnFailure` hook deliberately reports `SKIP`. A supported repeated exception can be suppressed within 24 hours of its last attempt; a suppressed failed attempt is still failed delivery. |
| DNS failed while local health passed | Inspect `vaultwarden-oci-dns.service` rather than assuming the application is down. |

Use `sudo vwctl config edit` for non-secret settings and `sudo vwctl secrets edit` for credentials. Validate and rerun the failing test. See [Configuration](CONFIGURATION.md#optional-automatic-failure-alerts). Never bypass TLS validation to make a test pass.

### Backup freshness warning while local health passes

The health timer also performs a local receipt observation. A warning about a
backup older than 36 hours concerns recovery protection; it does not by itself
mean Vaultwarden or Caddy is unhealthy. Open `sudo vwctl guide troubleshoot`,
then inspect the backup journal and saved policy. A failed scheduled attempt
and an older successful receipt are separate observations. A fresh local copy
does not establish offsite protection for a newly configured destination.

The alert does not upload or verify anything remotely. Investigate the cause
before deliberately creating another recovery point. Do not edit timestamps,
move archives, reset service failure or delete suppression state merely to
make the display green. After an actual successful recovery point is recorded,
the next local observation can clear its freshness exception. Mailbox arrival,
current remote presence and offline decryption remain separate checks.

## Local backup fails

**Diagnose:**

```bash
sudo vwctl doctor --json
journalctl -u vaultwarden-oci-backup.service --no-pager --lines=200
```

After diagnosing the failed prerequisite, review the saved offsite destination
and retention policy before deliberately retrying the supported operation:

```bash
sudo vwctl backup
```

This is a new backup transaction, which may upload and prune according to the
saved policy, not a read-only diagnostic. Do not run another invocation while
the first is active or merely to replace a preserved receipt.

**Interpretation:** backup requires verified dedicated storage, valid config/secrets, and the recovery transaction's consistency/integrity checks.

**Correction:** fix the reported prerequisite. Do not manually tar live data as a substitute for a verified `.vwrec`.

**Verify:**

```bash
sudo vwctl recovery list
```

The new local recovery point should be present and recorded as verified.

**Daily local backups succeed, but no new cloud backups appear?** Inspect `sudo vwctl recovery offsite status` first. If it says **disabled** or `[backup] remote` is empty, the single backup timer is correctly creating local-only archives: saved root rclone credentials or old `recovery.offsite` verified history do not enable publication. To mirror every new backup, choose the correct folder **once** with `sudo vwctl recovery offsite configure --remote 'REMOTE:folder'`, type `ENABLE`, and optionally prove an immediate upload using `sudo vwctl backup` (which independently downloads and verifies its cloud copy). Do not add a second timer, use raw `rclone sync`, or blindly revive an expired one-day retention policy. A destructive restore or scripted test may deliberately reinstate a local-only operator config. If a destination *is* configured, inspect `sudo journalctl -u vaultwarden-oci-backup.service -n 120 --no-pager` for the actual rclone publication failure; the verified local archive remains available after a remote failure.

## Offsite/rclone recovery fails

**Diagnose:** use the same explicit remote you configured/selected for the operation:

```bash
sudo vwctl recovery offsite status
sudo vwctl recovery list
sudo vwctl doctor --json
```

**Interpretation:** offsite publication is create -> local verify -> rclone copy/copyto-style publication -> remote re-download/verification. It never uses destructive sync semantics for normal publication.

**Correction:** repair the rclone remote credentials/connectivity or remote path outside the recovery artifact. Do not replace publication with `rclone sync`.

**Verify:** after the remote is healthy, explicitly publish a new verified point:

```bash
sudo vwctl backup
```

If an offsite backup fails with **`offsite recovery object already exists`**, the appliance intentionally did **not** overwrite the existing cloud object. Keep both the existing remote object and the new local `.vwrec`; investigate unexpected filename reuse or external storage changes before choosing a new destination. Do **not** use a raw `rclone copyto --immutable` overwrite test against a recovery point you intend to restore: some older provider/rclone combinations have been observed to replace it. Exercise collision handling only through the appliance on a disposable test prefix.

**Mutation lock unavailable after reboot?** The common lock owner provisions the private volatile directory on first use without starting services. An unsafe or inaccessible existing lock or directory fails closed; investigate ownership and filesystem identity, and preserve any restore journal. Do not remove or replace an active lock inode.

**Restore cancelled or unexpectedly attempted to restore?** The final prompt is an authorization boundary: type `CANCEL` (or anything other than uppercase `RESTORE`) to keep live Vaultwarden, Caddy, configuration, and database unchanged. Typing `RESTORE` deliberately begins the restore transaction for the **selected exact object**, so confirm the complete path displayed in the preflight summary first. An acceptance harness may deliberately hold the global mutation lock to prevent an accidental `RESTORE`; a reported `another mutating vwctl operation holds /run/vaultwarden-oci/lock` in that special test means the restore was blocked. Explicit interactive `--file`/`--from-remote` commands now require the same typed confirmation; unattended explicit restores require `--identity` plus `--confirm RESTORE`. Recovery verification and cancellation can create and remove protected temporary staging files but must not replace live state or stop containers.

**Remote restore shows no recovery points?** Enter the configured root **folder**, not just the remote name: `bw-backup:bw-backup` rather than `bw-backup`. Guided `sudo vwctl restore` and `sudo vwctl recovery list --remote 'bw-backup:bw-backup'` search that folder recursively, including `pr372-*` subdirectories. Verify root's access and the selected scope with `sudo rclone lsf 'bw-backup:bw-backup' --recursive --files-only`. The inventory lists backup candidates but does **not** decrypt them; the chosen recovery still requires full Age/SOPS verification and an exact `RESTORE` confirmation. Explicit `--from-remote` continues to expect an individual full object path. A listing failure is an error, not an empty recovery history. This broader **read-only** discovery never expands retention/prune deletion into subfolders.

### Common offsite-backup misunderstandings

- If the daily timer produces only local backups, run `sudo vwctl recovery offsite status`. Local-only is the default until you save an offsite destination with `sudo vwctl recovery offsite configure`; after configuration, the next daily job uploads and verifies automatically.
- If `sudo rclone listremotes` has no remote but your Ubuntu user's `rclone listremotes` does, you configured the **user's** remote rather than **root's**. Run `sudo rclone config` before `sudo vwctl recovery offsite configure`. The timer runs as root and must be able to refresh its root rclone credentials.
- If the remote copy uploads successfully but Age verification fails, copying was successful but **recoverability is not proven**. Use the matching offline recovery private key; the server's operational key cannot substitute.
- Automatic pruning is disabled when `local_retention_days = 0` / `remote_retention_days = 0`. With a positive value, age pruning runs only after the current backup has fully succeeded; remote pruning additionally waits for upload and read-back verification. A failed publication does not trigger retention. Check `[backup]` in `/etc/vaultwarden-oci/config.toml` if storage use differs from your expectation. If retention fails on dedicated storage or recovery-directory identity, stop and verify the correct mount and recovery state; do not remove the guard or initialize a replacement directory. Review both local and remote inventory before retrying, since deletions completed before a storage failure are not rolled back.

## A recovery artifact cannot be verified

If verification reports `recovery staging directory is unavailable` immediately after setup, check the dedicated mount and the root-owned `backups` directory under `/var/lib/vaultwarden-oci`. Stop before restore if either is missing. Preserve the original ciphertext and use a corrected fresh installation on approved storage. Do not start an empty vault or run a backup to create the directory.


For a local artifact:

```bash
sudo vwctl recovery verify --file /secure/recovery.vwrec
```

For a remote artifact:

```bash
sudo vwctl recovery verify --from-remote 'REMOTE:path/recovery.vwrec'
```

On an interactive terminal the command securely asks for the matching offline identity source; for non-TTY use supply `--identity /secure/offline-age-key.txt`.

**Interpretation:** wrong identity, corrupt/truncated envelope, manifest/checksum mismatch, SOPS mismatch, or retrieval failure must stop before live mutation.

**Correction:** use the matching custody material or another independently verified copy. Do not unpack or rewrite the `.vwrec` to force acceptance.

**Verify:** recovery verification returns PASS before any restore attempt.

See [Recovery](RECOVERY.md) for the recovery-kit versus `.vwrec` capability matrix and lost-server procedure.

## Update check or candidate preparation fails

Start read-only:

```bash
sudo vwctl update check
sudo vwctl status
sudo vwctl doctor --json
```

For an interactive explanation and a separately approved current discovery,
open `sudo vwctl guide update`. A stale scheduled result is historical; it must
not be reported as a current check. No public stable project release means no
stable candidate, while discovery/validation failure is a failed check. Neither
outcome authorizes automatic use of a prerelease or source checkout.

**Interpretation:** an update may intentionally stop at a prerequisite/handoff boundary and print an `ACTION`. That is not permission to bypass the boundary.

**Correction:** follow the exact action from the installed updater. If it requires a CrowdSec Worker recreation, confirm the new Fail Open routes for that invocation and rerun the **same installed** `sudo vwctl update apply`. If a supported update-controller handoff is active, leave the launcher/handoff state intact.

Do not run update code from a candidate checkout, manually switch `current`, or remove forward-only compatibility packages after an application rollback.

**Verify:** a completed apply reports the exact activated release, then status/doctor are healthy.

## Update health gate rolled back or recovery is required

**Diagnose:**

```bash
sudo vwctl status
sudo vwctl doctor --json
```

Read the updater's recorded recovery message. After possible candidate persistent-state mutation, a binary-only rollback is intentionally not treated as data rollback.

**Correction:** when the ordinary launcher works, use
`sudo vwctl guide update-recovery`. It reads the valid active guard and offers
the existing secure offline-identity chooser. Review its exact archive, SHA-256,
predecessor and candidate before approving coherent recovery.

If `current` is quarantined and the ordinary launcher cannot run, use the exact
installed candidate path printed in the recovery message:

```bash
sudo '/opt/vaultwarden-oci/releases/<recorded-candidate>/vwctl' update recover
```

Substitute only the recorded candidate. This command requires an interactive
terminal, the valid active guard and the matching installed source. A conflicting
or changed guard, wrong identity or corrupt archive requires investigation;
do not remove the guard, repoint symlinks, edit immutable files or guess another
release. Keep the original artifact and custody material.

The original **exact `vwctl update rollback ...` command and recorded
artifact/SHA/release values printed by the updater** also remain supported when
supplying the matching offline identity. An existing guard must match that
recorded transaction.

The command grammar is available without mutation:

```bash
vwctl update rollback --help
```

**Verify:** the updater proves the coherent predecessor/recovery state and predecessor health. If a permitted compatibility host dependency was installed before the later application failure, it is forward-only host state and is not removed by `.vwrec` rollback.

## Host maintenance or reboot verification is incomplete

Open `sudo vwctl guide host-maintenance` for separate apt-index refresh and
package-install decisions. Opening a menu does not authorize either action.
A recovery guard, wrong storage or changed selected source blocks maintenance;
resolve the named prerequisite and review again. The dependency-allowing
preview and execution forbid removals. Review held/phased packages separately;
a malformed, failed or removal-containing simulation blocks package changes.
Do not use full-upgrade, dist-upgrade or autoremove to bypass this guard. If apt fails or the command is
interrupted after package work starts, inspect the Ubuntu package diagnostics
and current appliance health. The pre-maintenance `.vwrec` protects application
state; it does not undo package or kernel changes.

Use `sudo vwctl guide reboot` to review the reboot-required flag, persistent
scheduling, storage and current security before an independently chosen reboot.
Keep its pre-reboot boot ID. After reconnecting, the same guide distinguishes
current-boot observations from historical completion. Without a different boot
ID, a reboot is not proven. Missing current-boot job completion or required
Worker evidence keeps the review on HOLD even when old receipts passed.
Source binding and natural timer dispatch remain separately displayed limits;
a scoped local PASS does not establish them when they are unverified. The guide
never reboots or repairs Worker/provider state on its own.

## Reboot leaves CrowdSec Worker unarmed

Start with `sudo vwctl guide security`. It shows the optional boot unit's current
enablement and last observed outcome separately from the current Worker
invocation, attestation and recorded Fail Open proof. If the optional unit was
disabled, manual re-arm is expected; this does not demonstrate a failed boot
reconciliation. A clean inactive Worker can be deliberately started and verified.
Failed or active-but-unattested Workers require diagnosis without a blind restart.

After recovery, `sudo vwctl crowdsec boot-enable --yes` is an explicit choice to
permit the existing one-shot reconciliation on future boots. It checks the current
experimental API capability using exact Route readback and never reboots or starts
the unit immediately. If unsupported, keep manual recovery; do not enable the
upstream package Worker or add an automatic restart loop. Disable future opt-in
with `sudo vwctl crowdsec boot-disable --yes` without stopping the current Worker.

The Worker is intentionally boot-disabled. First allow the normal `vaultwarden-oci.target` / lifecycle service to converge; do not manually create `/run/vaultwarden-oci`.

Check:

```bash
systemctl is-active vaultwarden-oci.target
systemctl is-active vaultwarden-oci.service
sudo vwctl status
sudo vwctl doctor --json
```

If the only remaining security failure is `crowdsec.cloudflare`, follow the
security review above. Deliberately re-arm only a clean inactive Worker; verify
Fail Open without restarting an already attested active invocation, and diagnose
failed/unattested state before further mutation.

Then re-check:

```bash
sudo vwctl timers
systemctl --failed --no-pager
```

## What to collect when asking for help

Prefer secret-free evidence:

```bash
sudo vwctl versions
sudo vwctl status --json
sudo vwctl doctor --json
sudo vwctl timers --json
systemctl --failed --no-pager
sudo vwctl support-bundle
```

Also record the exact command that failed and its complete error, whether the host is `amd64` or `arm64`, and whether this is a fresh install, normal day-2 operation, restore, reboot, or update transition.

Do **not** collect or paste plaintext SOPS values, Age private identities, recovery-kit passphrases, Cloudflare/SMTP/provider tokens, admin passwords/tokens, or CrowdSec bouncer credentials.

## See also

- [Install](INSTALL.md) — supported blank-host path and first-run ordering.
- [Configuration](CONFIGURATION.md) — accepted config keys, types/ranges, secrets scope, and restart behavior.
- [Operations](OPERATIONS.md) — normal day-2 commands and systemd automation.
- [Recovery](RECOVERY.md) — artifact roles, verification, restore, and disaster recovery.
- [Security](SECURITY.md) — control boundaries that troubleshooting must not weaken.
- [Cloudflare tokens](CLOUDFLARE-TOKENS.md) — token purposes, permissions, and scoping.

### Ordinary restore interrupted

If Doctor/readiness or startup reports an unresolved ordinary restore
transaction, retain the independent recovery archive and all staged/rollback
material. Verify storage, isolate automation and keep services stopped. Use
`sudo vwctl recovery reconcile --confirm RECONCILE` to recover the recorded
namespace; it does not start runtime. If it refuses an ambiguous, malformed or
unreadable transaction, do not delete the journal or any rollback object.
Review [the recovery procedure](RECOVERY.md#interrupted-ordinary-restore-durable-reconciliation).
For a distinct active **update** guard, follow the existing update-recovery
procedure instead.
