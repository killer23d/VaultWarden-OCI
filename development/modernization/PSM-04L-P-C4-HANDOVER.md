# PSM-04L Native ARM64 Acceptance — P-C4 Handover

**Status: P-A and P-B closed PASS_SCOPED; P-C open; publication HOLD.**

This handover is for the next Codex/GitHub agent continuing the VaultWarden-OCI PSM-04L native acceptance and eventual release-readiness work. It records operator-reported evidence and the exact acceptance boundary. It does not authorize release, merge, tag, publication, VM retirement, or security-policy changes.

## 1. Exact candidate and environment

- Repository: `killer23d/VaultWarden-OCI`
- Candidate commit: `0e5c737901e3129a21c1da9d301bc701d7c51dd9`
- Candidate tree: `adbcaea9d53c96a460e44a51298bc95e53a7766a`
- Source artifact SHA-256: `e5fba6cafdf768f88adca95fbab5af9ec0b2b832178276c4fd4e9c2d6906d21f`
- Initial approval SHA-256: `6c0ed1c53e7211a6ed3476e3e75d617df0828bac274dd0ea2a0629dffbb05704`
- P native host: VM5, `vaultwarden-oci-5-vnic`, ARM64, Ubuntu 26.04, private IP `10.0.0.131`
- K custody/coordinator: VM3, `vaultwarden-oci-3-vnic`, ARM64, private IP `10.0.0.62`
- P dedicated data filesystem UUID: `2d0426a4-9190-47c1-9095-3a6990f2c42d`
- P data transport: paravirtualized/local.
- Test domain: `bw-test@lazymocha.com` (domain `bw-test.lazymocha.com`); ACME email `bw@lazymocha.com`.
- VM5 remains running. Do not retire it. K remains the custody host.
- Private acceptance evidence base on K: `/home/ubuntu/psm04l-native-0e5c7379`
- Source checkout on K: `/home/ubuntu/psm04l-s2br1.WVWeWW/source`
- Source artifact on K: `/home/ubuntu/psm04l-s2br1.WVWeWW/artifact/vaultwarden-oci-source.tar.gz`

The operator has a two-VM concurrency limit. All native OneShots must be directly pasteable into VM or Cloud Shell terminals, with grouped checks, no file upload/download workflow, bounded execution, explicit progress markers, and script defect review before delivery.

## 2. Formal native event ledger

### P-A — closed

- Event SHA-256: `2fe695f04a97fa4d6847302620aba472e77afc5c173cccbd397cf99a3892b419`
- P-A closure: `/home/ubuntu/psm04l-native-0e5c7379/evidence/H-P-A-closed`
- Initial blank-host observation and hybrid custody roundtrip passed.
- Five P-A case receipts reconciled.
- Original offline identity and recipient custody retained.

### P-B — closed

- Event SHA-256: `c2094d73e4cabccada5159145ab49932abc895d701ad7340562c513e8b523e1b`
- P-B closure: `/home/ubuntu/psm04l-native-0e5c7379/evidence/H-P-B-closed`
- Closure manifest SHA-256 reported by P-B12-R22: `d9c58fdb046907f5c1b176f9a2aa3268b1c217683363e22f2f22bae42f548f78`
- P-B12-R22 evidence: `/home/ubuntu/psm04l-native-0e5c7379/logs/P-B12-R22.7b4zaii8`
- P-B12-R22 completed exact candidate, source artifact, complete A/B evidence chain, custody and pinned instrument checks.
- Latest scheduled backup on VM5:
  - `recovery-20270102T032210Z-3a575561.vwrec`
  - SHA-256: `709434ac5b3cf9bbad00e3097a7180fa4762a757bafcba31a8f4b1d212ec4c17`
