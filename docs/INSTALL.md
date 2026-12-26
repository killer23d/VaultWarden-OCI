# Install VaultWarden-OCI

This is the **first-time, interactive installation** guide. Follow Steps 1–4
and the installed first-start guide. Steps 5–7 are advanced equivalents; do
not repeat them after completing the guided workflow. The installer handles Docker, Caddy, CrowdSec, SOPS, Age, and other dependencies. You do not need to configure those components by hand. SOPS metadata inspection uses Ubuntu’s native `python3-yaml` package, installed and verified by setup.

## 1. Prepare the server and accounts

| You need | What to prepare |
| --- | --- |
| Ubuntu | Fresh **24.04 LTS or 26.04 LTS**, `amd64` or `arm64`, sudo access and Internet |
| Separate data disk | A non-boot disk or ext4/xfs filesystem for vault data |
| Cloudflare | Your domain, a **Proxied** IPv4 A record, and **two** API tokens |
| SMTP | Server hostname, port, security mode, allowed sender address, username and password |
| Recovery storage | A safe place **off the server** for a recovery-kit ZIP and another safe place for its passphrase |

**OCI network prerequisite:** For an OCI-hosted appliance, follow [Cloud Shell and private-only SSH](OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md) **before first start**. Configure private SSH via approved Private Network Access, verify it first, and ensure no effective public TCP22/80 ingress or unexpected NSG/list rules. OCI public TCP443 alone is not proof of Cloudflare-only origin protection. Never edit a shared default security list simply to close SSH on one VM.

**Disk safety:** Setup refuses production storage on the boot disk. Formatting the wrong separate disk can still destroy its contents. **Check the device name and size before confirming.**

A few terms: **A record** means hostname-to-IPv4; **Proxied** means Cloudflare's orange cloud; **DNS sync / DDNS** keeps that *existing* A record's address current; **offline Age identity** is the private key you keep off the server for recovery.

## 2. Prepare Cloudflare DNS and tokens

In Cloudflare DNS, create or confirm a record like this:

| Field | Example |
| --- | --- |
| Type | `A` |
| Name | `vault` (for `vault.example.com`) |
| Content | Your server's public IPv4, or the old origin's IPv4 during a planned move |
| Proxy | **Proxied** (orange cloud) |

There must be **exactly one A record** for the final vault hostname, with **no explicit AAAA record**. The updater does not create records, enable the proxy, or publish IPv6. If you are replacing an existing server, **do not move the A record to the new IP until the new app starts**.

**Worker routing:** Cloudflare's CrowdSec Worker **Route** is a filter in
front of the intended Caddy origin. A **Worker Custom Domain**, however,
makes the Worker itself the origin; it is not automatically a route to
Vaultwarden. For a new site, verify the final matching DNS/Worker path
and avoid an unintended Worker-owned hostname that cannot be maintained
by the appliance's single-A-record updater. Wildcard/route presence
alone is not proof of an unsafe path: confirm the effective target.
See [Security](SECURITY.md) and, for OCI, [the private access guide](OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md).

Create **two separate Cloudflare user API tokens** using [Cloudflare tokens](CLOUDFLARE-TOKENS.md):

- `cloudflare_dns_token` — Zone / Zone / Read and Zone / DNS / Edit on your zone; used for Caddy certificate challenges **and DNS updates**.
- `cloudflare_remediation_token` — separate, broader CrowdSec Worker token; required for the standard first-run security setup.

The appliance discovers Cloudflare Zone ID and Account ID itself. It also generates its local CrowdSec bouncer credential; you do not need to supply those.

Prepare an authenticated SMTP account. Use `starttls` for a provider's port 587 or `force_tls` for implicit TLS on 465, as your provider instructs. Make sure your chosen sender address is allowed. Operational HTTPS failure notifications are **optional**, not part of basic SMTP setup.

## 3. Download the correct code and identify the disk

**Source selection matters.** Install only from a separately approved immutable
release tag or reviewed commit. Do not use the moving default branch or a
`--use-latest` dependency override as an approved release.

Before installing the appliance, bring the fresh Ubuntu host's security
packages up to date. In its terminal, refresh the signed package indexes and
review the simulated transaction:

```bash
sudo apt-get update
sudo apt-get -s --with-new-pkgs --no-remove upgrade
```

