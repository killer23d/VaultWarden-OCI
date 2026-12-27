# PSM workstream status

## Disposition

**PSM-01 PASS_SCOPED; PSM-02 PASS; PSM RELEASE INTEGRATION HOLD.**

PSM-01 prepared the v0.1.0 source candidate for Post-Quantum and Storage
Modernization. It is not publication qualification and does not authorize
native host mutation, merge, release, or production deployment.

## Decisions for this stage

- Ubuntu 26.04 LTS Resolute is the only supported production OS.
- Keep amd64 and arm64 build/CI paths.
- Preserve historical Ubuntu 24.04 evidence without active support.
- Require project-managed hybrid ML-KEM-768 + X25519 Age identities after the
  official upstream interoperability proof is complete.
- Retain supported upstream Age and SOPS; do not implement project cryptography
  or weaken the recipient mechanism.
- Paravirtualized block devices remain the recommended OCI default; standard
  Linux iSCSI is a supported bounded device model. Runtime logic remains
  provider-neutral.
- Preserve the diagnostic, security, recovery, rollback, credential-custody,
  origin-protection, CrowdSec and systemd boundaries.

## Baseline evidence

Remote verification completed 2026-12-27:

| Reference | Verified value |
| --- | --- |
| `v3` | `330553e52b81d3895ad87e0397902750f80a345f` |
| PR #458 head | `8a81c2c9f9b62a68ee7452eceaaa6bb3b55819c3` |
| PR #459 head | `0861dd5df604ea949493930818851b7c635ba1f8` |
| `release/0.1.0-dxi` | `0861dd5df604ea949493930818851b7c635ba1f8` |
| modernization candidate | `release/0.1.0-psm` |
| public GitHub releases | none |
| product version | 0.1.0 |
| public predecessor manifest | intentionally empty |

The verified DXI integration record and publication-risk review retain their
existing HOLD, limitations and evidence boundaries. No historical evidence was
rewritten.

## PSM-01 work log

| Milestone | Commit | Result |
| --- | --- | --- |
| Baseline reconciliation and durable checkpoint | `d2a053966a8bc965b7135aed2a8b4aab9b3fc3dc` | Pushed and remote-verified |
| Ubuntu 26.04-only admission, tests, CI and active docs | `07678112b5e907c378340ec9843e38191c58e638` | Pushed and remote-verified; focused local validation passed |

## PSM-02 work log

| Milestone | Commit | Result |
| --- | --- | --- |
| Verified Age 1.4 tooling and trusted executable paths | `7f02fe8f709c6f3dda2c1a3f17b1bbc9e5d76977` | Pushed and remote-verified; official amd64/arm64 archive and member checksums pinned with atomic publication |
| Initial hybrid secret and custody boundaries (unqualified) | `506e6a5d2d9fd3b5a1ca530d9f64a9a31148462b` | Reproduced regressions; superseded |
| PSM-02R audit | `d44d8a1a9aa0aa2f859ed432826dd3a24bf9424a` | Baseline 1,149 tests; 97 failures, 41 errors |
| Corrected implementation and fixture reconciliation | `c49a2b80c1ff03678b548cebe4984f50602ed57e` | 1,156 local and native CI unit tests PASS; both real crypto/provenance jobs PASS; documentation wording audit failed |
| Exact qualified corrective candidate | `0e8e5886f62f4ede43e7ec53a269e9692cb79d99` | Documentation-only correction; all 12 exact-head CI jobs PASS |

## PSM-02R corrective cycle

**PSM-02=PASS.** The corrective cycle is closed at the qualified
implementation checkpoint `0e8e5886f62f4ede43e7ec53a269e9692cb79d99`,
[CI run 52179977397](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52179977397),
all 12 jobs successful. Native Ubuntu 26.04 Python 3.14 unit suite: 1,156/1,156.
Actual official Age 1.4.0/SOPS 3.13.3 interoperability, both architecture
SOPS SLSA verifications, populated recovery and rekey, and AES-256 recovery-kit
tests passed. The final record is documentation-only after that qualified
checkpoint; it does not change the implementation. See the
[corrective audit and findings register](PSM-02-CORRECTIVE.md). PSM-01 remains
PASS_SCOPED. Native OCI acceptance NOT RUN; public release HOLD.

