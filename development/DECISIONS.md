# VaultWarden-OCI durable decisions

Status: accepted durable product and implementation decisions.

This file complements `development/PROJECT-BOUNDARY.md`. It intentionally consolidates the durable contract rather than creating one ADR per bullet. Historical audit reports remain evidence and rationale, not competing product authority.

## 1. Product and compatibility boundary

**Decision:** VaultWarden-OCI is a fresh-install small-team appliance for roughly 10 users, operated by a junior administrator. The supported host is Ubuntu 26.04 LTS Resolute on `amd64` and `arm64`. Ubuntu 24.04 remains historical evidence only, not an active installation target. The runtime remains cloud-provider neutral; OCI is the principal deployment environment, not a runtime dependency.

The earlier product is intentionally retained as a **UI/UX, security, and behavioral design reference**. Its backend architecture is **not** a compatibility target. Do not recreate Make orchestration, Postfix/queue machinery, multiple backup tiers, migration/archive compatibility, broad helper libraries, broad repair commands, generic Docker cleanup, or the old implementation/test shape merely because they existed before.

## 2. Language and ownership boundary

**Decision:** The appliance uses Ubuntu 26.04's native Python 3.14 with a standard-library-first design. Bash is limited to thin bootstrap, supported interactive UI, host/container glue, or cases where shell is materially simpler.

Python owns configuration/version parsing, CLI dispatch, normalized subprocess execution, validation, locking, diagnostics, SOPS/Age orchestration, notification catalog/transport orchestration and failure classification, recovery metadata/orchestration, rclone orchestration, update transactions, and Cloudflare origin policy.

`vwctl` is the implementation and mutation authority. `setup.sh` and `dashboard.sh` are supported human interfaces and may orchestrate `vwctl`, but must not become independent mutation implementations.

Do not introduce frameworks, dynamic plugin/provider registries, ORMs, daemons, databases, event buses, workflow engines, generic transaction frameworks, distributed locks, Kubernetes/Swarm/HA layers, storage abstractions, updater daemons, or new monitoring stacks without a new explicit product decision.

## 3. Production storage invariant

**Decision:** Production persistent application state must reside on a dedicated storage filesystem/volume separate from the boot/root filesystem. A root-only production host is unsupported.

The setup/install path must validate this before accepting a production installation. Persistent application/recovery state must not silently fall back to root when the dedicated storage is unavailable. Host startup must fail safely rather than starting the application against the wrong filesystem.

The exact mount path/device mechanics are implementation details, but there is only one supported production invariant: persistent application state is on dedicated storage. Before formatting or mounting an unmounted state directory, recheck that it is a real empty directory (or absent). Refuse unexpected root data rather than concealing it beneath a mount. Diagnostics classify malformed or missing transport evidence as UNKNOWN, not healthy; they do not reconnect or mount devices.

The kernel mount table is authoritative for mount topology. A private
namespace may expose an exact writable state-directory mount below a
read-only primary view of the same writable filesystem. Require matching
device, filesystem root, parent and directory inode, an exclusive host
mount, and no unauthorized descendants. Linux nsfs namespace-handle roots
are valid kernel evidence but are not ordinary filesystem paths; recognize
them only for nsfs and retain their records for unauthorized-mount checks.
Malformed evidence fails closed. Production hardening remains unchanged.
For an unmounted device, accept only an empty list or a single null item
from lsblk and corroborate both the host and caller mount tables by kernel
block number. Missing/null fields, invalid/duplicate targets and mount
contradictions are not blank-device evidence. This does not establish
blank filesystem signatures or authorize formatting.

## 4. Configuration, secrets, and release authorities

**Decision:** There is one installed operator-editable non-secret configuration authority under `/etc/vaultwarden-oci`, one structured encrypted SOPS secret document, and one source-controlled exact version manifest.

Current canonical authorities are:

```text
/etc/vaultwarden-oci/config.toml
/etc/vaultwarden-oci/secrets.sops.yaml
versions.toml
```

`email-providers.toml` is immutable source-controlled release metadata, not a second operator-editable config authority. Operators may select supported provider IDs/options through normal config but may not define arbitrary endpoints, auth modes, headers, payload templates, success rules, retry rules, or general HTTP behavior.

Do not create a repository `.env` -> installed env -> generated env synchronization chain or another operator-editable representation of the same configuration.

## 5. First-run setup and `--use-latest`

**Decision:** The normal first-run experience is `setup.sh`.