If the preview is appropriate for this server, apply the reviewed Ubuntu
updates (including new dependencies, such as kernel packages, without package removal) separately with `sudo apt-get --with-new-pkgs --no-remove upgrade`. Do not continue after a
failed or interrupted package operation. Review security updates, held-back
packages and any reboot-required notice. On Ubuntu Pro-capable hosts,
`sudo pro security-status` can help identify remaining security updates,
including ESM coverage; do not assume an unavailable ESM update is fixed or
automatically attach a subscription. Follow Ubuntu's supported maintenance
guidance for kernel or held-back updates. Check whether Ubuntu requests a reboot:

```bash
if [ -f /var/run/reboot-required ]; then
    echo 'Reboot required'
else
    echo 'No reboot required'
fi
```

If required, run `sudo reboot`, reconnect, and repeat the update review before installing VaultWarden-OCI. A fresh cloud image is not necessarily fully patched. Do not install over a failed package transaction. You do not need to patch individual container packages or Go libraries.

In the Ubuntu terminal, install Git and CA certificates:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
```

**Select the immutable software release**
(replace the placeholder with the actual reviewed and published release tag):

```bash
git clone --branch '<APPROVED_RELEASE_TAG>' --single-branch \
  https://github.com/killer23d/VaultWarden-OCI.git VaultWarden-OCI
cd VaultWarden-OCI
git rev-parse HEAD
git status --porcelain
```

Verify the resulting commit against the approved release record before
running `setup.sh`. A blank status output means the checkout is clean,
**not** that the candidate passed host acceptance. Check the exact pins in
`versions.toml`. For a reviewed commit rather than a tag, clone the
repository, run `git checkout --detach '<APPROVED_COMMIT_SHA>'`, and compare
`git rev-parse HEAD` to that full approved SHA. Do not run setup if the
identity or version pins differ. The first stable release has no supported
in-place public upgrade predecessor. Use a fresh installation and the
documented recovery procedure only for a compatible, independently verified
archive. Older development archives with the previous DNS secret schema
require their matching recovery implementation; direct restoration into this
candidate is not qualified.

Inspect storage **without changing it**:

```bash
findmnt -n -o SOURCE,FSTYPE,TARGET --target /
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID,MODEL
```

Compare the root/boot device with the separate disk. The installer will show plausible non-boot choices again.

## 4. Run interactive setup

For an interactive terminal, start with:

```bash
sudo ./setup.sh install
```

Setup prompts only for missing site arguments. Enter the DNS domain or exact
vault hostname, the exact public HTTPS URL, and the administrator/certificate
contact email. A blank response, EOF or Ctrl-C cancels this input step before
installation. Invalid site input is rejected before installation. Disk selection
and the separate adoption/formatting confirmations remain in the storage owner.

You may instead supply any or all site arguments explicitly; supplied values
are not replaced. For automatic, noninteractive and dry-run forms, supply all
three required site arguments as before. For example:

```bash
sudo ./setup.sh install \
  --domain example.com \
  --url https://vault.example.com \
  --email admin@example.com
