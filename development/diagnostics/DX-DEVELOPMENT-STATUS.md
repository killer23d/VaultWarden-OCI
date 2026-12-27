# DX — Operator Diagnostics Development Status

## DX-01 — Frozen baseline, inventory and version-coupling audit

- Status: **PASS**
- Immutable development baseline: `330553e52b81d3895ad87e0397902750f80a345f`
- Baseline subject: `v0.1.0: full-stack dependency refresh and resilient security CI (#457)`
- Branch: `feature/operator-diagnostics`
- Pull request: draft #458
- Release target: release after v0.1.0
- Current implementation head: `ebe4ac5`

### Protected reference inventory

References were read before DX development. GitHub reported none of the
selected references as protected through the available branch API.

| Reference | Observed remote SHA |
| --- | --- |
| `v3` | `330553e52b81d3895ad87e0397902750f80a345f` |
| historical protected reference | `03c3437b2191b052534718d94e2ce96f129c62aa` |
| `main` | `16dc4c82a57234f8de8b54aa709a8ef32831f4e6` |
| `release/0.1.0-preparation` | `ea342cdef0cbf035c7c798c9069049fa52fe96d9` |

DX did not modify any of these references. The feature branch was created
directly from the remote `v3` commit. It was not based on, rebased onto,
cherry-picked from, or merged into an active release branch.

### Existing diagnostic capability inventory

The frozen baseline already owns the following reusable read models:

| Existing owner | Diagnostic evidence to reuse |
| --- | --- |
| `vaultwarden_oci.cli.doctor_checks` / `doctor_payload` | Supported host policy, architecture, config, release manifest, runtime, secrets, edge, CrowdSec, recovery and notification checks |
| `vaultwarden_oci.operations.status_payload` | Runtime, Doctor, storage, recovery, timer, automation, notification, update, reboot and operational aggregation |
| `vaultwarden_oci.operations.readiness_payload` | Required local foundations and explicit external-evidence limits |
| `vaultwarden_oci.troubleshooting` | Safe issue classification, impact, prerequisites and links to existing guides without exposing raw diagnostic messages |
| `vaultwarden_oci.runtime` | Docker/Compose capability checks, container state/health and runtime path ownership |
| `vaultwarden_oci.storage` | Dedicated-volume identity, mount, filesystem and mutation guard verification |
| `vaultwarden_oci.operations` timer/job evidence | Authoritative systemd timer inventory, execution result, freshness and release relevance |
| `vaultwarden_oci.recovery` | Local receipt, restore transaction, rclone local configuration and bounded rclone destination observations |
| `vaultwarden_oci.dns_publication` | Bounded, read-only Cloudflare DNS state observation |
| `vaultwarden_oci.notification` | Provider catalog, configuration, secret presence and historical delivery evidence |
| `vaultwarden_oci.update_status` / `update_guard` | Installed release, update evidence, interrupted update state and guards |
| `vaultwarden_oci.operations.support_bundle` | Existing secure, bounded, sanitized support archive |
| `vaultwarden_oci.dashboard` | Existing diagnostics menu, terminal styling, selected-release guard and guided workflow navigation |

### Authoritative requirement sources

DX must consume these existing sources rather than copy their requirements:

- `docs/PROJECT-BOUNDARY.md` for the supported production contract;
- `vaultwarden_oci.cli.SUPPORTED_UBUNTU_RELEASES` and
  `normalize_architecture` for platform qualification;
- the immutable installed release's `versions.toml`, loaded through
  `cli.load_versions`, for release identity and component pins;
- runtime `config.toml`, validated through the runtime/configuration owners;
- `runtime`, `edge`, `notification`, `recovery` and `storage` check functions;
- `operations.TIMER_UNITS` and existing systemd observations;
- operational recovery freshness and policy evidence from `operations`;
- installed release selection and immutable inventory through `install`;
- existing troubleshooting classifications and guided workflows.

### Version-coupling and brittle-interface audit