It must:

1. validate Ubuntu/architecture and dedicated production storage;
2. install required dependencies;
3. install the appliance;
4. prepopulate normal configuration from operator inputs;
5. assist creation/custody of secrets and recovery material;
6. leave an explicit config/secrets -> start path with truthful success/failure guidance.

`setup.sh` supports interactive operation, `--auto`, and an independent explicit `--use-latest` override. `--auto` does not imply `--use-latest` and means automatic installation steps, not necessarily a fully headless recovery-custody workflow.

When setup is attached to an interactive terminal and no `--offline-recipient` was supplied, both normal interactive setup and terminal-driven `--auto` may generate the separate offline Age identity only in root-owned volatile storage, pass only its public recipient into the installation owner, and require the existing verified recovery-kit handoff before deleting the private identity. For this generated-custody path, setup completes and validates the external runtime config/SOPS credentials needed for a truthful complete initial kit and authenticated SMTP delivery before the kit is published or email is offered. The recovery-kit passphrase and final custody acknowledgement remain interactive security boundaries even when the install steps use `--auto`.

A fully headless `--auto` run has no safe private-key handoff channel, so it must require an existing public `--offline-recipient` and fail before storage provisioning or other installation mutation when that custody input is missing. An explicitly supplied recipient is authoritative and must never be silently replaced by a generated recipient. Strict shared native hybrid Age ML-KEM-768 + X25519 public recipient validation rejects malformed encoding, checksum, key length, padding, and unusable or unsupported public keys before provisioning storage. Public validation is not private custody proof.

Frontend decisions about recipient presence, `--auto`, and `--use-latest` must use the authoritative setup CLI grammar/parser. Do not infer value-option presence from exact raw argv tokens in a way that can disagree with supported split, equals, or parser-accepted long-option forms.

`--use-latest` is a supported explicit operator choice, not a development-only feature. It resolves each remote version/image boundary once, freezes exact immutable values/digests, and records/uses only those values. It must never leave floating `latest` state behind.

Normal production releases remain exact and immutable after resolution. Setup serializes custody preflight, storage/layout and credential publication through the existing appliance mutation lock; nested layout acquisition is an explicit in-process reuse. Only a pristine factory config or an empty first-run placeholder may be initialized. Existing encrypted credentials require the matching private regular config before any storage provisioning; missing, unsafe or changed configuration calls for preserving and restoring the original, not silently reconstructing it.

## 6. Day-2 operator interface

**Decision:** `dashboard.sh` is a supported human day-2 interface, using the useful color-coded/AMTM-style interaction conventions of the earlier product as its visual/interaction reference.

The dashboard may display health/state and guide operations, but mutations must delegate to `vwctl`. One implementation authority does not mean one user interface.

`vwctl status`, `vwctl doctor [--json]`, logs, and explicit CLI forms remain first-class for automation and troubleshooting.

## 7. SOPS + Age and recovery identity custody

**Decision:** SOPS + Age remains the secret mechanism with one structured encrypted document and separate operational/offline identities.

The operational Age private key is root-only on the server. The separate offline recovery private identity is never persistent server state. It normally remains off-host; the supported first-run terminal custody flow may hold a newly generated offline identity only in root-owned volatile storage until the verified recovery-kit handoff completes. After successful handoff, that transient host-side private identity must be removed. If handoff fails or is not acknowledged, setup must report the retained volatile identity truthfully so the operator can secure that exact identity before reboot.

Plaintext secrets do not belong in operator TOML, release metadata, argv, ordinary logs, or persistent temporary files.

The supported secrets editor uses SOPS's plaintext editor callback to present
supported credential strings consistently double-quoted and reject malformed
or ambiguous documents before saving. It does not format encrypted YAML or
change SOPS recipient metadata. The canonical DNS credential is
`cloudflare_dns_token`; a development-only explicit key rename through the
validated editor preserves values and recipient custody, with mixed key
definitions rejected. There is no public old-schema reader.

Setup installs the official checksum-pinned 7-Zip 26.06 recovery-kit parser for both supported architectures as a narrow exception to signed APT host dependency management (Ubuntu USN-9534-1 fixes were ESM-only on both supported LTS releases at review). Recovery-kit operations use the managed absolute path without falling back to a distro parser. The project maintainer owns pin refresh and real ZIP compatibility checks; any future supported application predecessor transition must qualify dependency updates before activation. Ubuntu Pro remains optional.