```

`--domain` is the base domain or exact vault hostname, `--url` is the exact public HTTPS vault URL, and `--email` is your administrator/certificate contact. The URL host must equal the domain or `vault.<domain>`.

Follow the prompts in order:

1. **Disk:** select the separate volume. Approve adopting an existing ext4/xfs filesystem or, separately, confirm formatting a blank disk **only after checking the device**.
2. **SMTP config:** in the validated config editor, replace `smtp.invalid` with your SMTP host and set port, security and sender. This lives in `/etc/vaultwarden-oci/config.toml`.
3. **Encrypted secrets:** in the secrets editor, enter the two Cloudflare tokens and `smtp_username`/`smtp_password`. Keep the already generated admin credentials. The encrypted file is `/etc/vaultwarden-oci/secrets.sops.yaml`.
4. **Recovery kit:** if you did not supply an existing offline public recipient, interactive setup creates the offline recovery private identity temporarily, packs it into a **verified AES-256 ZIP**, and prompts for its passphrase and handoff. Keep the kit **off the server** and store its passphrase separately. After local export or SMTP acceptance, confirm the verified archive is accessible off-host and type `SAVED` before the temporary private identity is removed. SMTP acceptance alone does not establish mailbox receipt. If acknowledgment is declined or interrupted, secure the retained private identity before rebooting.

Setup prepares a root-owned, mode-0700 recovery directory at `/var/lib/vaultwarden-oci/backups` on the verified data volume. This lets a replacement host verify an off-host archive before its first backup. For a lost server, continue with [lost-server recovery](RECOVERY.md#lost-server-disaster-recovery) before any activation.

Setup may finish successfully while the **vault is still stopped**. Continue with the installed guide:

```bash
sudo vwctl guide setup
```

**Expected result:** this shows the next readiness step and asks for
consent before a change. If it displays HOLD or FAIL, follow the named
action; do not enable automatic jobs until the guide permits it.
After a healthy first start, review the backup and recovery checklist in
[Recovery](RECOVERY.md).

Use one exclusive administrator session. The guide reads current state rather than maintaining a second workflow database. It never generates a replacement offline identity. On an already activated appliance it only reviews readiness. Before first-run mutations it verifies dedicated storage, the recovery guard boundary and inactive/disabled schedules. An uncertain or inconsistent state stops with HOLD.

The guide uses the existing validated credential editors. If a single exact protected transient setup identity remains, it offers verified kit export using that identity and cleanup only after explicit SAVED acknowledgment. If no transient copy remains, it asks for administrator confirmation of offline identity and encrypted-kit custody. This is an acknowledgment, not independent evidence of off-host storage. A real SMTP test and administrator mailbox acknowledgment are separate steps. It verifies CrowdSec and origin policy, then offers manual or explicit opt-in API-assisted Worker Fail Open confirmation without restarting an active Worker. After supported first start, it checks Doctor and trusted loopback HTTPS; if ACME is still pending, resume once TLS is available without restarting the healthy stack.

Only PUBLISH authorizes moving public DNS to the displayed exact plan. A changed plan requires renewed consent. The guide refuses remote publication or pruning and requires current local backup evidence before enabling schedules. ENABLE separately authorizes persistent systemd automation, whose health timer also launches DNS synchronization that can move public traffic. Final readiness can remain incomplete until scheduled execution is observed. Neither loopback verification nor local recovery receipts prove external network protection or disaster recovery. Use the equivalent documented manual steps below if needed. If a key handoff fails, **secure the exact transient key before reboot**; do not rerun with a new key for already-encrypted secrets. Generated-custody setup refuses to create another offline identity when configuration, encrypted secrets or a previous transient setup workspace exists. Continue with the existing identity and supported recovery-kit handoff; this refusal does not delete or regenerate any key. See [Recovery](RECOVERY.md#recovery-kit-export-and-first-run-handoff).

## 5. Review and validate settings

The installed `sudo vwctl guide setup` is the normal first-activation path. Sections 5–7 are the advanced exact-command reference, not a second required workflow to replay after the guide has completed. Resume the guide to observe current state rather than repeating successful mutations.

If setup did not already complete the editors (for example, when you supplied a pre-existing public offline recovery recipient), run:

```bash
sudo vwctl config edit
sudo vwctl secrets edit
```

| Encrypted SOPS field | First-install requirement |
| --- | --- |
| `cloudflare_dns_token` | Required for DNS/certificates |
| `cloudflare_remediation_token` | Required for standard CrowdSec Worker setup |
| `smtp_username`, `smtp_password` | Required for authenticated SMTP |
| `vaultwarden_admin_token`, `admin_basic_auth_password` | Generated; normally keep unchanged |
| `email_api_token` | Only if enabling optional HTTPS failure alerts |

Keep all credential values double-quoted as shown in [Configuration](CONFIGURATION.md#editing-and-applying-changes). Only edit with the supported commands; do not paste secrets into the non-secret TOML file or shell arguments. A successful config/secrets editor may offer a restart if the stack is already running.

## 6. Validate and activate security

Run **in this order**, stopping to fix any `FAIL`:

```bash
sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
sudo vwctl secrets validate
sudo vwctl dns update --dry-run
sudo vwctl notification test --smtp
sudo vwctl crowdsec setup
sudo vwctl crowdsec remediation-start
```

- The DNS dry run checks the single existing Proxied A record and Cloudflare permissions **without moving public traffic**.
- The SMTP test sends a **real** test message; check your provider settings if it fails.
- CrowdSec setup and remediation start prepare the security services.

**Manual Cloudflare step:** open the Cloudflare dashboard, find **every Worker Route created by the CrowdSec bouncer**, and set its failure behavior to **Fail Open**. This is a required safety step for the **current** Worker invocation. Then:

```bash
sudo vwctl crowdsec confirm-fail-open
```

Do not skip that confirmation, even if other security services show healthy status.

**First-start diagnostic boundary:** CrowdSec setup can create the required
Vaultwarden acquisition-log directory *before* the app has ever started.
At that specific stopped/prestart checkpoint, `doctor --json` may report
`runtime.paths=FAIL` with "runtime paths are only partially materialized".
That is a genuine partial state; do not suppress or relabel the FAIL, and
do not manually create application directories to make the check pass.
After storage, secrets, origin filtering and the current Worker Route
Fail Open confirmation are proven, use the **supported** `sudo vwctl start`
to materialize the remaining paths, then re-run doctor. If
`runtime.paths` still fails **after start**, stop and diagnose the
specific owner rather than continuing to DNS publication.

## 7. Start, update DNS, and create the first backup

After all checks above pass:

```bash
sudo vwctl edge refresh
sudo vwctl start
sudo vwctl doctor --json
sudo vwctl status
```

Verify trusted local HTTPS as described below and separately authorize any public traffic change before running:

```bash
sudo vwctl dns update
sudo vwctl backup
sudo vwctl doctor --json
```

`start` brings up the app and its protected runtime. **Only after start**, `dns update` writes the server's public IPv4 to the **existing** proxied A record if different; Cloudflare is read back to verify it. The first `backup` creates and verifies an encrypted `.vwrec` application recovery point, which is **not** your credential recovery-kit ZIP.

`doctor --json` is the post-start diagnostic check. **Any `FAIL` must be fixed before continuing.** A `WARN` for unconfigured offsite/rclone recovery is expected until offsite backups are configured.

**Testing or replacing an existing live hostname:** The command sequence above
describes an **authorized production cutover**; it is not permission to
repoint an existing proxied A record while validating a second origin.
On an isolated test host, run `sudo vwctl start`, `sudo vwctl backup`
and `sudo vwctl doctor --json` *without* `sudo vwctl dns update`.
Test TLS locally using the configured hostname/SNI and explicit
loopback resolution, then publish DNS only in a separately approved
cutover. **Container health does not prove TLS readiness:** Docker Compose
`--wait` and Caddy's container health check can complete while Caddy is
still obtaining its first ACME DNS-01 certificate. Immediately after a
fresh authorized start, run the bounded read-only HTTPS diagnostic from
the exact reviewed source checkout (not from an unverified moving branch):

```bash
python3 -B tests/host-acceptance/https_readiness.py \
  --hostname vault.example.com --timeout-seconds 180