- Backup independently retrieved and verified by the unmodified `native-offhost.py` verifier.
- Off-host receipt SHA-256: `3ff87f277d512c6c3fe9e105624d857a6708e5ab1c4a500cf240cd122c1996b5`
- Original hybrid identity was recovered from the previously verified AES-256 recovery kit; recipient matched.
- Eight required P-B cases were recorded PASS: N1, R1, R4, headless-interactive, kit, inventory, storage-service-namespace, natural-update-check.
- Actual storage namespace test and natural update-check correlation were included.
- Scheduled backup and maintenance timer evidence reconciled.
- P-B12-R22 result: `P_B=PASS_SCOPED`, `P_B12_R22=PASS`, exit 0.
- No OCI, production, DNS or retirement mutation was performed.

## 3. P-C — opened, not closed

- P-C begin SHA-256: `eeb913ef1bfb56b3397fb866cee45304dd16ae50a090ba98dd53a75e517e44f7`
- Begin directory: `/home/ubuntu/psm04l-native-0e5c7379/evidence/H-P-C-begin`
- P-C4 checkpoint directory: `/home/ubuntu/psm04l-native-0e5c7379/logs/P-C4.NwUSGU`
- P-C4 is a diagnostic evidence checkpoint only. It is not a formal P-C closure.
- No C case index has been accepted by the native coordinator. Do not submit the P-C4 diagnostic `cases.json` as formal case receipts; it is intentionally an inventory, not the required sanitized case evidence mapping.
- The coordinator's exact required Batch C cases are: `application`, `crowdsec`, `C1`, `C2`, `C3`, `C4-scope`, `S1`, `S2`, `S3`, `S4`.
- The pinned coordinator permits the sole C2 UNKNOWN disposition to produce REVIEW_REQUIRED; other missing/failed cases prevent closure. Review the exact pinned `native-checkpoint.py` before constructing the final case index and closure command.

### P-C1 / SSH findings

P-C1-R1 successfully created the P-C begin record but stopped before observation because the initial launcher passed an incomplete single-slot event ledger. P-C1-R1 evidence is `logs/P-C1-R1.OlgSEE`.

P-C1-R2 was issued to reuse the existing begin and correct the A/B event chain. Its complete output was not supplied in the current handover context; inspect its retained K directory before relying on it.

Previously collected SSH evidence establishes:
- VM5 OpenSSH server effective KEX policy includes `mlkem768x25519-sha256`, `sntrup761x25519-sha512`, and classical algorithms including `curve25519-sha256`.
- A real SSH connection forced to `mlkem768x25519-sha256` succeeded.
- A real SSH connection forced to `curve25519-sha256` succeeded.
- Existing Ed25519 host key was retained and authenticated.
- These are useful S1/S2/S4 supporting observations, but the formal case receipts must be reconciled against the transport specification. S3 older supported administrator client compatibility remains NOT RUN.
- Do not claim older-client compatibility from forced KEX tests alone.

### P-C2 / CrowdSec findings

P-C2-R3 evidence: `logs/P-C2-R3.u5fge7`
P-C2-R4 evidence: `logs/P-C2-R4.kU8DGk`
P-C2-R5 evidence: `logs/P-C2-R5.YeRLYV`