## Implemented PSM-01 contract

- `vaultwarden_oci/cli.py` now has one supported release:
  Ubuntu 26.04 Resolute. The shared validator is used by installation,
  diagnostics and handover.
- `tests/test_setup_storage.py` now proves unsupported host admission exits
  before storage selection, storage provisioning or dependency installation.
- Both `amd64` and `arm64` remain build/CI architectures. Noble-only runners
  were removed from the active matrix; the recovery-crypto job now exercises
  exact SOPS binaries on Resolute amd64 and arm64.
- Active product, administrator and acceptance policy documents describe
  Resolute-only eligibility. Historical evidence retains its original
  observations and scopes.

## Cryptographic feasibility

Current authoritative upstream sources were checked on 2026-12-27:

- Age v1.4.0 release commit
  `27282b6f4feedd127d810e21e119d1ca61fcbadb`; `age-keygen` defaults to
  post-quantum hybrid identities and the release specifies
  ML-KEM-768 + X25519.
- SOPS v3.13.3 remains the pinned binary. Its amd64 build reports embedded
  `filippo.io/age v1.3.1`, which contains the native hybrid recipient
  implementation.

Official Linux release assets and exact SHA-256 values:

| Artifact | SHA-256 | Result |
| --- | --- | --- |
| Age 1.4.0 amd64 archive | `63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd` | checksum PASS; Sigsum policy `sigsum-generic-2025-1` PASS |
| Age 1.4.0 arm64 archive | `2d6f8a8c3eb30f365103993601a71fce71e57eeccf6a4c43c42192f899eab436` | checksum PASS; Sigsum policy `sigsum-generic-2025-1` PASS |
| SOPS 3.13.3 amd64 binary | `e5bec3346a873ae91d871550f3e698c1aad962aff462a080e40f25fde17fef6b` | checksum PASS |
| SOPS 3.13.3 arm64 binary | `53b0abacd38ef1b12a66d6c100956691b9cefce018d91f81e73ddf7438b94d77` | checksum PASS |

Disposable amd64 proof, with no retained private material in the repository:

1. Age 1.4.0 generated three native 1,959-character `age1pq1...` hybrid
   recipients.
2. Age 1.4.0 encrypted and decrypted a fixture with the hybrid recipient.
3. SOPS 3.13.3 encrypted, decrypted and edited a YAML fixture to two Age 1.4
   hybrid recipients.
4. `sops updatekeys -y` removed the old offline recipient and added a new
   hybrid recipient.
5. The new recipient decrypted the edited value; the removed old recipient
   failed decryption as expected.

Result: **SOPS 3.13.3 can be retained for the planned native hybrid migration.**
No weaker recipient mechanism is selected.

SOPS official SLSA provenance metadata was downloaded from the v3.13.3
release. Cryptographic verification with `slsa-verifier` 2.7.1 was attempted
but did not complete because the local environment could not resolve
`tuf-repo-cdn.sigstore.dev`. The PSM-01 provenance check was HOLD, not a
successful check. PSM-02R subsequently closed this gate with the pinned
SLSA verifier on both Ubuntu 26.04 architectures in exact-head run
[52179977397](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52179977397).
Both official SOPS binary provenance checks passed against the upstream source
repository and tag.

## Storage and TLS requirements

- Existing storage logic is already transport-neutral at the device boundary:
  it resolves a real block device, excludes the boot/root lineage, proves an
  ext4/xfs UUID and writes UUID-based mount identity. It can accept an
  already-attached paravirtualized or iSCSI-backed block device.
- PSM-03 may add iSCSI-specific boot ordering, but setup must not manage
  `iscsiadm`, targets, portals, CHAP or multipath. Standard Linux iSCSI
  attachment is an operator/platform prerequisite. Paravirtualized remains
  the recommended OCI default.
