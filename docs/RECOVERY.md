# Recovery

VaultWarden-OCI has two different recovery artifacts:

- `.vwrec` — encrypted application state used to verify or restore the appliance.
- recovery-kit ZIP — a separately password-protected AES-256 credential/custody handoff used to rebuild access and secrets.

They are not interchangeable. **First-install checklist:** keep the verified encrypted recovery-kit ZIP **off the server**, keep its passphrase **separately**, and create a `.vwrec` after the first healthy start. The kit contains the offline private recovery identity needed to unlock backup material. A backup without a matching usable identity may be unrecoverable.

## Evidence and custody checklist

Use `sudo vwctl handover` for the local evidence summary, then `sudo vwctl guide backup` or `sudo vwctl guide verify` for protection review. Keep these four observations separate:

| Evidence | What it establishes |
| --- | --- |
| Local receipt | Recorded local backup verification and freshness, not survival of disk loss |
| Offsite receipt | Historical upload/download checksum verification for the recorded destination, not current remote presence |
| Offline-key verification | Selected ciphertext decrypts with the matching independently held identity, not a completed restore |
| Disposable restore exercise | The observed recovery scope worked on the test host, not a blanket guarantee of future recovery |

Keep the encrypted kit off-host, its passphrase separately, the matching offline Age private identity under offline custody, and a separately protected way to regain root rclone access. The rclone configuration is in neither recovery artifact. Do not send these materials as part of handover.

## What a `.vwrec` contains

| Included | Explicitly excluded |
| --- | --- |
| Canonical non-secret `config.toml` | Server operational Age private key (`age-key.txt`) |
| Encrypted `secrets.sops.yaml` | Offline recovery private identity |
| Vaultwarden data with a consistent SQLite snapshot | Recovery-kit ZIP and its passphrase |
| Caddy persistent data/config required by the recovery contract | Volatile `/run/vaultwarden-oci` rendered/decrypted state |
| Manifest with format version, member paths, sizes, and SHA-256 checksums | Ordinary logs/support bundles and the backup directory as recursive input |

The `.vwrec` envelope uses Age. Its manifest `format_version = 2` is a real compatibility marker and is independent of product/release naming.

## Automatic versus manual protection

| Task | What happens today |
| --- | --- |
| Scheduled local backup | Once daily at **03:15 server-local time**, plus up to 15 minutes of randomized delay, after `vaultwarden-oci.target` is enabled |
| Local destination | `/var/lib/vaultwarden-oci/backups/` on the dedicated data volume (not protection against loss of that volume) |
| Offsite backup | **Optional automatic** daily verified publication through the same backup timer, enabled with `sudo vwctl recovery offsite configure`; local-only until configured |
| Offline-key verification | **Manual** with `vwctl recovery verify` and the matching off-server private Age identity |
| Retention | Opt-in age policy in `[backup]`: `local_retention_days` and `remote_retention_days`; `0` keeps indefinitely. Automatic pruning runs only after a successful backup/publication |
| Recovery-kit ZIP | Separate, password-protected credential handoff; the normal `.vwrec` backup timer does **not** create or upload it |

Backup briefly pauses running application containers for a consistent copy, snapshots SQLite, resumes the containers, and checks their health. It checks the staged manifest, then encrypts to the **offline public Age recipient**. The matching **private key** stays off-server, so a successful scheduled backup does **not** itself prove that the off-server key can decrypt the resulting file. Run an independent `recovery verify` periodically.

**Minimum practical plan:** make a first local backup; protect the credential recovery-kit ZIP and its separate passphrase off-server; publish a `.vwrec` offsite; verify decryption of the offsite copy with the offline identity; and practice restoring onto a disposable host. `vwctl doctor` reports the last recorded backup state but does not replace a real restore test.

## Create and verify without restoring

The dashboard's **Backup and disaster recovery** submenu presents current
protection, the existing schedule, local-only/offsite configuration, a manual
backup, recovery inventory, non-destructive verification, restore, credential-kit
export, and retention review. Start with:

```bash
sudo vwctl recovery protection
sudo vwctl guide backup
```

The protection view shows the exact saved destination, current retention and
actual verification history. It does not contact the cloud provider. It keeps
four distinct levels of evidence:

| Assurance | Evidence required |
| --- | --- |
| Backup exists | An observed recovery artifact; inventory alone does not prove its contents |
| Remote ciphertext readback verified | The published encrypted bytes were independently downloaded and matched; a receipt is historical and specific to its destination |
| Offline-key cryptographic recovery verified | The matching offline identity decrypted the selected archive and validated its manifest, checksums and SOPS custody |
| Disposable-host recovery demonstrated | A separately recorded restore of known populated data, followed by application and runtime verification on an authorized disposable host |

Historical receipts do not prove current remote presence, off-host key custody,
or a successful disaster recovery. The view never promotes archive verification
to the fourth assurance level.

`sudo vwctl recovery backup` reviews the saved destination and retention before
requesting the exact `BACKUP` confirmation. It uses the same existing pipeline
as `sudo vwctl backup` and the systemd service. Guided execution requires healthy
running services and verified storage; the explicit backup command keeps its
existing supported behavior. Neither command enables a timer.

On a healthy installed server, make and list a local recovery point:

```bash
sudo vwctl backup
sudo vwctl recovery list
```

Use the **actual** filename printed by the command:

```bash
sudo vwctl recovery verify \
  --file /var/lib/vaultwarden-oci/backups/recovery-REPLACE_ME.vwrec
```

To avoid typing an archive filename, use `sudo vwctl recovery verify` or
`sudo vwctl guide verify`. Both open the same local/recursive-remote picker used
by guided restore. Selecting a remote parent searches its subfolders and retains
the selected object's exact path. An unattended verification still requires an
explicit source and identity. Cancellation does not replace live data; successful
verification records history and removes transient key material.

On an interactive terminal, verification offers secure paste of the matching offline Age private identity, selection of an identity file (such as removable media), or a local encrypted recovery-kit ZIP. For unattended use, provide an explicit `--identity /secure/offline-age-key.txt`. The regular operational key at `/etc/vaultwarden-oci/age-key.txt` is **not** a replacement for your offline key.

This verification decrypts the real `.vwrec`, checks the manifest/checksums and verifies the encrypted SOPS document, **without changing live application data**. A backup-created PASS and an rclone upload checksum are not substitutes for this key-based check.

**Acceptance distinction:** Successful local encryption and SHA-256
readback are not a restore. Check that the separately held offline Age
identity can decrypt the exact recovery point; use only a distinct,
synthetic incorrect identity or a **temporary copy** for wrong-key or
tamper rejection tests. Do not corrupt the original `.vwrec`. A
recovery preflight that reaches the typed confirmation and is cancelled
safely proves the consent path, but still does not establish that the
live service was restored. The actual restore engine can be rehearsed
with isolated temporary paths and its Docker lifecycle deliberately
intercepted; this proves data promotion, SQLite validation and
operational SOPS rekeying in that sandbox, **not** a successful
host-level start. Close the production restore gate separately on
approved disposable storage using known recoverable vault state,
actual container lifecycle, and post-restore status/doctor. Never
confuse a test-only Age identity pasted into an operator transcript
with adequate private-key custody for production.

## Configure automatic offsite backups (rclone)

**One backup pipeline:** the timer and `sudo vwctl backup` both invoke the exact same backup command. When `[backup] remote` is nonempty, a successful local encrypted `.vwrec` is **immediately published to the selected rclone folder within that invocation**, independently downloaded for SHA-256 comparison, and recorded as offsite-verified. A failed cloud transfer fails the job, retains the verified local archive, and skips automatic pruning. No second timer, separate upload job, or repeat confirmation is needed. Enable the cloud destination **once**; rclone credentials alone do not establish permission or an unambiguous target.

**Offsite copies are optional and off by default.** Once enabled, the existing daily backup timer creates a local encrypted recovery point, uploads it through rclone, re-downloads the uploaded bytes, and checks SHA-256. Local recovery points are retained if publication fails, but the service returns failure and reports the offsite problem. No new background scheduler or destructive `rclone sync` is used. To protect recovery history, publication checks the destination folder and refuses an existing filename before invoking rclone, also using `--ignore-existing` and `--immutable`. A collision is reported as a failed offsite job; the verified local `.vwrec` remains available. These precautions do not constitute provider-level WORM/object locking against unrelated external writers.