Verified:
- `/etc/crowdsec/acquis.d/vaultwarden-oci.yaml` is a valid four-document YAML stream. It has two file sources and two journalctl sources.
- Vaultwarden file path: `/var/log/vaultwarden-oci/vaultwarden/vaultwarden.log`
- Caddy file path: `/var/log/vaultwarden-oci/caddy/access.log`
- Parser/collection `Dominic-Wagner/vaultwarden-logs` is installed and enabled.
- `crowdsecurity/caddy-logs`, `crowdsecurity/sshd-logs`, `crowdsecurity/sshd-success-logs`, `crowdsecurity/syslog-logs` are installed/enabled.
- Caddy live parser metrics: 382 parsed, zero unparsed at latest P-C2-R5 sample.
- Vaultwarden live parser metrics: 202 read, 202 unparsed; child parser 808 read, 808 unparsed.
- SSH live parser metrics: 108 read, 108 unparsed; child parser 2.16k read, 2.16k unparsed.
- However, controlled `cscli explain` samples of current Vaultwarden and SSH logs did show parser success for applicable event formats. Vaultwarden logs sampled were generic WARN messages such as `Parameter guard ... forwarding: BadStart('.').`, which are not necessarily targeted security events. SSH sample included successful public-key authentication, parsed by `sshd-success-logs`, and ordinary PAM session open/close lines.
- Therefore, do not call this a proven parser defect. It is a live parser-coverage / event-mix limitation requiring careful interpretation and perhaps further safe fixture testing. No CrowdSec configuration change or restart was made.
- CrowdSec engine and Cloudflare Worker bouncer both active.
- `vwctl crowdsec status` passed engine, hub, firewall ownership and Worker Fail Open checks.
- CrowdSec firewall bouncer effective/live ownership reported host INPUT only.
- Worker boot-disabled policy retained; Fail Open confirmed for current invocation.
- Application containers Vaultwarden and Caddy healthy.
- Doctor reports recovery.local PASS but recovery.offsite and recovery.rclone WARN (no configured offsite destination; scheduled remote publishing disabled/local-only).
- Notification provider/API/SMTP fallback/last delivery are SKIP in Doctor, despite an earlier explicit SMTP transport test being accepted. Do not conflate SMTP transport test with configured application notification provider.

### P-C3 / edge and TLS findings

P-C3 directory: `logs/P-C3.XC89X6`

- Public DNS resolved through system resolver to `104.21.86.10` and `172.67.213.187`.
- Public HTTPS returned HTTP 200; TLS verification result 0.
- OpenSSL public edge handshake: TLS 1.3, `TLS_AES_256_GCM_SHA384`, peer certificate CN `lazymocha.com`, verification OK.
- The P-C3 curl command used unsupported `ssl_version` and `ssl_cipher` write-out fields; do not rely on those blank values. OpenSSL output is the valid TLS evidence.
- Direct origin test to `163.192.14.152:443` timed out (curl exit 28, HTTP 000). This is NOT independent proof of origin firewall enforcement. C3 remains unresolved pending provider/network readback and appropriate test.
- Cloudflare Full (strict) provider configuration was not independently read back.
- Cloudflare origin key exchange telemetry unavailable; C2 remains UNKNOWN. Caddy/SSH capabilities are not evidence of Cloudflare-to-origin TLS KEX.
- C4-scope: AOP deferred; scope disposition PASS only for the documented deferral, not live AOP implementation.
- No DNS, firewall, Cloudflare, CrowdSec, application or OCI mutation was performed during these tests.

### P-C4 checkpoint findings

P-C4 directory: `logs/P-C4.NwUSGU`

- P-A and P-B manifests verified.
- P-C begin verified.
- P-C1-R2, P-C2-R3/R4/R5 evidence manifests verified.
- P-C3 partial evidence files were recovered and hashed.
- DNS verified with `getent` after `dig` was unavailable.
- Public HTTPS HTTP 200, TLS verify 0.
- OpenSSL TLS 1.3 / AES-256-GCM / certificate verification OK.
- Direct origin timed out, explicitly recorded `UNREACHABLE_NOT_PROVEN`.
- Forced hybrid SSH KEX succeeded.
- Forced classical SSH KEX succeeded.
- Server policy unchanged.
- Remote Doctor/application/CrowdSec checks remained healthy.
- P-C4 emitted a ten-case diagnostic inventory:
  - application: NOT RUN
  - crowdsec: UNKNOWN (security stack healthy, live parser coverage needs reviewed disposition)
  - C1: NOT RUN (Full strict provider readback missing)
  - C2: UNKNOWN (actual origin KEX telemetry unavailable)
  - C3: UNKNOWN (origin enforcement not proven)
  - C4-scope: PASS (AOP deferred)
  - S1: PASS
  - S2: PASS
  - S3: NOT RUN
  - S4: PASS
- P-C4 result: `P_C4=PASS_SCOPED_EVIDENCE_CHECKPOINT`, `P_C_CLOSURE=NOT_REQUESTED`, publication HOLD.
- The P-C4 OneShot fixed previous script defects (missing DNS file when dig absent; unsupported curl write-out fields).

