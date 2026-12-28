# PSM-04F — Integrated quality review

**Disposition: HOLD until the exact final remote candidate and all mandatory
CI gates are reconciled. No native acceptance or publication.**

## Reviewed checkpoints and method

Repository: killer23d/VaultWarden-OCI; candidate release/0.1.0-psm.
Pre-PSM integration baseline: `0861dd5df604ea949493930818851b7c635ba1f8`
(tree `2461da3c74cd7872f20c2f08bca1c5aaf4fe52f4`). Reviewed candidate
`b60345811eafb09b8ba7292dcb504d40d65a0819` (tree
`5510f5bc7c0c4d5e2cb8eaae0bdb53b1d06a653f`). Thirty-two intervening commits,
107 changed files (4,483 insertions, 579 deletions). Exact remote ancestry,
protected branch references, empty public predecessor manifest and absence of
public releases were checked before correction. The candidate is a
status-document-only descendant of the reviewed corrective implementation
`c0a651aa46ccedba32b6c9f3a9365981314a193f`, tree
`8417c13aec59b52ad36088fe631fc9de5e76462d`.

Direct Git checkout was unavailable due to local TLS trust; the reviewed Git
trees were reconstructed from the GitHub connector's exact blobs, with both
tree hashes verified. Local Git commits are synthetic rehearsal history, not
remote commit IDs. The local execution environment is Debian 13 / Python
3.12.16, PyYAML 6.0.3; it does not replace Ubuntu 26.04 / Python 3.14 CI.
Focused inspection followed shared runtime owners, setup and recovery
custody, storage and systemd, TLS/build, diagnostics and updater. Cumulative
changed-file inventory, code and test deltas, project contracts and operator
runbooks were used to trace the appliance lifecycle. Reproduction tests
preceded the material corrections. No OCI contact, actual credentials,
provider changes, protected branch mutation, release creation or publication.

## Stage review

| Stage | Assessment |
| --- | --- |
| PSM-01 | Shared OS admission, Ubuntu 26.04 and both architecture targets retained; no new provider dependency in runtime; fresh-install-only and empty predecessor gate unchanged. |
| PSM-02/02R | Reviewed pinned Age/SOPS, canonical hybrid public recipient and stanza validation, isolated tool paths, atomic key/secret publication, kit and recovery/rekey owner boundaries. Previously required real crypto/SOPS provenance CI passed at the starting checkpoint; additional first-run config and common lock findings below. No new crypto or migration. |
| PSM-03 | Ubuntu owns single-path device/login prerequisites; existing storage owner validates root family, selection, UUID, marker, mount and session. Existing systemd/Docker lifecycle ownership retained. Confirmed root-directory recheck gap below; live mounts, shutdown, reboot and reconnect remain native cases. |
| PSM-04/04R | Exact Caddy pins and isolated hybrid TLS/fallback tests, Full (strict) and native SSH boundaries, shared Doctor/storage and custody diagnostics, dashboard and report entrypoints reviewed. Corrected handling of malformed local storage evidence below. Provider negotiation and actual SSH remain unproven. |
| Cross-stage | Setup, storage, configuration, secrets, runtime, scheduled operations, recovery, updater, maintenance and diagnostics use existing owners; changes confined to preflight/locking, storage recheck and status classification. No predecessor eligibility or security assertion was relaxed. |

Prior independent findings RB1 (interrupted setup), RB2 (Caddy integration TLS
harness), RB3 (release-neutral terminology), M1 (dashboard terminal clearing)
and m1 (workstation instructions) were re-reviewed against the corrected
implementation and its tests, not marked closed from the older review alone.
The additional setup findings extend RB1 at distinct remaining boundaries.
Real crypto, both architecture Caddy TLS/fallback and compatibility jobs
passed at the exact reviewed predecessor; native provider observations were
not established.

## Confirmed corrective findings