```

Substitute the **installed hostname** for `vault.example.com`. The probe
connects to `127.0.0.1:443` with the correct SNI, checks the system trust
chain (never `--insecure`), and requires HTTP 200 for `/` and `/api/config`
and HTTP 401 for unauthenticated `/admin/`. A transient first-handshake
TLS error may be retried within the bounded window while ACME completes;
unexpected HTTP responses and a timeout remain **HOLD**. The probe never
starts/restarts containers, changes DNS or firewall rules, or sends mail.
An HTTPS loopback PASS does **not** prove public Cloudflare-only origin
packet denial; confirm that boundary from an independent external source.

A local verified backup typically moves `recovery.local`
from WARN to PASS; optional `recovery.offsite` and `recovery.rclone`
can remain WARN if remote publication is deliberately disabled.
Keep automation disabled until the prerequisites for scheduling are verified.

**Only after** the first backup succeeds, Doctor has no `FAIL`, trusted local HTTPS and all applicable activation prerequisites are verified, and you explicitly authorize recurring DNS synchronization that may change public traffic, enable persistent schedules:

```bash
sudo vwctl guide automation
```

For advanced operation, the following is an **alternative** to the guide after
the same saved-policy and recurring-DNS review and explicit consent. Do not run
both activation commands:

```bash
sudo vwctl automation enable --yes
```

Then inspect scheduling and the local handover. A manual update discovery is
optional and distinct from scheduled execution:

```bash
sudo vwctl timers
sudo vwctl update check
sudo vwctl handover
```

The manual check discovers an application candidate but does not seed persisted scheduled history. Wait for the real scheduled update-check service; previous-release evidence can be stale and no published stable candidate is not a discovery failure. Handover is a read-only local report, not a new backup, mail test or provider check. It does not establish external reachability, off-host custody or deployment approval.

The five-minute health timer launches **separate** local-health and Cloudflare DNS services; DNS failures cannot hide the local health state. The separate DNS service retries/debounces temporary network errors, while hard configuration/record errors fail immediately. Applying appliance updates is still **manual**.

### Protect the first backup offsite

The standard timer always makes a local encrypted backup daily at **03:15 server-local time**, plus up to 15 minutes random delay. To add **automatic offsite copies** to that same schedule, set up a cloud rclone remote under root, then follow the guided setup:

```bash
sudo rclone config
sudo vwctl recovery offsite configure
sudo vwctl backup
sudo vwctl recovery offsite status
```

Choose an existing rclone remote, enter the desired folder, and type `ENABLE` to make future scheduled backups upload automatically. Leave it unconfigured for local-only backups. You can later disable offsite publication without deleting backups. Do **not** give rclone your offline Age private key; store the separate recovery-kit ZIP and passphrase off-host, verify a selected offsite archive using the offline key, and practice on a disposable host. See [Recovery](RECOVERY.md#configure-automatic-offsite-backups-rclone).

## 8. Optional: automatic failure emails

Vaultwarden invitations and other application mail already use authenticated SMTP. **Automatic systemd failure emails are not enabled by SMTP alone**: add `[notifications]` for a supported built-in HTTPS provider and recipient, plus its encrypted `email_api_token`. SMTP is only the **eligible transient** fallback.

Follow [Configuration: Optional automatic failure alerts](CONFIGURATION.md#optional-automatic-failure-alerts), then test:

```bash
sudo vwctl notification test
sudo vwctl notification test --smtp
```

The first command needs the optional provider; the second can test SMTP without one. Providers supported by the current catalog include MailerSend, SendGrid, Mailgun, Postmark, Resend and CyberPersons.

## Advanced options (skip on your first interactive install)

**Automatic install:** `--auto` does **not** guess storage, imply formatting consent, or enable `--use-latest`. Terminal-driven `--auto` can still ask for a passphrase and recovery handoff when you have not supplied an offline recipient:

```bash
sudo ./setup.sh install \
  --domain example.com --url https://vault.example.com --email admin@example.com \
  --data-device /dev/disk/by-id/your-data-volume \
  --confirm-format --auto