No independent diagnostics engine exists on the frozen baseline. Existing
couplings are already centralized enough to support a small DX orchestrator:

- Version expectations come from `versions.toml`, not hardcoded diagnostic
  component versions.
- Supported OS versions are centralized in `SUPPORTED_UBUNTU_RELEASES`.
- Architecture normalization is centralized in `normalize_architecture`.
- Container names and status contracts remain owned by `runtime`.
- Timer names, freshness policy and operational classifications remain owned
  by `operations`.
- rclone and provider behavior remain owned by their production modules.

Potentially brittle interface boundaries identified for later DX implementation:

- Structured status is useful but consumers must validate required fields,
  tolerate additional fields, and treat missing or unknown values as
  `UNKNOWN` rather than inference.
- Doctor's `SKIP` classification is valid evidence; diagnostic presentation
  must not collapse it into PASS.
- `status_payload()` is the proposed Quick evidence owner, but its transitive
  behavior must remain local-only and receive a regression test that forbids
  external probes.
- DNS, public HTTPS and remote-rclone availability are separate Complete-mode
  capabilities. They must have bounded timeouts and exception isolation.
- Raw Doctor messages can contain operational detail. Reports must reuse the
  existing sanitization boundary and the safe troubleshooting explanations.
- Unknown Doctor check identifiers must retain the existing unclassified
  warning/failure fallback rather than gaining route inference from prefixes.
- Existing status output may use `WARN`, while the diagnostic UX requirement
  recognizes a five-state model including `UNKNOWN`. The canonical
  diagnostic model must translate unavailable or malformed aggregate evidence
  without changing status/Doctor contracts.

### Proposed minimal implementation architecture

1. Add one canonical `vaultwarden_oci.diagnostics` module.
2. Represent each observable as a small structured result:
   `PASS`, `WARN`, `FAIL`, `SKIP` or `UNKNOWN`, with subsystem, safe
   observation, impact, next step and optional existing guide.
3. Build Quick results from existing local structured `status`/Doctor evidence
   and existing troubleshooting classifications. Quick must never call
   `dns_publication.status`, public-host HTTPS, or remote rclone functions.
4. Build Complete results from Quick plus explicit bounded, read-only
   appliance-origin probes through supported production interfaces.
5. Filter one authoritative result set for Website, Application, Storage,
   Backup, Email, Schedule and Update subsystem views without duplicate
   observation engines.
6. Expose interactive menu and deterministic noninteractive behavior from the
   same module. `vwctl diagnose` and the dashboard delegate to it.
7. Export a plain-text report through the same secure output-file checks and
   redaction mechanism used by the existing support-bundle implementation.
8. Keep `diagnostics.sh` as a thin launcher for the installed `vwctl diagnose`
   command and include it in the immutable release inventory only.
9. Reuse support-bundle creation rather than collecting a second evidence
   payload.

No plugin system, compatibility database, independent updater, new service,
new timer, persistent diagnostic state, third-party dependency, or corrective
workflow is proposed.

### Expected change inventory

- `vaultwarden_oci/diagnostics.py` — canonical diagnostics and reporting.
- `vaultwarden_oci/cli.py` and the authoritative entrypoint — CLI grammar and
  dispatch.
- `vaultwarden_oci/dashboard.py` — dashboard delegation and menu.
- `diagnostics.sh` — thin shell launcher.
- `vaultwarden_oci/install.py` — immutable release packaging.
- `tests/test_diagnostics.py` and narrow existing test updates — policy,
  malformed-evidence, read-only, entrypoint and compatibility regressions.
- `docs/` and generated command-reference sources — operator usage and
  maintenance guidance.
- `AGENTS.md` — permanent capability-driven maintenance policy.
- This status document — checkpoint evidence and next-release handover.

### Regression strategy

Targeted development coverage will include healthy, incomplete, stopped,
unhealthy, missing-storage, interrupted transaction, stale backup,
local-only, optional notification, DNS/HTTPS failure, timeout, malformed
evidence, disabled automation, guide inhibition, redaction, report-write
failure, all entrypoints, no Quick external probes, and no unauthorized
mutation.