## 4. Important operator workflow and previous launcher defects

The operator explicitly requires:
- Group multiple tests per OneShot to reduce turns.
- Review scripts for defects before presenting them.
- Direct copy/paste into VM or Cloud Shell; no file upload/download workflow.
- Explicit progress markers and useful failure output; no silent SSH failure.
- Keep OneShots bounded and avoid asking for intermediate approvals for routine qualification.
- Preserve all evidence, event chain, pinned source and security gates.

Prior launcher defects encountered and corrected:
1. P-C begin was initially supplied only P-B event pin; native ledger requires the complete ordered A and B event chain.
2. `set -e` / `pipefail` handling of expected begin exit 2 stopped a launcher before observation.
3. Remote CrowdSec acquisition inventory was run unprivileged; `/etc/crowdsec/acquis.d` requires `sudo -n`.
4. CrowdSec acquisition YAML is multi-document; use `yaml.safe_load_all`, not `safe_load`.
5. One diagnostic counted words in `cscli explain` output rather than interpreting actual parser result.
6. One verifier diagnostic patched the wrong `check()` function; another used `inspect` without importing it. Do not repeat.
7. A recovery launcher used incorrect/mismatched begin manifest digest and undefined Bash variable; later corrected.
8. One evidence seal referenced a missing `public-dns.txt` when `dig` was unavailable; P-C4 uses `getent`.
9. curl version did not support `ssl_version` / `ssl_cipher` write-out fields; use OpenSSL for TLS details.
10. Do not infer successful origin denial from a timeout, nor Full (strict) from a valid public edge certificate.

## 5. Remaining P-C requirements

P-C is NOT complete. Before formal closure, next agent must finish or honestly disposition all ten exact cases.

1. **application** — On both original witnesses, supported browser/client workflow: disposable user, login, folder, vault items, attachment, Send, two-factor enrollment and verification. Use disposable test data; do not expose credentials in evidence.
2. **crowdsec** — Actual integration/detection/remediation behavior and reviewed parser-coverage disposition. Use controlled fixtures; do not generate attack traffic against public service or create real bans without a bounded safe plan.
3. **C1** — Independently read back Cloudflare SSL/TLS mode Full (strict), origin certificate validity/chain and hostname match. A public edge TLS certificate does not establish this.
4. **C2** — Actual Cloudflare-to-origin key-exchange telemetry only. UNKNOWN if unavailable; do not infer from Caddy or SSH.
5. **C3** — Independently prove origin protection/direct-origin denial using provider configuration and safe network test. A timeout alone is inconclusive.
6. **C4-scope** — Record AOP deferred with scope rationale, not a claim that AOP is implemented.
7. **S1** — Reconcile native SSH protocol/server/client evidence.
8. **S2** — Actual hybrid SSH KEX negotiation `mlkem768x25519-sha256` passed.
9. **S3** — Test actual older supported administrator clients; not run.
10. **S4** — Existing Ed25519 host key/authentication and classical compatibility observed; reconcile formal scope.

The next agent should consolidate the operator/browser and Cloudflare/provider readback session as much as possible, then prepare one formal P-C case index and closure OneShot only after reviewing all exact requirements in the pinned `native-checkpoint.py` and `PSM-NATIVE-ARM64-ACCEPTANCE.md`.

A sole C2 UNKNOWN may be accepted as `REVIEW_REQUIRED` per the pinned coordinator; any other missing or non-PASS case prevents P-C closure. Do not invent evidence or turn untested cases into PASS. If C2 is UNKNOWN and all other nine cases PASS, close P-C only as REVIEW_REQUIRED, not PASS_SCOPED. This limitation propagates; later final stage remains HOLD per coordinator policy.

## 6. Subsequent native acceptance milestones

