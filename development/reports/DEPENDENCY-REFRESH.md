# v0.1.0 full-stack dependency refresh — 2026-12-26

**Candidate only. Public release HOLD.** Baseline v3 commit
`c9f376200a58aef412447f121f8e1be84c6f7171` (tree
`feabb14a1cc1129b248ea762d482ea4d9e5d2b4c`). Prior qualification and
[publication-risk review](PUBLICATION-RISK-REVIEW.md) remain historical
evidence; no production or preserved acceptance host has been changed.
Both prior CI security ZIPs (run 51998061110) were checksum-matched and
saved separately in operator Library custody before expiry. No tag or
release is authorized by this refresh.

## Immutable application and image inventory

Official release API and tag lookups on 2026-12-26:

| Component | Current latest stable or reviewed commit | Disposition |
| --- | --- | --- |
| [Vaultwarden](https://github.com/dani-garcia/vaultwarden/releases/tag/1.38.0) | 1.38.0 | Retain |
| [Caddy](https://github.com/caddyserver/caddy/releases/tag/v2.11.9) | 2.11.9 | Retain |
| [Caddy DNS](https://github.com/caddy-dns/cloudflare/tags) | v0.2.4 | Retain |
| [Cloudflare IP](https://github.com/WeidiDeng/caddy-cloudflare-ip/commit/f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5) | f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5, current commit | Retain, no stable tag substituted |
| [Combine ranges](https://github.com/fvbommel/caddy-combine-ip-ranges/tags) | v0.0.1 | Retain |
| [Rate limit](https://github.com/mholt/caddy-ratelimit/tags) | v0.1.0 | Retain |
| [xcaddy](https://github.com/caddyserver/xcaddy/releases/tag/v0.4.7) | 0.4.7 | Retain builder |
| [Go](https://go.dev/doc/devel/release) | 1.27.5 | Retain builder |
| [SOPS](https://github.com/getsops/sops/releases/tag/v3.13.3) | 3.13.3 | Retain both existing installer checksums |

Registry tag index, both platform manifests and config objects were
retrieved directly from the authenticated Docker Registry API. Each
platform manifest and config SHA-256 was recomputed and matched its
descriptor; both configs identify their expected architecture. All six
platform digests exactly match [versions.toml](../../versions.toml).
The current same-tag index digests are:

| Tag | Index SHA-256 |
| --- | --- |
| vaultwarden/server:1.38.0 | `56a42f2a8c00a9cdc4ba9e4bcbbe752799d2fa602544b380aa487ca1013ff950` |
| caddy:2.11.9-builder-alpine | `9b3b78b3c3217d80a9c3b1ed0bef225f88a08b13b6ab49d2acb9c25236ce2d8b` |
| caddy:2.11.9-alpine | `003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0` |

The CI-only vulnerability scanners were also checked: Trivy v0.77.0 and
govulncheck v1.11.0 are the latest stable upstream releases and remain
unchanged.

The builder configs identify Go 1.27.5 and xcaddy 0.4.7 on both
architectures. This is config evidence, not new linked binary evidence.
No newer same-tag image was identified. Do not replace the official
Vaultwarden image with a self-maintained fork.

## Explicit Caddy module refresh

The Go module proxy latest endpoint, list of non-prerelease tags and
exact tagged go.mod were independently queried for each of the eleven
existing overrides. Latest and highest stable tag agreed. The required
Go versions (1.24 through 1.26) do not exceed the pinned builder.

| Module | Previous | Candidate |
| --- | --- | --- |
| [golang.org/x/net](https://pkg.go.dev/golang.org/x/net@v0.65.0) | v0.64.0 | v0.65.0 |
| [klauspost/compress](https://github.com/klauspost/compress/releases/tag/v1.21.0) | v1.20.2 | v1.21.0 |
| [go-chi/chi](https://github.com/go-chi/chi/releases/tag/v5.5.0) | v5.5.0 | unchanged |
| [smallstep/certificates](https://github.com/smallstep/certificates/releases/tag/v0.31.0) | v0.31.0 | unchanged |
| [OpenTelemetry](https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.48.0) otel, log, metric, sdk, sdk/log, sdk/metric, trace | v1.47.0 each | v1.48.0 each |

All seven OpenTelemetry modules were checked individually, including
both logging modules. Nine pins change in total. Existing security
floors and forbidden-module checks remain intact. The real Caddy build
integration now additionally checks each effective linked replacement
against the exact manifest. Synthetic tests exercise rejection of a
lower, higher, or missing exact replacement. Transitive dependencies
continue to follow upstream Caddy/plugin/module graphs; arbitrarily
overriding every transitive library is not a supported safe update
strategy. Fresh binary/build metadata and security scans on both
architectures must establish the effective dependency graph.

## Alpine runtime

Official Alpine 3.24 main indexes for [AMD64](https://dl-cdn.alpinelinux.org/alpine/v3.24/main/x86_64/APKINDEX.tar.gz)
and [ARM64](https://dl-cdn.alpinelinux.org/alpine/v3.24/main/aarch64/APKINDEX.tar.gz)
advertise the same exact six pinned package versions: busybox,
busybox-binsh and ssl_client 1.37.0-r35; libcrypto3/libssl3 3.5.10-r0;
zlib 1.4-r0. Index hashes match the prior verified index hashes. Retain
the current official image branch; no edge repository or unrelated
base distribution change. Actual signature enforcement and installed
package inventory are gates in the image build.

## Host-managed dependencies

The project installs latest eligible signed APT packages, not fixed
upstream tarballs, for host components except the verified recovery-kit
parser described below. The following observed versions
are repository/release metadata, not installed-host inventory; APT must
verify signed metadata/packages on the actual host. Never downgrade or
switch distribution channels simply to match an upstream version string.

| Tool | Latest upstream identified | Current supported channel |
| --- | --- | --- |
| Docker Engine/CLI | 29.10.2 | 29.10.2, Docker stable Noble/Resolute on both architectures |
| Docker Compose | 5.8.1 | 5.8.1, both releases/architectures |
| Docker Buildx | 0.39.1 | 0.39.1, both releases/architectures |
| containerd | 2.4.4 | Docker stable containerd.io 2.4.3, both releases/architectures; await vendor package |
| CrowdSec | 1.8.3 | 1.8.3, vendor any/main both architectures |
| CrowdSec Cloudflare Worker | 0.0.18 | 0.0.18, vendor any/main both architectures |
| CrowdSec firewall bouncer | 0.0.38 | 0.0.38, vendor any/main both architectures |
| Age | 1.4.0 | Noble 1.1.1-1ubuntu0.24.04.3, Resolute 1.2.1-1build1 |
| rclone | 1.76.1 | Noble 1.60.1+dfsg-3ubuntu0.24.04.6, Resolute 1.60.1+dfsg-4ubuntu3.2 |
| 7-Zip | 26.06 | Project-pinned verified upstream 26.06; ordinary Noble 23.01+dfsg-11 and Resolute 26.00+dfsg-1 lack the reviewed fixes |

Sources: [Docker stable repository](https://download.docker.com/linux/ubuntu/dists/),
[CrowdSec repository](https://packagecloud.io/crowdsec/crowdsec),
[Age releases](https://github.com/FiloSottile/age/releases),
[rclone releases](https://github.com/rclone/rclone/releases),
[7-Zip releases](https://www.7-zip.org/),
[Ubuntu Age](https://packages.ubuntu.com/age),
[Ubuntu rclone](https://packages.ubuntu.com/rclone),
[Ubuntu 7-Zip](https://packages.ubuntu.com/7zip).

The installer at https://install.crowdsec.net was inspected without
executing it: it uses the vendor **any/main** APT channel. Both actual
architectures' indexes were read. Docker stable indexes for all four
OS/architecture combinations were read; no unsupported distribution
fallback is needed. Full exact package suffixes and signed installation
remain native acceptance evidence.

Python3 (Ubuntu's native version; the installer supports Python 3.12 on
Noble and 3.14 on Resolute), python3-yaml, curl, gnupg, nano, util-linux,
ca-certificates, logrotate, systemd and their OS transitive libraries
remain Ubuntu-maintained. Do not pin a foreign Python or bypass distro
security updates. Full per-architecture signed APT candidate and
installed-package inventory for these OS dependencies has not been
reconciled here; some Ubuntu package search endpoints were unavailable.
Record actual versions in native qualification.

### Publication-relevant host exceptions

- Age 1.4 defaults to post-quantum keys; the existing canonical X25519
  identity/archive contract is not qualified for that change. Keep
  compatible distro Age until a deliberate, tested custody decision.
- [USN-8782-1](https://ubuntu.com/security/notices/USN-8782-1) confirms
  rclone's September remote-control flaw is backported to the listed
  distro packages. Upstream December [RC advisory](https://github.com/rclone/rclone/security/advisories/GHSA-5vmm-fpmj-hqm4)
  and [serve advisory](https://github.com/rclone/rclone/security/advisories/GHSA-5wv3-crj9-jw4r)
  are fixed upstream in 1.76.1. Normal appliance rclone use is discrete
  transfer/listing/config commands, not an RC or webdav/restic server.
  Do not infer universal distro patch coverage, or add a resident server.
- [USN-9534-1](https://ubuntu.com/security/notices/USN-9534-1) lists
  7-Zip fixes for Noble **and** Resolute in Ubuntu Pro ESM Apps only
  at review time. Crafted archive parsing is relevant to recovery-kit
  inspection. [CVE-2026-125742](https://nvd.nist.gov/vuln/detail/cve-2026-125742)
  is fixed in 26.06; [CVE-2026-14266](https://bugs.debian.org/1142293)
  was fixed in 26.02. The operator approved retaining signed APT
  management except for the narrow patched parser path. The installer
  now uses [official 7-Zip 26.06](https://github.com/ip7z/7zip/releases/tag/26.06)
  assets, verifies release API SHA-256 and exact executable SHA-256,
  extracts only the regular 7zz member without traversing archive paths,
  and atomically publishes it at /usr/local/bin/7zz. Recovery operations
  use that absolute path without a distro fallback. Both downloaded
  assets matched the published digests. No Ubuntu Pro enrollment is
  needed. Project maintainers own this security pin; do not use a
  floating download or ask junior administrators to replace it manually.

  | Architecture | Archive SHA-256 | Executable SHA-256 |
  | --- | --- | --- |
  | amd64 | `2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e` | `f94066e93f9a807547a3bff1021b3ec79d5ea4f57dfead018e9698182ad283b5` |
  | arm64 | `edcc408aacce77da5223728f2eceb5e9f6dc713b8a9df934ad21e2a7f7560627` | `798bf71d3e2c33ae098c32965b9868e1b4ae8bfaeeba9bed06d9eabceffcd1a4` |

The new installer is fresh-install only under the existing empty
predecessor catalog. Any future supported update must qualify the
maintenance route for the managed binary; APT will not update it.
Hosted recovery integration exercises the production installation owner
on amd64 and ARM64. Preserve the existing password transport and archive
format; native recovery/custody interoperability remains a gate.

## Candidate gates

The Go-only checkpoint passed local Python discovery (1,101 tests) and
both exact-head CI runs (10/10 jobs each: 52000353592, 52000369123).
Those results predate the 7-Zip correction and are not final candidate
or native runtime qualification. With the 7-Zip correction, local full
Python discovery passed 1,107 tests, including six new installer guards,
and the release-neutral static/documentation audit passed. The real
AMD64 26.06 binary installed to a disposable temporary path passed AES-256
ZIP creation, member verification, correct/wrong/empty/no-password
checks and bounded mode-0600 offline identity extraction. ARM64 asset
and extracted executable SHA-256 matched; ARM64 execution is pending. No Docker
daemon is present in the development workspace. Exact-head hosted CI,
both real custom Caddy builds and binary/OS scans, fresh scoped native
ARM64 runtime compatibility and any required recovery-tool validation
remain pending. Reconcile Vaultwarden's outstanding security advisories
and new scan findings; do not declare the full stack vulnerability-free.

Keep v3 unchanged until the draft candidate passes applicable checks,
the host package exceptions are resolved, and the operator authorizes
integration. Public release and production deployment remain separate
decisions.

## Focused native ARM64 qualification and final CI correction

The operator's checksum-verified VM9 receipt covers exact candidate
`e8e033094e7012531efb34a17d237776762ad8bb` (tree
`2a8ce3c0daa4e9c8a002f5c278af0a6a793e343a`). Native qualification is
PASS_SCOPED: 1,107 regression tests, official 7-Zip 26.06 ARM64 binary
integrity and synthetic AES-256 recovery roundtrip (including rejection
of wrong and inline passwords), native Caddy HTTP/admin/rate-limit
acceptance, all eleven exact linked module pins, required Caddy modules
and Alpine package pins. The Caddy fixture required test-only isolation
adaptation; production source was not edited. Existing containers,
their start times and the installed appliance remained unchanged;
Doctor reported 23 PASS, 4 SKIP, 0 WARN and 0 FAIL.

The native scan reported zero Caddy vulnerability rows. The immutable
Vaultwarden image had 437 rows including 74 HIGH rows representing
24 distinct HIGH advisory identities, unchanged from the prior baseline,
and no CRITICAL rows. This is scoped scanner evidence, not a declaration
that Vaultwarden is secure. No candidate fresh appliance installation
or populated restore was repeated. Provider/deployment limitations and
unaccepted publication risks remain. The final native evidence package
is in private operator custody; do not publish its contents indiscriminately.

Exact candidate push CI 52000966898 passed 11/11 jobs. PR CI 52000971847
failed its Noble edge packet job twice (jobs 160780879981 and
160797819539) at Docker's host-port 443 bind, before packet assertions;
the other ten jobs passed. This exposed a test isolation defect, not
evidence of a production origin-policy failure. The packet harness now
uses a private network/mount namespace and independent Docker daemon,
imports the existing digest-pinned fixture by verified config ID, retains real
published port 443 and the unmodified production origin rules, and
verifies pre-policy reachability of all four sources before testing
allowed and denied IPv4/IPv6 traffic and container-originated egress.
Setup failures remain fail-fast; no whole-test retry or skipped
assertion substitutes for a fresh pass. The same harness serves both
Noble and Resolute CI. This correction changes no installed product
source, dependency pin or image digest. Reconcile fresh CI against
the corrected head before integration. Public release remains HOLD.

First corrective runs 52006946937 and 52006952970 verified all Noble
packet assertions, but Resolute reported a containerd-store manifest ID
when the isolated classic store expected the config ID. Preserve that
failed evidence. The follow-up derives the configuration SHA-256 from
the single image in the saved digest-pinned archive and verifies the
loaded image by that identity. It also masks the runner system
containerd socket inside the private mount namespace so the isolated
daemon owns its runtime. Both OS gates must pass on the final head.
