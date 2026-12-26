# Operations

These operations apply to supported Ubuntu 24.04 LTS Noble and Ubuntu 26.04 LTS Resolute hosts. Application updates and Ubuntu package maintenance remain separate; `vwctl update` does not perform an Ubuntu release upgrade.

`sudo vwctl menu` opens the day-2 administrator console. `vwctl` remains the single implementation and mutation authority: the console reads the authoritative operational status and delegates state-changing actions to existing `vwctl` commands. Its only direct system command is bounded read-only `journalctl` display. Both existing `dashboard.sh` launchers remain supported.

**OCI administrator access:** Before using SSH or changing network rules, consult [Cloud Shell network modes and private-only SSH](OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md). Use Cloud Shell Public Network for GitHub clones, OCI Service Network for provider readback, and Private Network Access for authenticated SSH to the approved VM **private IPv4**. Do not open public TCP22 as a troubleshooting workaround; independently verify all attached security lists and NSGs. The documented P8T private SSH correction is accepted only for its disposable host, not a reusable automatic network change.

## Administrator lifecycle

For a new installation, use the [Install guide](INSTALL.md) first.
For routine operation, you normally need only the dashboard and the following
three separate tasks:

| Task | Command | When to use |
| --- | --- | --- |
| Application update | `sudo vwctl guide update` | A separately approved supported project release |
| Ubuntu package maintenance | `sudo vwctl guide host-maintenance` | Review OS/security package updates |
| Server restart | `sudo vwctl guide reboot` | Plan and verify a reboot; never automatic |

None of these commands replaces a tested recovery point.