After P-C:
- P-D: storage fault and lifecycle qualification (N4, N5, N6, N7, N8, N10); preserve the currently approved P data and boot identity; no destructive operation without exact guard and readback.
- P-E: natural backup/retention, offsite independent retrieval (D2), hybrid archive/SOPS/SQLite independent verification (D3), quiesce and seal P, then only after a verified retirement receipt and provider readback may operator retire P.
- RI: independent iSCSI replacement admission and recovery of P's populated appliance; preserve UUID/data/custody; no third VM.
- I: independent iSCSI original full qualification, including its own interactive path.
- RP: paravirtualized replacement recovery of I's populated appliance.
- FINAL: full chain reconciliation, all manifests and archive identities. The native acceptance plan requires all these stages; P-C4 does not authorize skipping them.

The user has a two-VM limit. Use the one appliance slot sequentially, keep K separate, and do not retire any appliance until its formal E seal, independent off-host archive and explicit provider identity/termination readback are complete.

## 7. Security, recovery and release gates

- Publication/release remains **HOLD**.
- User's 2026-12-27 directive: do not publish until crypto modernization / post-quantum hybrid is implemented and qualified. Do not infer PSM-04L native SSH hybrid negotiation alone satisfies the VaultWarden-OCI application encryption modernization requirement.
- Preserve immutable release enforcement and same-version update refusal.
- Do not weaken fail-closed behavior, native guards, host firewall, Worker Fail Open policy, or evidence requirements.
- Offsite application recovery is not configured; Doctor reports local-only backup and warns offsite/rclone unavailable. This remains a release/operational limitation to reconcile.
- No VM retirement authorized.
- No DNS or Cloudflare mutation authorized.
- No merge, tag or release publication authorized.
- Keep original P-identity, recipient, rewrapped identity, recovery kit, encrypted backup, all off-host receipts and evidence manifests intact. Never store plaintext identity or passwords in GitHub.
- GitHub should contain sanitized handover and checksummed evidence summaries only, not private VM files, credentials, known_hosts, private approval resource identifiers, recovery identities, encrypted custody bundles, or raw application logs.

## 8. Evidence locations on K (not uploaded by this handover commit)

All actual raw receipts remain on K under:
`/home/ubuntu/psm04l-native-0e5c7379`

Important paths:
- `evidence/H-P-A-closed/`
- `evidence/H-P-B-closed/`
- `evidence/H-P-C-begin/`
- `evidence/PSM-H-observation-neded32t/`
- `logs/P-B12-R22.7b4zaii8/`
- `logs/P-C1-R1.OlgSEE/`
- `logs/P-C2-R3.u5fge7/`
- `logs/P-C2-R4.kU8DGk/`
- `logs/P-C2-R5.YeRLYV/`
- `logs/P-C3.XC89X6/`
- `logs/P-C4.NwUSGU/`

The GitHub handover records reported manifest/event hashes and evidence paths. It does not claim the actual private K/VM evidence directories have been uploaded or independently fetched by GitHub. The next agent must verify the actual receipts on K and preserve their manifests.

## 9. Recommended next-agent instruction

Resume from exact candidate `0e5c737901e3129a21c1da9d301bc701d7c51dd9`, P-A/P-B formally closed, P-C begun with pin `eeb913ef1bfb56b3397fb866cee45304dd16ae50a090ba98dd53a75e517e44f7`, and P-C4 checkpoint at `logs/P-C4.NwUSGU`.

First read:
- `development/modernization/native/README.md`
- `development/modernization/PSM-NATIVE-ARM64-ACCEPTANCE.md`
- `development/modernization/native/native-checkpoint.py`
- `development/modernization/native/native-single-slot.py`
- current PSM-04L status / T9U handover files if present.

Verify exact candidate and all source/instrument pins. Retrieve and validate actual P-A/P-B closure manifests and P-C begin chain on K. Inspect P-C1-R2 retained output before relying on it. Then group the remaining P-C operator and provider checks, with preflight and script validation before each OneShot. Do not create a second P-C begin. Do not close P-C until all ten case receipts meet the pinned coordinator's schema and evidence requirements.

Proceed through P-D, P-E, RI, I, RP and FINAL only under the exact single-slot native protocol. Maintain publication HOLD until the full PSM crypto modernization and every required release gate independently pass. Do not publish in this handover workstream.
