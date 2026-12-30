# 02 — Install and activate VaultWarden-OCI

Use this for a fresh installation. The first stable release has no supported in-place upgrade predecessor. Until separately authorized and published, install only a reviewed immutable commit for authorized validation, not a moving branch or an assumed release tag. See [release notes](../../RELEASE-NOTES.md).

## Before you begin

- Fresh Ubuntu 26.04 LTS, ARM64 or AMD64, sudo and Internet access. For OCI, complete [server setup](01-OCI-SETUP.md).
- Separate dedicated data volume; inspect it before selecting or formatting.
- An existing Cloudflare zone and two separate API tokens.
- Authenticated SMTP mailbox/provider (host, port, TLS mode, allowed sender, username and password).
- Protected off-server storage for the recovery kit and a separate location for its passphrase.

## 1. Prepare Cloudflare

Create exactly one existing **Proxied** (orange cloud) IPv4 A record for the real vault hostname, with no explicit AAAA. For a planned move, leave it pointing at the original host until authorized cutover. Check the effective Worker Route/Custom Domain path: a Worker Custom Domain is not simply a filter in front of Caddy.

Create the DNS and separate remediation tokens using the exact [Cloudflare permissions reference](../reference/CLOUDFLARE-TOKENS.md). The appliance discovers zone/account IDs and creates its local CrowdSec bouncer key. Do not paste credentials into a shell.