- TLS modernization must retain certificate/hostname validation for HTTPS
  and authenticated SMTP. A later Caddy build must prove its linked Go
  toolchain supports the upstream TLS 1.3 hybrid X25519MLKEM768 behavior on
  both architectures using actual build metadata and negotiation evidence.
  No appliance-specific TLS cryptography is permitted.

## Validation log

Candidate `07678112b5e907c378340ec9843e38191c58e638`:

- `PYTHONPATH=.:tests python3 -B -m unittest -v tests.test_install
  tests.test_setup_storage tests.test_setup_auto_offline tests.test_vwctl
  tests.test_handover tests.test_production_readiness_inventory
  tests.test_production_new_host_preflight tests.test_setup_guide`
  — PASS, 113 tests.
- Temporary PyYAML validation environment:
  `tests.test_setup_storage tests.test_administrator_documentation
  tests.test_release_surface` — PASS, 40 tests.
- `python3 -m compileall -q vaultwarden_oci tests` — PASS.
- `bash -n setup.sh dashboard.sh vaultwarden_oci/dashboard.sh
  tests/acceptance_edge_packet.sh .github/scripts/retry-command.sh
  .github/scripts/scan-custom-caddy.sh` — PASS.
- `.github/workflows/ci.yml` parsed with PyYAML — PASS.
- `git diff --check` — PASS.
- GitHub Actions run
  [52165106326](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52165106326)
  is the exact `07678112...` CI run. It exposed nine errors from a stale
  checksum pin for the changed host-acceptance companion; attempt 2 retained
  those errors and is not a PASS.
- GitHub Actions run
  [52165863844](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52165863844)
  is the corrected exact `788aaab356c0b5d14bae8d82c141df3461a852ac` run.
  Attempt 1 was `action_required` without jobs; one authorized rerun
  (attempt 2) completed successfully. All 12 jobs passed, including
  `quality-unit` with 1,145 tests, Resolute amd64/arm64 compatibility,
  both recovery-crypto architecture jobs, both Caddy architecture jobs,
  security, packet, admin-image and recovery-kit integrations.
- The full local discovery attempt on 2026-12-27 ran 1,145 tests but seven
  release-artifact tests could not create fixture commits because the
  environment's mandatory commit-signing hook rejected their missing Co-authored
  trailer. Exact CI supplied the unaffected full-suite proof: 1,145 tests
  passed on native Ubuntu 26.04 Python 3.14.

## Unresolved work and blockers

- PSM-02R crypto qualification and official SOPS SLSA provenance are closed
  PASS within the observed AMD64/ARM64 CI scope. Native OCI is a separate gate.
- Implement bounded iSCSI ordering and transport tests in PSM-03 without
  acquiring target/credential ownership.
- Run exact-candidate native ARM64 OCI acceptance only after separate
  authorization.

Native OCI acceptance, protected-host mutation, merge to `v3`, tagging,
publication and production deployment are not run and remain HOLD.

## Next actionable step — PSM-03 handover

The authoritative branch remains `release/0.1.0-psm`. Verify its current
remote head and preserve the qualified PSM-02 implementation and all
protected references. Read AGENTS.md, PSM-PLAN.md, PSM-STATUS.md,
PROJECT-BOUNDARY.md and DECISIONS.md before editing.

On explicit PSM-03 assignment, implement the bounded transport-aware
storage behavior through the existing storage/installation owners. Prove
paravirtualized and already-attached standard Linux iSCSI device admission,
stable filesystem UUID and boot ordering as applicable. Preserve root-disk
exclusion, fail-closed mount/device verification and protected-state
boundaries. Do not acquire iSCSI target discovery, CHAP credential management,
multipath or provider-specific ownership. Keep Ubuntu 26.04 AMD64/ARM64
coverage and the qualified hybrid custody and diagnostics gates. Test and
record coherent exact-source checkpoints; no native OCI host contact, merge,
tag, public release or production mutation without separate authorization.

PSM-03 was not begun during PSM-02R. The release remains fresh-install only;
PSM-04 integrated qualification and PSM-05 release reconciliation remain
separate stages.
