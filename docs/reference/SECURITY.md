# Security

VaultWarden-OCI keeps a small explicit trust boundary: one supported Ubuntu 26.04 Resolute appliance host, mandatory dedicated persistent storage, immutable release code, root-owned operator config, SOPS/Age encrypted credentials, volatile plaintext runtime material, Cloudflare-restricted public origin ingress, a closed notification catalog, and explicit recovery/update boundaries.

## Administrator access and evidence

For OCI use the [private-only SSH procedure](../OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md); independently verify the site-specific security lists/NSGs, public Cloudflare HTTPS, non-Cloudflare origin denial and absence of public SSH. A healthy local appliance is not proof of external enforcement. `sudo vwctl handover` is a local report with only allowlisted fields; it is not a fresh provider readback. Optional CrowdSec boot reconciliation is separately consented and does not make the upstream Worker boot-enabled; a new invocation needs its own policy and Fail Open evidence. Review the configured hostname before sharing a report.

## Secrets and privilege

`/etc/vaultwarden-oci/config.toml` is the single durable non-secret operator configuration authority. `/etc/vaultwarden-oci/secrets.sops.yaml` is the encrypted credential authority. The root-only operational Age private identity stays on the appliance. The separate offline recovery private identity is never persistent server state: it normally stays off-host, but terminal-driven first-run setup, including `--auto`, may generate it only in root-owned volatile `/run` storage when no `--offline-recipient` was supplied. Only its public recipient is configured; the private identity enters the verified encrypted recovery kit and is removed from host-side volatile storage only after successful custody handoff. Fully headless setup must receive an existing public recipient. If an operator supplies `--offline-recipient` explicitly, that recipient is authoritative and setup must not silently generate or substitute another identity. Plaintext credentials do not belong in config, release metadata, ordinary logs, argv, or `.vwrec` artifacts. Edit credentials only through `sudo vwctl secrets edit`; the supported plaintext editor quotes known string fields before opening and after saving, and SOPS itself owns encryption and metadata. The two Cloudflare tokens are separate: `cloudflare_dns_token` for certificate DNS-01 and DNS sync, `cloudflare_remediation_token` for the Worker. See [Cloudflare tokens](CLOUDFLARE-TOKENS.md).

Vaultwarden's upstream Admin UI normally persists edits in `DATA_FOLDER/config.json`, and that user file takes precedence over environment configuration. The steady-state appliance must not allow that file to become a second durable authority, but an upgrade also must not silently discard policy that was already saved there. A fresh or explicitly reconciled installation therefore uses `CONFIG_FILE=/tmp/vaultwarden-admin-config.json` on container tmpfs. If an upgrade finds a pre-existing `/data/config.json`, the candidate deliberately keeps that historical file effective until the operator reconciles appliance-supported values through the validated config/SOPS editors and explicitly finalizes the transition. The finalization marker is root-only and bound to the SHA-256 of that exact historical file; the file is retained for evidence rather than deleted. A later modification invalidates the marker and makes reconciliation pending again. Unsupported/incompatible/sensitive legacy key **names** are shown before finalization, but their values are not printed.

Runtime containers use narrow mounts, fixed non-root identities where applicable, dropped capabilities/read-only roots where applicable, and `no-new-privileges`. Volatile generated/decrypted material belongs under `/run/vaultwarden-oci`. A transient setup-generated offline identity is a narrow first-run custody exception to the usual off-host location, not permission to retain that identity under `/run` after successful handoff.

## Dedicated-storage fail-safe

Production services are not allowed to silently write persistent application/recovery state to `/` if the intended volume is missing. Setup, mutating CLI commands, doctor, and the Docker systemd mount guard prove the dedicated storage identity. Missing or wrong storage is an availability failure, not permission to create replacement state on the boot disk. A fully headless `--auto` install that lacks an offline public recipient must fail before storage provisioning or other installation mutation; missing recovery custody is not permission to proceed and repair custody later.

## Caddy trust versus origin filtering

Caddy is an exact-pinned xcaddy build with Cloudflare DNS, Cloudflare trusted-proxy/real-client-IP support, combined Cloudflare ranges, and rate limiting. The trusted-proxy module is the single request-layer authority for trusting the real client IP; the project does not render a second static Cloudflare `trusted_proxies` CIDR list into Caddy.