Future-version coverage will simulate changed `versions.toml` expectations,
supported and unqualified OS metadata, added/removal of optional policy
fields, additional structured fields, missing required fields, unknown
enumerations and observation exceptions. These tests verify architectural
resilience and do not qualify untested upstream versions.

The v3 checkout has Python `unittest` suites but no
`tests/run-tests.sh` inventory referenced by the current repository
instructions. DX-05 must use the strongest available frozen-baseline test
entrypoint and report the exact command actually executed.

### Known gaps and limitations

- Billing/credit usage is unavailable from the current session. Recorded
  allocations are planning targets only, not verified consumption.
- Native ARM64 appliance acceptance is not part of this development.
- Integration reconciliation against the completed v0.1.0 baseline is
  deliberately pending for a later authorized activity.
- External provider connectivity establishes appliance-origin observations
  only; it does not prove independent public ingress or off-host custody.
- Existing tests and production owners must be rechecked as implementation
  begins because this checkpoint records inventory, not acceptance.

### Remaining work

- DX-02: implement the canonical diagnostic model and Quick/Complete checks.
- DX-03: wire all entrypoints, report export, support bundle and packaging.
- DX-04: update operator/maintainer docs and permanent AGENTS policy.
- DX-05: obtain independent review, run the authoritative regression gate,
  record exact evidence and leave the PR unmerged.

Recommended next action: implement DX-02 after creating and verifying the
draft PR. Recommended next model: current primary MAI Code 2.

### DX disposition at DX-01

- `DX_DEVELOPMENT=PARTIAL`
- `DX_BASELINE_SHA=330553e52b81d3895ad87e0397902750f80a345f`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_INDEPENDENT_REVIEW=NOT_STARTED`
- `DX_REGRESSION_GATE=NOT_RUN`
- `DX_FUTURE_VERSION_REGRESSION=NOT_IMPLEMENTED`
- `DX_VERSION_COUPLING_AUDIT=PASS`
- `DX_PINNED_VERSION_INTEGRITY=PASS`
- `DX_READ_ONLY_GATE=DESIGN_ONLY`
- `DX_SANITIZATION_GATE=DESIGN_ONLY`
- `DX_AGENTS_POLICY=NOT_IMPLEMENTED`
- `DX_NATIVE_ARM64_ACCEPTANCE=NOT_STARTED`
- `DX_RELEASE_INTEGRATION=PENDING`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_BUDGET_STATUS=UNVERIFIABLE; DX-01 PLANNING ALLOCATION $1`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=ebe4ac5`

## DX-02 — Capability-driven diagnostic implementation

- Status: **PASS**
- Implementation checkpoint: `4a08923546b890aff0821b3743070fdaf1885981`
- Current implementation head at checkpoint evidence: pending evidence commit
- Protected references remained unchanged: `v3` `330553e52b81d3895ad87e0397902750f80a345f`,
  historical protected reference `03c3437b2191b052534718d94e2ce96f129c62aa`, `main`
  `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, and
  `release/0.1.0-preparation`
  `ea342cdef0cbf035c7c798c9069049fa52fe96d9`.

Completed:

- Added `vaultwarden_oci/diagnostics.py` as the canonical read-only
  diagnostic implementation.
- Added Quick, Complete and individual subsystem collection.
- Added `PASS`, `WARN`, `FAIL`, `SKIP` and `UNKNOWN` result semantics.
- Reused `operations.status_payload`, existing Doctor evidence,
  `troubleshooting`, runtime, release, recovery, DNS and rclone owners.
- Kept Quick local-only; Complete separately adds bounded DNS, configured
  HTTPS and offsite destination observations.
- Added installed release image-identity comparison derived from the installed
  immutable `versions.toml` rather than copied component versions.
- Added safe per-observation failure isolation, malformed-evidence handling,
  deterministic noninteractive behavior and plain-language actions.
