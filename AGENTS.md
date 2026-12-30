# AGENTS.md — VaultWarden-OCI repository map

## Current release objective

Prepare the first public stable release (0.1.0). The current line is
`release/0.1.0-psm` (Ubuntu 26.04 only, hybrid Age/SOPS, paravirtualized or
single-path iSCSI storage, hybrid-capable origin TLS and unified diagnostics).
Read the authoritative [PSM-STATUS](development/modernization/PSM-STATUS.md)
and [PSM-04F integrated review](development/modernization/PSM-04F-REVIEW.md).
Verify the exact remote checkpoint and required CI jobs before the separately
authorized [native ARM64 stage](development/modernization/PSM-NATIVE-ARM64-ACCEPTANCE.md).
Native instruments are prepared only; they must not be executed on protected hosts.
PSM-04L corrective engineering uses the verified K source tree and the isolated
`corrective/psm-04l-crowdsec-storage` branch. Read the
[T9U handover and epoch boundary](development/modernization/PSM-04L-T9U-HANDOVER.md).
See [PSM-04L review](development/modernization/PSM-04L-REVIEW.md).
R5E qualified tree `7b334e9d8f23861ffff7dddc57fde812e0fe0893`
passed 1,263/1,263 source regression tests on Ubuntu 26.04 ARM64.
Later documentation and acceptance instrument changes are not that tested tree. Exact
remote CI and installed corrected native qualification remain outstanding.
Preserve VM3, VM4 and all previous receipts; do not overlay the installed
release. The stable immutable updater refuses this same-version pair; the
bounded supported route is independent replacement recovery, not migration.
Use the handover preservation review; a separate fresh-host chain and
independent provider disposition are required. Hosted CI remains
PENDING_EXTERNAL_SERVICE; no substituted local result. Publication HOLD.
PSM-04K addresses native blank-device admission after PSM-04J. The former
acceptance chains (including VM4 open P-A) remain historical; no closure
or native corrected-candidate qualification has been established.
Do not patch an installed immutable release or relabel prior case receipts.
See [the current corrective review](development/modernization/PSM-04K-REVIEW.md).
PSM-04H reserves one dedicated OCI custody VM and one appliance slot.
The only current native launcher follows P → RI → I → RP with admission,
per-role case closures, independent encrypted recovery and immutable event
pins. Do not contact retired roles. K never becomes an appliance; verify
its identity, no active swap and bounded volatile staging. Cloud Shell is
coordination only after confirmed active swap. The PSM-04G dual-appliance
coordinator is retained for regression/reference, not an operational CLI.
PSM-05 release reconciliation has not started.

Earlier history: the software refinement
was squash-integrated into the development branch at
`30c501e654fa6341f960955c359de40bf556c459`. Documentation refinement was integrated into v3 at
`c632e4bbd38b3740b0c675ba0353932d4b12959b`. Public release remains on HOLD;
see the [focused publication-risk review](development/reports/PUBLICATION-RISK-REVIEW.md).
The operator's 2026-12-27 release-sequence decision is to complete
first-release diagnostics integration and exact native ARM64 acceptance
before publication; see the [integration record](development/diagnostics/DXI-INTEGRATION-STATUS.md).
No publication while mandatory gates or unaccepted residual risks remain.
Production deployment remains a separate authorization. The release is fresh-install only:
`release-predecessors.json` is intentionally empty. Never promote an
unsupported development update or rewrite a historical archive.