- Install on reviewed immutable source and dedicated storage; follow the installed `sudo vwctl guide setup` for first activation.
- After activation use `sudo vwctl handover` and `sudo vwctl readiness` to review observations and outstanding responsibilities. The latter separately probes trusted loopback HTTPS; neither approves a site deployment.
- Normal scheduling runs unattended through systemd. Use `sudo vwctl menu` for occasional review, `sudo vwctl guide` for maintenance, `sudo vwctl guide troubleshoot` for failures, and `sudo vwctl guide restore` for approved recovery.
- For a lost server, use the distinct [disaster recovery procedure](RECOVERY.md#lost-server-disaster-recovery) and separate off-host custody.

### Administrator handover

```bash
sudo vwctl handover
```

Or use **Setup and readiness → Administrator handover**. This human-readable report selects fields from the installed version manifest and existing operational observations. It includes the configured Vault URL, platform, operational state, backup policy and receipt history, retention, scheduling and invocation evidence, optional notification readiness and Worker boot opt-in. It withholds raw diagnostics, keys, credentials, remote destinations and internal identifiers. Treat the Vault hostname itself as site information when sharing the report.

Exit 0 means the selected local operational observation is OPERATIONAL with no blocking Doctor/runtime/storage/guard or identity problem; exit 1 reports attention, failure or incomplete observation. A successful report is not `readiness` PASS or a cryptographic/provider attestation. Historical receipts and current boot/source/dispatch evidence remain distinct. The standard backup cadence is not proof of effective override settings; use `vwctl timers` and review the actual systemd schedule when needed. NEXT uses the observed systemd calendar/monotonic deadline converted to UTC at inspection time; unavailable evidence is unknown, and wall-clock changes can change the displayed projection. No backup, DNS write, mail, configuration change or attestation is authorized by opening the report.

## Dashboard

Open the console from the installed CLI:

```bash
sudo vwctl menu
```

The console remains available for diagnosis when setup is incomplete or a recovery
guard blocks an operation and a release remains selected. If recovery quarantines
`current`, use the exact installed-candidate recovery command printed by the
updater, as described under [Application updates](#application-updates). Each
operation still uses its existing storage,
permission, recovery, and confirmation checks. Root is required for interactive
operation; help remains available without root.

The existing installed launcher and source-checkout launcher remain compatible:

```bash
sudo /opt/vaultwarden-oci/current/vaultwarden_oci/dashboard.sh
# From the source checkout:
sudo ./dashboard.sh
```

The home screen shows the observed operational outcome and actionable exceptions
before routine choices. It distinguishes recovery required, critical problems,
attention, operational, incomplete setup, and a stopped appliance with unknown
administrator intent. It keeps detailed diagnostics, exact versions, service
results, and logs available in the menus.

| Menu | Administrator objective |
| --- | --- |
| Setup and readiness | Inspect local foundations, complete first activation and open the sanitized administrator handover. |
| Backup and disaster recovery | Create, list, verify, or restore application recovery points; manage saved offsite publishing and the separate credential kit. |
| Security and connectivity | Diagnose origin, DNS, and CrowdSec protection; perform explicitly selected supported changes. |
| Automation and alerts | Inspect actual execution; deliberately activate/resume or suspend schedules, review Worker boot opt-in, configure alerts and explicitly test delivery. |
| Updates and maintenance | Review and apply a guided application update, recover a guarded update, separately maintain Ubuntu packages, and review reboot readiness. |
| Configuration | Edit and validate the existing TOML and encrypted SOPS authorities. |
| Diagnose a problem | Inspect checks, container logs, selected system journals, versions, and sanitized support diagnostics. |
| Advanced operations | Find supported expert operations without making them routine defaults. |

Use the displayed number or shortcut, `b` to go back, and `q` or `e` to exit.
Invalid input leaves the current menu open. Confirmation defaults to **No**.
`NO_COLOR` disables color, including when its value is empty; a non-TTY or
`TERM=dumb` also uses plain output. Existing JSON, captured CLI output, raw logs,
and systemd exit contracts are unchanged.

Installed console commands use `/usr/local/bin/vwctl`, including the supported
temporary update-controller handoff. If immutable release selection changes,
the old console exits safely and asks you to reopen `sudo vwctl menu`. It never
patches a release, changes the launcher itself, or keeps navigating with stale
presentation code. The legacy launchers suppress Python bytecode writes too.

**Cancellation and interruption:** read the operation owner's result and next
action. Some successful cancellations deliberately return exit 0; this is not
evidence that a mutation completed. The console does not add a generic successful
mutation message based only on that code. Ctrl-C or EOF at a menu exits safely.
After interrupting an operation, inspect its result and current status before
retrying; an interrupted command may already have performed part of its work.

**Expected success:** the screen truthfully reflects `vwctl status --json` and doctor state. **On failure:** exit to `sudo vwctl status --json` and `sudo vwctl doctor --json`; never interpret a dashboard presentation error as appliance health.

### Available guided operations

```bash
sudo vwctl guide
sudo vwctl guide troubleshoot
sudo vwctl guide backup
sudo vwctl guide verify
sudo vwctl guide retention
sudo vwctl guide restore
sudo vwctl guide offsite
sudo vwctl guide recovery-kit
sudo vwctl guide setup
sudo vwctl guide security
sudo vwctl guide automation
sudo vwctl guide notifications
sudo vwctl guide update
sudo vwctl guide update-recovery
sudo vwctl guide host-maintenance
sudo vwctl guide reboot
```

These entries explain purpose, prerequisites, impact, and verification before
calling existing guided owners:

| Guide | Existing operation | Required decision and next check |
| --- | --- | --- |
| `troubleshoot` | Current structured appliance observations and the existing diagnostic/guided owners | Review every detected exception, its evidence, impact and prerequisites. Choose one supported next action; the guide rechecks current observations before opening it. Enter cancels. The selected owner retains its own mutation consent. |
| `backup` | `vwctl recovery configure`, existing offsite owner and backup pipeline | Choose local-only or an exact offsite destination. Missing root credentials can open the supported `rclone config` workflow with separate consent. `ENABLE` saves publication; a first backup requires its own `BACKUP` confirmation. |
| `verify` | `vwctl recovery verify` with the shared local/remote picker | Select an archive and provide the matching offline identity or encrypted kit. Records cryptographic verification without replacing live data; this is not a populated-host restore. |
| `retention` | `vwctl recovery retention` and the authoritative config/retention owners | Inspect measured sizes, labelled projections and exact current deletion candidates. `SAVE` changes policy only; existing successful-backup retention applies later. Zero keeps indefinitely. |
| `restore` | `vwctl restore` local/remote picker and shared offline-identity chooser | Review the authenticated selected point and type `RESTORE` only to authorize replacement. The default leaves the stack stopped; review recovered policy, then explicitly start and run doctor when appropriate. |
| `offsite` | `vwctl recovery offsite configure` | Configure root's rclone first, select the intended folder, and type `ENABLE` to save it. Check offsite status, then create and verify a recovery point when authorized. |
| `recovery-kit` | `vwctl recovery-kit export` | Supply the existing offline identity through its protected chooser and enter an independent ZIP passphrase. Email has separate consent. Keep the verified kit off-host and its passphrase separately. |
| `setup` | Existing setup, credential, recovery, security, lifecycle, DNS, backup and systemd owners | Continue first-run installation from observed state. Separate custody, SMTP, DNS and automation consent; see [Install](INSTALL.md). Already activated appliances only review readiness. |
| `security` | Existing CrowdSec, Worker policy, Route and boot-reconciliation owners | Review local evidence first. Deliberately start a clean inactive Worker or verify its current invocation; failed or unattested Workers require diagnosis. Manual confirmation, experimental API assistance and future boot opt-in are separate decisions. |
| `automation` | `vwctl automation enable/suspend` over existing systemd units | Review saved backup/retention policy and recurring DNS impact. `ENABLE` activates persistent scheduling; `SUSPEND` stops new dispatch and waits for in-flight jobs without killing them. |
| `notifications` | Validated config/SOPS editors and existing notification tests | Review current configuration and historical receipts. Editing, sending and mailbox acknowledgement are separate choices; `SEND` is bound to the reviewed configuration. |
| `update` | Existing stable release discovery, exact prepared plan and application update transaction | Review freshness and prerequisites, deliberately discover a candidate, then separately approve the displayed exact plan. A manual check does not establish timer execution; cancel or no candidate never means applied. |
| `update-recovery` | Recorded recovery guard, shared offline identity chooser and coherent rollback owner | Review the exact predecessor/candidate and recovery archive/hash. Provide the matching identity only through the protected chooser and explicitly authorize recovery. Quarantine uses the recorded candidate's direct `update recover` entrypoint. |
| `host-maintenance` | Existing `host-upgrade` owner | Type `REFRESH` to refresh apt indexes and simulate upgrade; separately type `HOST-UPGRADE` to approve package work. Application recovery does not roll back Ubuntu packages; no automatic reboot follows. |
| `reboot` | Existing status, readiness, systemd and boot evidence | Review prerequisites before a separately chosen reboot and current-boot evidence afterward. A previous-boot receipt is not proof of a new boot's execution or Worker protection. |

Opening a guide does not authorize its changes. The original CLI forms and their
noninteractive arguments remain available. The first-run guide is not a general
security, automation or update repair wizard; use the relevant menu and manual
for those operations. Local verification or a sent email does not establish
independent off-host custody or successful disaster recovery.

### Operational evidence and deployment readiness

The status JSON retains its existing fields and exit behavior and adds an
`operational` object. Its outcome distinguishes OPERATIONAL, SETUP INCOMPLETE,
ATTENTION, MAINTENANCE / STOPPED (intent unknown), CRITICAL, and RECOVERY
REQUIRED. Captured status text keeps its existing exit contract. Scheduled
health requires running healthy services after bounded mutation coordination;
unverified storage fails closed
without reading recovery or notification receipts. Use the new evidence rather
than interpreting a historical
receipt as a currently enabled backup policy. A running stack with a missing,
skipped or unverified required foundation cannot be OPERATIONAL. A stopped
stack with missing setup foundations is incomplete unless genuine failures
take precedence; neither label establishes the administrator's intent.

- Local and offsite backup receipts use the existing 36-hour freshness threshold.
  A current local receipt also checks that the recorded regular archive exists
  with its recorded size; this is not a new checksum or decryption. Offsite
  evidence must match the exact saved publication folder. A disabled policy is
  local-only regardless of prior receipts. A configured folder with a receipt
  for a different destination has no current applicable verification. Scheduled
  backup service failure is separate from the last successful artifact receipt;
  manual failures without a service result are not recorded by this view.
  The exact saved rclone remote name is checked against local configuration
  without cloud polling. A local configuration match is not proof of destination
  reachability; use the explicit offsite status command to check access.
- If dedicated storage is unverified, status JSON and doctor withhold persistent
  backup, delivery, update, and invocation-bound security evidence. Untrusted
  files on the boot filesystem cannot be counted as successful receipts.
- Update check history is separate from a current check of this installed release;
  stale, invalid and failed evidence must not be shown as a fresh success.
- Automation target, timers, triggered service results and independent DNS job
  results are separate. A systemd default success result without an observed
  service exit is not execution evidence. Runtime-only target enablement is
  not boot persistence. Required jobs, including DNS, need a recorded successful
  completion before the operational outcome is green; a pending or currently
  running job remains unestablished. These are separate from the legacy timer
  and non-TTY health-service exit contracts. The optional CrowdSec boot reconciliation
  unit is reported independently; recorded confirmation for the observed Worker
  invocation is not current Cloudflare API readback.
- During an active required job, ATTENTION can mean that completion is pending.
  `running_or_active` alone proves neither timely progress nor successful work.
  Inspect the existing service's invocation, start time, result and configured
  timeout; retain unknown timing, previous-boot and source-unbound evidence as
  unestablished. Observe completion within that existing bounded service window,
  then take a fresh status reading. If the unit fails or exceeds its allowed
  window, investigate it; other genuine failures remain actionable throughout.
  Do not reset failures, start another job or rerun a backup just to obtain a
  green display. Completion does not establish natural timer dispatch or exact
  current-source execution unless the corresponding evidence also proves it.
- Application SMTP configuration, optional operational alert configuration and
  past delivery results are different. A successful receipt for another provider
  is historical and cannot establish success for the configured provider.
  A matching provider still does not prove the current recipient, credentials,
  configuration or mailbox delivery. An optional boot-reconciliation service
  that reports failure is visible as attention, not silently treated as healthy.
  Unconfigured optional protection alone does not mean a delivery failed.

Run `sudo vwctl readiness` after setup or when reviewing deployment foundations.
The read-only command returns 0 for locally verified required foundations,
1 for failure or incomplete verification, and parser usage errors remain 2.
`--json` emits a separate schema 1 object with required checks, recommended
protection, unestablished administrator attestations and unestablished external
verification. A local PASS is **not** deployment approval. The explicit command
performs bounded unauthenticated HTTPS GETs against the configured hostname
resolved to loopback with system CA validation (normal access logs may result).
It never updates DNS, starts services, sends mail, downloads recovery material,
or queries an external ingress path. Off-host kit/key custody, mailbox receipt,
external HTTPS and non-Cloudflare denial, provider policy, current remote object
presence and disposable restore remain separate evidence. Neither a stopped
stack nor disabled timers establish administrator maintenance intent.

## Lifecycle, status, doctor, and logs

| Task | Command | Expected success | If it fails |
| --- | --- | --- | --- |
| Start | `sudo vwctl start` | `PASS` and healthy containers | Run doctor; fix storage/secret/edge failure first. |
| Stop | `sudo vwctl stop` | Containers removed; volatile secrets cleaned | Inspect Docker state; do not delete persistent data. |
| Restart | `sudo vwctl restart` | Re-rendered exact runtime becomes healthy | Run doctor and logs. |
| Summary | `sudo vwctl status` / `sudo vwctl status --json` | Truthful service/storage/recovery/update summary | Use doctor for check-level causes. |
| Diagnostics | `sudo vwctl doctor --json` | No `FAIL` | Fix the named stable check ID before acceptance. |
| Readiness | `sudo vwctl readiness` / `sudo vwctl readiness --json` | Local machine foundations assessed separately from external and custody evidence | Resolve failed or unverified requirements; complete the site acceptance checklist separately. |
| Logs | `sudo vwctl logs --tail 200` | Bounded recent container logs | Use systemd journal if launch failed before containers ran. |

Useful journals:

```bash
journalctl -u vaultwarden-oci.service
journalctl -u vaultwarden-oci-health.service
journalctl -u vaultwarden-oci-dns.service
journalctl -u vaultwarden-oci-backup.service
journalctl -u vaultwarden-oci-maintenance.service
journalctl -u vaultwarden-oci-update-check.service
journalctl -u 'vaultwarden-oci-notify@*'
journalctl -u vaultwarden-oci-crowdsec-boot.service
journalctl -u crowdsec.service
journalctl -u crowdsec-firewall-bouncer.service
journalctl -u crowdsec-cloudflare-worker-bouncer.service
```

`sudo vwctl support-bundle` creates a bounded sanitized artifact in root-only volatile storage by default. It excludes config/secrets files and includes journal text only when loaded secret values can be applied to fail-closed redaction.

## Config and secrets

**Prerequisite:** the installed `/etc/vaultwarden-oci` authorities and valid dedicated storage. See [Configuration](CONFIGURATION.md) for the full pre-populated setting catalog and defaults.

```bash
sudo vwctl config edit
sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
sudo vwctl secrets edit
sudo vwctl secrets validate
sudo vwctl doctor --json
```

The config editor parses a protected candidate before atomic replacement. The secret editor lets SOPS operate on a protected encrypted candidate, then validates recipients, operational decryption, and credential pairing before replacement.

On a fresh or fully reconciled appliance, a successful interactive `config edit` or `secrets edit` checks the stack state and offers to restart a running stack immediately. Accepting uses the same supported lifecycle as `sudo vwctl restart`; declining prints the command to run later. If the stack is stopped, the validated changes apply on the next start. Non-interactive callers do not receive a blocking prompt.

Vaultwarden's web Admin settings are not a second durable appliance authority in the steady state. A fresh/reconciled runtime points upstream `CONFIG_FILE` at container tmpfs, so Admin-panel changes are temporary diagnostics and do not override `/etc/vaultwarden-oci/config.toml` after restart.

An upgrade that finds a pre-existing `/data/config.json` does **not** silently ignore it. The candidate keeps that historical Admin file effective until the operator reconciles its appliance-supported values through `vwctl config edit`/`secrets edit`. Supported differences are shown without secret values and finalization is refused while they differ. When they match, the interactive flow names legacy-only/incompatible/sensitive keys whose values will stop participating, asks for explicit confirmation, and records a digest-bound finalization marker. Only then does the next start/restart switch `CONFIG_FILE` to tmpfs. If the historical file later changes, its digest no longer matches the marker and reconciliation becomes pending again.

**Expected success:** validation passes before restart or the next start, and an upgraded host with historical Admin policy reaches appliance-only authority only after explicit reconciliation. **On failure:** the original config/SOPS authority remains installed and an unfinalized legacy Admin file remains effective; correct the candidate through the supported editors rather than copying plaintext secrets around.

## Recovery custody after setup

The operational Age private identity is normal root-only appliance state. The offline recovery private identity is not. If first-run setup generated the offline identity because a terminal-driven install, including `--auto`, omitted `--offline-recipient`, that private identity exists only temporarily under root-owned volatile `/run/vaultwarden-oci` while the verified recovery-kit handoff is in progress. Both local export and SMTP acceptance require the exact `SAVED` off-host custody acknowledgment before that transient identity is removed. SMTP acceptance alone does not establish mailbox receipt or off-host custody.

If setup reported a failed or unacknowledged handoff and displayed the transient identity path, secure that exact identity before reboot. Do not delete it and do not rerun setup in a way that creates a different offline identity for config/secrets already addressed to the original recipient. For normal later recovery-kit export, use the off-host identity already in operator custody.

An install performed with an explicit `--offline-recipient` uses that existing off-host custody and does not create a replacement offline private identity. Fully headless `--auto` therefore requires an explicit public recipient.

## Caddy, Cloudflare origin protection, and `/admin`

Caddy uses exact-pinned Cloudflare DNS, Cloudflare trusted-proxy/real-client-IP, combined-range, and rate-limit modules. Its trusted-proxy module is the single Caddy authority for Cloudflare client-IP trust.

For creation or rotation of `cloudflare_dns_token` and `cloudflare_remediation_token`, including the intentionally different Cloudflare permission sets, see [Cloudflare tokens](CLOUDFLARE-TOKENS.md). Keep the two credentials separate and update them only through `sudo vwctl secrets edit`.

### Built-in Cloudflare DNS updates (DDNS)

The appliance keeps **one existing Proxied IPv4 A record** for `[site].domain` in sync with this server's public IPv4. Use the same encrypted `cloudflare_dns_token` as Caddy's certificates; do not create another DDNS account, zone-ID setting, or token.

| Task | Command | Outcome |
| --- | --- | --- |
| Inspect | `sudo vwctl dns status` | Reports public IPv4, record IPv4, and `in_sync`; exits nonzero if they differ |
| Preview | `sudo vwctl dns update --dry-run` | Reports `PASS` or `PLAN`; never changes DNS |
| Apply | `sudo vwctl dns update` | Patches only the A-record address and verifies Cloudflare's read-back |
| See scheduled runs | `journalctl -u vaultwarden-oci-dns.service --no-pager --lines=100` | DNS service results |

Create exactly **one Proxied A record**, with no explicit AAAA, before the first dry run. The updater will not create records, disable proxying, or publish IPv6. For a replacement server, run the dry run before startup, but **do not move DNS until the new Vaultwarden is running**.

The host separately owns a fail-closed Docker `DOCKER-USER` origin filter that permits published TCP/443 only from validated Cloudflare IPv4/IPv6 ranges. A bounded last-known-good range set can be used. With neither current nor safe cached ranges, public origin ingress remains blocked.

`/admin` uses only the intended small stack: Vaultwarden admin token, Caddy rate limiting, and one outer Basic Auth gate. A deliberately disabled admin route is a valid closed state. The outer route defaults to 60 requests per minute, which is intentionally high enough for the Admin page's normal multi-request UI while still bounded. Vaultwarden's own admin-login limiter remains separate at its 300-second/3-burst default. The previous 5-requests-per-5-minutes outer limit was too restrictive for normal Admin navigation and could return HTTP 429 before an SMTP test reached Vaultwarden.

To **enable or rotate** admin access, edit the encrypted secret authority and set both `vaultwarden_admin_token` and `admin_basic_auth_password` together; changing either value is treated as a rotation of that layer:

```bash
sudo vwctl secrets edit
sudo vwctl secrets validate
sudo vwctl doctor --json
```

Accept the restart prompt, or run `sudo vwctl restart` later if you decline it. If a legacy Admin reconciliation is still pending, complete that explicit transition before expecting an appliance config change to replace values from the historical Admin file.

To **disable** `/admin`, run `sudo vwctl secrets edit` and remove both `vaultwarden_admin_token` and `admin_basic_auth_password`, then validate and restart when prompted. Do not place either plaintext value in `config.toml`.

Diagnose the separate Cloudflare origin policy with `sudo vwctl doctor --json`.
If its findings require a refresh, separately authorize the existing owner to
fetch validated ranges and change the host filter, then verify the result:

```bash
sudo vwctl edge refresh
sudo vwctl doctor --json
```

### Automatic DNS and local health

Every five minutes, `vaultwarden-oci-health.service` checks local health and a **separate** `vaultwarden-oci-dns.service` synchronizes DNS. DNS/API outages do **not** fail the local health check. Temporary DNS HTTPS failures are retried and the first **two consecutive timer failures** are deferred; the third fails the DNS unit and triggers its `OnFailure` hook. Invalid record shapes, permissions, proxy state and read-back errors fail immediately. A successful DNS run clears the transient counter. Email is only sent if an optional HTTPS operational provider is configured; otherwise the notification hook skips email. Daily maintenance separately refreshes the Cloudflare origin policy.

**Expected success:** the secrets transaction validates, restart succeeds, and edge/trusted-proxy/admin doctor checks show either protected admin access or the deliberate closed/disabled state. **On failure:** the validated editor leaves the previous authority intact; do not bypass the origin filter or remove only one admin secret to obtain green status.

## CrowdSec and Cloudflare remediation

The supported CrowdSec path restores the useful earlier-product detection breadth without restoring its competing Docker-firewall ownership. `vwctl crowdsec setup` installs and manages:

- the CrowdSec Security Engine;
- `crowdsecurity/caddy`, `crowdsecurity/linux`, `crowdsecurity/iptables`, and `Dominic-Wagner/vaultwarden` Hub collections;
- acquisition of Caddy access logs, Vaultwarden security logs, Ubuntu `ssh.service`, and kernel/firewall journal events;
- the Cloudflare Worker bouncer for locally generated proxied web decisions;
- the nftables firewall bouncer for broad/community/list decisions on **host INPUT only**.

The Cloudflare Worker is intentionally limited to exactly `only_include_decisions_from: ["cscli", "crowdsec"]`. Broad CAPI/community/list decisions stay off the Worker/KV path and are consumed by the host firewall bouncer instead. `crowdsec.cloudflare` can report `PASS` only when the active Worker invocation is bound to a policy attestation containing that exact source set and a digest of the exact base/local config files it started from. Editing the config after start, starting the service outside the supported `vwctl` flow, or carrying an attestation across a new systemd invocation therefore fails the check.

The firewall bouncer is intentionally constrained to the nftables `input` hook. It must not own Docker `forward` or `DOCKER-USER`; the existing Cloudflare-only origin filter remains the single owner of published container ingress.

First setup or a deliberate reconfiguration is:

```bash
sudo vwctl crowdsec setup
sudo vwctl crowdsec status
sudo vwctl crowdsec remediation-start
```

`crowdsec setup` leaves the Cloudflare Worker boot-disabled and clears any prior Fail Open confirmation because a new remediation invocation must be explicitly authorized. `remediation-start` starts the Worker only through the supported one-shot token path and records the current invocation/config policy attestation before returning success. The upstream **daemon** deletes and recreates its Worker/Routes after a stop; Cloudflare defaults new Routes to **Fail Closed**. This is particularly disruptive on the Workers Free plan if a request quota is reached.

**Cloudflare Free opt-in (experimental API field):** For an explicitly authorized new invocation, use:

```bash
sudo vwctl crowdsec remediation-start --auto-fail-open
sudo vwctl crowdsec status
```

For an **already running, policy-attested** invocation, do **not restart it** just
to set the mode. An unsupported manual start has no valid source-policy
attestation; diagnose that state through `sudo vwctl guide security` instead of
using Fail Open confirmation to bless it:

```bash
sudo vwctl crowdsec ensure-fail-open
sudo vwctl crowdsec status
```

These commands use the existing root-only SOPS `cloudflare_remediation_token`, discover the configured Cloudflare zone, require exactly one `<configured-domain>/*` Route attached to the exact CrowdSec Worker script, and reject unrelated/ambiguous Routes. If the Route is already Fail Open, they only read it. Otherwise they issue one bounded Cloudflare Route `PUT` carrying `request_limit_fail_open: true`. They then independently `GET` the **same Route ID** and require a literal Boolean `true` before recording a root-only confirmation bound to the **current** systemd invocation and local-only CrowdSec policy. Starting with **rc.15**, a Cloudflare API acknowledgement followed by a temporarily stale `false` GET is handled with **up to 12 read-only direct GETs** (three-second bounded intervals), requiring **two consecutive** `true` results for the same Route ID, pattern and Worker script. This is **not a second PUT** and never restarts the Worker or masks an absent/unsupported API field; after the bounded window, it remains a HOLD with no confirmation. The rc.14 initial GET-after-PUT path could return exit 1 while Cloudflare eventually converged to true; this is distinct from the upstream verified SIGTERM exit-1 normalization.

**Compatibility warning:** Cloudflare returns this flag in its API today but it is absent from the public Workers Routes OpenAPI request schema; upstream CrowdSec's proposed implementation is not yet merged. No assumption that the field will remain supported is permitted. If Cloudflare stops returning/accepting it, the command exits nonzero, keeps the Worker running **unconfirmed**, and must not falsely mark `crowdsec.cloudflare` PASS. Do not retry `remediation-start` after that failure while the Worker is active. Use the dashboard manual fallback and confirm the same current invocation:

```bash
# In Cloudflare's Worker Routes settings: set the newly created
# CrowdSec Route(s) to Fail Open, and visually verify the result.
sudo vwctl crowdsec confirm-fail-open
sudo vwctl crowdsec status
```

Without `--auto-fail-open`, the existing `remediation-start` workflow stays manual. The package Worker itself **remains boot-disabled**; this command does not enable any systemd timers or mutate Cloudflare DNS. The API-readback confirmation proves Route state **at the time of that GET**, not continuous future Cloudflare configuration. Recheck after each new Worker invocation, route replacement or provider policy change. No public LAPI, unsupported browser-session automation, token in argv/environment, or paid Cloudflare plan is required.

**Explicit opt-in boot re-arm:** Use `sudo vwctl guide security` to review the
current Worker invocation, local-only attestation, recorded Fail Open evidence,
optional boot enablement and last observed outcome. To deliberately permit
one-shot re-arm after future reboots, the current Worker must be healthy and
confirmed. The owner also performs a GET-only independent check of the exact
managed Route and experimental Fail Open field before enabling the existing
`vaultwarden-oci-crowdsec-boot.service`:

```bash
sudo vwctl crowdsec boot-enable --yes  # future boots only; never --now
systemctl is-enabled vaultwarden-oci-crowdsec-boot.service
```

To disable future reconciliation without stopping the current Worker:

```bash
sudo vwctl crowdsec boot-disable --yes
```

On a later boot, systemd waits for the CrowdSec engine, network-online and mounted dedicated data volume before running one `/opt/vaultwarden-oci/current/vwctl crowdsec boot-reconcile` attempt. If the Worker is cleanly inactive, it uses the existing token-gated `remediation-start` and exact local-only attestation, then applies and independently verifies Fail Open for the **new** Cloudflare Route. If already active and properly attested, it verifies the existing Route without another start. The boot unit is **oneshot, without auto retries** and has OnFailure notifications. An unexpectedly `failed` or active-but-unattested Worker, absent data device, missing CrowdSec engine/firewall bouncer, unsupported provider API field, missing/ambiguous Route, or changed invocation **fails the unit**; operators must inspect it. The upstream Worker remains `UnitFileState=disabled` and `Restart=no`: the opt-in boot one-shot, not the bouncer's own Restart policy, is the single start owner.

```bash
systemctl show vaultwarden-oci-crowdsec-boot.service --property=ActiveState,Result,UnitFileState,ExecMainStatus
sudo vwctl crowdsec status
sudo vwctl doctor --json
```

For an **intentional stop**, prefer the supported `sudo vwctl crowdsec remediation-stop`. Upstream CrowdSec's `HandleSignals` treats SIGTERM as an error and can terminate with exit status `1` even after successful Cloudflare Route cleanup. This owner first verifies the exact current confirmed Route and invocation, then issues **one** systemd stop, proves no running process / no automatic restart, independently verifies that the prior Cloudflare Route was removed, and **only then** runs `systemctl reset-failed` for the specific Worker unit if it ended with the recognized `exit-code 1`. Unknown exit statuses, unexpected restart or incomplete provider cleanup remain visible as FAIL: there is deliberately **no** global `SuccessExitStatus=1` workaround, and crashes are not normalized.

Disable unattended re-arm if desired with `sudo vwctl crowdsec boot-disable --yes`
after reviewing that separate change; the current Worker remains running and the
upstream bouncer remains boot-disabled. This boot service is independent of
`vaultwarden-oci.target` and does not prove production automatic Caddy/Vaultwarden
startup or the four scheduled operations; verify those separately for your deployment.

A healthy final state has four CrowdSec doctor checks: `crowdsec.engine`, `crowdsec.hub`, `crowdsec.firewall`, and `crowdsec.cloudflare`, all `PASS`. The firewall bouncer should be active/enabled; the Cloudflare Worker should be active for the current explicit invocation but remain disabled at boot.

Normal day-2 commands remain:

```bash
sudo vwctl crowdsec status
sudo vwctl crowdsec decisions
sudo vwctl crowdsec unban 203.0.113.7
```

`cloudflare_remediation_token` must carry the Worker/KV and read permissions documented in [Cloudflare tokens](CLOUDFLARE-TOKENS.md). The appliance discovers Cloudflare Account ID and Zone ID and generates the Cloudflare Worker's local LAPI credential. For the host firewall bouncer, `vwctl crowdsec setup` creates a separate `vaultwarden-oci-firewall` LAPI credential only after the CrowdSec engine is healthy and writes that key plus the loopback LAPI URL into the root-only `.yaml.local` override. The package-owned base firewall-bouncer config remains unchanged, so package upgrades retain ownership of package defaults while the appliance owns its narrow credential/policy override.

**Expected success:** engine, required Hub collections, host-input firewall remediation, and explicitly armed Cloudflare remediation all report healthy state. **On failure:** inspect the named CrowdSec doctor check, `systemctl status crowdsec.service`, `systemctl status crowdsec-firewall-bouncer.service`, and the Cloudflare Worker service before changing firewall policy. Never add the CrowdSec firewall bouncer to Docker `FORWARD`/`DOCKER-USER` to make a check green.

## Notifications and email tests

`sudo vwctl guide notifications` shows current configuration separately from
historical operational delivery, opens the existing validated editors only
after consent, and offers distinct operational-route and direct SMTP tests.
The guide displays the recipient/route and requires `SEND`; a changed config
or SOPS document invalidates that reviewed send. A successful transport result
is followed by a separate mailbox acknowledgement. Missing acknowledgement
is incomplete evidence and never causes an automatic resend. Direct SMTP
acceptance does not populate operational-provider history or enable alerts.

**Vaultwarden application mail** uses `[smtp]` and encrypted SMTP credentials for invitations, account verification and email 2FA. The direct SMTP test shares this configuration and always validates TLS certificates and hostnames.

**Automatic failure alerts** are **optional**. They require `[notifications]` with a built-in **HTTPS email provider**, recipient and encrypted `email_api_token`. **SMTP alone does not activate systemd alerts**. The provider API is primary; authenticated SMTP is only a fallback for classified temporary failures. There is no durable mail queue. See [Configuration](CONFIGURATION.md#optional-automatic-failure-alerts) for a working example.

```bash
sudo vwctl notification test          # Real operational-route email
sudo vwctl notification test --smtp   # Real direct SMTP email
sudo vwctl doctor --json              # notification.* checks
journalctl -u 'vaultwarden-oci-notify@*' --no-pager --lines=100
```

If the operational route is unconfigured, the first test cannot send via a provider and automatic failure hooks skip. A successful direct SMTP test does **not** mean alerts are enabled. CyberPersons 503 qualifies as status-only transient, unlike 429 and 500. Permanent, TLS, authentication and ambiguous provider errors are not silently hidden with fallback.

Vaultwarden-only `smtp.embed_images` and `smtp.accept_invalid_*` do not weaken the appliance's direct-SMTP TLS checks. A Vaultwarden Admin-panel SMTP test returning HTTP 429 plus a JavaScript JSON parse error can be a Caddy rate-limit response rather than SMTP rejection.

### Automatic exceptions and continuing reminders

When operational notifications are configured, the existing scheduled health
path observes local backup verification receipts using the same 36-hour
freshness threshold as status. A missing, stale, invalid or failed local
receipt needs attention. Configured offsite protection is assessed separately,
and only a receipt for the exact saved destination applies. Deliberate
local-only policy is not an offsite failure. This observation does not contact
rclone or a cloud provider, create a backup, decrypt an archive or prove that a
remote object still exists.

The health owner releases its mutation lock before requesting the existing
notification service. That service reads the current policy and receipts
again before deciding what to send. Its notification result does not change
the local-health exit code or turn stale backup evidence into an application
outage. A genuine health or DNS failure retains its independent existing
failure hook. There is no additional timer, daemon or mail queue.

For backup freshness and the supported scheduled-unit failure events, a new
exception, escalation or changed policy scope can send immediately. Repeated
observations of the same exception are suppressed for 24 hours from the last
attempt. The next eligible observation or event after that window can send a
continuing reminder. A failed attempt also starts the window, preventing an
unavailable mail route from being retried every five minutes; the failed
outcome remains a failure, not successful delivery. Each actual attempt still
uses the existing bounded HTTPS retry and eligible SMTP fallback policy.
Explicit operator tests keep their original behavior and consent.

Service-failure suppression tracks the unit and current configuration. A
changing diagnosis within one continuously failing unit remains within that
unit's episode; use the current troubleshooting view for its individual
diagnostic findings. Local and offsite backup freshness use separate issue
identities and severity. Distinct issues can deliver concurrently: the short
state lock is released before a network attempt, and its completion updates
only the matching attempt's metadata.

Positively established recovery clears that exception's suppression history;
a recurrence can therefore send immediately. Missing or unknown evidence
does not prove recovery. Generic/lifecycle events outside the supported
suppression set retain their existing delivery behavior. A 24-hour policy is
not a new scheduler: a unit that produces no further eligible event is not
promised a new reminder exactly 24 hours later.

Messages identify the affected scope, observed evidence, impact, prerequisites
and supported next action. They omit raw journal content, credentials and
recovery object destinations. A transport success remains acceptance by that
transport, not independent mailbox confirmation. Review the notification
journal for suppressed attempts, unavailable evidence or delivery failure:

```bash
journalctl -u 'vaultwarden-oci-notify@*' --no-pager --lines=100
sudo vwctl guide troubleshoot
```

## Backups, offsite copies, and restore

The enabled `vaultwarden-oci.target` schedules a daily `.vwrec` at **03:15 server-local time** plus up to 15 minutes random delay. A local encrypted recovery point is always created on the dedicated data volume at `/var/lib/vaultwarden-oci/backups/`. **If** the optional `[backup] remote` is configured, that **same** job then uploads to rclone and independently re-downloads/compares SHA-256 before recording offsite success. Unconfigured systems continue to run local-only. A configured unreachable remote fails the job, without discarding the local artifact; the normal failure-notification rules apply.

| Task | Command |
| --- | --- |
| Set up root's cloud remote | `sudo rclone config` |
| Guided saved offsite setup | `sudo vwctl recovery offsite configure` |
| Headless saved offsite setup | `sudo vwctl recovery offsite configure --remote 'offsite:Vaultwarden-OCI'` |
| Check saved destination and connectivity | `sudo vwctl recovery offsite status` |
| Disable scheduled publication without deleting backups | `sudo vwctl recovery offsite disable` |
| Create backup now (uses saved destination if enabled) | `sudo vwctl backup` |
| Override remote for one backup only | `sudo vwctl backup --remote 'another:folder'` |
| List local and configured remote recovery points | `sudo vwctl recovery list` |
| Recursively list backups beneath a Box/root folder | `sudo vwctl recovery list --remote 'bw-backup:bw-backup'` |
| Verify a chosen recovery point with the offline key | `sudo vwctl recovery verify --from-remote 'offsite:folder/recovery-REPLACE_ME.vwrec'` |
| Guided local/remote restore | `sudo vwctl restore` |
| Explicit local/remote restore | `sudo vwctl restore --file /secure/recovery.vwrec` (terminal requires typed `RESTORE`) |
| Headless explicit restore consent | `sudo vwctl restore --file /secure/recovery.vwrec --identity /secure/offline-age-key.txt --confirm RESTORE` |
| Check scheduled jobs and failures | `sudo vwctl timers` and `journalctl -u vaultwarden-oci-backup.service --no-pager --lines=100` |

**Local and remote publication happen in one job.** Once `sudo vwctl recovery offsite configure` saves an explicit destination, *every* ordinary `sudo vwctl backup`—including the daily timer—creates one local encrypted archive and then uploads and verifies that same archive to that destination. Dashboard **Backup now** uses this same command; the separate **one-time alternate remote** choice does *not* save a destination for future backups. If the saved destination is empty, every backup is local-only even when root's rclone credentials exist. Restoring a historical configuration can re-enable a dangerous short retention period or disable publication; review `sudo vwctl recovery offsite status` before letting timers resume.

The recovery picker lists local backups or, for the remote option, **all `.vwrec` recovery points in the selected rclone folder and its subfolders**. All interactive restore sources require an exact final `RESTORE` confirmation *after* selected-point Age/SOPS/manifest preflight; choosing a backup does not stop services, disable timers, or alter live state. Enter a parent such as `bw-backup:bw-backup` rather than each nested folder. The list shows each complete object path for unambiguous selection, including duplicate filenames in separate directories. Remote inventory is read-only: pruning and routine publication remain scoped to the configured folder itself, not recursively to its descendants. The encrypted `.vwrec` and separate encrypted recovery-kit ZIP remain distinct. Remote publication first refuses an already-existing object filename, then uses rclone copy with `--ignore-existing` and `--immutable`, followed by independent checksum verification; it **never syncs**. An existing-name collision fails the backup job while retaining its new verified local archive. These protections are not a substitute for provider-enforced object locking against other writers. Automatic retention is disabled by default: `local_retention_days = 0` and `remote_retention_days = 0`. Positive values in the `[backup]` table prune only expired `.vwrec` files after the current backup has fully succeeded; remote retention waits for read-back verification and does not run for a one-time alternate `--remote`. Credential-kit upload or recovery-key verification is not implied. The root rclone configuration is **not** in the recovery archive. The explicit preview-and-confirm `vwctl recovery prune` remains available for deliberate remote count-based cleanup. Automatic and explicit retention verify dedicated storage under the mutation lock before interpreting recovery state, after inventory enumeration and before deletion. Storage loss or identity drift blocks further deletion and fails the operation; prior successful deletions are not rolled back. See [Recovery](RECOVERY.md) and [Troubleshooting](TROUBLESHOOTING.md).

## Timers and automation

systemd owns scheduling. The enabled `vaultwarden-oci.target` wants the health, backup, maintenance, and update-check timers. Every five-minute health activation starts the local health service and independently pulls in the DNS synchronization service; they do not share a failure result.

```bash
sudo vwctl guide automation
```

The advanced command below is an **alternative** after reviewing the saved
backup/retention policy and recurring-DNS impact and explicitly consenting to
activation. Do not run both activation commands:

```bash
sudo vwctl automation enable --yes
```

Observe activation and execution evidence separately:

```bash
sudo vwctl timers
sudo vwctl timers --json
sudo vwctl automation status --json
systemctl list-timers 'vaultwarden-oci-*'
```

`vwctl timers` checks the triggered services too, so a waiting timer cannot hide a previously failed run.

`vwctl automation status` additionally displays the reconciled invocation
history below, and its JSON form exposes each job's evidence. Its exit 0 requires
persistent activation and fresh completion of the required jobs. Missing,
stale, deferred or failed evidence returns exit 1 with HOLD or FAIL explained.
The older `timers` command retains its activation/result exit contract.

Activation verifies storage, recovery-guard absence, healthy local foundations,
trusted loopback HTTPS, current local recovery evidence and DNS matching this
origin. It checks these prerequisites independently of final readiness, so
missing job history does not prevent enabling scheduling for the first time.
It enables the persistent target and starts all four timers, including an
individually stopped update-check timer. It does not enable optional Worker
boot reconciliation. Activation can immediately dispatch a persistent job;
review offsite and positive-retention policy before giving consent.

To isolate scheduling before guided recovery:

```bash
sudo vwctl automation suspend --yes
sudo vwctl timers --json
```

Suspension disables and stops the target and every timer, including the
independently installable update-check timer, and disables future optional
Worker boot reconciliation. It leaves the application and current Worker
running. It waits up to 120 seconds for in-flight jobs and queued DNS/lifecycle
work without stopping or killing them. A longer-running backup produces a
visible incomplete result; let it finish and verify suspension again. Existing
failed results remain visible. Guided restore still performs its own isolation
checks, and successful validation/restore never resumes automation. Explicit
activation and suspension are serialized by one volatile control lock; they
never retain the data-mutation lock while waiting for systemd job completion.
The common lock owner provisions the missing private volatile directory and lock
on first use after reboot; unsafe existing objects are refused, not repaired.

**Scheduled coordination:** health and maintenance wait at most 180 seconds
for the existing global mutation lock; backup waits at most 600 seconds. After
acquisition each rechecks storage, update guard, selected immutable source and
current config. Existing owners run once. There is no duplicate backup or
automatic retry of a failed upload. Health observes the completed mutation
boundary, including origin refresh and backup/update quiescence. A real paused,
stopped or unhealthy runtime, failed firewall policy, interrupted refresh or
expired wait remains a failure with the existing notification hook. Interactive
mutations retain immediate lock refusal. DNS is ordered after local health when
both are queued, without requiring health success. Scheduled DNS waits at most
60 seconds for the existing lock and rechecks the same foundations after
acquisition. Its separate exit-zero lock-deferral contract remains in effect
when that bound expires; deferred DNS is not completed provider work.

**Execution evidence:** active timers and persistent target enablement are
separate from service completion. The read model reconciles bounded journal
records with current systemd properties, keyed to service invocation and boot.
Newer failure, interruption or deferral outranks older success. Historical
success can survive oneshot unloading or timer isolation, while missing or
rotated evidence stays unknown. Each job exposes freshness, source release
relevance, boot scope and dispatch evidence. A manually started service is not
declared timer-dispatched; absent trigger metadata remains unestablished.
Freshness windows are 30 minutes for health/DNS, 36 hours for backup/maintenance
and 48 hours for update checks. Backup receipts independently describe current
saved policy and artifact evidence. Do not repeat a verified backup solely to
replace unloaded systemd properties; inspect its journal and existing receipt.

**Expected success:** target and four timers active, with separately established
fresh completion evidence. Historical or previous-boot success does not prove a
new reboot or current provider operation. **On failure:** inspect the named
service journal and notification evidence; do not reset failure state to make
readiness pass.

## Application updates

The guided application update reviews current evidence, prerequisites, the exact
candidate and the intended impact before asking for consent:

```bash
sudo vwctl guide update
```

`sudo vwctl update guide` opens the same authoritative human workflow. Opening
the guide does not apply an update. It keeps the single discovered, prepared
candidate through the consent boundary; the approved plan is not resolved a
second time against a potentially changed upstream release. Cancellation,
no-change, blocked prerequisites, failure and completed activation are distinct
outcomes. If the installed release changes during review, reopen the guide from
the newly selected release.

An old scheduled check can be stale or belong to an earlier installed version.
The guide labels that history and a new manual discovery separately. A missing
public stable project release means there is no stable candidate; a network or
malformed-catalog failure does not mean the appliance is current. A manual
check never replaces evidence of scheduled execution.

The original explicit CLI remains available:

```bash
sudo vwctl update check
sudo vwctl update apply
```

The updater discovers/stages exact immutable content before downtime where practical, verifies a pre-update `.vwrec`, activates the immutable release, and health-gates it. A recovery snapshot briefly pauses/unpauses the running containers for consistency; the updater allows only a bounded Docker-health recovery window afterward. Unrelated failures still fail closed immediately. If candidate runtime activation may have changed persistent state, it refuses to pretend a binary-only rollback restored data; the verified pre-update recovery point is the downgrade boundary.

For a failed update with a valid recovery-required guard, use:

```bash
sudo vwctl guide update-recovery
```

The guide reads the recorded predecessor, candidate, recovery artifact and
SHA-256, validates those bindings, and uses the existing secure offline-identity
chooser. It rechecks the transaction before preparation and while holding the
mutation lock. A conflicting or changed guard must be investigated, not
overwritten. A wrong key, cancellation or failed verification does not authorize
live replacement. Successful recovery restores application data, release
selection and matching units, proves predecessor health, and only then removes
the matching guard.

If `current` is quarantined, the ordinary launcher and console may be
unavailable. Use the **exact installed candidate path recorded by the updater**:

```bash
sudo '/opt/vaultwarden-oci/releases/<recorded-candidate>/vwctl' update recover
```

Replace the placeholder only with that recorded candidate; do not choose an
arbitrary release. This terminal-only recovery entrypoint validates its installed
source and the active guard. It does not make an unrelated source checkout safe
to run or provide a manual symlink/guard-clearing shortcut; the existing coherent
rollback owner remains responsible for release selection and guard changes. The original
explicit `update rollback` grammar remains available for a recorded transaction;
see [Update recovery](RECOVERY.md#update-recovery-boundary).

An update that changes the Cloudflare Worker decision-source contract may deliberately stop **before** creating the recovery point. In that case the candidate re-arms the Worker under the required local-only policy, invalidates the previous invocation's Fail Open confirmation, and prints an `ACTION` telling the operator to set every newly recreated Worker Route to **Fail Open** and run `sudo vwctl crowdsec confirm-fail-open`. After confirming the new invocation, rerun the **same installed `vwctl update apply` command**. Do not substitute a candidate checkout, run `crowdsec setup`, reuse the old Fail Open confirmation, or bypass this stop.

A narrowly supported predecessor transition may print one additional pre-recovery `ACTION` after that prerequisite is healthy: the exact validated target update controller has been staged and the same `sudo vwctl update apply ...` command must be rerun. At this boundary `/opt/vaultwarden-oci/current` and the running appliance still select the predecessor. Only installed `vwctl update ...` is temporarily routed through the exact staged target controller so the retry can use target-owned update safety logic; `vwctl status`, `doctor`, lifecycle, CrowdSec, and every other command continue to execute from the selected predecessor. Do not edit `/usr/local/bin/vwctl`, switch `current`, invoke the candidate checkout, or remove the root-only handoff state manually. Successful target selection restores the normal `/usr/local/bin/vwctl -> /opt/vaultwarden-oci/current/vwctl` launcher automatically. A failed recovery/update leaves the handoff in place so the same supported update can be retried without patching immutable predecessor code.

The broader host CrowdSec package/Hub/acquisition/firewall transition is not allowed to occur until the target-owned retry has created and verified the pre-update recovery point. An explicitly tested supported-predecessor transition may then install a host dependency required by the target appliance security/runtime contract. This is a narrow compatibility exception, not ordinary Ubuntu maintenance: it happens only after candidate prevalidation and verified recovery, does not include a kernel upgrade or reboot, and its host package/security-control changes are **forward-only state outside `.vwrec` rollback**. If later candidate activation fails and the application is coherently rolled back, the rollback restores application data, release selection, application systemd units, and update guard state; it does not uninstall or downgrade that compatibility dependency. Leave the retained host controls in place, require the predecessor to remain healthy with the Worker still local-only and Fail Open confirmed and the firewall still INPUT-only, then retry the same supported target update. Do not manually remove the dependency to make the host look like its pre-update package set.

### Public release compatibility and authenticity

The initial stable release supports **fresh installation only**. The authenticated
`release-predecessors.json` matrix is deliberately empty. Historical prereleases,
development snapshots and `*.latest.*` snapshots have no promised in-place
public upgrade path, even where semantic version ordering would otherwise offer
one. Preserve and independently verify a recovery artifact using its matching
reviewed recovery implementation. The renamed development DNS credential
is not a public upgrade or direct historical-archive migration path; follow
the bounded [development-only rename](CONFIGURATION.md#development-only-dns-credential-rename)
only where appropriate. Do not patch the old updater.

Historical installed controllers may still offer a numerically newer stable
release before understanding its policy. The first stable candidate itself
refuses stable update preparation and activation (including stable-based
`--use-latest` snapshots), before candidate-owned preparation operations.
This does not retrospectively authenticate downloads or prevent arbitrary old
controller behavior before the candidate interface is called. Never attempt a
public upgrade from a historical snapshot. The candidate-side refusal is a
fresh-install-only safeguard, not a substitute for the installed controller's
independent artifact verification. A future explicitly supported transition
must qualify both sides and implement candidate-side admission with the
verified predecessor context; adding a matrix row alone is insufficient.

For a future direct public update, the target must explicitly declare the stable
predecessor version, architecture and SHA-256 fingerprint of its entire installed
immutable release (canonical manifest, filenames, bytes, modes and directories).
An absent or mismatched row is not eligible. ARM64 requires native validation;
AMD64 remains best effort. A future declaration requires independent successful
native transition and rollback evidence, including installed dependencies, prior
controller and recovery compatibility. The updater refuses missing Python YAML
support before pre-recovery candidate execution and does not install host
packages automatically for this policy.

The installed updater independently authenticates the newest stable release
using the fixed project's GitHub HTTPS API. It requires an immutable release,
a direct commit tag, a complete recomputed Git tree and exactly one uploaded
`vaultwarden-oci-source.tar.gz` asset with an independently obtained SHA-256 and
size. The complete archive inventory, modes and blobs must match that Git tree
before extraction; no auto-generated tarball or fallback to an older release
is accepted. The release commit, tree and archive digest are displayed with
the plan. This is GitHub repository/platform trust, not an independent publisher
signature.

Public `vwctl update ... --use-latest` is not eligible under the tested
predecessor policy. The explicit fresh-install `setup.sh --use-latest` choice
and gated developer/test source freeze remain distinct. The update-check timer
checks/notifies automatically; application **apply** remains operator-driven.

**Expected success:** check reports a coherent candidate/no-update state; apply may stop at an explicitly described prerequisite/handoff boundary, and the final apply ends with exact active version plus healthy status/doctor. If the candidate reports a pre-existing Vaultwarden Admin config transition, existing Admin policy remains effective until the separate explicit reconciliation described above. **On failure:** follow the updater's recovery/rollback message; do not manually repoint either `current` or `/usr/local/bin/vwctl`. If a supported compatibility dependency was already installed, do not manually remove it after application rollback; verify predecessor health and retry the supported target update.

## Ubuntu package updates and reboot-required state

Routine host package maintenance is deliberately separate:

```bash
sudo vwctl guide host-maintenance
sudo vwctl guide reboot
```

The maintenance guide explains that refreshing apt indexes contacts Ubuntu
repositories and changes their local cache; it requires a deliberate decision
before that check. Package installation has its own approval and creates the
required application recovery point before the existing package owner runs.
Storage, selected release and recovery protection are checked again at the
mutation boundary; a changed prerequisite requires a fresh review.
The displayed apt simulation is a preview, not a frozen operating-system package
transaction; repository indexes can change before the separately approved apply.
Both preview and execution use `apt-get --with-new-pkgs --no-remove upgrade`,
which permits new dependencies (including versioned kernel packages) but
forbids removals. Apply refreshes and repeats the no-removal simulation under
the mutation lock before installing packages. An unavailable, contradictory
or removal-containing preview blocks package installation.
Review host security status as part of regular maintenance. On an
Ubuntu Pro-capable host, `sudo pro security-status` can distinguish standard
security updates from ESM updates. Even this dependency-allowing upgrade may leave held or phased
packages or security updates requiring additional coverage. Identify and
review those separately; neither an empty dependency-allowing upgrade preview nor a
passing application Doctor establishes complete host security clearance.
Do not enable Ubuntu Pro or remove required appliance packages automatically.
A kernel upgrade or required reboot remains a separate administrator decision.
Type `REFRESH` only for the index refresh/simulation and `HOST-UPGRADE` only for
the package operation. A failed or interrupted package operation may leave
partially changed Ubuntu state and requires package diagnostics. If the only
reported error is that another mutating vwctl operation holds the lock, and
package installation has not begun, wait for that operation to finish, review
host health and run the maintenance guide again. Never delete the lock, kill
its owner or automatically retry a partially applied package transaction.

The explicit CLI forms remain:

```bash
sudo vwctl host-upgrade check
sudo vwctl host-upgrade apply
```

The narrow supported-predecessor compatibility dependency described above does not turn application update into a general host-upgrade path. Application recovery does not roll back apt/kernel changes. The appliance never auto-reboots; dashboard/status surface `/var/run/reboot-required` and the administrator chooses when to reboot.

Use the reboot guide before and after an independently chosen reboot. Review
dedicated storage, recovery protection, runtime/doctor, persistent scheduling
and the optional Worker boot opt-in. Preserve the pre-reboot boot ID for the
post-reboot comparison. After reconnecting, verify a different boot ID, current
runtime/security, the new Worker's invocation and its applicable Fail Open
evidence, and completed jobs from the current boot. An old success receipt, an
active timer or a disabled optional boot unit cannot prove a new invocation.
The guide does not reboot, enable schedules, re-arm the Worker or modify provider
state. Its local recorded Fail Open evidence is not a new Cloudflare API readback.
Missing current-boot completion remains HOLD without repeating backups solely
to produce fresh history. If optional Worker boot reconciliation is disabled,
review the manual re-arm plan or separately choose the supported opt-in before
proceeding; the guide does not enable it. Follow the separate security/automation guides when an observed problem
requires an explicitly authorized change.

**Expected success:** package outcome and reboot requirement are reported truthfully. **On failure:** use normal Ubuntu package diagnostics; do not use `.vwrec` as an apt rollback mechanism.

## Troubleshooting

For failures, use the symptom-oriented [Troubleshooting guide](TROUBLESHOOTING.md). It starts from the observed problem, gives safe diagnostics, explains what the result means, names the supported correction, and ends with a verification step.

A good first triage is:

```bash
sudo vwctl status
sudo vwctl doctor --json
sudo vwctl timers
systemctl --failed --no-pager
```

Do not use broad Docker cleanup, bypass dedicated storage or the Cloudflare origin filter, delete state, or manually repoint the active release to make a check green. Use `sudo vwctl support-bundle` when you need a bounded sanitized diagnostic artifact.

## Where things live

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
| Expected storage identity | `/etc/vaultwarden-oci/storage-identity.json` |
| Dedicated persistent data mount | `/var/lib/vaultwarden-oci` |
| Historical Vaultwarden Admin config during bounded reconciliation | `/var/lib/vaultwarden-oci/data/config.json` |
| Legacy Admin reconciliation marker | `/var/lib/vaultwarden-oci/state/legacy-admin-config-finalized.json` |
| Vaultwarden CrowdSec security log | `/var/lib/vaultwarden-oci/vaultwarden/log/vaultwarden.log` |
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
| Installed systemd units | `/etc/systemd/system/vaultwarden-oci*` |

The offline recovery private identity and recovery-kit ZIP passphrase do **not** belong in persistent server paths. During terminal-driven first-run setup only, a generated offline identity may temporarily exist under root-only volatile `/run/vaultwarden-oci`; successful handoff must remove it.

An unresolved ordinary restore transaction is a recovery-required operational
boundary, not a routine warning. Runtime activation, scheduled work and backup
retention are inhibited. The existing readiness guard check also reflects this
state; it is not an instruction to use the failed-update rollback workflow.
Keep services stopped and use the explicitly consented reconciliation described
in [Recovery](RECOVERY.md#interrupted-ordinary-restore-durable-reconciliation).
The command never automatically activates runtime or automation.