- Added `vwctl diagnose --mode {quick,complete}`, `--subsystem`, and `--json`.
- Preserved existing guide references and correction boundaries.

Files changed:

- `vaultwarden_oci/diagnostics.py`
- `vaultwarden_oci/cli.py`
- `tests/test_diagnostics.py`

Tests executed:

- `python3 -m py_compile vaultwarden_oci/diagnostics.py vaultwarden_oci/cli.py tests/test_diagnostics.py` — PASS
- `python3 -m unittest -v tests.test_diagnostics` — PASS, 16 tests
- `./vwctl diagnose --mode quick --json` — executed locally as a smoke test;
  returned a valid JSON report and exit 1 for the expected incomplete
  development host (38 results, 18 FAIL, 7 WARN, 6 UNKNOWN, 5 PASS, 2 SKIP)
- Related baseline command
  `python3 -m unittest -q tests.test_vwctl tests.test_operations tests.test_troubleshooting tests.test_dashboard_console`
  — DX tests in those modules did not expose a new regression, but the command
  was not fully green because the environment lacks `yaml` and
  `test_troubleshooting` requires the tests directory on `PYTHONPATH`.

Known limitations:

- Entry-point parity, dashboard integration, shell launcher, packaging,
  report export and support-bundle integration remain DX-03.
- The implemented external observations prove only appliance-origin
  reachability.
- The development environment is not a qualified native appliance.
- Billing usage is unavailable; no verified DX credit claim is made.

Remaining work: proceed to DX-03 after checkpoint evidence is pushed.

Recommended next action: integrate dashboard, report export, `diagnostics.sh`
and packaging. Recommended next model: current primary MAI Code 2.

Current disposition after DX-02:

- `DX_DEVELOPMENT=PARTIAL`
- `DX_BASELINE_SHA=330553e52b81d3895ad87e0397902750f80a345f`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_INDEPENDENT_REVIEW=NOT_STARTED`
- `DX_REGRESSION_GATE=PARTIAL; DX-FOCUSED TESTS PASS`
- `DX_FUTURE_VERSION_REGRESSION=PARTIAL; IMPLEMENTED IN FOCUSED TESTS`
- `DX_VERSION_COUPLING_AUDIT=PASS`
- `DX_PINNED_VERSION_INTEGRITY=PASS`
- `DX_READ_ONLY_GATE=PASS; IMPLEMENTATION AND TESTS`
- `DX_SANITIZATION_GATE=PARTIAL; REPORT EXPORT PENDING DX-03`
- `DX_AGENTS_POLICY=NOT_IMPLEMENTED`
- `DX_NATIVE_ARM64_ACCEPTANCE=NOT_STARTED`
- `DX_RELEASE_INTEGRATION=PENDING`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_BUDGET_STATUS=UNVERIFIABLE; DX-02 PLANNING CUMULATIVE TARGET $5`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=4a08923546b890aff0821b3743070fdaf1885981`

## DX-03 — Entry points, reports and compatibility regression

- Status: **PASS**
- Implementation checkpoint: `82142db8bd72b5d87858b5871b8b2b1ea7492c70`
- Protected references remained unchanged from the DX-01 inventory.

Completed:

- Replaced the dashboard's independent diagnostic choices with delegation to
  the canonical `vwctl diagnose` implementation.
- Added the thin `diagnostics.sh` launcher, included in immutable releases.
- Added an optional protected plain-text `--output` report with no overwrite,
  restrictive mode and the existing diagnostic redaction mechanism.
- Reused `operations.support_bundle` for `vwctl diagnose --support-bundle`.
- Added explicit entrypoint, packaging, report failure, redaction, support
  bundle reuse, malformed result, local-only and future-version tests.
- Preserved noninteractive behavior: interactive menu only when no explicit
  scope or output was supplied; exit 0 is PASS/WARN, 1 is FAIL and 2 is
  UNKNOWN/invalid request.

Files changed:

- `diagnostics.sh`
- `vaultwarden_oci/cli.py`
- `vaultwarden_oci/dashboard.py`
- `vaultwarden_oci/diagnostics.py`
- `vaultwarden_oci/install.py`
- `tests/test_diagnostics.py`
- `tests/test_install.py`

Tests executed:

- `bash -n diagnostics.sh` — PASS
- `python3 -m py_compile vaultwarden_oci/diagnostics.py vaultwarden_oci/cli.py vaultwarden_oci/dashboard.py tests/test_diagnostics.py` — PASS
- `python3 -m unittest -v tests.test_diagnostics` — PASS, 23 tests
- `PYTHONPATH=tests:. python3 -m unittest -q tests.test_dashboard_console tests.test_install tests.test_immutable_vwctl_bytecode tests.test_update_interrupt_safety` — PASS, 52 tests
- `shellcheck -S warning diagnostics.sh` — not run because ShellCheck is
  unavailable in the development environment

Known limitations:

- Documentation and permanent AGENTS maintenance policy remain DX-04.
- No native ARM64 or production appliance validation has occurred.
- Future-version tests establish simulated architectural resilience, not
  qualification of actual untested releases.

Remaining work: add operator/maintainer documentation, packaging guidance and
permanent diagnostic maintenance instructions.

Recommended next action: complete DX-04. Recommended next model: current
primary MAI Code 2.

Current disposition after DX-03:

- `DX_DEVELOPMENT=PARTIAL`
- `DX_BASELINE_SHA=330553e52b81d3895ad87e0397902750f80a345f`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_INDEPENDENT_REVIEW=NOT_STARTED`
- `DX_REGRESSION_GATE=PARTIAL; 75 FOCUSED TESTS PASS`
- `DX_FUTURE_VERSION_REGRESSION=PASS; SIMULATED`
- `DX_VERSION_COUPLING_AUDIT=PASS`
- `DX_PINNED_VERSION_INTEGRITY=PASS`
- `DX_READ_ONLY_GATE=PASS`
- `DX_SANITIZATION_GATE=PASS; FOCUSED TESTS`
- `DX_AGENTS_POLICY=NOT_IMPLEMENTED`
- `DX_NATIVE_ARM64_ACCEPTANCE=NOT_STARTED`
- `DX_RELEASE_INTEGRATION=PENDING`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_BUDGET_STATUS=UNVERIFIABLE; DX-03 PLANNING CUMULATIVE TARGET $7`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=82142db8bd72b5d87858b5871b8b2b1ea7492c70`

## DX-04 — Documentation, UX and permanent maintenance policy

- Status: **PASS**
- Implementation checkpoint: `a8bbc2c7e61de2eebe6feee1f347819220c31656`
- Protected references remained unchanged from the DX-01 inventory.

Completed:

- Added a junior-administrator Quick/Complete/subsystem guide with examples,
  classifications, exit behavior, evidence limitations and safe report export.
- Updated the command reference, operations and troubleshooting runbooks,
  README and installed file-location reference.
- Added maintainer guidance requiring authoritative-policy consumption and
  compatibility regression when operational interfaces or release metadata
  evolve.
- Added permanent AGENTS instructions for capability-driven, operationally
  read-only diagnostics without a separate updater or duplicate policy model.
- Documented that simulated future-version regression is not native or
  upstream qualification.
- Kept navigation to mutating workflows separate from diagnostic observation.

Files changed:

- `AGENTS.md`
- `development/DEVELOPMENT.md`
- `README.md`
- `docs/reference/COMMANDS.md`
- `docs/reference/FILE-LOCATIONS.md`
- `docs/runbooks/03-OPERATIONS.md`
- `docs/runbooks/07-TROUBLESHOOTING.md`

Tests executed:

- `PYTHONPATH=tests:. /tmp/dx-venv/bin/python -m unittest -v tests.test_administrator_documentation`
  — PASS, 7 tests
- The temporary venv used only PyYAML for existing documentation tests; it
  is not part of the repository or diagnostic runtime.