1. Set up a cloud provider with `sudo rclone config`. The scheduled service uses **root's** rclone configuration, not the Ubuntu login user's configuration. Do not store provider tokens, passwords, or the offline Age private identity in `config.toml`.
2. Run `sudo vwctl recovery offsite configure`. Choose a numbered rclone remote, provide a destination folder (default `Vaultwarden-OCI`), and type `ENABLE` to save it. This validates root's rclone remote before modifying the protected operator configuration.
3. Run a first manual backup and inspect the results:

   ```bash
   sudo vwctl backup
   sudo vwctl recovery offsite status
   sudo vwctl recovery list
   sudo vwctl timers
   ```

4. Verify actual Age/SOPS decryption periodically using the **separate offline private identity**, for example by choosing a remote filename from `recovery list`:

   ```bash
   sudo vwctl recovery verify --from-remote 'offsite:Vaultwarden-OCI/recovery-REPLACE_ME.vwrec'
   ```

For a headless administrator, configure the destination explicitly:

```bash
sudo vwctl recovery offsite configure --remote 'offsite:Vaultwarden-OCI'
sudo vwctl recovery offsite status
```

The explicit `--remote` passed to `sudo vwctl backup --remote 'another:folder'` overrides the saved destination **for that run only**. Do not change the scheduled unit or add a second timer. If you deliberately want local-only scheduled backups again, use `sudo vwctl recovery offsite disable` (or add `--confirm` for a headless invocation). Disabling does **not** delete local/remote backup files.

The rclone connection/credentials must separately survive total server loss; they are **not** in the application `.vwrec` or credential-recovery ZIP. An optional rclone crypt remote is compatible but does not replace offline Age private-key custody. Automatic pruning is disabled by default. To opt in, set `local_retention_days` and/or `remote_retention_days` in `[backup]`; positive values delete only recovery files older than the configured age after the new backup has completely succeeded. Remote publication failure therefore retains both the new local backup and all older history. A successful remote checksum roundtrip alone does not prove that the **offline recovery key** can decrypt a backup.

For a guided choice between local-only and offsite, use
`sudo vwctl recovery configure`. If root's remotes are unavailable, it offers the
existing `rclone config` program after a separate `RCLONE` confirmation. rclone
continues to own provider authentication. Credentials do not authorize a
destination: selection and `ENABLE` remain mandatory. A cancellation stops the
guide. After a completed choice, an immediate backup is optional and requires
separate consent. The resulting readback proves the encrypted object, not
offline-key decryption or a restore.

## Review retention before changing policy

```bash
sudo vwctl recovery retention
```

The guide reads the authoritative settings, local inventory and, when configured,
the exact saved remote folder. It shows actual file counts, known byte sizes,
local free space and a clearly labelled estimate for 30 additional backups at
the observed average size. This projection is neither a growth measurement nor
a claim about the current schedule.

The current and proposed policies use the same age selector as existing
automatic retention. The preview identifies the exact existing filenames
currently eligible for removal. Remote retention remains flat: recursive
recovery discovery never expands deletion into subfolders. A failed or changed
inventory blocks saving. `CHANGE` opens proposed values, and only exact `SAVE`
commits them after configuration and inventory are checked again under the
existing mutation lock. Cancellation keeps the policy unchanged.

This guide never deletes an archive. Saving positive days authorizes the
existing pipeline to prune expired recovery points after a future successful
backup/publication. The newly verified point is protected; existing points can
age into eligibility later. Zero keeps indefinitely. Manual count-based
`recovery prune` remains a separate explicit operation.

For recursive discovery under an existing Box backup folder, run `sudo vwctl recovery list --remote 'bw-backup:bw-backup'`. This includes recovery points in child directories and shows their full object locations. Explicit `--from-remote` verification or restoration still requires the selected **full object path**.

## Same-host restore

Use this when the server is intact and the canonical dedicated storage identity still passes. **Restore replaces live application state and involves downtime.** Practice on a disposable host rather than risking your only production copy.

