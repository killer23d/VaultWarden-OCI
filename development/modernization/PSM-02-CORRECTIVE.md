# PSM-02R corrective development register

**Disposition: PSM-02 HOLD; audit reproduced.** Native OCI acceptance NOT RUN; public release HOLD.

## Verified baseline (2026-12-27)

- Authoritative branch `release/0.1.0-psm`: `506e6a5d2d9fd3b5a1ca530d9f64a9a31148462b`.
- PSM-01 checkpoint `b73d3e2e48b3af0e60506ae1d9a3d882a7117135`; two subsequent commits `7f02fe8f709c6f3dda2c1a3f17b1bbc9e5d76977` and `506e6a5d2d9fd3b5a1ca530d9f64a9a31148462b`. GitHub compare confirms 19 modified/added paths, no divergence.
- Protected `v3`: `330553e52b81d3895ad87e0397902750f80a345f`; `main`: `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`; `v2`: `03c3437b2191b052534718d94e2ce96f129c62aa`.
- A connector-fetched snapshot of all 263 blobs was verified against each Git object ID and reproduced the exact remote tree `6ac28ff02295ead78104cb45076d4743baefe8fb`. Direct HTTPS Git access failed TLS certificate verification; verification was not disabled.
- Local Debian 13 / Python 3.12.16, not native Resolute or ARM64: `PYTHONPATH=.:tests python3 -B -m unittest discover -s tests -q` ran 1,149 tests, 97 failures, 41 errors, exit 1. Local log SHA-256 `bd64b57ec60b756c3d1e9d2ae33d91c823a32861634d88bb79ce0f41b0c4748f`. No native qualification claimed.
- Exact prior push CI [52176185997](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52176185997): action_required; zero jobs executed. Not PASS.

## Findings

| ID | Severity | Evidence / reproduction | Required correction and evidence |
| --- | --- | --- | --- |
| PSM02R-F01 | High | `recovery.py` invokes bare age and header-only verification accepts a constructed classical Age v1 header. Reproduced locally using synthetic bytes. | Absolute reviewed executable, strict real hybrid inspection before publication/download/decryption; explicit negative fixtures. |
| PSM02R-F02 | High | `secrets._age_metadata` ignores alternate key providers; synthetic metadata with two hybrid recipients, a nonempty KMS route and explicit hybrid inspection results is accepted. | Reject alternative providers/groups, validate actual stanzas and restrict intended identity discovery. |
| PSM02R-F03 | High | SOPS subprocesses inherit SOPS/AGE environment and default discovery/config; setup initial encryption can publish before verification; archived SOPS preflight decrypts before full two-stanza policy validation. | Restrict credential environment and SOPS metadata before consequential use; stage initial secrets safely; verify restore rekey validation. |
| PSM02R-F04 | High | Directly inspected `setup.py`: existing binary check lacks owner/mode validation; suite publishes members sequentially before validating all archive members; review early setup and installed acceptance paths. | Verify reviewed tool paths, hashes, permissions and installation sequencing; test failure boundaries. |
| PSM02R-F05 | High | Baseline full regression fails (97 failures, 41 errors). Representative root causes: classical recipient fixtures, obsolete bare age-keygen/SOPS fake routing, SOPS fixtures lacking encrypted stanza evidence, prior apt Age bootstrap expectation. | Correct fixtures and mock dispatch, preserve original behavior assertions; deliberate ciphertext fixture evidence, actual upstream integrations. |
| PSM02R-F06 | Medium | Active recovery runbook and product decision still state classical X25519 custody; status records hybrid checkpoint as pending. | Reconcile active docs and qualification limitations without rewriting historical evidence. |
| PSM02R-F07 | Release gate | SOPS 3.13.3 provenance remains HOLD; prior CI has no jobs. Actual exact binary execution in current environment not available yet. | Verify upstream provenance and qualify exact candidate in both CI architectures. Maintain HOLD until observed. |

No production or native hosts contacted; no protected refs, releases or tags changed.

Next: implement trusted executable/custody corrections in existing owners; then recovery validation, fixtures, actual interoperability and exact CI qualification.