Stage J corrective development (J2B3B) is closed PASS_SCOPED at
`1f307bbb6f8a5c55d7b62ddc6d60fa50c0eb4108`. Native ARM64 corrective
qualification (J2B3C) is PASS_SCOPED; the [final closure record](development/reports/RELEASE-REFINEMENT.md#j2c--j2d-final-readiness-disposition-2026-12-26)
records the verified scope and outstanding publication gates. Integration
into v3 is separately authorized; publication and production deployment
remain separate decisions. Do not treat a passing Doctor or zero findings
in one image as universal security clearance.

Qualification is scoped, not universal. Read
[RS-03 qualification](development/acceptance/RS03-RELEASE-QUALIFICATION.md)
and the current refinement review. Earlier native results remain historical;
no repeat of unchanged acceptance is required merely to create evidence.
ARM64 native OCI qualification is mandatory; AMD64 CI/build coverage is
supplementary. Preserve native AMD64, credential, recovery, security and
provider limitations. Do not use protected acceptance or production hosts
for candidate mutation.

## Start here

VaultWarden-OCI is a fresh-install Vaultwarden appliance for a small team of roughly 10 users, operated by a junior administrator on Ubuntu 26.04 LTS Resolute. `amd64` and `arm64` are supported targets. The runtime is cloud-provider neutral, with Cloudflare as the supported public-edge model.

The product was developed greenfield using an earlier implementation only as a source of proven operator/security/recovery lessons. **The earlier UI/UX is a design reference; the earlier backend architecture is not a compatibility target.** Do not recreate Make-based orchestration, Postfix/queues, backup tiers, migration compatibility, broad helper libraries, or the old test architecture.

For each task, use this order of authority:

1. explicit human instructions for the current task;
2. `development/PROJECT-BOUNDARY.md` and `development/DECISIONS.md` as the durable product/implementation contract;
3. current implementation, CLI parsers, schema, tests and acceptance evidence; then the administrator manuals in `docs/runbooks/` and `docs/reference/`;
4. this file as the repository map;
5. historical material only as evidence/rationale unless the human explicitly promotes it for the task.

`development/reports/TEST-STRATEGY.md` is the current supporting validation policy. [The consolidated historical infrastructure and host acceptance record](development/acceptance/HISTORICAL-INFRASTRUCTURE-ACCEPTANCE.md) records **historical results, not a second product authority**. Obsolete workstream prompt archives do not belong in the normal repository surface.

## Maintenance and security policy

- Design for unattended normal operation and a junior administrator. Routine human maintenance is weekly Ubuntu package updates, a deliberate reboot when required, supported application/container updates through the existing guide, and supported Ubuntu LTS transitions when necessary. Do not promise untested LTS transitions.
- Prefer official upstream images and supported fixes. Project maintainers own component pins, custom Caddy dependencies, architecture builds and CI security qualification; administrators do not maintain upstream libraries or reconcile CVEs.
- Assess material applicable security risks, available supported fixes, exposure and residual limitations. Zero scanner findings is not a release requirement. Do not fork upstream images merely to eliminate scanner rows, suppress findings, or waive unresolved material release risks.
- Reuse existing update, host-maintenance, dashboard and recovery owners. Automate checks and actionable reporting; retain deliberate approval for application changes and reboots. No resident vulnerability scanner or mandatory Ubuntu Pro enrollment. Host maintenance simulates and applies `apt-get --with-new-pkgs --no-remove upgrade` with matching semantics, fresh guarded simulation, no removals and no automatic reboot. Setup only advises.

## Product invariants

- Supported hosts are Ubuntu 26.04 LTS Resolute on `amd64` and `arm64`. Ubuntu 24.04 is unsupported for the current candidate; earlier scoped real-host results remain historical evidence. Ubuntu 26.04 ARM64 has historical disposable OCI qualification, most recently rc.34 and rc.35 for the scopes recorded above. It does not imply equivalent qualification of this candidate, 26.04 AMD64 real-host coverage or production approval.
- Production persistent application state must live on a dedicated storage filesystem/volume. A root-only host is not a supported production install.
- The normal first-run human path is `setup.sh`: validate host/storage, install dependencies and the appliance, prepopulate config from operator inputs, assist secrets/recovery custody, then leave an explicit config/secrets -> start path.
- `setup.sh` supports interactive mode, `--auto`, and an independent explicit `--use-latest` override. Terminal-driven `--auto` may generate the separate offline Age identity only when no `--offline-recipient` was supplied, keep that private identity only in root-owned volatile storage, and require verified recovery-kit handoff before deleting it. Fully headless `--auto` requires an existing public `--offline-recipient`. An explicitly supplied recipient is authoritative and must never be silently replaced. Frontend custody decisions must use the same authoritative CLI grammar/parser as the installer rather than ad-hoc raw-token inspection.
- `--use-latest` resolves once to exact immutable values and must never leave floating `latest` state. The setup frontend must interpret `--use-latest` and `--auto` through the same CLI grammar used by the installer so supported value/long-option forms cannot bypass confirmation semantics.
- `dashboard.sh` is a supported day-2 human interface. `vwctl` remains the implementation/mutation authority. One implementation authority does not mean one user interface.
- Retain useful color-coded/AMTM-style interaction conventions from the earlier product as the visual/interaction reference.
- Native Ubuntu 26.04 Python 3.14 standard-library-first owns structured config/state/validation/update/recovery logic. Bash remains thin bootstrap/UI/host glue where materially simpler.
- One operator-editable non-secret authority under `/etc/vaultwarden-oci`, one encrypted SOPS secret document, and one source-controlled exact version manifest.
- Credential values are presented double-quoted through the supported SOPS plaintext editor; never reserialize ciphertext or SOPS metadata. The canonical DNS credential is `cloudflare_dns_token` for certificate DNS-01 and DNS synchronization; keep `cloudflare_remediation_token` separate. Reject mixed names and do not create broad compatibility readers. A stopped, authorized disposable development host can rename the legacy key through the validated editor as documented.
- SOPS + Age remains the secret mechanism. The operational Age private key is root-only. The separate offline recovery private identity is never persistent server state; it normally stays off-host and may exist on the appliance only transiently in root-only volatile storage during the supported first-run recovery-kit handoff.
- A password-protected recovery-kit ZIP is a separate credential-handoff artifact from the normal encrypted `.vwrec` application recovery point.
- Caddy remains an exact-pinned xcaddy custom build. Reviewed same-module security replacements in versions.toml must participate in the frozen build identity and be verified in actual linked build metadata on both target architectures. Exact runtime Alpine security package corrections, if required, must use a supported signed repository, be included in frozen Caddy image identity, and be tested on both architectures. Keep Cloudflare DNS, Cloudflare trusted-proxy/real-client-IP support, combined Cloudflare IP ranges, and Caddy rate limiting.
- Caddy's Cloudflare trusted-proxy module owns real-client-IP trust. Do not also generate a static trusted-proxy CIDR block in Caddy.
- Host-level Cloudflare-only origin protection is separate: keep one small fail-closed Docker `DOCKER-USER` path allowing published HTTPS only from validated Cloudflare ranges.
- CrowdSec detects Caddy, Vaultwarden, SSH/Linux, and kernel/firewall abuse. Proxied real-client web decisions are remediated through Cloudflare. A separate nftables firewall bouncer may enforce broad/community decisions on host `INPUT` only; it must never claim Docker `FORWARD` or `DOCKER-USER` ownership.
- Preserve lightweight `/admin` defense in depth: Vaultwarden admin token, Caddy-side rate limiting, and one simple outer authentication gate.
- Vaultwarden application mail uses direct authenticated SMTP. Operational notification providers remain the closed source-controlled catalog.
- CyberPersons current catalog behavior is authoritative unless official provider documentation is deliberately re-verified for a focused change: `503` is status-only retry/fallback eligible; `429` account-wide quota/rate-limit and `500 send_failed` are not transient by status alone.
- One encrypted `.vwrec` application recovery format; no public db/full/emergency tier model and no compatibility reader for the earlier archive format.
- Restore retains explicit noninteractive CLI forms and also has a guided local/remote picker for humans.
- Recovery-kit ZIP: AES-256, passphrase entered/confirmed interactively, independent of stored credentials, never argv/env/file/email, fully verified before email is attempted.
- Application updates are operator-driven: discover a stable project release, stage/download/build before downtime, verify a pre-update recovery point, activate an immutable release, health-gate it, and roll back coherently when safe. Automatic checking/notification is supported; unattended apply is not the default.
- Direct source-layout update compatibility is guaranteed only from the explicitly tested supported predecessor release. The public updater does not offer arbitrary intermediate-release selection; do not promise undocumented incremental hops. Older unsupported development snapshots require a separate compatible recovery procedure using the matching reviewed implementation; no direct historical-archive compatibility is promised.
- General Ubuntu package maintenance is separate from application updates. A deliberately implemented/tested supported-predecessor transition may install only a narrowly required appliance host dependency after candidate prevalidation and verified recovery; that dependency is forward-only host state outside `.vwrec` rollback. Application rollback must leave the predecessor healthy with approved security ownership and the same target retryable without destructive package cleanup. This exception never authorizes a general Ubuntu upgrade, kernel change, or reboot. Never auto-reboot.
- Normal product surfaces are release-neutral. Do not introduce product-generation, branch-stage, preview, or implementation-stage names into runtime/docs/file names. Genuine technical schema/archive/release version values remain valid compatibility identifiers.

## Implementation ownership

Use Native supported Python standard-library-first for structured logic: CLI parsing, TOML/config/version handling, validation, subprocess orchestration, locking, diagnostics, secrets orchestration, notification classification, recovery metadata, rclone orchestration, update transactions, and edge policy.

Use Bash only for the smallest bootstrap, interactive operator UI, host/container glue, or cases where shell is materially simpler. Do not let Bash become the owner of structured configuration, retry policy, state machines, complex locking, or recovery/update transactions.

`vwctl` is the mutation/implementation authority. `dashboard.sh` and `setup.sh` may orchestrate or present supported human workflows, but they must call into the same authoritative implementation rather than reimplementing state mutations. `vaultwarden_oci/setup_frontend.py` owns only the first-run human custody wrapper; the install parser and installation mutations remain in `setup.py` and existing owners.

`secrets.py` owns validated credentials and the SOPS plaintext editor callback;
`runtime.py` owns the generated Compose/Caddy paths and read-only managed
locations; recovery and install owners supply their authoritative paths.
Dashboard routes both configuration and recovery menus to `vwctl config locations`.
No file browser, decryption, provider read, or arbitrary path input belongs there.

The installed operator-editable non-secret config authority is `/etc/vaultwarden-oci/config.toml`; the source-controlled version authority is `versions.toml`. `email-providers.toml` is immutable release metadata, not a second operator-editable config authority.
The manifest determines exact runtime image tags/digests and plugin refs;
SOPS and 7-Zip exact binary checksums belong to the existing installer owner.
7-Zip is a narrow upstream exception for the recovery-kit parser because
ordinary Ubuntu repositories lack the reviewed security fix; it uses an
absolute managed path, not a distro fallback. Maintain and test both
architecture pins; Ubuntu Pro stays optional. Other host dependencies use
signed Ubuntu/Docker/CrowdSec package repositories and
maintained OS updates, not a blanket apt freeze. Record actual installed
versions per OS/architecture at qualification; do not mistake upstream tags
or builder image environment metadata for the custom binary's linked
dependency versions. Validate Caddy build-info and security exposure on both
architectures. Do not claim post-quantum recovery support without an explicit
design and interoperability qualification.

## Design discipline

Prefer the smallest coherent owner and fewest clear files. Do not add speculative frameworks, dynamic plugin/provider registries, ORMs, daemons, databases, event buses, workflow engines, generic transaction frameworks, distributed locks, Kubernetes/Swarm/HA abstractions, storage abstractions, updater daemons, monitoring stacks, or generic cloud/notification/firewall frameworks without an explicit product decision.

Do not recreate earlier Make orchestration, Postfix/local MTA, backup tiers, broad repair commands, generic Docker cleanup, or migration compatibility. A useful earlier UI/security behavior may be copied conceptually; its implementation shape is not required.

## Operator diagnostics

Operator diagnostics are a permanent component of VaultWarden-OCI. Diagnostics
must derive applicable requirements from authoritative project policies,
installed release metadata and supported production interfaces rather than
maintaining independent version-specific requirements.

Routine operating system qualification, dependency updates and container version
updates must preserve diagnostic compatibility and exercise the interfaces
diagnostics consumes. Unknown or incompatible evidence must not silently become
PASS. Diagnostics remain capability-driven and operationally read-only; they
must not acquire a separate updater, provider registry, policy model, service or
database. Diagnostic functionality ships with the immutable VaultWarden-OCI
release, and normal future release qualification includes applicable diagnostic
regression and native acceptance coverage.

## Testing and working rules

Use three permanent validation layers: focused unit tests, small integration tests, and disposable real-host release acceptance. Continue native-Python/OS-sensitive CI on Ubuntu 26.04 for both supported architectures. Historical Ubuntu 24.04 and rc.11/rc.12 or later host evidence is limited to the scope in
[the qualification records](development/acceptance/RS03-RELEASE-QUALIFICATION.md).
For changed dependency builds and credential schema, require exact-source
fresh installation, startup, DNS-01, DDNS, application functions including
client compatibility, security integrations, backup and independent restore
verification, plus applicable update/rollback refusal. Keep historical scope
distinct from newly observed evidence. Ubuntu 26.04 AMD64 real-host and
production cutover remain `NOT RUN`. Test security, availability, recoverability, and operator truthfulness rather than private source structure.

Before editing, confirm the current branch/head and inspect the existing owner of the behavior. Keep changes bounded to the assigned task. Preserve secret redaction, fail-closed security boundaries, truthful success/failure reporting, and recoverability.

For setup/custody changes, test both terminal-driven and fully headless `--auto`, explicit-recipient preservation in supported CLI forms, failure before storage mutation when headless custody is missing, and transient-key cleanup only after successful handoff.

Run validation proportional to the change and report exactly what ran and what did not. Never claim host, architecture, provider, CI, destructive, or release validation that was not actually performed.
## Administrator documentation

Use the task-oriented [runbooks](README.md#get-started) as the primary
junior administrator workflow and the reference documents for technical
detail. Preserve legacy entry points as navigation, not duplicate manuals.
Keep an immutable implementation-grounded verification record under
`development/documentation/`: inspect the actual command owners, parser,
schema, service definitions, and relevant tests before changing instruction
text. Verify external-provider instructions against current authoritative
sources; label unverified external steps. Each runbook must identify its
starting conditions, execution location, consequential confirmation,
expected result, safe failure path and completion criteria. Validate
commands, internal links and anchors, source artifact inclusion and
administrator journeys after changes. Never invent unsupported commands,
prompts, paths, guarantees or successful output. Keep deployment and
publication approval separate.