**Prerequisites:** `/var/lib/vaultwarden-oci` is the expected dedicated mount, a verified `.vwrec` is available locally or remotely, and you have the offline Age private identity.

Before a **guided** restore, deliberately isolate automation and let in-flight
work finish. Use `sudo vwctl guide automation` and choose suspension, or run
`sudo vwctl automation suspend --yes` after reviewing its impact. This disables
the target, all four timers and future Worker boot re-arm, then waits for
in-flight jobs without terminating them. An incomplete or failed result is a
HOLD for restore; inspect the named work and verify isolation after it finishes.
The restore guide observes that the appliance target, its four timers and
the optional Worker boot re-arm are disabled and inactive, and that scheduled
jobs including DNS have finished. It checks this before `RESTORE` consent and
again before the transaction. If the state is active or uncertain, it blocks and
points to the explicit automation owner for administrator review. It never pauses,
resumes or enables schedules itself. Work in an exclusive administrator session;
do not start background work during the restore. Explicit CLI restore forms
retain their existing contracts, so their caller must establish the same safe
operating conditions.

Guided path:

```bash
sudo vwctl restore
```

1. Choose local or remote.
2. If you choose remote, accept the saved offsite destination or enter a **parent folder** using `REMOTE:folder` syntax. The picker searches that folder **and all subfolders** for encrypted `.vwrec` recovery files, displays the exact object path for each, and lets you choose a numbered recovery point (newest first). **You do not need the exact recovery filename or its nested directory.** For example, with Box backups under `bw-backup:bw-backup/pr372-...`, enter only `bw-backup:bw-backup`. The recovery listing is read-only and does not prune any nested files.
3. Supply the matching offline Age private identity through the interactive chooser:
   - press Enter to paste an `AGE-SECRET-KEY` with input echo disabled;
   - select an existing identity file from removable media or another secure path; or
   - select a local encrypted recovery-kit ZIP discovered under `/root/vaultwarden-recovery/`; or
   - select **option 4** to enter the absolute path to an AES-256 recovery-kit ZIP you brought from an offline/email handoff (for example, `/home/ubuntu/vaultwarden-recovery-kit-...zip`). The file must be regular (not a symlink), owned by root or the invoking user, mode `0600`, and at most 16 MiB. The operator-selected **encrypted** ZIP is copied to private `/run/vaultwarden-oci` staging before verification; the passphrase is entered with echo disabled and the extracted Age identity is removed on completion. This does **not** search home directories or store the Age private key permanently on the appliance.
4. Review the dedicated-storage gate, downloaded backup, decryption, manifest/checksums, and SOPS custody preflight. The remaining free-space, ownership, SQLite, and staged promotion checks run **after** your final authorization but **before** the application is stopped.
5. Review the **full exact source path** and the live state that would be replaced. If you selected the wrong recovery point, type `CANCEL`; `RESTORE` is an authorization to replace live data from the selected point.
6. Type the exact uppercase `RESTORE` confirmation **only when you intend to replace live state**. Any other text cancels without stopping services or replacing live data.
7. Review recovered configuration, hostname, exact offsite destination and both
   retention values. Inspect status, doctor and timers. Start separately when
   ready if you did not request `--start`, then verify the known restored vault
   contents. Review automation and DNS as separate decisions; a successful
   restore does not authorize either.

Explicit local form:

```bash
sudo vwctl restore \
  --file /secure/recovery.vwrec \
  --identity /secure/offline-age-key.txt
```

Explicit remote form:

```bash
sudo vwctl restore \
  --from-remote 'REMOTE:path/recovery.vwrec' \
  --identity /secure/offline-age-key.txt \
  --start
```

Both explicit forms display the verified source and then require you to type `RESTORE` on a terminal. To perform an **unattended** explicit restore, supply the full chosen file/object path, the offline identity, and intentional consent in the command itself:

```bash
sudo vwctl restore --file /secure/recovery.vwrec \
  --identity /secure/offline-age-key.txt --confirm RESTORE
```

Do not pass `--confirm RESTORE` when your purpose is to preview or cancel a restore. It is only accepted with an explicit `--file` or `--from-remote` source, not the guided picker.