| ID/severity | Root cause and reproduced behavior | Correction and regression |
| --- | --- | --- |
| F-01 High | Complete key + encrypted credentials returned from preflight before checking configuration. Absent, empty or pristine config could be regenerated, while changed config failed late after storage. A template merely containing the placeholder could be overwritten. | setup.py checks private regular configuration and exact pristine template, validates matching desired config before storage even with both credentials. test_setup_resume covers missing/empty/template/changed config, unsafe mode and modified placeholder. Preserve original bytes; refuse before provision. |
| F-02 High | Existing appliance lock covered layout but not preceding credential generation/preflight/storage. Holding the real fixture lock did not prevent setup from proceeding. | setup.py holds the existing mutation lock over setup work, with same-thread nested reuse for layout; setup_frontend.py rechecks generated custody inside it. test_setup_resume exercises lock contention, test_setup_storage validates nested use and fixture isolation. No new lock authority. |
| F-03 High | The unmounted canonical directory was checked before acknowledgement; later appearance of root data could be concealed by formatting/mounting. Reproduced on blank and existing-volume paths. | storage.py rechecks absence/empty real directory at the consequential boundary and refuses unexpected state. test_storage_transport covers both paths, no mutation commands and preserved root content. |
| F-04 Medium | Non-string storage state/transport from malformed status could raise a membership TypeError; a mounted state with no transport could appear PASS. | diagnostics.py validates shared state and transport before PASS, troubleshooting.py rejects malformed classification inputs; test_diagnostics covers several malformed shapes, missing transport, truthful UNKNOWN, normal healthy and failed cases. |

Corrected in the PSM-04F candidate commit containing this record. The
regressions were run against test-only fixtures, not operational data.
No tests were disabled to make the correction pass.

## Preliminary quality findings

- QR-01: release notes distinguish historical 1,097/10 qualification from
  1,205/12 exact prior modernization tests; document storage, hybrid custody,
  TLS capability vs negotiated behavior and continuing HOLD.
- QR-02: initial interruption precedes successful install. R1 uses headless P,
  R2/R3 uses interactive I, with a guarded test-only interruption instrument;
  R4 preserves and restores stopped original credentials. No reset loop.
- QR-03: independent off-host verifier checks reviewed executable SHA-256,
  explicit single hybrid identity, isolated environment, volatile scratch,
  archive/manifest, SOPS and SQLite integrity without recording plaintext.
- QR-04: two original witnesses plus explicitly approved RP/RI replacement
  hosts and dedicated fixture volumes. Cross-attachment restoration preserves
  source data/archive and uses matching independent identity.
- QR-05: batch F covers installed diagnostic surfaces, CLI/report modes,
  interactive UI, redaction, nonmutation, Quick network and updater refusal.
- QR-06: PSM-STATUS and AGENTS point to the current exact-candidate gate;
  earlier work logs and scope are preserved.
- QR-07: shared checksum-bound Cloud Shell coordinator, native read-only
  guard, interruption fixture and independent recovery verifier; private
  evidence and explicit operator case results. Actual OCI attachment OCIDs
  require separate Console readback. The scripts are prepared fixtures,
  not automatic certification of operator-attested results.

## Qualification and next gate

Starting full local regression: 1,205 tests, no skips. Final corrected local
regression: 1,216 tests, no skips (18.975 seconds); Python compilation, all
tracked shell syntax checks, the CI release-neutral/documentation audit and
instrument manifest verification passed. A previous run exposed a fixture
using non-private config permissions; corrected its fixture to the installed
0600 contract, not the production guard. Five synthetic preparation tests
check resource identity/duplicates, previous evidence scope, checksum
tampering, UNKNOWN propagation, and instrument manifest completeness. Both reviewed remote
runs had 12/12 successful jobs: [implementation run 52204736528 attempt 2](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52204736528)
and [closure run 52207016484](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52207016484).
The closure quality job recorded 1,205 tests, no skips. These results
establish the reviewed starting point, not qualification of this correction.
The exact remote candidate CI must re-run all required jobs, including native
Ubuntu 26.04 unit and historical transitions, architecture builds, scans,
real Caddy TLS, real Age/SOPS and recovery-kit/provenance. Local host lacks
Docker and ShellCheck; do not substitute prior results for final required
checks.

The [native runbook](PSM-NATIVE-ARM64-ACCEPTANCE.md) and
[OneShot instructions](native/README.md) provide prepared A–G instruments;
`native/INSTRUMENTS.sha256` records each instrument hash. The exact final
remote commit/tree and independent source artifact checksum must be obtained
from the qualified checkpoint before authorizing native use. No native
launchers have been executed, no OCI host has been contacted. Native storage
faults/lifecycle, client behavior, provider origin negotiation (UNKNOWN when
unobservable), SSH negotiation, natural scheduled backups, cross-attachment
recovery and diagnostic safety remain required, not waived. Real AMD64 host
acceptance is not established. PSM-05 and publication remain HOLD.
