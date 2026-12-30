# PSM-04L documentation verification

Engineering-only review; publication HOLD.

Compared the operations and installation runbooks, file-location and
security reference, release notes, decisions, AGENTS and status records
with the exact R5E source tree (see [PSM-04L review](../modernization/PSM-04L-REVIEW.md)).
The production owners are `runtime.lifecycle`, `cli.mutation_lock`,
`host_logs.prepare` / `healthy`, the installer, edge acquisition/rotation,
and the installed lifecycle service. The service runs `vwctl start` /
`vwctl stop`, declares the dedicated mount and Docker prerequisites, owns
the private runtime directory and can be enabled separately from schedules.
The CLI implements status and doctor. Explicit lifecycle service restart
after Docker maintenance is an administrator recovery route, not an
unconditional or automatic restart guarantee. Its live behavior still
requires corrected native qualification; do not add restart propagation
without exercising intentional shutdown and fault ordering.

The paths and scope statements were reconciled with the production delta.
The documented host web logs are ordinary telemetry, not vault state or
recovery inputs. No migration, fallback or change in private key custody is
documented. Native capacity, rotations, acquisition and recovery evidence
remain necessary; configuration checks are not proof of live parsing.
The new qualification record describes operator-reported evidence and does
not turn source regression into installed acceptance, nor confer approval
on the documentation descendant. The original receipts and two-VM ceiling
remain intact. The exact final candidate needs normal hosted CI and the
existing independently authorized native workflow.
