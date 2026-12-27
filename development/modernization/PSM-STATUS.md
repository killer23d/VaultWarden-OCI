# PSM-01 status

## Disposition

**IN PROGRESS — checkpoint and baseline reconciliation complete.**

PSM-01 is preparing the v0.1.0 source candidate for Post-Quantum and Storage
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
| Baseline reconciliation and durable checkpoint | pending | Initial remote checkpoint in preparation |

## Validation log

No PSM-01 implementation or qualification tests have run at this checkpoint.

## Unresolved work and blockers

- Change the shared host admission contract and rejection tests.
- Reconcile active CI matrices and Ubuntu package assumptions.
- Update active operator and product documentation; preserve historical
  records.
- Verify official Age 1.4/SOPS 3.13.3 provenance, checksums and disposable
  hybrid interoperation.
- Establish bounded iSCSI and TLS modernization requirements.
- Run focused regression and affected CI checks.

No blocker is accepted yet. If official hybrid interoperability is not
proved, the cryptographic integration remains HOLD rather than falling back.

## Next actionable step

Implement and test the Ubuntu 26.04-only shared admission contract, then push
the first coherent implementation checkpoint.
