# Diagnostics integration — first stable release preparation

## Release-sequence decision (2026-12-27)

The operator directed that diagnostics integration and qualification be
completed **before the first public stable release**, superseding the former
post-publication prerequisite. No stable release was published when the
decision was made, as checked against the repository's Releases page.
The version authority remains 0.1.0; the initial release is fresh-install
only. The empty `release-predecessors.json` is intentional: there is no
published predecessor to admit, and a development-host update is not an
authorized public upgrade. Preserve the existing update refusal safeguards.

The earlier standalone diagnostics work remains closed within its recorded
scope. Preserve [PR #458](https://github.com/killer23d/VaultWarden-OCI/pull/458),
its original feature branch and the
[final closure evidence](https://github.com/killer23d/VaultWarden-OCI/pull/458#issuecomment-8115736412).
No historical acceptance is rewritten or presented as new qualification.

## Baseline and reconciliation

- Verified development baseline: `330553e52b81d3895ad87e0397902750f80a345f`.
- Final reviewed diagnostics source: `8a81c2c9f9b62a68ee7452eceaaa6bb3b55819c3`.
- Recorded final feature tree: `b9a1233c98fb3fa742d38d5ace46496802808623`.
- Remote comparison: feature source 16 commits ahead of the baseline and zero
  behind; the baseline is the merge base. No conflicting later stable
  changes were observed. The dedicated integration branch starts from the
  reviewed feature head, preserving the complete accepted delta.
- The preceding dependency-refresh work was integrated in the baseline
  ([PR #457](https://github.com/killer23d/VaultWarden-OCI/pull/457)); all
  component pins and canonical Cloudflare credential ownership are retained.
- Protected historical references verified: `main`
  `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, earlier implementation
  `03c3437b2191b052534718d94e2ce96f129c62aa`.
- Previous feature-head push and PR CI runs 52078266119 and 52078270650
  were verified completed successfully. Their results are not qualification
  of future integrated commits.

This integration-scope documentation does not change runtime implementation,
component pins, test assertions, release admission policy or historical
evidence. The first-release source candidate includes the diagnostics engine,
launcher, dashboard and CLI routes, installer inventory, focused tests and
implementation-grounded administrator documentation.

## Gates

| Gate | Current disposition |
| --- | --- |
| DXI-01 — release baseline and sequence | PASS: first-release scope; no public predecessor |
| DXI-02 — reconciliation | Reviewed feature delta is on the exact unchanged baseline; exact candidate and source review remain required |
| DXI-03 — integrated source, regression, artifact and CI | PENDING |
| DXI-04 — disposable ARM64 host, blank dedicated disk and isolated test custody | PENDING; no host selected or mutated |
| DXI-05 — exact fresh installed release and diagnostics | NOT RUN |
| DXI-06 — network/mutation safety, recovery and supported update disposition | NOT RUN; public predecessor transition is not applicable, refusal and applicable recovery safeguards still require validation |
| DXI-07 — native operational acceptance | NOT RUN |
| DXI-08 — independent final review and reconciliation | PENDING |
| DXI-09 — integration, post-integration qualification and publication | HOLD |

Exact integrated native ARM64 acceptance must use the unmodified candidate,
including its own version manifest and installed immutable inventory. No
mixed-manifest compatibility overlay, historical native witness or CI status
substitutes for that gate. Preserve previous acceptance hosts and all original
recovery material. Use explicitly designated disposable blank data and
isolated test-only provider destinations. Apply the existing
[host acceptance](../acceptance/HOST-ACCEPTANCE.md) and
[release-readiness](../DEVELOPMENT.md#software-release-readiness-versus-site-deployment)
policy. Distinguish local observations from independent ingress/recovery
verification and simulated from actual native adverse states.

Publication remains HOLD until exact-candidate regression, native acceptance,
independent review, artifact checks and the previously identified
[publication risk](../reports/PUBLICATION-RISK-REVIEW.md) are reconciled.
Recheck supported security fixes and applicability at the publication
boundary; fix material issues or hold unresolved material risk. Existing
unaccepted limitations are not waived by the release-sequence decision.
No merge, public tag, release or production deployment has occurred for
this integration workstream. Production deployment remains excluded.