Known limitations:

- Full authoritative regression and independent review remain DX-05.
- No native ARM64 or production appliance validation has occurred.
- Integration against the completed v0.1.0 baseline remains pending and out of
  scope for this DX branch.

Recommended next action: perform DX-05 independent review and full available
regression. Recommended next model: Claude Sonnet 5.6 for independent review,
where available; otherwise record that it was not performed.

Current disposition after DX-04:

- `DX_DEVELOPMENT=PARTIAL`
- `DX_BASELINE_SHA=330553e52b81d3895ad87e0397902750f80a345f`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_INDEPENDENT_REVIEW=NOT_STARTED`
- `DX_REGRESSION_GATE=PARTIAL`
- `DX_FUTURE_VERSION_REGRESSION=PASS; SIMULATED`
- `DX_VERSION_COUPLING_AUDIT=PASS`
- `DX_PINNED_VERSION_INTEGRITY=PASS`
- `DX_READ_ONLY_GATE=PASS`
- `DX_SANITIZATION_GATE=PASS; FOCUSED TESTS`
- `DX_AGENTS_POLICY=PASS`
- `DX_NATIVE_ARM64_ACCEPTANCE=NOT_STARTED`
- `DX_RELEASE_INTEGRATION=PENDING`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_BUDGET_STATUS=UNVERIFIABLE; DX-04 PLANNING CUMULATIVE TARGET $8`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=a8bbc2c7e61de2eebe6feee1f347819220c31656`

## DX-05 — Independent review and development acceptance

- Status: **PASS**
- Reviewed implementation head: `1f2dc5d18065f3e8054e3a0965e617da351448a6`
- Independent reviewer: Claude Sonnet 5.6
- Draft pull request: #458, remains unmerged and targets `v3`
- Protected references remained unchanged: `v3`
  `330553e52b81d3895ad87e0397902750f80a345f`, historical protected reference
  `03c3437b2191b052534718d94e2ce96f129c62aa`, `main`
  `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, and
  `release/0.1.0-preparation`
  `ea342cdef0cbf035c7c798c9069049fa52fe96d9`.

Independent review sequence:

- Initial review of `09afbb5e05c2b0578e09261f35554190d307c505` found seven
  actionable issues.
- Corrective commit `0c87e307487599e680ee4eb1762d6deb9c3a0e4f` resolved the
  original findings; re-review found one remaining unknown-guard overstatement.
- Corrective commit `1f2dc5d18065f3e8054e3a0965e617da351448a6` fixed that
  remaining defect.
- Final independent verification of `1f2dc5d18065f3e8054e3a0965e617da351448a6`
  reported no remaining high-confidence findings.

Final tests executed on the reviewed implementation head:

- `GIT_CONFIG_COUNT=0 GIT_CONFIG_GLOBAL=/dev/null PYTHONPATH=tests:. /tmp/dx-venv/bin/python -m compileall -q vaultwarden_oci tests` — PASS
- `bash -n setup.sh dashboard.sh diagnostics.sh vaultwarden_oci/dashboard.sh tests/acceptance_edge_packet.sh` — PASS
- `GIT_CONFIG_COUNT=0 GIT_CONFIG_GLOBAL=/dev/null PYTHONPATH=tests:. /tmp/dx-venv/bin/python -m unittest discover -s tests -p 'test_*.py' -q` — PASS, 1,137 tests
- The temporary venv supplied only PyYAML for the existing repository test
  environment. The git configuration override disabled this session's
  forced commit-signing wrapper for synthetic test repositories; it did not
  change repository code or disable commit signing for branch commits.
- Focused final review command `python3 -m unittest -q tests.test_diagnostics`
  — PASS, 30 tests

Independent review confirmed:

- one canonical diagnostic engine and three consistent entrypoints;
- authoritative installed release metadata and existing policy consumption;
- no independent hardcoded container/component version requirements;
- unknown or incompatible evidence remains UNKNOWN rather than successful;
- Quick is local-only and Complete uses bounded read-only observations;
- storage/update/ordinary-restore guards inhibit corrective navigation;
- reports and bundles reuse existing sanitization and secure output behavior;
- no separate updater, service, timer, database or operational policy model;
- immutable-release packaging includes the thin `diagnostics.sh` launcher;
- documentation and permanent AGENTS maintenance policy are present.

Known limitations and pending next-release work:

- Simulated future-version regression establishes architectural resilience,
  not qualification of actual untested upstream software or operating systems.
- No production deployment, native ARM64 appliance acceptance or live provider
  qualification occurred in DX.
- The separately authorized integration must reconcile this frozen-v3 DX work
  against the completed v0.1.0 baseline and preserve all accepted corrections.
- Billing/actual credit consumption remains unavailable. DX planning targets
  are not independently verified spend.
- No known unresolved DX-introduced defects remain.

Final disposition:

- `DX_DEVELOPMENT=PASS`
- `DX_BASELINE_SHA=330553e52b81d3895ad87e0397902750f80a345f`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_INDEPENDENT_REVIEW=PASS; CLAUDE SONNET 5.6`
- `DX_REGRESSION_GATE=PASS; 1137 TESTS`
- `DX_FUTURE_VERSION_REGRESSION=PASS; SIMULATED`
- `DX_VERSION_COUPLING_AUDIT=PASS`
- `DX_PINNED_VERSION_INTEGRITY=PASS`
- `DX_READ_ONLY_GATE=PASS`
- `DX_SANITIZATION_GATE=PASS`
- `DX_AGENTS_POLICY=PASS`
- `DX_NATIVE_ARM64_ACCEPTANCE=NOT_STARTED; PENDING NEXT RELEASE`
- `DX_RELEASE_INTEGRATION=PENDING; DO NOT REBASE/MERGE DURING DX`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_BUDGET_STATUS=UNVERIFIABLE; DX-05 PLANNING CUMULATIVE TARGET $12`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=1f2dc5d18065f3e8054e3a0965e617da351448a6`

## DX-06 — Final corrective development and closure

- Status: **PASS**
- Frozen baseline: `330553e52b81d3895ad87e0397902750f80a345f`
- Previous independent review head: `1f2dc5d18065f3e8054e3a0965e617da351448a6`
- DX-06 starting head: `60496a3c70490adb668f08a546e6e61b6c3297a6`
- Tested production implementation head: `ba8447a72239c861724e5a64a58cb132751b3870`
- CI-audit correction and tested candidate head: `2fa2a37bad6d3e7918fbaeca7b03207ca0c9eda9`

Corrections:

- **F01:** individual subsystem collection now runs only its matching additional
  collectors. Docker image identity inspection is limited to application or
  all-subsystem diagnostics. Complete-mode probes are limited to the selected
  website or backup subsystem. The existing authoritative local status
  snapshot remains shared because it supplies storage, release, recovery,
  update-guard and policy safety evidence; this necessary limitation is
  documented in the operator runbook and report limitations.
- **F02:** one UTC, timezone-aware timestamp is captured for the collection and
  reused in JSON, terminal and exported text reports. Missing, naive or
  malformed evidence renders as `unavailable` without changing report export
  protection, sanitization or the supplied payload.
- **F03:** the real Quick production observation call chain was inspected
  through Doctor, runtime, recovery, notification and operational evidence.
  rclone status paths use local version/config/remote-list observations;
  bounded provider connectivity remains confined to the explicit Complete
  probe. Regression coverage now executes the production `status_payload()`
  orchestration while trapping URL, socket, DNS and all unapproved subprocess
  access, including remote rclone and non-local Docker operations.

Affected files:

- `vaultwarden_oci/diagnostics.py`
- `tests/test_diagnostics.py`
- `docs/runbooks/03-OPERATIONS.md`
- `development/diagnostics/DX-DEVELOPMENT-STATUS.md`

Validation:

- `python3 -m py_compile vaultwarden_oci/diagnostics.py tests/test_diagnostics.py`
  — PASS.
- `python3 -m unittest -v tests.test_diagnostics` — PASS, 37 tests, 0 failures,
  0 errors. Seven focused regressions were added to the prior 30-test file.
- `GIT_CONFIG_COUNT=0 GIT_CONFIG_GLOBAL=/dev/null PYTHONPATH=tests:. python3 -m compileall -q vaultwarden_oci tests`
  — PASS.
- `GIT_CONFIG_COUNT=0 GIT_CONFIG_GLOBAL=/dev/null PYTHONPATH=tests:. python3 -m unittest discover -s tests -p 'test_*.py' -q`
  — PASS, 1,144 tests, 0 failures, 0 errors; the seven DX-06 regressions explain
  the increase from the accepted 1,137-test baseline.
- `bash -n diagnostics.sh` — PASS.
- `shellcheck -S warning diagnostics.sh` — PASS with ShellCheck 0.9.0; it is
  validation-only and is not an appliance dependency.
- `git diff --check` — PASS.
- Focused DX-06 review found one test-boundary weakness: the network trap
  accepted unrecognized child processes. It was corrected to fail closed on
  every unapproved subprocess before final review disposition. No remaining
  high-confidence DX-06 finding was identified.
- The initial CI audit at implementation head `ba8447a` correctly failed on six
  release-neutral string fixtures/history labels. All 10 non-quality jobs
  passed. Test-only fixture labels and the DX record labels were corrected at
  `2fa2a37` without changing production implementation.
- Push run `52019030058` at `2fa2a37` — SUCCESS; all 11 jobs completed
  successfully.
- Pull-request run `52019033461` at `2fa2a37` — SUCCESS; all 11 jobs completed
  successfully, including quality/unit, documentation, shell, platform,
  ARM64-compatibility, Caddy, recovery, edge and security integration jobs.

Closure limitations and references:

- Protected references were reverified unchanged at `v3`
  `330553e52b81d3895ad87e0397902750f80a345f`, historical protected reference
  `03c3437b2191b052534718d94e2ce96f129c62aa`, `main`
  `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, and
  `release/0.1.0-preparation`
  `ea342cdef0cbf035c7c798c9069049fa52fe96d9`.
