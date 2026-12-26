# v0.1.0 — focused publication-risk review (2026-12-26)

**Disposition: documentation review PASS_SCOPED; public release HOLD.**
This review follows the [final qualification record](RELEASE-REFINEMENT.md#j2c--j2d-final-readiness-disposition-2026-12-26).
The operator authorized documentation integration, not acceptance of residual
risks, a public tag/release, production deployment, or mutation of acceptance
hosts. This is not another development or native qualification cycle.

## Evidence and corrections

Reviewed source: v3 commit `c632e4bbd38b3740b0c675ba0353932d4b12959b`,
tree `8af80217b2aaca81f554f5a3d89bda4def7331e7` (PR #456 equivalent
squash integration). [Exact-head push CI 51998061110](https://github.com/killer23d/VaultWarden-OCI/actions/runs/51998061110)
completed successfully, with all ten jobs independently confirmed successful.
Both security ZIPs were downloaded, their SHA-256 matched the CI artifact
metadata, and every entry in each internal SHA256SUMS was verified.

| Architecture | CI artifact ID | ZIP SHA-256 |
| --- | --- | --- |
| ARM64 | 17932160188 | `cd1dbb0de670ba50d071720516df7a65cd47e624bd31e7be8eb4fbb9ab53a9a6` |
| AMD64 | 17930899436 | `8346481ddbdf7db54646bc85625562cb4e7ff73fc58f8d7bf8724f3aef31291e` |

Artifact expiration is 2027-01-02; preserve verified copies in maintainer
evidence custody before expiration. This report is not a substitute for the
raw artifacts. The archive identity architecture and Vaultwarden pin records
agree with the manifest. Both scans used Trivy database updated
2026-12-26 13:10:01 UTC. These are historical scans, not a new scan.

- ARM64 official Vaultwarden 1.38.0 image digest:
  `sha256:7ec6641bf4360542ea5fced9b8bab8a2a1eedd8911682609f047dde979271129`.
- AMD64 official Vaultwarden 1.38.0 image digest:
  `sha256:95bb647cb333f6f7dfa6732532368f837fd857eb64410c63308dc5364dbf82ab`.
- On **each** architecture the Debian 13.8 report has 437 rows: 74 HIGH,
  176 MEDIUM, 154 LOW, 33 UNKNOWN, zero CRITICAL. There are 230 distinct CVE
  IDs, including the same 24 distinct HIGH IDs on both architectures. The
  earlier qualification reports source/advisory identities; this independent
  recount deduplicates by CVE ID, not by binary-package row. The 24 HIGH IDs
  map to **11 Debian source-package families**, not nine. All 74 HIGH rows
  lack a scanner fixed-version value on each architecture.
- Both exact custom Caddy scans have zero vulnerability rows at scan time.
  This is not proof of absence of vulnerabilities in Caddy, Vaultwarden,
  Ubuntu, or deployed services.

## HIGH advisory disposition

All 24 individual Debian tracker pages below were consulted on 2026-12-26.
The returned tracker snapshots (crawled today or within the prior two days)
list Trixie as vulnerable for every identity; no fixed Trixie package was
identified. This is stronger than an empty scanner fixed-version field,
but not an assertion that no upstream fix exists. Debian lists fixed
unstable versions for 19 IDs and no unstable fix for five (three krb5
and two SQLite IDs). Several Trixie records defer a dedicated security
update as minor; this is Debian's release-specific handling, not a
reclassification of Trivy HIGH or a proof of non-exploitability.
The official [Vaultwarden releases](https://github.com/dani-garcia/vaultwarden/releases)
page lists 1.38.0 as latest at review; the current registry was not
independently queried for a refreshed same-tag image. No supported fixed
Vaultwarden image was established by this review. Do not substitute
unstable Debian packages or modify the upstream image in place.

| Source family (HIGH IDs) | Individual Debian tracker IDs | Appliance exposure assessment (not a reachability proof) |
| --- | --- | --- |
| SQLite (6) | [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373), [119374](https://security-tracker.debian.org/tracker/CVE-2026-119374), [119379](https://security-tracker.debian.org/tracker/CVE-2026-119379), [119586](https://security-tracker.debian.org/tracker/CVE-2026-119586), [154739](https://security-tracker.debian.org/tracker/CVE-2026-154739), [154740](https://security-tracker.debian.org/tracker/CVE-2026-154740) | Priority: database library present; FTS5, session changesets and SQLite shell recovery have particular prerequisites. The project uses SQLite persistent state, but linked library, enabled extensions, and user/API reachability of the affected routines were not independently proven. Host Python recovery uses its own SQLite, not necessarily the scanned container library. |
| glibc (1) | [CVE-2026-146838](https://security-tracker.debian.org/tracker/CVE-2026-146838) | Priority: conversion error in specific legacy encodings; locale, conversion calls and input control are not established. |
| curl (2) | [CVE-2026-12064](https://security-tracker.debian.org/tracker/CVE-2026-12064), [8458](https://security-tracker.debian.org/tracker/CVE-2026-8458) | Priority: specific SFTP/SCP CLI invocation and libcurl Negotiate authentication reuse respectively, not generic HTTPS flaws. Those use patterns are not part of the documented appliance workflow; upstream image/application call paths remain unverified. |
| util-linux (4) | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642), [78408](https://security-tracker.debian.org/tracker/CVE-2026-78408), [78409](https://security-tracker.debian.org/tracker/CVE-2026-78409), [78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | Mount/namespace/cgroup operations depend on local privilege or specific authorized mounts. Non-root/capability restrictions reduce likely exposure; no proof of immunity. |
| dpkg (1) | [CVE-2026-91094](https://security-tracker.debian.org/tracker/CVE-2026-91094) | Source-package extraction path is outside normal appliance operation; no in-container packaging workflow is supported. |
| acl (1) | [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | Local pathname ACL operations require a vulnerable caller and controllable path; actual callers not established. |
| krb5 (3) | [CVE-2026-137717](https://security-tracker.debian.org/tracker/CVE-2026-137717), [144713](https://security-tracker.debian.org/tracker/CVE-2026-144713), [144715](https://security-tracker.debian.org/tracker/CVE-2026-144715) | KDC, cross-realm principal mapping, and KDC/admin database operations; no Kerberos service configured in the appliance stack. Library presence alone does not prove these services are present or reachable. |
| mariadb (3) | [CVE-2026-101679](https://security-tracker.debian.org/tracker/CVE-2026-101679), [101775](https://security-tracker.debian.org/tracker/CVE-2026-101775), [101796](https://security-tracker.debian.org/tracker/CVE-2026-101796) | Debian tracks MariaDB package impact from MySQL advisories. Image rows concern client library/common packages. No MariaDB server or replication service is configured; actual client paths not verified. |
| systemd (1) | [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | Local homed account-management path; image rows are libraries, and homed is not a configured container service. Ubuntu host is a separate package/security domain. |
| ncurses (1) | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | Terminal-description inspection utility; no normal web-request path to that utility established. |
| perl (1) | [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | Archive::Tar parsing needs a relevant consumer of untrusted archives; scanner row is perl-base, and affected module presence/use not proved. |

The generated Compose in `vaultwarden_oci/runtime.py` sets Vaultwarden to
UID/GID 65532, read-only root, no capabilities, no-new-privileges, constrained
tmpfs and resource limits, narrow writable data/log mounts, read-only secret
mount, and backend-only networking without a published Vaultwarden port.
Only Caddy publishes HTTPS. Project origin filtering, admin authentication,
rate limiting and CrowdSec provide additional boundaries when configured
and independently verified. None of these controls establishes immunity to
an application/library flaw reachable by legitimate requests or protects
all writable data/accessible secrets after process compromise.

**All 24 remain open for publication review.** No confirmed exploitable
project defect or supported fixed image was demonstrated by this bounded
assessment; lack of proof is not proof of safety. Keep the first three
families as priority for maintainer follow-up, not as a quantitative risk
ranking. Monitor official Vaultwarden releases/security advisories, Debian
Trixie tracker and exact architecture image digests. Before publication,
recheck for a supported image correction and material applicability changes.
If a supported correction exists or a material reachable defect is
demonstrated, qualify the correction before release; do not simply waive it.
Do not suppress findings, silently change pins, or delegate package/CVE
maintenance to junior administrators.

## Qualification evidence reconciliation

The following is a reading of the existing closure record, not new
native tests or new independent verification of the private evidence.

| Scope | Disposition |
| --- | --- |
| Native ARM64 VM9 corrective runtime | PASS_SCOPED: native Caddy binary, package set, base layers and runtime configuration were matched to reviewed CI content; full image byte equality not established. |
| Recovery | VM9 independently verified preactivation archive, with no user/cipher records; populated restore is earlier VM8 evidence, not a corrected VM9 populated restore. Host-maintenance archive owner-verified, independent off-host copy not established. |
| Reboot and schedules | Different boot, automatic startup, Worker reconciliation, natural health/DNS and Doctor 23 PASS/4 SKIP/0 WARN/0 FAIL recorded. Current-boot natural backup and maintenance not observed; update-check completed but timer dispatch was not independently established. Prior VM8 scheduled execution is historical. Full pre/post reboot hash comparison incomplete. |
| Offsite/custody | Remote archive metadata preserved, not all archive bytes; Box retrieval host-mediated, old OAuth revocation and independent offline custody copy not reconciled. Cloud Shell off-host does not imply air-gapped. |
| Site-dependent security and delivery | External origin-denial and public SSH absence not independently established; public SSH used for test management. SMTP transport passed, mailbox receipt not independently confirmed. Optional notification delivery and positive live retention not qualified. |
| Platform and release | Supported targets are Ubuntu 24.04/26.04 LTS ARM64/AMD64, dedicated storage. Native ARM64 OCI is the mandatory qualification gate; 24.04 has earlier scoped native evidence, 26.04 AMD64 native acceptance not run. Production cutover not authorized. Fresh install only; no public update predecessor. |

Inherit earlier scoped results only where the implementation and evidence
still apply. Do not restart VM8/VM9, repeat historical tests, or run destructive
provider actions to fill cosmetic evidence gaps. For a real deployment,
use the existing [installation](../../docs/runbooks/02-INSTALLATION.md),
[OCI](../../docs/runbooks/01-OCI-SETUP.md),
[backup](../../docs/runbooks/05-BACKUP.md) and
[disaster recovery](../../docs/runbooks/06-DISASTER-RECOVERY.md) runbooks.
Before production use independently verify site HTTPS/direct-origin denial,
private SSH, Cloudflare Worker Fail Open, mailbox receipt, independent
provider access/custody (including prior credential revocation if applicable),
and a compatible populated recovery drill. Check actual scheduled outcomes
and optional provider/retention features when used; retain scope if not used.

## Publication decision

- Software qualification and integration: PASS_SCOPED; no material new
  implementation defect identified in this review.
- Public stable 0.1.0 publication: **HOLD** pending maintainer security
  follow-up at the publication boundary and explicit operator acceptance
  of the remaining security and scoped evidence/provider limitations.
- Production deployment: **NOT AUTHORIZED**, a separate site decision.
- No tag, release, runtime/configuration changes, credential changes or
  deployment was performed by this review.

A future approval should identify the reviewed exact commit and image pins,
the dated advisory assessment and any changed findings, explicitly accept
the outstanding publication limitations (or require correction), and authorize
only creation of the immutable release and verified artifact. Acceptance is
not certification that every vulnerability is unreachable and is not blanket
permission to deploy.
