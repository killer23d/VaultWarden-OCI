# PSM-02R corrective development register

**Disposition: PSM-02 PASS; corrective cycle closed.** Native OCI acceptance NOT RUN; public release HOLD.

## Verified baseline (2026-12-27)

- Authoritative branch `release/0.1.0-psm`: `506e6a5d2d9fd3b5a1ca530d9f64a9a31148462b`.
- PSM-01 checkpoint `b73d3e2e48b3af0e60506ae1d9a3d882a7117135`; two subsequent commits `7f02fe8f709c6f3dda2c1a3f17b1bbc9e5d76977` and `506e6a5d2d9fd3b5a1ca530d9f64a9a31148462b`. GitHub compare confirms 19 modified/added paths, no divergence.
- Protected `v3`: `330553e52b81d3895ad87e0397902750f80a345f`; `main`: `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`; legacy protected development ref: `03c3437b2191b052534718d94e2ce96f129c62aa`.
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

## Corrective implementation checkpoint

Audit checkpoint: `d44d8a1a9aa0aa2f859ed432826dd3a24bf9424a`.
Its [CI run 52178932074](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52178932074)
reproduced the same 1,149-test / 97-failure / 41-error baseline in
both quality-unit and Ubuntu 26.04 compatibility. Ten other jobs reported
success. This is not the corrective candidate's qualification.

The corrective implementation groups the trusted executable, SOPS custody,
recovery boundaries and mutually dependent fixture corrections in one
coherent candidate checkpoint:

- F01: all production recovery encryption/decryption uses the pinned absolute
  Age path; a common inspector requires exactly one native hybrid stanza with
  the recognized format before local publication, remote publication/readback,
  download promotion and restore/verification. Failed downloads remove partials.
- F02/F03: SOPS metadata is limited to the reviewed schema, refuses nonempty
  alternative providers and groups, and checks each data-key ciphertext.
  Subprocesses isolate SOPS environment, config, default SSH and Age identity
  discovery. Restore preflight validates the archived custody pair before
  decryption and rekey. Initial credentials are staged, inspected and decrypted
  before atomic publication. Public metadata/inspection alone cannot establish
  private possession; the independent off-host decryption gate remains.
- F04: verify installed executable SHA-256, root ownership and mode 0755
  before using real managed crypto tools. Review all archive members before
  publishing any; each binary publication is atomic. A mixed interrupted suite
  cannot pass the exact current pins. Setup refuses invalid existing custody
  before provisioning and keeps pre-existing explicit recipient authority.
- F05: replace obsolete positive classical fixtures with shared synthetic
  public hybrid envelopes; leave deliberate classical refusal cases. Fake
  inspection is derived from explicitly marked fixture bytes, never filenames
  or call order. Add malformed/failed inspector, extra/provider, ambient-key,
  incorrect ciphertext and publication failure tests.
- F06: reconcile current administrator installation/recovery/security
  guidance, configuration reference, release notes and current decision;
  historical acceptance is unchanged.
- F07: GitHub's official upstream release metadata independently matches
  both existing Age archive pins and both SOPS binary pins. The existing
  recovery-crypto CI matrix now carries an exact SHA-256-pinned SLSA verifier
  v2.7.1 and official provenance-file digest, verifies source repo/tag and
  runs actual hybrid tests on each architecture. Exact candidate results are
  recorded in the qualification section below.

Focused local run: 109 tests PASS. Additional targeted run: 59 tests PASS,
including new security regressions and administrator documentation. Full
candidate regression and exact native CI are separate gates.

Full local applicable regression: `PYTHONPATH=.:tests python3 -B -m unittest
discover -s tests -q` — **PASS, 1,156 tests** (18.234 s; Debian 13 /
Python 3.12.16, not native Ubuntu). Log SHA-256:
`4b5298368469f2f6b148556e2ef741029dccafdf9fbc9c3fbd192ed3bc4d72cd`.
Compileall, shell syntax, CI YAML parse and git diff whitespace checks PASS.
PR #458 and #459 heads remain unchanged from the recorded PSM-01 baseline.

## Exact corrective candidate CI — first attempt

Implementation `c49a2b80c1ff03678b548cebe4984f50602ed57e`,
tree `4f372275d826a690f0a5cc86e411ae4fc371dec0`, push run
[52179769328](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52179769328).

Observed both architecture recovery-crypto jobs PASS (AMD64 job
`161354171304`; ARM64 job `161354172017`). Both logs report
`PASSED: SLSA verification passed` for the exact official SOPS 3.13.3 binary;
the official native Age 1.4 and SOPS hybrid custody integration, real secret
editing, populated recovery/rekey/prune, and AES-256 ZIP acceptance succeeded.
The Ubuntu 26.04 Python 3.14 quality-unit suite passed all 1,156 tests,
and both compatibility jobs passed. The distinct release-neutrality
documentation audit failed solely because the corrective evidence contained
a literal historical generation-labelled branch name. The evidence line now
retains the exact SHA without that label; the audit policy is unchanged.
Exact corrected-head CI remains mandatory.

## Final exact-source qualification and closure

Qualified candidate: `0e8e5886f62f4ede43e7ec53a269e9692cb79d99`.
Qualified tree: `c565b36bb9da097e63c28de44cdcf0f0a8ec23a2`.
[Exact push CI run 52179977397](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52179977397),
attempt 1: **SUCCESS, 12/12 jobs**.

| Required CI gate | Result | Job |
| --- | --- | --- |
| Quality: native Python unit/integration, historical compatibility, artifact rehearsal, documentation audit | PASS | 161354841282 |
| Ubuntu 26.04 AMD64 compatibility | PASS | 161354840721 |
| Ubuntu 26.04 ARM64 compatibility | PASS | 161354841007 |
| Actual AMD64 recovery crypto including SOPS official SLSA provenance | PASS | 161354840995 |
| Actual ARM64 recovery crypto including SOPS official SLSA provenance | PASS | 161354841057 |
| Independent ARM64 recovery-kit integration | PASS | 161354841037 |
| Exact AMD64 Caddy build and configuration/security | PASS | 161354841031 |
| Exact ARM64 Caddy build and configuration/security | PASS | 161354841102 |
| Ubuntu 26.04 security integration | PASS | 161354841094 |
| CrowdSec package integration | PASS | 161354841033 |
| Origin packet integration | PASS | 161354841012 |
| Exact Vaultwarden admin-image integration | PASS | 161354841026 |

F01–F07 are closed within this bounded PSM-02 development and CI scope.
The earlier action-required run with no executed jobs remains historical
non-passing evidence; subsequent actual runs supersede it, without claiming
a successful rerun of that obsolete candidate. The first corrective
implementation run failed only the evidence wording audit with all other
11 jobs passing; the corrected exact head passed all 12 jobs.

The final closure record changes documentation only after the qualified
candidate. It records the passing implementation/CI ref rather than
pretending a self-referential commit ID was tested. No native OCI host
acceptance, production deployment, tag, merge or public release was run.
Preserve historical classical archives with their matching reviewed
recovery implementation; no predecessor or archive migration support was
introduced. Full integrated release and native OCI acceptance remain gates
outside PSM-02.

**PSM-02=PASS. Native OCI acceptance=NOT RUN. Public release=HOLD.**
PSM-03 handover is in [PSM-STATUS.md](PSM-STATUS.md); no PSM-03 code was
started during this cycle.