A remote object is downloaded once into protected, automatically cleaned staging; that **same download** is verified and, **only after confirmation**, restored. Interactive explicit `--file` and `--from-remote` commands require the same final typed `RESTORE` confirmation as the guided picker. A **noninteractive** explicit restore fails closed unless both `--identity` and the deliberate `--confirm RESTORE` argument are supplied. Read-only discovery and pre-confirm verification do **not** stop containers, disable timers, replace live state, or update recovery verification metadata. The preflight may create temporary files in protected staging (and rclone may refresh its authentication token). After consent, the engine stages the candidate, checks free space/SQLite/ownership, and finally stops containers and promotes the restored state under the global mutation lock.

Interactive restore and verification display the configured public offline recovery recipient before asking for the matching private identity. The offline private key is **not stored on the appliance by default**. Pasted identities and identities extracted from a recovery-kit ZIP exist only in root-owned protected volatile storage under `/run/vaultwarden-oci`, mode `0600`, and are removed when the command completes, fails, is cancelled, or is interrupted. The operational key at `/etc/vaultwarden-oci/age-key.txt` is a different identity and is not a substitute for offline recovery.

**After restoring an old recovery point:** the recovered `config.toml` is authoritative. If its `[backup] remote = ""`, the application now warns that future local backups will be local-only; to resume automatic remote copies, explicitly re-enable the intended rclone folder. If the restored policy has positive retention days, review them *before* starting backup timers: a one-day historical remote setting can delete old recovery points after the next successful backup. Never silently infer a cloud destination from the last remote backup record.

**Expected success:** known restored state is present and `sudo vwctl status` plus `sudo vwctl doctor --json` pass after start. **On failure:** do not manually unpack/promote files. A preflight failure should leave healthy live state untouched; if promotion began, follow the reported recovery boundary.

## Lost-server disaster recovery