SOPS/Age provide cryptography. Do not add project cryptography, a KMS abstraction, a secrets-provider framework, or a second secrets authority.

## 8. Recovery kit versus application recovery

**Decision:** The password-protected recovery-kit ZIP is a separate credential-handoff artifact from the normal `.vwrec` application recovery point.

Recovery-kit rules:

- AES-256 encrypted ZIP;
- passphrase entered and confirmed interactively;
- passphrase independent of stored project credentials;
- passphrase never supplied via argv, environment variable, file, or email;
- encrypted ZIP fully verified before email is attempted;
- email failure must not be represented as successful handoff;
- setup-generated custody completes/validates required external runtime credentials before publishing the initial complete kit, so SMTP delivery is actually available and the kit is not frozen before those credentials exist;
- first-run generated custody includes the matching offline recovery private identity plus the operational identity and current generated/SOPS-managed credential values;
- a setup-generated offline identity is removed from host-side volatile storage only after successful handoff.

Application recovery remains one encrypted `.vwrec` format. There is no public `db`/`full`/`emergency` tier model and no compatibility reader for the earlier archive format.

Human restore has a guided local/remote picker in the useful style of the earlier product while explicit noninteractive CLI forms remain for automation.

## 9. Caddy build and real-client-IP ownership

**Decision:** Caddy remains an exact-pinned xcaddy custom build carrying the useful modules from the earlier product:

- Cloudflare DNS;
- Cloudflare trusted-proxy/real-client-IP support;
- combined Cloudflare IP ranges;
- Caddy rate limiting.

Caddy's Cloudflare trusted-proxy module owns real-client-IP trust. Do not also generate a static Cloudflare CIDR list for `trusted_proxies` in Caddy.

Caddy-side rate limiting is used for lightweight abuse controls including `/admin` and selected authentication/API paths.

Generated origin TLS is explicitly limited to TLS 1.2 and 1.3. Ciphers and
key-exchange groups remain owned by the exact linked Go defaults: do not pin
an unsupported Caddy cipher list or override Go's X25519MLKEM768 preference.
Real isolated negotiation must prove the exact custom binary; a linked Go
version or configuration string alone is not evidence. Cloudflare Full
(strict) validates the origin server certificate and hostname, while the
separate Cloudflare-only host filter protects network origin access.
Authenticated Origin Pulls and any other new certificate authority are not
part of this candidate.

Ubuntu 26.04 OpenSSH is retained from the signed distribution. Do not build a
custom SSH server or replace the effective KEX list: current clients may
negotiate ML-KEM-768 + X25519 while supported older clients retain a
compatible fallback. SSH host/user-key authentication remains classical and
requires independent native acceptance; transport hybrid KEX is not
end-to-end quantum safety.

## 10. Cloudflare origin security and CrowdSec

**Decision:** Real-client-IP trust, origin network filtering, CrowdSec detection, and remediation are separate controls with deliberately non-overlapping ownership.

The project owns one small fail-closed Docker `DOCKER-USER` origin-filter path using strictly validated Cloudflare IPv4/IPv6 source ranges. A bounded last-known-good policy may be used. If neither current nor acceptably fresh last-known-good policy is safe, published HTTPS ingress fails closed.

The Caddy trusted-proxy module does **not** replace this host-level origin protection.

The configured Vaultwarden hostname is also owned by one bounded `vwctl` Cloudflare DNS publication path. It reuses the existing SOPS `cloudflare_dns_token` and configured `[site].domain`, discovers the Cloudflare zone rather than persisting another zone-ID authority, discovers the host public IPv4 through bounded direct HTTPS, and may patch only the content of exactly one pre-existing proxied IPv4 A record. Explicit AAAA records, missing/multiple A records, or DNS-only proxy state fail closed for operator review. The token must remain inside the Python owner and never enter argv, environment variables, ordinary logs, or persistent runtime files. The existing five-minute health timer starts local health and DNS synchronization as independent oneshot services rather than serial commands in one failure domain. DNS transport failures use bounded HTTPS retry and must reach three consecutive timer failures before the DNS service enters failure/OnFailure; structural configuration, credential, record-shape, proxy-state, and authoritative-readback failures remain immediate. DNS is ordered after health when both are queued, without requiring health success. Scheduled DNS waits at most 60 seconds for the existing global mutation lock and rechecks storage, update guard, selected immutable source and configuration after acquisition. Contention beyond that bound still skips cleanly for the next interval; the deferral is not completed provider work. Interactive DNS mutations retain immediate lock refusal. This avoids a second scheduler solely for DDNS while preventing transient external HTTPS loss from being reported as a Vaultwarden health outage.