```

**Fully headless:** prepare an Age recovery private identity on a **separate trusted workstation** and keep that private key off the appliance. Pass **only its actual public** `age1...` recipient. Example for an **existing** ext4/xfs filesystem:

```bash
sudo ./setup.sh install \
  --domain example.com --url https://vault.example.com --email admin@example.com \
  --data-device /dev/disk/by-id/your-data-volume \
  --offline-recipient 'age1REPLACE_WITH_YOUR_REAL_PUBLIC_RECIPIENT' \
  --accept-existing-filesystem --auto
```

Replace the placeholders. For an approved **blank** device, use `--confirm-format` **instead of** `--accept-existing-filesystem`. A fully headless run without an offline recipient is deliberately rejected before installing or changing storage. Supplying a recipient never causes a new one to be silently substituted. Setup checks the canonical lowercase native X25519 public recipient (Bech32 encoding, exact key length, checksum and padding, usable key type) before provisioning storage. Empty, malformed, noncanonical or unsupported recipients fail even in dry run. Obtain the public value from your actual off-host identity with `age-keygen -y`; syntax validation is not proof of private-key custody. The headless path does **not** open credential editors automatically; complete Step 5 yourself.

**Dry run:** `--dry-run` checks host/inputs/devices without formatting, mounting or installing; a headless/`--auto` dry run still needs `--offline-recipient`.

**Latest components:** by default setup uses the repository-tested exact pins. `--use-latest` is a separate opt-in that resolves current upstream versions to fixed values. Leave it off for first installs.

**Safe reruns:** use the **same** identified storage and recovery recipient after an interrupted attempt. A `--confirm-format --auto` rerun only accepts the previously prepared filesystem when the stored host/device identity proves it was initialized by the prior attempt. Never change to boot storage or generate a different private recovery identity for existing encrypted data.

## If a step fails

Start with [Troubleshooting](TROUBLESHOOTING.md), not generic Docker cleanup or manual firewall changes. Useful checks: `sudo vwctl status`, `sudo vwctl doctor --json`, `sudo vwctl dns status`, `sudo vwctl timers`, and `journalctl -u vaultwarden-oci-dns.service --no-pager --lines=100`. Never share plaintext tokens, private Age identities or kit passphrases in support output.

Next: [Configuration](CONFIGURATION.md) · [Operations](OPERATIONS.md) · [Recovery](RECOVERY.md).

Do not reinstall or select another immutable release as a way around an
interrupted ordinary restore. A recorded restore transaction blocks installation
and activation until the recovery owner reconciles it. See
[interrupted ordinary restore](RECOVERY.md#interrupted-ordinary-restore-durable-reconciliation).