If the server and its data disk are lost, do not start from an empty vault.
First identify your off-host recovery materials and the matching reviewed
software release. See [managed locations](OPERATIONS.md#where-things-live)
for the normal backup path, but remember it may have been lost with the disk.

**Compatibility:** the first stable release has no supported public
in-place predecessor. A development archive encrypted with the previous
DNS credential schema must be verified/recovered with its matching reviewed
implementation in isolation. Do not edit its encrypted payload or use a
different release simply to get a successful restore.

This is intentionally a different procedure from same-host restore.

**Required off-host material:** a `.vwrec`, the matching offline Age private identity, and preferably the complete recovery-kit ZIP plus its separately stored passphrase. If the only `.vwrec` is on an rclone remote, you also need the credentials/config needed to retrieve it.

1. Build a fresh supported Ubuntu host—24.04 LTS Noble or 26.04 LTS Resolute—on a supported architecture and attach a **dedicated** ext4/xfs data volume. Do not restore onto root-only storage. A `.vwrec` is application-level recovery material, not an operating-system snapshot; an OS move is performed by restoring onto a fresh supported host rather than upgrading the old host in place.
2. Obtain a trusted release/source checkout and inspect storage as described in [Install](INSTALL.md).
3. On a **trusted workstation with Age installed**, derive the **public** recovery recipient from your matching off-server private key:

   ```bash
   age-keygen -y /secure/offline-age-key.txt
   ```

   Copy only the printed canonical X25519 `age1...` **public** value to the replacement server. The current archive/custody contract does not support the new post-quantum Age identity format (Age 1.4 defaults to that format). Do not replace the existing matching key, even if a newer Age tool offers to generate a different one. Do not place your offline private identity in persistent server storage. A fresh Ubuntu image may not have `age-keygen` until setup installs its dependencies.

4. Run the trusted `setup.sh install` from [Install](INSTALL.md) with your domain/URL/email and **`--offline-recipient` set to that existing public value**. Choose and explicitly confirm the new **dedicated data disk**. Setup must preserve the existing offline identity instead of generating a new one. **Do not move the public Cloudflare A record to this server yet.**

   Before continuing, check that `sudo stat -c '%u:%a' /var/lib/vaultwarden-oci/backups` reports `0:700` on the verified dedicated volume. Fresh setup prepares this empty directory for verification and restore. If it is missing, stop and check the installed release and storage identity. Verification deliberately refuses to initialize missing storage. Keep the vault stopped and preserve the off-host archive.

5. Make the desired `.vwrec` available under a secure local path (such as `/secure/recovery.vwrec`). If it exists only in cloud storage, reconfigure **root's** rclone remote or retrieve the file via a trusted workstation and securely transfer it. Root's rclone config and access credentials are **not inside the `.vwrec` or recovery kit**. Preserve the original remote object and identity.

6. Verify **decryption** of the archive before modifying the freshly installed state:

   ```bash
   sudo vwctl recovery verify --file /secure/recovery.vwrec
   ```

   On an interactive terminal, supply the matching off-server Age private identity through the secure chooser. For noninteractive workflows, an explicit `--identity /secure/offline-age-key.txt` is required.

7. Restore the verified application archive, keeping services stopped until the recovered configuration and required host security are ready:

   ```bash
   sudo vwctl restore --file /secure/recovery.vwrec
   sudo vwctl config validate --file /etc/vaultwarden-oci/config.toml
   sudo vwctl secrets validate
   sudo vwctl dns update --dry-run
   ```

   On an interactive terminal, review the verified source and type `RESTORE` at the final confirmation. In headless automation, add `--identity /secure/offline-age-key.txt --confirm RESTORE` explicitly.

   Restore replaces the Vaultwarden data/SQLite database, Caddy persistent state, config, and encrypted secrets. It retains or regenerates/rekeys the new host's **operational** Age identity as needed, while the **offline private key stays in your separate custody**. It does not restore Ubuntu, packages, firewall service setup, or root's rclone configuration.

   Complete the standard Cloudflare/CrowdSec security activation and the **Worker Route Fail Open** confirmation in [Install, Step 6](INSTALL.md#6-validate-and-activate-security) **before** starting. Then follow [Install, Step 7](INSTALL.md#7-start-update-dns-and-create-the-first-backup): start the recovered app, check status/doctor, **only then** update the existing Cloudflare A record to the new host, create a verified backup, and enable timers. If the old host is still active, plan the DNS cutover deliberately rather than blindly overriding live traffic.

**Expected success:** the known vault state is healthy on the new dedicated volume and operational secrets are again server-encrypted. **On failure:** keep the original `.vwrec` and offline material unchanged, correct the fresh-host prerequisite, and retry on disposable/new state rather than modifying the artifact.

## Recovery-kit export and first-run handoff

A complete kit contains exactly:

- `README.txt`
- `config.toml`
- `credentials.txt` with current top-level SOPS-managed credential values
- `operational-age-identity.txt`
- `offline-recovery-identity.txt`

During first-run setup from an interactive terminal, including terminal-driven `--auto`, omitting `--offline-recipient` asks setup to establish this recovery custody for you. Setup generates the separate offline Age private identity only under root-owned volatile `/run/vaultwarden-oci`, passes only its public recipient into the installer, creates and verifies the recovery-kit ZIP, and removes the transient private identity only after the exact `SAVED` off-host custody acknowledgment. That acknowledgment is required after both local export and SMTP acceptance; SMTP acceptance alone is not mailbox or off-host custody proof. The recovery-kit passphrase remains an independent interactive secret even when the installation steps use `--auto`.

A fully headless `--auto` run cannot use that generated-key handoff because no operator is present to receive the private identity and passphrase. It must use a pre-existing off-host identity and pass only its public `--offline-recipient`. An explicitly supplied recipient always wins; setup does not silently generate another recovery identity. The same canonical native X25519 recipient validation applies to setup, configuration, SOPS metadata and recovery. Use the recipient derived from the retained private identity, not an example or placeholder. Public encoding validation does not establish possession; independently decrypt and verify a recovery point.

Export a later/current kit interactively:

```bash
sudo vwctl recovery-kit export
```

The same secure identity chooser is used here. You can also supply the already-custodied identity explicitly:

```bash
sudo vwctl recovery-kit export --offline-identity /secure/offline-age-key.txt
```

This keeps identity selection explicit for scripted wrappers, but recovery-kit export itself remains an interactive TTY workflow because its independent ZIP passphrase is entered and confirmed securely at run time.

The command proves the supplied offline identity matches config, proves both operational/offline identities decrypt the same current SOPS document, prompts twice for an independent passphrase of at least 16 characters, creates AES-256 ZIP encryption, verifies the exact member set/encryption, proves correct-password success and wrong/empty/no-password failure, then atomically publishes the archive. Email, when configured/chosen, happens only after ZIP verification and sends only the encrypted ZIP through the existing authenticated SMTP owner.

**Password custody:** never put the ZIP passphrase in email, config, secrets, argv, environment, or a file beside the archive. Store or communicate it separately from the ZIP. Interactive recovery-kit selection also supplies this passphrase with echo disabled and the secure 7-Zip stdin transport; it is never placed in argv or the environment.

For non-TTY explicit restore callers, both `--identity` and `--confirm RESTORE` are required; missing confirmation fails before recovery staging or live mutation. For non-TTY recovery verification callers, omission of `--identity` is an immediate error. For non-TTY recovery-kit export, omission of `--offline-identity` is an immediate error. Noninteractive workflows never read `/dev/tty`, choose a local recovery kit automatically, or attempt to recover a private identity on their own.

**Transient-key custody:** after successful first-run handoff, the setup-generated offline private identity must no longer exist on the appliance. If setup reports a failed handoff and says that the transient identity remains in `/run`, secure that exact identity before reboot; losing it can strand recovery material already addressed to its public recipient.

## Extract the AES-256 recovery kit

Use software that supports AES-encrypted ZIP archives, on a trusted workstation rather than a cloud preview/extraction service.

- **Ubuntu/Linux with 7-Zip:** `7zz x recovery-kit.zip` (or `7z x recovery-kit.zip` where that is the installed command).
- **macOS:** install 7-Zip if needed (`brew install sevenzip`), then `7zz x recovery-kit.zip`.
- **Windows:** use current 7-Zip (`Extract...`) or `7z x recovery-kit.zip` from a terminal.

Enter the passphrase interactively when prompted.

**Expected success:** exactly the documented members extract. **On failure:** after repeated passphrase/integrity failure, retrieve another verified custody copy; do not weaken or convert the archive in place.

## Retention and explicit cleanup

Plan deletion first:

```bash
sudo vwctl recovery prune --remote 'REMOTE:path' --keep-last 7
```

Execute only after review:

```bash
sudo vwctl recovery prune --remote 'REMOTE:path' --keep-last 7 --confirm
```

The explicit prune command affects only `.vwrec` files under the **specified remote path**; review the Keep/Delete plan and independently verify the retained recovery points and matching Age private identity before confirming.

For routine age-based retention, configure the operator TOML:

```toml
[backup]
remote = "offsite:Vaultwarden-OCI"
local_retention_days = 30
remote_retention_days = 90
```

`0` means keep indefinitely. A positive value prunes files older than that many days only after the current backup has succeeded; configured remote retention waits for upload **and read-back checksum verification**. The just-created recovery point is protected. A one-time `--remote` override never causes automatic deletion on that alternate remote. If pruning itself fails, the backup service reports failure, but the newly verified recovery point remains. Neither local nor remote backup jobs automatically refresh the credential recovery-kit ZIP, so refresh its secure off-server custody after credential rotation.

## Update recovery boundary

Application update verifies a pre-update `.vwrec`. A candidate that fails before possible persistent-state mutation may permit coherent binary rollback. Once candidate runtime may have changed persistent data, the verified pre-update recovery point—not an old binary symlink—is the downgrade boundary. Ubuntu apt/kernel state is outside `.vwrec` recovery. The separate host-maintenance guide first verifies application recovery, then permits reviewed new dependencies without package removals. It never reboots automatically.

When an update has left a valid recovery-required guard, start the guided path:

```bash
sudo vwctl guide update-recovery
```

This workflow is bound to the guard's exact previous release, candidate release,
archive and SHA-256. It reuses the protected offline-identity chooser described
above, including secure paste, an explicitly selected identity file, or an
encrypted recovery-kit ZIP. Private identity material extracted or pasted by
the chooser remains in protected volatile staging and is cleaned up when the
flow ends. The operational key cannot substitute for the matching offline key.

Review the selected transaction before consenting. Wrong-key, corrupt-archive,
changed-guard and cancellation paths do not permit live promotion. The existing
coherent rollback owner restores application data, code selection and matching
systemd units under its mutation lock. It retains recovery protection until
predecessor health succeeds. Failed recovery can leave `current` quarantined;
preserve the guard, artifact and printed recovery command.

If the ordinary launcher cannot run because `current` is quarantined, invoke
the exact installed candidate recorded in that command:

```bash
sudo '/opt/vaultwarden-oci/releases/<recorded-candidate>/vwctl' update recover
```

Use the recorded value in place of the placeholder; do not select another
candidate or execute a source checkout. This terminal-only path requires a valid
active guard and verifies its source. The explicit `update rollback` command
remains supported with its required recorded artifact, checksum, release and
identity arguments, including historical recorded transactions without a guard.
An existing guard must agree with those arguments; neither path overwrites a
conflicting guard or authorizes manual symlink edits. Check grammar safely with
`vwctl update rollback --help`.

If backup, rclone publication, verification, identity selection, restore, or update recovery does not behave as described, use [Troubleshooting](TROUBLESHOOTING.md). Preserve the original recovery artifact and custody material while diagnosing the failure.

### Interrupted ordinary restore: durable reconciliation

After a reboot with all appliance units stopped, the common mutation-lock owner
recreates only its private volatile lock directory and lock inode if absent.
It refuses unsafe existing ownership, permissions, symlinks or nonregular locks;
no service activation or journal removal is needed to obtain the lock.

The ordinary restore owner acquires the existing mutation lock before
decryption, validation and staging, retains it through promotion, stops/removes
containers, synchronizes
the prepared candidates and original targets, and records a root-only
`/var/lib/vaultwarden-oci/state/restore-transaction.json` **before** replacing
any live target. The old targets are retained beside their original paths until
the new configuration, encrypted secrets, application/Caddy state and any
replacement operational identity are durably promoted. The journal is distinct
from the update recovery guard; it never selects an application release.

If restore is interrupted, an immediate rollback may complete. Otherwise the
persistent journal inhibits ordinary start/restart (including boot), backup,
pruning, updates and automation even after process termination. Doctor and
readiness report the unresolved recovery boundary. Do not manually start Docker,
remove the journal, rename rollback directories, edit configuration, or delete
recovery files to bypass it.

First verify dedicated storage and isolate automation; keep services stopped.
Review diagnostics and explicitly authorize the recorded reconciliation:

```bash
sudo vwctl doctor
sudo vwctl recovery reconcile --confirm RECONCILE
```

The command either restores every original target from an uncommitted
transaction or completes cleanup of an already durably committed restore.
It does not decrypt a new archive, start services, resume automation, or change
provider state. Repeating a completed reconciliation reports `absent`. If the
journal, filesystem/device identity or namespace cannot be proven, it fails
closed: retain the journal, staged and rollback objects and independent recovery
point; inspect them on an authorized recovery host before attempting any manual
repair. Never clear the journal merely to get a green status. Review restored
configuration/custody, verify known vault contents and then explicitly start
and separately resume reviewed automation.

The fsync/atomic-rename ordering is designed for abrupt termination on supported
local filesystems; it does not prove survival of physical media failure,
filesystem corruption or storage hardware that disregards durability barriers.
An interrupted decryption can leave protected temporary staging; never export
its contents or private identities as evidence.

### Retention during recovery

Under the same mutation lock as update guard publication/clear, backup and
retention first verify dedicated storage and its recovery state directory.
Retention rechecks that identity after inventory enumeration and before each
deletion; loss or drift stops further deletion and reports failure. A provider
request already issued cannot be undone, so partial pruning is possible.
Retention validates the guard's canonical local archive path and SHA-256. Both routine
local/remote age deletion and explicit remote keep-last pruning preserve that
archive and any matching remote name (including case variants) regardless of
age or count. Unrelated eligible points still follow the approved policy.
An unreadable/malformed guard, missing/altered bound archive, or unresolved
ordinary restore inhibits deletion; repair the recorded recovery boundary
rather than disabling it. Backup success receipts refer only to the newly
verified point, not independent proof of every historical or remote copy.