CrowdSec installs the useful earlier-product detection coverage for Caddy, Vaultwarden, Ubuntu SSH/Linux, and kernel/firewall signals. The appliance owns one acquisition file for those sources. Caddy propagates its already-trusted real client IP to Vaultwarden so application-auth decisions are not attributed to a Cloudflare edge address.

The live web-security file acquisitions are ordinary host telemetry, not application state. Store them explicitly under the private host logging root `/var/log/vaultwarden-oci`, on a filesystem distinct from the dedicated data volume. Preserve Caddy JSON and Vaultwarden log formats, rotation, labels, SSH/kernel journal acquisition and existing bouncer boundaries. The installer/runtime reject unsafe paths and dedicated-device aliases; storage authorization still precedes application state creation. No storage fallback, automatic relocation of historical logs, migration of unsupported development installs or recovery archive change is authorized. Host protection must not depend on an active data disk. File rotation is not an instantaneous disk quota; host log capacity and live acquisition/rotation require native qualification.

The lifecycle service may be enabled independently of the scheduling target after an explicit healthy start. Docker must not restart either web container after a daemon/host restart without the lifecycle. Vaultwarden's on-failure policy retains container-error recovery without daemon-start reactivation; Caddy remains restart-disabled. Correctly refusing an unsafe existing lock directory remains mandatory.

Remediation is intentionally split:

- the Cloudflare Worker receives locally generated (`cscli`/`crowdsec`) proxied web-client decisions and remains the enforcement point for real client IPs arriving through Cloudflare;
- the CrowdSec nftables firewall bouncer may consume broader CAPI/community/subscribed-list decisions for direct host services, but it is constrained to the host `input` hook only.

The CrowdSec firewall bouncer must never own Docker `forward` or `DOCKER-USER`. Those remain exclusively owned by the project Cloudflare origin filter, avoiding two independent mutation owners for published container ingress.

**Cloudflare Free Worker availability:** Keep the Worker boot-disabled and its local-only decisions / per-invocation attestation authoritative. The daemon-created Route may default to Fail Closed after each restart. A small **explicit opt-in**, bounded to the single configured hostname and exact managed Worker script, may request Cloudflare's currently accepted but **undocumented** `request_limit_fail_open` field through the existing encrypted remediation token. The invocation can be confirmed programmatically only after a fresh API GET proves the same Route ID, pattern and script report a literal Boolean true and the original Worker source-policy invocation remains current. Unknown/missing field, ambiguous Route, provider error or invocation drift must **not** record a PASS; the existing human Cloudflare dashboard confirmation remains the fallback. Do not create a new edge credential, upstream fork, second daemon, public LAPI, automatic **package Worker unit** boot enablement, or general Cloudflare Route mutation framework for this feature. A Cloudflare API readback proves state at that instant, not continuous provider state. A separately installed, disabled-by-default **one-shot** `vaultwarden-oci-crowdsec-boot.service` may be explicitly enabled by the operator after the candidate is fully installed and accepted. It waits for network, the CrowdSec engine, and the mounted dedicated device, then uses the existing one-shot-token/start/attestation owner and the verified Cloudflare Fail Open API path exactly once, with no automatic retries. Untrusted active state or a previously failed Worker is not automatically reset/restarted. Cloudflare Worker remains `disabled` and `Restart=no`; this preserves the original safety boundary while allowing opt-in unattended re-arm. The upstream bouncer's intentional SIGTERM path returns `exit-code 1` even after cleanup; normalize that specific systemd failed state **only** for an explicit supported stop after independent proof of no process and no remaining Cloudflare Route. Never use global `SuccessExitStatus=1` to suppress genuine crashes.

Do not add another Docker firewall backend or generic firewall/cloud-provider abstraction.

## 11. `/admin` defense in depth

**Decision:** Preserve a small, understandable `/admin` defense-in-depth stack:

1. Vaultwarden admin token;
2. Caddy-side rate limiting;
3. one simple outer authentication gate.

Do not add an enterprise identity stack or multiple redundant outer gates.

## 12. Mail and operational notification catalog

**Decision:** Vaultwarden application mail and project operational notifications are separate concerns.

Vaultwarden application mail uses direct authenticated SMTP.

