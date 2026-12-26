# First stable release refinement — review and qualification

**Current recommendation:** scoped integration into v3 is authorized; public
release and deployment remain on HOLD pending the final decision. See the
[final readiness disposition](#j2c--j2d-final-readiness-disposition-2026-12-26).
The following dated entries retain their historical dispositions. This is not
a published release or authority to deploy. No production or protected acceptance host
was contacted or changed. Recorded 2026-12-23.

## Baseline and scope

- Starting branch: `release/0.1.0-preparation`; starting commit
  `ea342cdef0cbf035c7c798c9069049fa52fe96d9`; tree
  `fd74ef632002ae0dc507c435884240324724bf29`.
- Implementation branch: `release/0.1.0-refinement`.
- Ubuntu 24.04 LTS (Noble) and 26.04 LTS (Resolute), ARM64 and AMD64;
  dedicated persistent data filesystem. ARM64 native OCI is a release gate;
  AMD64 CI/build is supplementary, not equivalent to native qualification.
- [RS-03 qualification](../acceptance/RS03-RELEASE-QUALIFICATION.md) records
  rc.34 native operational acceptance and rc.35 corrective installation,
  custody and admission qualification, including inherited limitations.
  Historical evidence is unchanged. First stable release admission remains
  fresh-install only, with no supported public predecessor.

## Implemented scope

1. The SOPS plaintext editor shows all administrator credential values in
   double quotes. Scalar-only validation/quotion preserves strings,
   special characters, encrypted metadata and both recipients; rejection,
   cancellation or no change leaves ciphertext untouched. No YAML formatter
   is applied to encrypted SOPS content.
2. The canonical key is `cloudflare_dns_token` for ACME DNS-01 and DDNS.
   `cloudflare_remediation_token` is independent. The explicit existing
   development-host edit path accepts an old-only document for a validated
   rename; simultaneous old/new names fail closed. No permanent fallback
   reads; historical archives use their matching reviewed recovery owner.
3. Read-only `vwctl config locations` is available from Configuration and
   Recovery; paths derive from runtime, recovery and install authorities.
   Includes host/container/remote distinctions and off-host private identity
   custody; does not decrypt, read arbitrary files, contact remote providers
   or mutate state.
4. Updated Vaultwarden and Caddy builder pins; explicitly select the Caddy
   version and local toolchain in the build. CI inspects the actual linked
   binary for known vulnerable dependency versions rather than inferring
   safety from Docker tags. A confirmed vulnerable build required a bounded
   correction using fixed exact upstream same-module replacements.
5. Reviewed README and all administrator manuals for installation order,
   credential scope, editor operation, first start, backups, restore,
   troubleshooting, off-host custody, package maintenance and reboots.
6. Refreshed AGENTS.md with first-stable objective, exact source baseline,
   current owners, qualification boundary, version authority and tests.

## Version and digest inventory

The only source-controlled component manifest is [versions.toml](../../versions.toml).
Both old and candidate image manifests and config objects were read from
the registry and their content hashes checked against their digest.
All six candidate architecture digests match the corresponding current
version-tag platform manifests. Old Caddy builder digests remain valid
immutable objects but are no longer the current tag manifests. Their
image config identifies Go 1.27.4; candidate builder configs identify
Go 1.27.5 and xcaddy 0.4.7 on each architecture.

| Component | Baseline | Candidate |
| --- | --- | --- |
| Vaultwarden | 1.37.5 | 1.38.0 |
| Caddy | 2.11.9 | 2.11.9 |
| Caddy builder Go | 1.27.4 | 1.27.5 |
| xcaddy | 0.4.7 | 0.4.7 |
| Linked x/net | 0.60.0 (initial CI) | 0.64.0 (exact replacement) |
| Linked compress | 1.20.1 (initial CI) | 1.20.2 (exact replacement) |
| Caddy Cloudflare DNS | v0.2.4 | v0.2.4 |
| Caddy Cloudflare IP | f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5 | unchanged |
| Caddy combined IP ranges | v0.0.1 | v0.0.1 |
| Caddy rate limit | v0.1.0 | v0.1.0 |
| SOPS | 3.13.3 | 3.13.3 |
| Age | signed Ubuntu package, X25519 custody | unchanged |

| Image | Architecture | Baseline digest | Candidate digest |
| --- | --- | --- | --- |
| vaultwarden | amd64 | `sha256:f8863ab2519364bfc657144006682a830784e0bb501606d5e34516ee76b60b5c` | `sha256:95bb647cb333f6f7dfa6732532368f837fd857eb64410c63308dc5364dbf82ab` |
| vaultwarden | arm64 | `sha256:2c45fafac6673687cfd50408c537e966d89fa6c53f21dc6de6a4ff5c2a175630` | `sha256:7ec6641bf4360542ea5fced9b8bab8a2a1eedd8911682609f047dde979271129` |
| caddy_builder | amd64 | `sha256:29f98311e17e583811355fa62cc080f71d6f3aa19cf09a9e1494d30579f8bebf` | `sha256:69a8293c8033dcb916b134efb57d0092ebc9f6aa1535d2dda8bda4e1f3eef003` |
| caddy_builder | arm64 | `sha256:f68d5c35fe57f624a04143b87dbea141d2a9eae9264c8bbe8f25eb43f8e40735` | `sha256:285540ddabbc86de04b4e4c1b44234df330b46de89b62cc5fe8661957775dfd4` |
| caddy_runtime | amd64 | `sha256:fc9cbc100585871d18d4e451cca7021785c90a7006087427ae5ceb3e4efe6424` | `sha256:fc9cbc100585871d18d4e451cca7021785c90a7006087427ae5ceb3e4efe6424` |
| caddy_runtime | arm64 | `sha256:9ee998103a2bc0d4392bbe9738b4069da1562d6920b3cd8088cfd098a8270120` | `sha256:9ee998103a2bc0d4392bbe9738b4069da1562d6920b3cd8088cfd098a8270120` |

SOPS installer hashes remain in [setup.py](../../vaultwarden_oci/setup.py):
AMD64 `e5bec3346a873ae91d871550f3e698c1aad962aff462a080e40f25fde17fef6b`;
ARM64 `53b0abacd38ef1b12a66d6c100956691b9cefce018d91f81e73ddf7438b94d77`.
See [upstream SOPS 3.13.3](https://github.com/getsops/sops/releases/tag/v3.13.3).
The local synthetic crypto fixture used independently checksum-verified
upstream Age 1.3.1 and SOPS 3.13.3, not a modified production package policy.

## Upstream security and compatibility

- [Vaultwarden 1.38.0](https://github.com/dani-garcia/vaultwarden/releases/tag/1.38.0)
  contains security fixes with linked advisories
  [GHSA-mjm7-vhfm-hjp7](https://github.com/dani-garcia/vaultwarden/security/advisories/GHSA-mjm7-vhfm-hjp7)
  and [GHSA-9f85-5g8x-mrr8](https://github.com/dani-garcia/vaultwarden/security/advisories/GHSA-9f85-5g8x-mrr8);
  details are not established here beyond the release announcement.
  Web vault 2026.11.5, newer clients 2026.12.0+ require the update, and
  account encryption version 2 requires clients at least 2026.10.1.
  `ENFORCE_SINGLE_ORG_WITH_RESET_PW_POLICY` defaults true; retain the
  upstream policy rather than add a bypass. Exercise compatible clients,
  registration/login, sync, attachments, account-recovery policy and
  ciphertext restoration. Do not perform a binary-only downgrade.
- [Caddy 2.11.9](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)
  is the retained stable server pin. [Go releases](https://go.dev/doc/devel/release)
  identify 1.27.5; registry config proves the builder toolchain, not the actual
  custom binary. [Caddy upstream issue](https://github.com/caddyserver/caddy/issues/8554)
  and [Go advisory](https://pkg.go.dev/vuln/GO-2026-7051) /
  [compress advisory](https://github.com/advisories/GHSA-fpmh-frq8-7rj8)
  establish exposure requiring investigation: upstream Caddy go.mod
  references x/net 0.60.0 and compress 1.20.1; the identified fixed floors
  are x/net 0.64.0 and compress 1.20.2. Initial AMD64 CI actually linked the vulnerable versions despite Go
  1.27.5 and otherwise passing routing/HTTP tests. The correction pins
  the exact [x/net 0.64.0 module](https://github.com/golang/net/blob/v0.64.0/go.mod)
  (requires Go 1.26.0) and [compress 1.20.2 module](https://github.com/klauspost/compress/blob/v1.20.2/go.mod)
  (requires Go 1.25). The reviewed xcaddy same-module replacement mechanism
  is pinned in the manifest, recorded in frozen snapshots and included in
  the snapshot image identity. This is not a Caddy major upgrade or an
  arbitrary fork. A latest override selecting a different Caddy version
  does not force old replacements on that version. The gate rejects missing
  build metadata, lower versions and unverifiable module replacements;
  run actual custom builds on AMD64 and ARM64 to establish compatibility.
  Do not assume a new compiler fixes library vulnerabilities.
- Plugin refs remain exact; current upstream release/commit observations are
  [Cloudflare DNS](https://github.com/caddy-dns/cloudflare/releases/tag/v0.2.4),
  [Cloudflare IP](https://github.com/WeidiDeng/caddy-cloudflare-ip/commit/f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5),
  [combined IP ranges](https://github.com/fvbommel/caddy-combine-ip-ranges/releases/tag/v0.0.1),
  [rate limit](https://github.com/mholt/caddy-ratelimit/releases/tag/v0.1.0),
  [xcaddy](https://github.com/caddyserver/xcaddy/releases/tag/v0.4.7).
  Retain until a changed version is compatibility- and security-tested.
- [Age 1.4 release](https://github.com/FiloSottile/age/releases/tag/v1.4.0)
  changes the default newly generated identity to post-quantum. A synthetic
  default-generator trial was rejected by the appliance's canonical X25519
  recipient contract, as intended. Preserve this contract, not an untested
  major custody transition. The signed Ubuntu Noble and Resolute package
  versions researched were 1.1.1-1ubuntu0.24.04.3 and 1.2.1-1build1,
  respectively; verify actual installed security-updated package versions
  during native qualification.
- Host packages deliberately follow signed supported Ubuntu/vendor channels:
  [Docker Ubuntu installation](https://docs.docker.com/engine/install/ubuntu/),
  [CrowdSec Linux installation](https://docs.crowdsec.net/docs/getting_started/install_crowdsec/),
  Ubuntu Age/rclone/7zip/curl/gnupg/nano/util-linux/python3-yaml and
  CA certificates. Upstream release observations (not installed package
  versions): CrowdSec 1.8.3, Cloudflare Worker bouncer 0.0.18,
  firewall bouncer 0.0.38, Docker Engine 29.10.2, containerd 2.4.4,
  Buildx 0.39.1, Compose 5.8.1, rclone 1.76.1, 7-Zip 26.06, curl 8.24.0.
  Do not bypass package signatures, substitute unsupported Ubuntu
  distributions or freeze host packages at a stale security patch.
  Record exact installed package versions with dpkg-query on each native
  test host, including transitive dependencies; assess repository security
  notices and verify vendor-supported distribution coverage. That inventory
  and a current comprehensive vulnerability scan are pending; upstream
  release tags are not evidence of native installation.

## Validation and exclusions

Local machine is an isolated AMD64 Linux development environment, not a
supported appliance host. Test values and identities were synthetic; no
real operator credentials were accessed or transmitted.

- Full available Python discovery regression: 1,078 tests, 0 failures,
  0 errors. Intentional fail-closed diagnostic messages in negative
  fixtures are not failed tests. This includes focused editor, path,
  linked-build-policy and existing recovery/update/redaction tests.
- Actual Age/SOPS recipient crypto and plaintext editor acceptance passed:
  generation, double quotes, special characters, dual identity decryption,
  bounded rename, ambiguous credentials, rejected/cancelled/unchanged edit,
  and atomicity. Initial Age 1.4 default identity trial correctly rejected
  (see above), rerun with verified X25519 fixture passed.
- Real Age/SOPS/rclone fresh-host recovery, verification, rekey and prune
  fixture passed with an isolated local rclone backend (Debian rclone
  1.60.1-DEV); not a live offsite provider or production package proof.
- Repository release-neutral content/path/complexity and internal link audit
  passed; 53 Markdown anchor targets also verified. Python compilation,
  shell parsing, CLI help and diff whitespace checks passed.
- All 12 old/candidate architecture-tag manifest/config digest checks passed.
  Current candidate tag links checked; old builder tag drift recorded.
- No native ARM64 disposable host or approved provider credentials were
  accessible here; no live DNS-01, DDNS, application, CrowdSec, offsite
  provider or independent native recovery test was performed.
- No local Docker daemon: custom build linked-version gate, actual image
  behavior, full CI package/packet/transition integrations await exact-head
  CI. Local unit fixtures do not qualify these. Real recovery-kit ZIP
  acceptance was not rerun locally because the supported 7zz command
  is unavailable here; its unchanged historical evidence is preserved.
- Scope-limited fresh installation only. Explicit old-only development
  secrets rename is tested with synthetic SOPS data; real development host
  migration, application database rollback/restore and changed-image upgrade
  qualification remain unperformed. A supported public predecessor is absent.

## Exact-head CI reconciliation

The initial submitted implementation tree
`60854402a0d8e27cdbc74b97cf76f45ae2a78518` passed two independent
source-archive rehearsals. Push CI run
[51456170532](https://github.com/killer23d/VaultWarden-OCI/actions/runs/51456170532)
passed native Ubuntu 26.04 ARM64 compatibility, real exact Vaultwarden
image Admin credential behavior, real Docker origin packet isolation,
Age/SOPS/rclone and AES-256 recovery-kit crypto, CrowdSec packaging and
Ubuntu 26.04 compatibility/security integrations. Its quality-unit job
reported an invalid reference to historical rc.35
`826693a4c8a53c19094ff5694d3a55b1fa9d2d94` after the older host
transition passed. The exact object was independently fetched from
GitHub, with tree `37c577ea50801808d54eb17aaca5a1b519767562`.
The workflow now fetches a missing historical fixture by its exact commit
SHA and checks its identity, rather than skipping a test or substituting
a moving branch. Reconcile the corrected commit's entire CI separately;
the original failed check remains in the initial run record. Corrected
push CI [51456406384](https://github.com/killer23d/VaultWarden-OCI/actions/runs/51456406384)
subsequently passed the entire quality-unit job, including all historical
fixture transitions and the full automated regression suite.

The same initial push CI job `159009654257` independently confirmed the
actual Caddy build security gate HOLD: Go 1.27.5, x/net 0.60.0, compress
1.20.1. Full adapted routes and real HTTP behavior passed on each of two
attempts; vulnerable linked versions did not. The replacement correction
and expanded two-architecture CI require fresh exact-head evidence.

## Remaining gates and recommendation

HOLD until the actual custom-build dependency gate passes on both target
architectures, exact-source CI and artifact rehearsal are reconciled, and
disposable native ARM64 qualification demonstrates installation, startup,
DNS-01, DDNS, compatible Vaultwarden clients/policy, encrypted backups,
independent recovery, security integrations and managed paths. Record
installed package versions and current vulnerability assessment, exact
source and image identities, and a bounded failed-start/recovery drill.
Use isolated provider resources and separate offline custody; preserve all
prior acceptance receipts and restrictions.

No inherited limitation is silently removed. Newly explicit limitations:
historical development secret schema needs its matching reviewed recovery
implementation; canonical X25519 Age custody is retained; newer clients
and policy changes require qualification; Caddy linked-library security
not yet proved. No merge, tag, stable release or publication is authorized.


## Stage J — security corrective candidate (2026-12-25 UTC)

**HOLD — corrective development and security verification in progress.**
This section preserves the prior exact-candidate functional qualification;
it is not evidence of native acceptance for the new dependency profile.

### Baseline and collected evidence

The operator-supplied VM8 handover identifies the pre-correction exact
candidate `84c8cbdf5eab814bef999c182a62b381b177d113`, tree
`d3f8f222e4285a19f4a8543e62726b88cdbfe2d4`. The operator's reconciliation
reported native before/after identity equality, prior receipts verified,
and J1CD evidence manifest SHA-256
`76cdb6aab722895baee08e9412c04f7f9d0797c8ad68fb104326d5b73f1f5cbf`.
The original acceptance instrument exited 1; read-only Go module cache
cleanup failed. Its original result is preserved. Collection reported 11
OSV/upstream records in seven alias groups (some overlap), 59 binary
finding rows, and seven Trivy scan reports, of which the native custom
ARM64 image identity remained incomplete. No secret values, production
configuration or private custody material were accessed here.

### Corrective work and disposition

| Workstream | Implemented or investigated | Remaining gate |
| --- | --- | --- |
| JSEC-01 | Pin same-module chi 5.5.0, Smallstep certificates 0.31.0, and the coordinated OpenTelemetry core/log/metric/SDK/trace modules 1.47.0; preserve x/net 0.64.0 and compress 1.20.2. Explicitly reject linked Go JOSE v3/unversioned lines. | Actual builds and binary scans on both architectures; any remaining advisories need disposition. Source-level reachability is not established. |
| JSEC-02 | Retain existing immutable Caddy builder/runtime pins pending registry and Alpine package reconciliation. | Verify refreshed digests or bounded package correction, both architectures. |
| JSEC-03 | Current upstream stable Vaultwarden release observed as 1.38.0; retain official image policy. | Reconcile exact platform digests and Debian source-package advisory status, including unresolved fixes. |
| JSEC-04 | Add image archive verifier (config SHA-256, platform, ordered uncompressed layer DiffIDs, content-addressed blobs, archive digest) and exact custom-image CI scan on both architecture jobs; retain strict scanner ID comparison. | Run the actual builds/scans; reconcile the historical mismatch without retroactively passing it. |
| JSEC-05 | Improve junior administrator initial Ubuntu security maintenance and ongoing standard/ESM/held-update guidance. No host mutation. | Identify the three reported ESM Apps updates, refresh security information and independently plan authorized host maintenance. |
| JSEC-06 | New CI scanner cleanup repairs only private workspace directory permissions and preserves primary exit status. | Exercise corrective Cloud Shell cleanup and retain original instrument failure; no evidence rewritten. |

Authoritative dependency records inspected:
- [chi 5.5.0 release](https://github.com/go-chi/chi/releases/tag/v5.5.0) and
  the operator-collected GO-2026-6824 fixed floor.
- [Caddy 2.11.9 go.mod](https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod)
  requires Smallstep 0.30.2 and Go JOSE v3 indirectly. The released
  [Smallstep 0.31.0 go.mod](https://github.com/smallstep/certificates/blob/v0.31.0/go.mod)
  no longer requires v3, requires crypto 0.95.0 and Go JOSE v4.1.9.
  [Upstream migration](https://github.com/smallstep/certificates/issues/2847)
  documents the unpatched v3 line. Moving Smallstep is a compatibility
  hypothesis until actual Caddy build and behavior tests pass; do not
  substitute v4 directly for the incompatible v3 module path.
- [OpenTelemetry 1.47.0 release](https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.47.0)
  confirms the Logs API/SDK stable-version transition and both relevant
  security corrections. The SDK/log 1.47.0 module exists and requires
  the coordinated 1.47.0 API/SDK modules. The chosen fixed floor is
  narrower than general dependency modernization.
- [Go JOSE upstream advisory](https://github.com/advisories/GHSA-mgcc-cww5-fp2q)
  confirms no patched v3 release in that advisory. The compiled binary
  gate rejects v3 even if v4 is also linked.

The operator's Trivy 0.77.0 receipts reported 74 HIGH rows per Vaultwarden
architecture, 29 per builder architecture, 22 per base-runtime architecture,
and 14 for the historical custom ARM64 scan with incomplete identity.
Rows are not unique CVEs or proven exploitability. The existing host report
recorded 450 packages, 63 standard security updates and three ESM Apps
updates from cached data (71 upgrades simulated, four not upgraded).
These facts remain review inputs, not authorization to patch or reboot VM8.

### Local validation and pending qualification

Direct Git TLS verification failed in the development executor; source
was materialized from authorized GitHub file reads, verifying every blob
and the original 224-file tree. Baseline full local unittest discovery:
1,078 tests, 0 failures/errors (log SHA-256
`895eac8d8d5aa72e91577963780234c0b417848f7b7fe845ce50bb001dab954f`).
Corrective full local discovery: 1,082 tests, 0 failures/errors (log
SHA-256 `8f0e8e1abe927ec04bfad3a4a60d5426044c75ccaca0fb2285bfb8c815598b8f`).
Python compilation, Bash syntax, YAML parsing and whitespace checks passed.
No local Docker daemon or native VM8 contact: actual builds, scans,
registry assessment, source reachability and exact-head hosted CI are
pending; the correction is not qualified at this point.

Prior acceptance evidence is retained for historical scope. The change
impacts Caddy compilation, routing/security integration and runtime
image identity; it also changes installer version manifest validation.
Re-run all static/unit/hosted tests and exact image/binary scans.
Native admission must be explicit for the corrected candidate, including
fresh-install/start requirements, DNS-01/DDNS, client/application
behavior, security integrations, backup and independent restore
verification to the scope genuinely affected. Retain unrelated evidence
only after an explicit inheritance review; any host package maintenance
and reboot remain independently bounded, not a project update transaction.

Do not deploy, merge, tag or publish. The first stable release still has
no supported public in-place update predecessor.

### Hosted J1E identity follow-up

The first corrective commit `1ef3a2d8899f0ff241a013fb7802d14cac225290`
completed both real Caddy builds and HTTP/config behavior checks; the
compiled Go floors (including absence of JOSE v3) passed on ARM64.
Both push and PR workflows passed nine of ten jobs, including AMD64
custom-image and Go scanning. ARM64 failed before scanning, at the strict
Docker-save identity comparison (push 51738974066, PR 51738978510).
Docker's containerd image store can expose an OCI target/index digest
rather than a configuration digest; see the
[Docker Engine maintainer explanation](https://github.com/kubernetes-sigs/kind/issues/3795).
This is a hypothesis for the specific failure, not a confirmed explanation.
The follow-up verifier preserves the direct config-digest case and can
also prove the exact target by hashing its OCI manifest/index descriptor
chain, config and each layer against the Docker archive and rootfs DiffIDs.
An absent, ambiguous, corrupt or mismatched chain fails closed. The scan
still must identify the verified raw config digest; no equivalence based
only on matching metadata is accepted. Failure diagnostics and checksummed
partial receipts are retained. Repeat actual hosted and historical VM8
identity checks; security clearance remains HOLD.

Follow-up local regression: 1,083 tests, no failures/errors (log SHA-256
`f934ba4ba59d65f6207adeae7dc9c0fac9114c3d20cd1a6b66c122fd124b24f5`).
Synthetic tests cover legacy configuration IDs, single OCI manifest and
nested index targets, invalid descriptor bytes, wrong layer content,
wrong platform, scanner ID mismatch and changed archive bytes. Actual
ARM64 hosted follow-up is still required.

## J2B3B — bounded corrective development (2026-12-25)

Recommendation remains **HOLD — do not merge or publish**. Development
starts from `afa79cd3cf599b554d5f925ffbfdb9abaae513cd`, tree
`f42d7a4e00987f24d04c777484cb1c3b70e95019`. VM8 and VM9 are not
development targets. The historical J2B3A operator receipt
(`d14bff65576795e70fd6faf3f7c9cdb1d106c334cd371e3e446f3d778f6b1af1`
manifest SHA-256) established 157 native comparisons, 19 distinct below-fix
Alpine origin/advisory records (43 scanner rows) and 421 Debian rows with
open tracker records without fixed versions, not reachability or risk
acceptance. Preserve current VM8 stopped and VM9 recovery evidence.

### Maintainer container correction

The current upstream release lookups returned Caddy 2.11.9 and Vaultwarden
1.38.0. Direct registry platform-manifest lookups returned the same
architecture digests as the immutable runtime and Vaultwarden pins. Thus
no refreshed runtime base or supported Vaultwarden image revision was
identified. Keep the official Vaultwarden image and Caddy builder/runtime
digests unchanged; keep all reviewed Go module replacements and the
forbidden Go JOSE v3 gate.

The official [Alpine supported-branch security database](https://secdb.alpinelinux.org/v3.24/main.json)
was independently read (SHA-256
`fa231074227c7381a8ae35a32d741065fe696db858a4f6f01c77f6039f4fc943`).
Its exact branch fixes agree with the 19 previously below-fix origin/advisory
records. Official repository indexes independently confirmed these exact
versions on both architectures:

| Origin | Installed subpackages | Historical | Reviewed target | Advisory identities |
| --- | --- | --- | --- | ---: |
| busybox | busybox, busybox-binsh, ssl_client | 1.37.0-r31 | 1.37.0-r35 | 6 |
| openssl | libcrypto3, libssl3 | 3.5.9-r0 | 3.5.10-r0 | 12 |
| zlib | zlib | 1.3.2-r1 | 1.4-r0 | 1 |

Signed-index archives retrieved over HTTPS from official v3.24 main
([aarch64](https://dl-cdn.alpinelinux.org/alpine/v3.24/main/aarch64/APKINDEX.tar.gz),
[x86_64](https://dl-cdn.alpinelinux.org/alpine/v3.24/main/x86_64/APKINDEX.tar.gz)):
SHA-256 `c226923abb481db74ac81cf8be3da96d9cc5b9031604c8ec60e221fd1cfef905`
and `287932a1b59711e0686b4c92a44c5b30cf61ede19749798032ef7e10281e4758`
respectively. Both advertised all six subpackages at the reviewed versions.
This proves index availability, not a successful signed package installation;
the actual builds must prove APK's normal signature enforcement and effective
package versions. The historical CI artifact ZIP hashes from 51742219312
were independently matched before extracting the baseline package inventory
(32 packages on each architecture).

The custom image build now applies only the six exact package versions from
the supported Alpine 3.24 main repository. The version manifest freezes the
package profile into the custom-image identity, frozen snapshots and receipts.
The runtime Dockerfile rejects unexpected branches/repositories and downgrades;
no package removal, edge repositories, unsigned packages, or running-container
changes are part of this correction. Package availability changes require
maintainer review and a newly qualified manifest rather than floating upgrades.
CI compares complete before/after package inventories and verifies each of the
19 reviewed official advisories with Alpine's native comparator; it scans exact
custom Caddy and official Vaultwarden images on each architecture. Do not
claim correction or clearance solely from the manifest or published indexes.

### Ubuntu host maintenance

J2B3A's native cached preview showed four held-back upgrades under ordinary
APT upgrade (Oracle kernel meta-packages and ubuntu-drivers-common). Allowing
new dependencies proposed four upgrades, 20 installations, zero removals,
zero remaining held packages and a kernel transition from 7.0.0-1015-oracle
to 7.0.0-1021-oracle. This is historical planning evidence only.

Setup remains advisory-only. Host package review and apply now share
`apt-get --with-new-pkgs --no-remove upgrade` semantics. Apply creates and
verifies application recovery, revalidates source/config/secrets and locks,
refreshes indexes, repeats the guarded C-locale preview, rejects malformed,
contradictory or removal-containing transactions, and rechecks identity before
execution. The explicit approval, package manager failure reporting, reboot
flag and separate reboot workflow remain. Held and phased updates remain
visible; do not force them or automatically reboot, autoremove, full-upgrade,
or dist-upgrade. Ubuntu Pro is optional. The routine administrator does not
maintain container internals.

### Security disposition and remaining gates

- Historical Go metadata and binary scans were favorable, but this corrected
  candidate needs exact-head builds, routing checks, real binary and OS scans.
- Historical Debian findings remain unresolved unless authoritative current
  upstream evidence demonstrates a supported correction. Vaultwarden is
  proxied through Caddy; retain Cloudflare-only origin, configured authentication,
  rate limits and CrowdSec, but these do not prove library unreachability or
  neutralize every application-layer advisory. Assess current findings by
  source/advisory identity, explicitly retain open HIGH findings for operator
  risk review, and monitor upstream releases/security tracker. The maintainer
  owns remediation and qualification. No blanket acceptance of upstream CVEs.
- Historical evidence is scoped. VM9 full-image identity vs CI, populated
  restore, controlled reboot provenance, prior-boot full hashes and natural
  backup/maintenance/update-check are not established. Remote archive history
  was metadata-only; Box retrieval host-mediated, old Box credential revocation
  and independent offline custody copy require reconciliation. External
  origin denial/public SSH absence and independent SMTP mailbox receipt were
  not established by current evidence. Preserve all previous limitations.
- CI and native exact-image qualification, independently verified pre-mutation
  recovery, safe same-version development staging, approved host maintenance,
  controlled reboot and automatic Worker/health/DNS reconvergence remain
  required. Do not use the public updater to replace a same-version
  development installation. See [J2B3C plan](../acceptance/J2B3C-NATIVE-QUALIFICATION.md).
  RELEASE_CLEARANCE=PENDING.


## J2C / J2D final readiness disposition (2026-12-26)

### Corrective source and accepted evidence

- J2B3B: **PASS_SCOPED**, closed at
  `1f307bbb6f8a5c55d7b62ddc6d60fa50c0eb4108`, tree
  `1a9571cb106e93d4114286b56690377b932efdda`. Reported local regression:
  1,097/1,097 passed. Exact [PR CI run 51908306101](https://github.com/killer23d/VaultWarden-OCI/actions/runs/51908306101)
  independently checked: ten of ten jobs succeeded. Both corrected Caddy
  architecture scans had zero findings at the recorded scan time.
- J2B3C: **PASS_SCOPED**. Disposable ARM64 VM9 received the frozen corrective
  candidate using a separate development-only release identity. A fresh
  encrypted recovery point was copied off-host and independently decrypted
  and verified before candidate activation. Original local archives,
  configuration, encrypted secrets and dedicated storage were preserved.
  The native Caddy build passed real HTTP behavior, linked module checks and
  an independently identified image scan (zero findings). Its binary
  SHA-256 matched CI; complete package set, base layers and runtime image
  configuration matched the reviewed content. Image byte equality with
  hosted CI and with the later running image was not established.
- The supported host-maintenance apply initially refused a busy appliance
  mutation lock. A later attempt succeeded with verified recovery and no
  automatic reboot. The resulting kernel was 7.0.0-1021-oracle. After an
  explicit reboot, a different boot was observed, automatic startup and
  Worker reconciliation succeeded, natural health/DNS timing was correlated
  using raw systemd timestamps, Doctor reported 23 PASS, zero WARN/FAIL and
  four optional SKIP, local/public HTTPS returned 200/200/401, and all
  required timers were active through the persistent target. Final recovery
  archive checks and zero failed systemd units passed.
- J2C evidence audit: **PASS_SCOPED**. Operator-supplied Cloud Shell evidence
  manifest SHA-256
  `8beb5abbc559989b13f687b9f1c9e9d3a09105686193eb09b244fcdcb76127e1`;
  final native reconciliation manifest SHA-256
  `00a181638b91464645d682ad08b2b59c254d3254aef72b18448091476d44ea73`.
  VM8 was reported stopped by the final OCI console receipt; that specific
  marker was not captured inside the hashed native log. Prior failed
  acceptance instruments remain evidence, not product failures. No repeat
  scan, forced timer dispatch, new reboot or feature expansion is warranted
  solely to replace already accepted evidence.

### Residual risks and limits

- Official Vaultwarden 1.38.0 image scans: 437 Debian rows per architecture,
  230 distinct source/advisory identities, 24 distinct HIGH, no CRITICAL;
  the reviewed Debian tracker had no published fix for those identities.
  Individual reachability was not proved. Maintain upstream monitoring and
  supported image updates; do not claim CVE-free operation or transfer
  component/CVE maintenance to junior administrators. Publication requires
  explicit residual-risk acceptance. Ubuntu Pro remains optional.
- Native current-boot backup and maintenance natural execution were not
  observed at closure; update-check completed, but its exact natural timer
  dispatch was not independently established. Earlier VM8 scheduled jobs
  passed within their historical scope. VM9's independently verified archive
  was empty of user/cipher records; populated restore is historical VM8
  evidence, not a VM9 corrected-candidate populated restore. Full pre/post
  reboot hash comparison is incomplete; the archive/config checks are scoped.
- Box transfer preserved historical remote inventory (metadata, not every
  archive's bytes). Box download was host-mediated; old OAuth credential
  revocation and independent offline custody copy require operator
  reconciliation. Cloud Shell custody is off-host, not proven air-gapped.
  The specific host-maintenance recovery artifact was owner-verified; an
  independent off-host copy of that artifact was not established.
- External origin-denial and public SSH absence were not established by this
  evidence; public SSH was used for test management. Verify those separately
  for any real deployment. SMTP transport passed, mailbox receipt was not
  independently established. Optional operational notification delivery,
  positive retention, native Ubuntu 26.04 AMD64 and production cutover
  remain outside the accepted scope.

### Decision boundary

The corrected software and native qualification are accepted within scope.
Integration into v3 may proceed after repository checks under the operator's
explicit authorization. This is not a tag, release, deployment authorization
or acceptance of residual risks. Retain first-stable fresh-install-only
admission; no public upgrade predecessor. No new features, discretionary
refinements or repeated historical tests. Reopen development only for a
reproducible material defect. **Publication remains HOLD** until an explicit
release decision covering the residual security and operational limitations.
