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
upstream tarballs, for host components. The following observed versions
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
| 7-Zip | 26.06 | Noble 23.01+dfsg-11, Resolute 26.00+dfsg-1 ordinary Ubuntu package |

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
  inspection. The standard archive ownership/mode/size checks do not
  establish parser immunity. This is an additional publication risk:
  establish a supported patched parser path or explicitly resolve its
  applicability before publication. Ubuntu Pro remains optional as a
  product policy; do not silently require it or assert ordinary APT
  updates correct this issue.

A change from distro packages to independently verified upstream binaries
for recovery tools would modify the installer and maintenance contract.
That decision and real recovery/secret/ZIP/Box interoperability validation
are separate from the current Go-only changes. No such switch or
installation on a host has been made by this checkpoint.

## Candidate gates

Local Python discovery: 1,101 tests passed (including the new exact
replacement gate). This is not native runtime qualification. No Docker
daemon is present in the development workspace. Exact-head hosted CI,
both real custom Caddy builds and binary/OS scans, fresh scoped native
ARM64 runtime compatibility and any required recovery-tool validation
remain pending. Reconcile Vaultwarden's outstanding security advisories
and new scan findings; do not declare the full stack vulnerability-free.

Keep v3 unchanged until the draft candidate passes applicable checks,
the host package exceptions are resolved, and the operator authorizes
integration. Public release and production deployment remain separate
decisions.