Operational notifications retain the existing closed built-in HTTPS provider catalog. Canonical IDs remain:

```text
mailersend
sendgrid
mailgun
postmark
resend
cyberpersons
```

`cyberpanel` remains an alias of `cyberpersons`, not a separate transport definition.

The canonical provider-template message vocabulary remains exactly:

```text
from_email
from_name
from_header
to_email
subject
text
```

Routine provider endpoint/auth/request/success/retry changes belong in `email-providers.toml` plus focused tests/docs when the existing schema can represent them safely. Python changes are reserved for a genuinely new transport capability.

### Delivery and fallback policy

Primary HTTPS delivery uses a small bounded retry. Authenticated SMTP fallback is eligible only for failures clearly transient by network semantics or current official provider documentation.

There is no blanket all-`5xx`-is-transient rule. Permanent, authentication, TLS-validation, malformed request/configuration, and ambiguous delivery failures remain visible.

### CyberPersons current verified behavior

Preserve the current catalog/implementation behavior unless official provider documentation is deliberately re-verified for a focused change:

- HTTP `503 service_unavailable` is status-only transient/retry/fallback eligible;
- HTTP `429 rate_limit_exceeded` is **not** transient by status alone because current provider behavior covers account-wide minute/hour/day/month limits shared across API and SMTP credentials;
- HTTP `500 send_failed` is **not** transient by status alone and is not SMTP-fallback eligible merely because it is HTTP 500.

Do not reintroduce the older assumption that CyberPersons 429 is automatically transient.

There is no Postfix/local MTA, durable queue, spool, dead-letter system, persistent retry scheduler, dynamic provider loading, arbitrary HTTP scripting, provider SDK, or generic notification registry.

## 13. Recovery publication and restore

**Decision:** Normal offsite publication is:

```text
create candidate recovery point
-> verify required local contents/integrity/encryption
-> rclone copy/copyto-style publication
-> verify the required remote recovery point
-> report offsite success
```

Normal publication must not use destructive `rclone sync`. Retention/pruning/deletion is a separate explicit operation.

Restore validates/decrypts/checks/stages before live mutation and uses a small explicit promotion boundary. The offline recovery identity remains separate; the operational Age private key is excluded from ordinary recovery artifacts.

No storage-provider framework or background replication daemon is introduced.

## 14. Application updates

**Decision:** Normal application updates are safe, explicit, and operator-driven.

The intended flow is:

```text
discover a stable project release
-> resolve/stage/download/build before downtime
-> verify a pre-update recovery point
-> activate an immutable exact release
-> health-gate
-> roll back coherently when safe
```

Automatic update checking/notification is desirable. Unattended application update apply is not the default.

Rollback must respect persistent-state safety. If candidate runtime activation may have changed persistent state, do not blindly switch binaries backward and pretend that application state was rolled back; the verified pre-update recovery point is the downgrade boundary.

A verified pre-update recovery snapshot may transiently pause/unpause the running containers. The post-snapshot current-runtime gate may wait only for the bounded Docker healthcheck recovery window; persistent unhealthy/stopped services or any unrelated doctor failure still fail closed.

One deliberately narrow supported-predecessor compatibility handoff is allowed when immutable predecessor update code cannot implement a target-required orchestration safety fix. After the exact candidate has passed source/build/config validation and any pre-recovery operator prerequisite, but before recovery or application mutation, the appliance may pre-stage that exact immutable target release and temporarily route only `vwctl update ...` through its update controller. The selected/running predecessor release remains unchanged, and every non-update `vwctl` command must continue to execute from the selected predecessor. The handoff must be durable, idempotent, bound to one explicitly supported release pair and exact target identity, fail closed on launcher/state drift, and restore the canonical `/opt/vaultwarden-oci/current/vwctl` launcher after successful target selection. It must not patch predecessor files in place, alter application data/systemd/runtime state by itself, require a source-checkout command, or become a generic multi-version dispatcher or second mutation authority.

## 15. Ubuntu host package updates

**Decision:** General Ubuntu package maintenance is a separate workflow from normal application updates. Application recovery does not claim to roll back apt/kernel changes, and the project must never auto-reboot the host.

One deliberately narrow compatibility exception is allowed: an explicitly tested supported-predecessor application transition may install a host package that is required for the target appliance's own security/runtime contract when all of the following are true:

- the dependency is bounded to that named compatibility transition rather than being a general host-upgrade mechanism;
- candidate source/build/config validation has already succeeded;
- the pre-update `.vwrec` has been created and verified before the package transaction begins;
- package maintainer service starts are contained and the resulting appliance-owned host policy is fail-closed and explicitly health-proven;
- the transition does not install a kernel, perform a general Ubuntu upgrade, or reboot the host;
- package/host-control changes are treated as **forward-only host state outside `.vwrec` rollback** rather than being silently uninstalled or downgraded during application rollback.

If later candidate activation fails after such a host dependency transition, coherent application rollback restores application data/release selection/systemd application units/guard state only. It must not claim that apt state was restored. The retained forward host state must itself be safe for the predecessor: predecessor health must be proven, security ownership must remain within the approved boundary, and retrying the same supported target update must safely converge without requiring destructive host cleanup.

This exception does not authorize ordinary package drift during application updates. Routine Ubuntu package updates remain owned by the separate host-maintenance workflow.

## 16. Testing boundary

**Decision:** Permanent validation has three layers:

1. focused unit tests;
2. small integration tests;
3. disposable real-host release acceptance on supported Ubuntu architectures where environments are available, alongside native Python 3.14 and OS-sensitive Ubuntu 26.04 compatibility CI. An intentional Ubuntu 26.04 **ARM64 OCI exercise** was subsequently completed for the specific frozen rc.11 and corrected rc.12 gates documented in [the historical acceptance record](acceptance/HISTORICAL-INFRASTRUCTURE-ACCEPTANCE.md). Unsupported or unperformed live-host/provider/product-version gates, including 26.04 AMD64 and this candidate's exact native qualification, remain `NOT RUN`.

Tests protect security, availability, recoverability, and operator truthfulness. Setup/custody coverage must protect the explicit-recipient boundary, supported CLI value forms, headless fail-closed-before-mutation behavior, and transient-key cleanup after handoff. Do not add permanent private source-string/order assertions, prose freezing, duplicated state machines, a custom test-runner product, or a coverage-percentage gate.

## 17. Documentation contract

**Decision:** Administrator documentation is a user manual first. It should provide exact steps, expected success, and recovery/troubleshooting guidance, while distinguishing current implementation limitations from approved product behavior.

The documentation must distinguish terminal-driven `--auto` from fully headless automation: the former may still require human recovery-kit custody when setup generates the offline identity; the latter must provide a pre-existing public recipient. Do not use “noninteractive” as shorthand for both custody modes when that would obscure this security boundary.

Keep the durable documentation set small. Update current authorities instead of creating a new ADR/report for every correction.

## 18. Release-neutral naming end state

**Decision:** Normal product/repository surfaces are release-neutral. Do not leave product-generation names, branch-stage names, preview labels, or implementation-stage labels in normal runtime/docs/file names. Genuine technical schema/archive format version numbers remain valid.

The repository follows this release-neutral end state; future changes must not reintroduce stage-era naming into normal product surfaces.

## Administrator handover and evidence boundary

The guided CLI is the normal novice interface; supported exact-command and noninteractive forms remain available. The human-readable `vwctl handover` report is a read-only presentation over the selected immutable manifest and existing observed operational state. Use explicit allowlists rather than exporting raw status/configuration or redacting a full dump. Do not persist new attestations, introduce another owner, query providers solely for a handover, or interpret an operational observation as deployment approval. Report historical, source/boot/dispatch, current verification and administrator custody responsibilities separately. The separate readiness and support-diagnostic facilities remain authoritative for their own scopes.

### Native corrective candidate evidence epochs

The single-slot acceptance coordinator may append a separately pinned epoch
for a reviewed corrective descendant on the same populated, unsealed P.
Reverify the old immutable ledger, exact artifact, ancestry, old open begin,
complete case impact, new approvals, current installed identity/UUID and
independent qualification receipts. The epoch is not a product upgrade
mechanism or permission to alter existing receipts or waive a failed case.
The first stable release remains fresh-install-only. See the
[epoch protocol](modernization/native/README.md#candidate-transition-before-original-p-retirement)
and [PSM-04L handover](modernization/PSM-04L-T9U-HANDOVER.md).

A populated first-stable corrective pair with the same immutable version
may not use a manual overlay, alternate release selector or bypassed
recovery guard. Where a safe bounded populated update is unavailable,
use supported fresh installation and independent recovery; preserve prior
chain and volumes, require separate admission/authorization, do not seal
the old chain as if a replacement had been formally verified. A read-only
replacement review is not a native event, migration or retirement approval.
