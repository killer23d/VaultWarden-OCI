# Diagnostics documentation verification

Reviewed 2026-12-27 against the diagnostics feature branch at commit
`22a96110628568c2105c5c1e6f6ab49992e21b5a`, tree
`e622cb4e9fff947d93c685f5759008b7a4a6ccf0` ([PR #458](https://github.com/killer23d/VaultWarden-OCI/pull/458)).
This is a focused documentation audit; the previous stable documentation
[verification](VERIFICATION.md) remains historical. No independent
review, release integration, publication or deployment is implied.

## Findings and corrections

The earlier clarification was consistent with the task-oriented runbook
structure but still left actionable differences between the manuals and the
implementation. Corrected the following against the frozen source:

| Document | Correction | Authoritative source |
| --- | --- | --- |
| [README](../../README.md) and [operations](../../docs/runbooks/03-OPERATIONS.md#operator-diagnostics) | Use the actual main-menu label and shortcut, Quick selection, Enter and back navigation. Clarify that the standalone menu makes one selection and returns to the shell. | `dashboard.draw_main_menu`, `dashboard.main`, `dashboard.diagnostics_menu`, `dashboard._menu`, `dashboard._command_screen`, `diagnostics.interactive` |
| Operations and [troubleshooting](../../docs/runbooks/07-TROUBLESHOOTING.md) | Start with Quick; distinguish a focused check from overall health. Show both supported focused Complete examples; retain the shared local safety observation and evidence limits. Do not imply a provider check proves recovery or public ingress. | `diagnostics.collect`, `diagnostics._quick_results`, `diagnostics._dns_probe`, `diagnostics._https_probe`, `diagnostics._offsite_probe`, `operations.status_payload`, `recovery.rclone_destination_diagnostics` |
| Troubleshooting | Retain the symptom-specific stop points and explicit guide boundaries. Identify pre-install/SSH alternatives, explain how to read a saved report and preserve a support archive, and distinguish report creation from health. | `dashboard._troubleshoot`, `diagnostics.print_report`, `diagnostics.export_report`, `diagnostics.command`, `operations.support_bundle` |
| [Commands](../../docs/reference/COMMANDS.md#diagnostics-options-and-results) | Consolidate the launcher, modes, scopes, noninteractive defaults, exit codes, output options and support-bundle behavior in one reference section. Bundle creation is a separate command result, not an Overall diagnostic result. | `cli._parser`, `cli.main`, `diagnostics.command`, `diagnostics.exit_code`, `diagnostics.export_report`, `operations._support_output`, `diagnostics.sh` |
| [File locations](../../docs/reference/FILE-LOCATIONS.md) | Document the protected volatile support-bundle directory. Preserve the installed launcher path. | `operations.SUPPORT_ROOT`, `operations._support_output`, `runtime.RUN`, `install.CURRENT_LINK`, `install.RELEASE_FILES` |

The task-oriented runbooks remain the primary administrator journey.
Command grammar and technical details stay in the reference; the README
provides navigation. No legacy entry points or existing supported commands
were removed. No provider configuration instructions were changed.

## Local validation

- Inspected the public parser, CLI dispatch, dashboard and standalone menu,
  collectors, report renderer/export, support-bundle owner, installation
  inventory, related tests and the project boundary/decision documents.
- Parsed 22 documented diagnostic and support-bundle invocations (including
  the installed launcher) against the authoritative parser. Exercised menu
  labels, one-shot selection, cancellation, the support-bundle route and
  path constants with local mocks; no real probes or service actions.
- Focused documentation, diagnostics, release-surface and release-artifact
  suites: 60 tests passed, including command examples and local link/anchor
  checks. Full local discovery: 1,144 tests passed on Python 3.12.16 before
  the final minor prose refinement; the 60 focused tests passed again after
  that refinement. Bash syntax for the unchanged launcher passed.
- No production implementation, test, release pin, service definition or
  established acceptance evidence was changed. The original diagnostic
  qualification remains scoped; this audit does not substitute for exact
  integration CI or native ARM64 appliance acceptance.

No native appliance, provider, public ingress, offsite retrieval, recovery or
deployment operation was executed for this audit. Complete the remaining
integration and native acceptance gates at the appropriate release boundary.