- No known DX-06-introduced defect remains.
- Billing/actual remaining credit is not exposed by the development
  environment and remains unverified.
- CI ARM64 compatibility is not native-appliance release acceptance. Native
  ARM64 acceptance remains pending next-release qualification.
- Draft pull request #458 remains unmerged; next-release integration remains a
  separate authorized activity.

Final disposition:

- `DX_06_F01_SUBSYSTEM_SCOPE=PASS`
- `DX_06_F02_REPORT_TIMESTAMP=PASS`
- `DX_06_F03_QUICK_NETWORK_ISOLATION=PASS`
- `DX_TARGETED_REGRESSION=PASS; 37 TESTS`
- `DX_FULL_REGRESSION=PASS; 1144 TESTS`
- `DX_SHELLCHECK=PASS`
- `DX_GITHUB_CI=PASS; RUNS 52019030058,52019033461`
- `DX_PREVIOUS_INDEPENDENT_REVIEW=PASS_RECORDED`
- `DX_06_FOCUSED_REVIEW=PASS`
- `DX_KNOWN_OPEN_DEFECTS=NONE_KNOWN`
- `DX_PROTECTED_REF_MUTATION=PASS`
- `DX_BUDGET_STATUS=UNVERIFIABLE`
- `DX_NATIVE_ARM64_ACCEPTANCE=PENDING_NEXT_RELEASE`
- `DX_RELEASE_INTEGRATION=PENDING_NEXT_RELEASE`
- `DX_PR_NUMBER=458`
- `DX_FINAL_HEAD=2fa2a37bad6d3e7918fbaeca7b03207ca0c9eda9`
- `DX_DEVELOPMENT=PASS`