In the zone's Cloudflare SSL/TLS settings, select **Full (strict)**. Caddy
obtains and serves the appliance's hostname-valid certificate; Flexible or
Full mode would weaken origin certificate/hostname authentication. The
generated origin policy accepts TLS 1.2 and 1.3 without overriding Cloudflare's
supported cipher choice. A modern Go client can negotiate X25519MLKEM768;
this is not a claim that the visitor-to-edge leg or every Cloudflare origin
connection uses post-quantum key exchange. Keep the separate Cloudflare-only
origin firewall. See [origin TLS security](../reference/SECURITY.md#origin-tls-and-its-limits).

## 2. Get the approved source

On the **Ubuntu server**, complete initial updates and reboot if required; follow [OCI setup](01-OCI-SETUP.md#5-prepare-ubuntu) for the package steps even on other providers. Install Git and CA certificates:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
```

Check the project’s [GitHub Releases](https://github.com/killer23d/VaultWarden-OCI/releases) page. Use only a published, immutable stable release with a `vaultwarden-oci-source.tar.gz` asset and recorded source commit/tree and SHA-256. If no such release is available, stop unless you are performing separately authorized validation of an exact reviewed commit. For the Git checkout below, replace APPROVED_RELEASE_TAG with that published tag.

```bash
git clone --branch 'APPROVED_RELEASE_TAG' --single-branch https://github.com/killer23d/VaultWarden-OCI.git VaultWarden-OCI
cd VaultWarden-OCI
git rev-parse HEAD
git status --porcelain
```

Compare HEAD and the component pins in `versions.toml` to the approved release record; an empty status only means a clean checkout. For a reviewed commit instead, clone without the branch option and use `git checkout --detach APPROVED_COMMIT_SHA`, checking the full SHA. Stop on any mismatch.

## 3. Run interactive setup

On the Ubuntu server, inspect the devices without changing them:

```bash
findmnt -n -o SOURCE,FSTYPE,TARGET --target /
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID,MODEL
```

**Formatting destroys the contents of the selected disk.** Identify its device,
size and attachment; never use the root/boot disk. A persistent Linux alias
under `/dev/disk/by-id/` or `/dev/disk/by-path/` is accepted with
`--data-device` if it resolves to the intended block device. Setup mounts by
filesystem UUID, not by the current device name.

If using standard Linux iSCSI, first install Ubuntu's `open-iscsi` package,
establish the authorized session and enable automatic login for that node
through the operating system. The appliance will not discover targets,
create logins or collect CHAP credentials. For OCI-specific steps, use the
[OCI setup runbook](01-OCI-SETUP.md#optional--connect-an-iscsi-attachment). From the approved checkout:

```bash
sudo ./setup.sh install
```

1. Fill in the requested site domain or hostname, exact HTTPS URL, and contact email.
2. Choose the identified separate device. Confirm formatting a blank disk or adopting an approved existing ext4/xfs filesystem only after verifying device identity. A previously configured host will refuse a blank or different replacement device, even with format confirmation. If interrupted before storage identity is established, inspect the filesystem and explicitly approve adoption only if it is the correct one. If the device is refused, verify that Ubuntu exposes the approved volume, it is writable, and it is not mounted elsewhere. Do not format or remove partitions to bypass an admission error.
3. Complete the SMTP settings in the validated config editor. Use the provider's required `starttls` or `force_tls` mode (commonly 587 or 465 respectively).
4. In the secrets editor fill `cloudflare_dns_token`, `cloudflare_remediation_token`, `smtp_username` and `smtp_password`. Keep the generated admin credentials. See [configuration editing](../reference/CONFIGURATION.md#editing-and-applying-changes).
5. If using setup-generated offline custody, choose and confirm the independent recovery-kit passphrase. Save the verified AES-256 ZIP off the host; store the passphrase separately. Check you can access the saved kit, then type `SAVED`. SMTP acceptance alone does not prove receipt. If handoff fails, secure the retained exact identity before reboot; never generate a new one for already-encrypted data.

Setup can finish with the vault stopped. Docker, SOPS, Age and other
dependencies are managed by setup. Setup uses reviewed Age 1.4.0 hybrid
recovery tooling; a supplied offline public recipient must begin with
`age1pq1`. Keep its matching private identity off-host. Classical Age
recipients are refused before storage provisioning. To supply your own,
follow [create an offline recovery identity](#create-an-offline-recovery-identity);
if setup stops early, follow [resume an interrupted setup](#resume-an-interrupted-setup). The separate recovery-kit
ZIP remains AES-256 encrypted, with its own interactively entered passphrase.
Setup installs a verified, project-pinned 7-Zip for recovery kits; no separate
download or Ubuntu Pro subscription is required. This protects project-managed
archives and credentials; it does not change Vaultwarden client encryption or
establish complete end-to-end quantum safety.

### Create an offline recovery identity

Required for headless (`--auto` without a terminal) setup; optional otherwise.
Do this on a **trusted workstation, not the server**, in a protected folder
that is not cloud-synced. These commands are verified on Linux with the
official Age 1.4.0 release. On ARM64 use the `linux-arm64` file name and hash.

```bash
curl -fLO https://github.com/FiloSottile/age/releases/download/v1.4.0/age-v1.4.0-linux-amd64.tar.gz
echo "63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd  age-v1.4.0-linux-amd64.tar.gz" | sha256sum -c -
# ARM64 SHA-256: 2d6f8a8c3eb30f365103993601a71fce71e57eeccf6a4c43c42192f899eab436
```

Continue only if the check prints `OK`. Upstream also publishes
[Sigsum proofs](https://github.com/FiloSottile/age/blob/v1.4.0/SIGSUM.md)
for every platform; other operating systems are not verified by this project.

```bash
tar -xzf age-v1.4.0-linux-amd64.tar.gz
./age/age-keygen --version
./age/age-keygen -o offline-age-identity.txt
./age/age-keygen -y -o offline-age-recipient.txt offline-age-identity.txt
```

The version must be `v1.4.0`; older distribution packages may not create or
read hybrid keys. `age-keygen` never overwrites an existing file.
`offline-age-identity.txt` is **private**: keep it, with a second protected
copy, off the server. Copy only `offline-age-recipient.txt` (one long public
`age1pq1...` line) to the server, then run setup from the approved source. Replace
the placeholders; `--confirm-format` erases the selected blank disk (use
`--accept-existing-filesystem` instead to adopt an approved ext4/xfs volume):

```bash
sudo ./setup.sh install --auto --domain YOUR_DOMAIN --url YOUR_HTTPS_URL --email YOUR_EMAIL --data-device YOUR_DATA_DEVICE --confirm-format --offline-recipient "$(cat offline-age-recipient.txt)"
```

To use a recovery kit, open the AES-256 ZIP on a trusted machine with a tool
such as 7-Zip. `./age/age-keygen -y offline-recovery-identity.txt` must print
the recipient named in the kit's README. Delete extracted private files
afterwards.

### Resume an interrupted setup

If setup stops part way (lost SSH session, error, Ctrl+C), fix the reported
cause and rerun from the same approved source with the same site values. Do
not delete credential files or reformat. Empty placeholder files are expected.
If the earlier attempt formatted the dedicated volume, verify that it is the
same approved filesystem, then rerun the original setup command with
`--accept-existing-filesystem` instead of `--confirm-format`. This acknowledges
adoption of the existing filesystem, not formatting. If the UUID or attachment
differs, stop; do not acknowledge an unexpected volume.

If setup generated the offline identity, the failure message names a
`/run/vaultwarden-oci/setup-offline-recovery-...` directory. It **does not
survive a reboot**. Before rebooting, print its public recipient, rerun with
it, then export the kit (choose EXPORT):

```bash
sudo ls -d /run/vaultwarden-oci/setup-offline-recovery-*
sudo /usr/local/bin/age-keygen -y /run/vaultwarden-oci/YOUR_WORKSPACE/offline-age-identity.txt
sudo ./setup.sh install --accept-existing-filesystem --offline-recipient YOUR_PUBLIC_AGE_RECIPIENT
sudo vwctl guide setup
```

If that private identity is already lost, check the size of the secrets file:

```bash
sudo stat -c %s /etc/vaultwarden-oci/secrets.sops.yaml
```

- `0` or missing, and the appliance never started: move
  `/etc/vaultwarden-oci/config.toml` aside, then rerun with your own
  [offline recipient](#create-an-offline-recovery-identity).
- Larger than `0` and the appliance has never stored data: rebuild the server
  and reinstall with a new identity.
- Otherwise stop and follow [disaster recovery](06-DISASTER-RECOVERY.md).

If setup reports that credentials were already established but a file is
missing or empty, or that the saved configuration differs from your setup
inputs, it refuses before changing storage. Preserve the existing files.
Use the original site values and configuration; do not reset them to a template. Do not delete
`/etc/vaultwarden-oci/credentials-established`; follow
[disaster recovery](06-DISASTER-RECOVERY.md) with your recovery kit or
`.vwrec` recovery point.

## 4. Continue guided first start

Use an exclusive interactive administrator session:

```bash
sudo vwctl guide setup
```

The guide observes existing state and skips already-completed steps. Read each prompt and approve only the displayed change:

| Stage | What you review |
| --- | --- |
| Credentials and custody | Use EDIT if prompted. If a transient identity remains, use EXPORT to create a kit from that same key, then SAVED after securing it off-host; otherwise confirm CUSTODY only after securing the matching identity and kit off-host. VALIDATE checks DNS and sends a real SMTP test; type RECEIVED only after seeing it in the intended mailbox. |
| Security | When requested, SECURITY configures CrowdSec and START-WORKER starts one invocation. Choose MANUAL, [verify the Route is Fail Open](../reference/SECURITY.md#manual-worker-fail-open-confirmation), then type FAIL-OPEN. Experimental API assistance is opt-in. |
| Start | ORIGIN refreshes and verifies the Cloudflare-only host filter if needed; START starts the app after storage and other safeguards pass. Wait for trusted local HTTPS. |
| DNS publication | Approve the exact proxied A-record plan with PUBLISH if it changes public traffic |
| Backup | BACKUP creates the first verified local encrypted .vwrec if needed; first-run guide refuses remote publication or pruning. |
| Automation | ENABLE only after the local prerequisites and backup succeed; recurring DNS can move public traffic |

For OCI, before approving PUBLISH, ensure the reviewed HTTPS transport rule is in place after the host origin filter has been verified. Do not move a live hostname to a host that cannot receive protected HTTPS. If the guide reports HOLD or FAIL, resolve the identified condition and resume. If certificate issuance is pending, wait for TLS instead of restarting a healthy app. The activation check can remain incomplete until scheduled jobs have actually run.
After START, run `sudo vwctl doctor` again: missing runtime paths before
start may clear when supported startup creates them. Do not manually create
the paths; investigate any remaining FAIL.

Use `sudo vwctl timers` and `sudo vwctl readiness` to distinguish pending
first executions (HOLD until records exist) from failed jobs (FAIL; diagnose
the reported service). A manual service execution is not proof of a natural
timer run. Review pending Ubuntu package maintenance separately using the
[weekly maintenance guide](04-UPDATES.md#1-weekly-ubuntu-packages).

For an administrator resuming a separately reviewed manual activation with the same storage, security, HTTPS, backup and DNS prerequisites, use the automation guide (skip if the first-start guide already enabled schedules):

```bash
sudo vwctl guide automation
```

The following is the advanced **alternative**, not another activation step, after explicit recurring-DNS consent:

```bash
sudo vwctl automation enable --yes
```

Do not use raw systemctl starts/enables for the automation units. For deliberately approved lifecycle-only boot startup without scheduled jobs, see [start and stop](03-OPERATIONS.md#when-you-need-to-start-stop-or-restart).

## 5. Verify and protect the site

```bash
sudo vwctl doctor
sudo vwctl status
sudo vwctl timers
sudo vwctl handover
```

Confirm no Doctor FAIL, healthy running services, fresh local recovery evidence and persistent activation of the scheduling target (calendar and monotonic timers behave differently). For OCI, only after the host origin filter is established, have the authorized administrator enable the reviewed TCP 443 transport rule in the dedicated network policy, if not already authorized. Verify public HTTPS from an independent connection, sign in with a supported client, check the admin gate, and independently establish direct-origin denial and private-only SSH. Local PASS is not proof of these outcomes.

Follow [backup](05-BACKUP.md) to set up offsite protection and verify an archive using the independent key. Optional operational alerts need a separate supported HTTPS provider and email API token, not SMTP alone:

```bash
sudo vwctl guide notifications
```

## Completion checklist

- [ ] Site and credentials validated; kit and independent passphrase safely off-host.
- [ ] Protected HTTPS, authorized DNS, login and admin access independently checked.
- [ ] First backup verified; offsite protection and offline recovery custody confirmed where configured.
- [ ] Automation enabled intentionally and actual scheduled results reviewed.

Next: [routine operations](03-OPERATIONS.md). If a step fails, [troubleshoot](07-TROUBLESHOOTING.md) instead of reinstalling or bypassing a safety guard.