The host-level `DOCKER-USER` path is separate. It allows published HTTPS only from strictly validated Cloudflare IPv4/IPv6 sources, uses bounded last-known-good data, and fails closed if no safe policy exists. Never disable this filter merely to make an origin test work.

### Origin TLS and its limits

The generated Caddy policy accepts TLS 1.2 and TLS 1.3 only. It deliberately
does not pin cipher names or key-exchange groups: the exact linked Go
toolchain owns the currently reviewed defaults, so unsupported or stale
cipher configuration cannot create a silent downgrade. TLS 1.3 uses Go's
preferred X25519MLKEM768 hybrid key exchange when the peer supports it.
TLS 1.2 and classical TLS 1.3 peers remain compatible; a fallback handshake
does not mean it is post-quantum.

Cloudflare still terminates the visitor-to-edge leg. Configure the zone for
**Full (strict)** and retain a valid origin certificate for the configured
hostname, as described in Cloudflare's
[SSL modes](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/)
and [origin cipher suites](https://developers.cloudflare.com/ssl/origin-configuration/cipher-suites/).
The appliance does not claim that every Cloudflare edge-to-origin connection
uses a hybrid group; prove that separately for the selected zone and current
provider behavior.

Cloudflare
[Authenticated Origin Pulls](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/)
adds client-certificate authentication between Cloudflare and the origin. It
is not configured by this appliance: enabling it would add a provider-managed
certificate trust and renewal boundary. The supported origin protection is
the full TLS certificate/hostname check plus the existing Cloudflare-only
host firewall. Server and client public-key authentication remain classical;
hybrid key exchange protects session establishment but is not end-to-end
application-encryption qualification.

**OCI operator boundary:** SSH is **private-only TCP22** in the target subnet's effective security-list/NSG union; never accept global public SSH22 even when the VM retains a public IPv4 for HTTPS. Prove the private route and authenticated private SSH **before** changing an existing subnet association; use a dedicated list without changing the shared VCN default, and independently read back the effective rules afterward. Cloud Shell Public Network is for GitHub, OCI Service Network for authenticated OCI provider reads, and Private Network Access for private SSH. See [OCI Cloud Shell and private-only SSH](../OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md). Public OCI TCP443 is transport only until host `DOCKER-USER` and external packet-path gates pass.

CrowdSec is separate again. It ingests the appliance-owned Caddy and Vaultwarden logs from the private host logging directory plus Ubuntu SSH and kernel/firewall signals. Web log acquisition must not hold the dedicated vault filesystem open. The host engine and INPUT-only firewall bouncer remain independent of application storage; a missing disk still blocks the application. The Cloudflare Worker remediates locally generated proxied web-client decisions where the trusted real client IP is enforceable. Its effective source filter must be exactly `only_include_decisions_from: ["cscli", "crowdsec"]`; broad CAPI/community/list decisions are deliberately kept off the Worker/KV path and consumed by the host-input firewall bouncer instead. A healthy Worker requires an invocation-bound attestation containing that exact source set and a digest of the exact base/local config files. A config edit or new systemd invocation invalidates that proof. The Worker remains boot-disabled and every recreated route requires a fresh explicit Fail Open confirmation for the current invocation.

The CrowdSec nftables firewall bouncer may consume broader CrowdSec/community/list decisions for host services, but it is constrained to the host `input` hook and must not claim Docker `forward` or `DOCKER-USER` ownership.

## Manual Worker Fail Open confirmation

The supported security guide offers a manual decision. In Cloudflare select
the owning account and website, open Worker Routes and edit the exact
bouncer-created route. Set the request-limit failure mode to Fail Open;
review each managed route. Follow [CrowdSec's Worker Route fail-mode instructions](https://docs.crowdsec.net/u/bouncers/cloudflare/).
Then follow the guide's current-invocation confirmation prompt. This does not
restart the Worker and manual acknowledgment is not independent API readback.
If the option or exact route is unavailable, stop and investigate rather than
creating an unrelated custom domain or weakening the origin firewall.
Fail Open allows the request to reach the protected origin if Worker
remediation fails; it is not a guarantee of uninterrupted access.

## Automatic Cloudflare DNS safety

`sudo vwctl guide security` first shows local diagnostics, current Worker
invocation/attestation and the limits of recorded Fail Open evidence. A clean
inactive Worker can be deliberately re-armed; a failed or active-but-unattested
Worker is blocked for diagnosis. Manual confirmation remains an administrator
observation; the optional API path independently reads the exact managed Route.
Both guided paths bind consent and the final confirmation to the reviewed
invocation, refusing a change during verification.

Future one-shot reboot reconciliation is a separate explicit opt-in through
`vwctl crowdsec boot-enable --yes`. It validates current prerequisites and
GET-only exact Route evidence before enabling the existing unit, without
starting it immediately. `boot-disable --yes` disables future runs without
stopping the Worker or clearing its failures. The package Worker remains
boot-disabled with `Restart=no`; unsupported provider behavior requires manual
recovery. Last-boot success is historical evidence, never a promise of future
Route availability. See [Operations](../OPERATIONS.md#timers-and-automation).

DNS synchronization reuses the encrypted Cloudflare certificate/DNS token and configured vault hostname. It can update **only one existing Proxied IPv4 A record**, after checking that no explicit AAAA exists; it cannot create a record, disable proxying or manage IPv6. The initial DNS write belongs **after** healthy application startup. Timed DNS failures are independent of local health and transient external failures are debounced.

## `/admin`

When enabled, `/admin` has Vaultwarden's admin token, Caddy per-client rate limiting, and one outer Basic Auth gate. The high-entropy `vaultwarden_admin_token` value in SOPS remains the operator's recoverable `/admin` login secret; at start/restart the appliance uses the exact pinned Vaultwarden image to derive an Argon2id PHC and materializes only that PHC into the Vaultwarden runtime boundary. The source Basic Auth password is likewise encrypted in SOPS; only its derived hash is materialized into volatile Caddy runtime state. Removing both admin secrets deliberately disables/closes the admin route. Both enabled and disabled modes use mutually exclusive Caddy handles before the catch-all proxy. The conservative `/admin*` matcher includes the bare path, subpaths and other admin-prefixed paths; disabled requests receive Caddy HTTP 404 rather than an upstream response. Enabled unauthenticated requests receive HTTP 401 within the rate-limit budget. Doctor checks the live HTTP route graph through the container-local read-only Caddy management endpoint, not just the rendered directive text. Missing, conflicting or unavailable live policy cannot pass. A stopped service does not establish effective enforcement. Explicit readiness separately verifies trusted loopback HTTPS root, API and admin responses; periodic health does not perform these application probes.

The rate limits are intentionally layered rather than duplicated at the same boundary. Caddy's outer interactive `/admin*` route defaults to 60 requests per minute per trusted real client IP, enough for normal Admin HTML/API activity while remaining bounded. Vaultwarden separately retains its much tighter admin-**login** limiter (300-second average interval with a burst of 3 by default). The previous outer 5-requests-per-5-minutes setting applied to every Admin request, not just authentication attempts, and could deny normal navigation or an SMTP test with HTTP 429 before Vaultwarden handled it. Raising only the outer interactive budget does not remove Basic Auth or weaken Vaultwarden's login-specific throttle.

## Notification and SMTP security

Automatic systemd failure emails are **disabled until** an administrator selects a supported `[notifications]` HTTPS provider, recipient and encrypted `email_api_token`. SMTP for Vaultwarden invitations alone does **not** enable failure alerting. Operational HTTPS providers are defined only in immutable `email-providers.toml`. Operator config can select supported IDs/options but cannot inject arbitrary endpoints, auth headers/modes, request templates, success rules, or retry rules. Authorization-bearing HTTPS requests retain TLS validation and do not silently follow unsafe credential-bearing redirects.

Vaultwarden application mail and the appliance direct-SMTP path share the common `[smtp]` host/port/security/sender/timeout values and SOPS `smtp_username`/`smtp_password`; Vaultwarden does not receive a separate credential set. `smtp.embed_images`, `smtp.accept_invalid_certs`, and `smtp.accept_invalid_hostnames` are Vaultwarden application-mail controls, not appliance-direct-SMTP controls. The direct operational SMTP implementation always creates a normal validating TLS context and intentionally ignores Vaultwarden's invalid-certificate/hostname exceptions. Do not weaken that boundary merely to make an application-specific exception behave the same everywhere. Operational SMTP fallback follows only an eligible transient API/network result. Permanent/authentication/TLS/ambiguous delivery failures remain visible; there is no local MTA, durable spool, queue, or dead-letter service.

## Recovery and update security

A `.vwrec` is encrypted application state and excludes the server operational Age private key. New recovery points require a single native hybrid Age ML-KEM-768 + X25519 stanza; SOPS requires exactly two distinct intended hybrid recipients with their own hybrid-encrypted data-key stanzas. The verified tool suite refuses classical or unsupported ciphertext. An actual independent off-host decryption remains necessary to prove possession and recoverability. The recovery-kit ZIP is a different credential artifact with AES-256 encryption and an independent interactively entered passphrase. The ZIP must be fully verified before email handoff. Terminal-driven `--auto` can automate installation while still requiring this human recovery-kit passphrase/custody boundary when setup generated the offline identity; `--auto` does not weaken that boundary.

**Restore authorization boundary:** selecting a backup, acquiring the offline Age identity, downloading remote bytes, and verifying the manifest/SOPS happen before the final `RESTORE` decision; they may use private temporary staging but do not stop production services or replace live application state. Guided **and explicit interactive** restore commands require a typed `RESTORE` after the verified full source path is shown. Unattended explicit restore requires both the offline identity and an opt-in `--confirm RESTORE`, not merely a file path. Cancellation does not record a successful verification or change live config, secrets, recovery metadata, or application databases. Internal restore-engine calls are privileged and still guarded by the global mutation lock at promotion.

Read-only remote restore discovery uses rclone's recursive listing and requires each reported recovery object to have a consistent, safe **relative** path before the full object location is offered for selection. Discovery does not change or expand the non-recursive deletion scope of scheduled or explicit retention; the selected object must still pass Age/SOPS/manifest verification before any restore mutation.

**One-backup/two-copies policy:** remote publishing happens only with an explicitly saved `[backup] remote` destination (or a consciously chosen one-time override). The daily timer and manual backup use the same guarded implementation: local Age encryption and recovery verification, then remote append-only publication and independent SHA-256 readback, all within one invocation. If remote publication fails, the local point is kept and the job fails, with no retention pruning. The application must never auto-select a cloud destination just because root's rclone configuration exists. Restore surfaces the recovered backup destination and age-retention policy so a disabled remote or aggressive historical pruning cannot be silently mistaken for current protection.

Offsite `.vwrec` publication is guarded by an explicit remote-name existence check before upload, transfer-side `--ignore-existing`/`--immutable`, and mandatory read-back SHA-256 verification. Existing-name collisions and unreadable destination listings fail closed, retaining the verified local artifact. This is **not** a backend-enforced object-lock/WORM policy: external concurrent clients and provider storage behavior remain separate threat boundaries. Where available, independently enable provider versioning or immutable retention for disaster-recovery copies.

Application updates stage exact immutable content, verify a pre-update recovery point, health-gate activation, and refuse unsafe old-binary rollback after possible persistent-state mutation. A compatibility update that must recreate the Cloudflare Worker may stop before recovery so the operator can set the new route Fail Open and confirm that new local-only invocation; the previous Fail Open proof is never carried across the restart. Broader host CrowdSec package/Hub/acquisition/firewall migration is not performed until the rerun has a verified recovery point and enters candidate activation under the update transaction. Ubuntu package changes remain a separate recovery domain and the appliance never auto-reboots.

A pre-existing Vaultwarden Admin `config.json` is a bounded upgrade-compatibility exception to the single-authority steady state. Keeping it effective until explicit reconciliation is safer than silently replacing its policy. It must not become an open-ended second config framework: once supported values are reconciled and the operator explicitly acknowledges legacy-only/sensitive keys, the next start/restart returns to tmpfs Admin persistence and `config.toml`/SOPS-only durable authority.

## Unsupported security-expanding designs

Do not add another Docker firewall owner, give the CrowdSec firewall bouncer `forward`/`DOCKER-USER` ownership, add an enterprise identity stack, arbitrary notification scripting, KMS/provider framework, dynamic plugin framework, Postfix/queue, generic repair engine, HA/Kubernetes layer, or compatibility reader for an earlier archive format without an explicit new product decision.

After security or credential changes, accept the interactive restart offer when appropriate or restart explicitly, then run:

```bash
sudo vwctl doctor --json
```

A human dashboard summary must never reinterpret a doctor `FAIL` as success.
