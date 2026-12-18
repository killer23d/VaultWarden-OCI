"""Explicit opt-in one-shot CrowdSec re-arm at boot, never a Worker restart policy.

systemd only invokes this through the separately enabled
vaultwarden-oci-crowdsec-boot.service. Its parent unit stays disabled.
The local-only policy and Cloudflare Route Fail Open must be proven for
the *new* invocation; no background retries and no fake confirmation.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from . import restore_transaction
from . import cli, cloudflare_route_mode, crowdsec_worker_policy, edge, storage, update_guard

BOOT_SERVICE = "vaultwarden-oci-crowdsec-boot.service"


@dataclass(frozen=True)
class BootResult:
    invocation_id: str
    started: bool
    cloudflare_route_updated: bool


@dataclass(frozen=True)
class BootConfiguration:
    enabled: bool
    changed: bool
    unit_file_state: str
    invocation_id: str | None


def worker_properties(runner=edge.run_command) -> dict[str, str]:
    """Read containment and lifecycle state without starting or probing a Route."""
    state = runner([
        "systemctl", "show", edge.BOUNCER_SERVICE, "--no-pager",
        "--property=LoadState,ActiveState,MainPID,Restart,UnitFileState,Result",
    ])
    if not state.ok:
        raise edge.EdgeError("CrowdSec Worker systemd state could not be read")
    return dict(line.split("=", 1) for line in state.stdout.splitlines() if "=" in line)


def _boot_properties(runner) -> dict[str, str]:
    result = runner([
        "systemctl", "show", BOOT_SERVICE, "--no-pager",
        "--property=LoadState,ActiveState,Result,UnitFileState",
    ])
    if not result.ok:
        raise edge.EdgeError("Optional Worker boot reconciliation state could not be read")
    values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    if values.get("LoadState") != "loaded":
        raise edge.EdgeError("Optional Worker boot reconciliation unit is missing or unloaded")
    return values


def _enable_prerequisites(paths, runner, expected_invocation) -> str:
    storage.verify()
    if restore_transaction.pending() or update_guard.load() is not None:
        raise edge.EdgeError("Complete recorded update recovery before enabling Worker boot reconciliation")
    for unit in (edge.CROWDSEC_SERVICE, edge.FIREWALL_BOUNCER_SERVICE):
        if not edge._active(unit, runner):
            raise edge.EdgeError("CrowdSec engine and host INPUT-only firewall bouncer must be active")
    worker = worker_properties(runner)
    if (worker.get("LoadState") != "loaded" or worker.get("ActiveState") != "active"
            or worker.get("MainPID") in {None, "", "0"}
            or worker.get("UnitFileState") != "disabled" or worker.get("Restart") != "no"):
        raise edge.EdgeError("Worker must be active, boot-disabled and Restart=no before opting into boot reconciliation")
    invocation = edge._service_invocation_id(runner)
    if (invocation is None or not crowdsec_worker_policy.runtime_policy_healthy(paths, runner)
            or not edge._fail_open_confirmed(paths.fail_open_confirmation, invocation)):
        raise edge.EdgeError("Current Worker invocation requires local-only policy and recorded Fail Open verification")
    if expected_invocation is not None and invocation != expected_invocation:
        raise edge.EdgeError("Worker invocation changed since review; boot opt-in refused")
    boot = _boot_properties(runner)
    if (boot.get("ActiveState") not in {"inactive", "active"}
            or boot.get("Result") not in {"", "success"}
            or boot.get("UnitFileState") not in {"disabled", "enabled", "enabled-runtime"}):
        raise edge.EdgeError("Optional boot unit is failed, busy, masked or unsupported; diagnose before enabling")
    return invocation


def configure(
    *, enabled: bool, expected_invocation: str | None = None,
    paths: edge.EdgePaths = edge.EdgePaths(), runner=edge.run_command,
) -> BootConfiguration:
    """Explicitly change future boot opt-in; never start/stop/reset a service.

    A current independent GET proves the experimental field is available now,
    not a promise that the provider will support it on a future boot. Disabling
    remains possible without a healthy Worker, storage, or provider connection.
    """
    if os.geteuid() != 0:
        raise edge.EdgeError("Worker boot configuration requires root")
    with cli.mutation_lock():
        boot = _boot_properties(runner)
        state = boot.get("UnitFileState", "unknown")
        if not enabled:
            if state in {"disabled", "masked", "masked-runtime"}:
                return BootConfiguration(False, False, state, None)
            if state not in {"enabled", "enabled-runtime"}:
                raise edge.EdgeError("Optional boot enablement is unknown; inspect systemd before changing it")
            command = ["systemctl", "disable"]
            if state == "enabled-runtime":
                command.append("--runtime")
            if not runner([*command, BOOT_SERVICE]).ok:
                raise edge.EdgeError("Disabling future Worker boot reconciliation failed; inspect current state")
            actual = _boot_properties(runner).get("UnitFileState", "unknown")
            if actual != "disabled":
                raise edge.EdgeError("Future Worker boot reconciliation is not verified disabled")
            return BootConfiguration(False, True, actual, None)

        invocation = _enable_prerequisites(paths, runner, expected_invocation)
        route_id = cloudflare_route_mode.read_owned_route_id(require_fail_open=True)
        cloudflare_route_mode.wait_owned_route_stable(route_id)
        _enable_prerequisites(paths, runner, invocation)
        if state == "enabled":
            return BootConfiguration(True, False, state, invocation)
        if not runner(["systemctl", "enable", BOOT_SERVICE]).ok:
            raise edge.EdgeError("Enabling future Worker boot reconciliation failed; inspect current state")
        actual = _boot_properties(runner).get("UnitFileState", "unknown")
        if actual != "enabled":
            raise edge.EdgeError("Persistent Worker boot reconciliation enablement was not verified")
        return BootConfiguration(True, True, actual, invocation)


def reconcile(*, paths: edge.EdgePaths = edge.EdgePaths(), runner=edge.run_command) -> BootResult:
    if os.geteuid() != 0:
        raise edge.EdgeError("CrowdSec boot reconciliation requires root")
    # Do not bring the bouncer up without the approved durable volume.
    # This is intentionally done before any Cloudflare/API mutation.
    storage.verify()
    if not edge._disabled(edge.BOUNCER_SERVICE, runner):
        raise edge.EdgeError("CrowdSec Worker must remain boot-disabled; only the opt-in reconciliation unit may start it")
    for unit in (edge.CROWDSEC_SERVICE, edge.FIREWALL_BOUNCER_SERVICE):
        if not edge._active(unit, runner):
            raise edge.EdgeError("CrowdSec engine and host INPUT-only firewall bouncer must be active before Worker boot re-arm")

    values = worker_properties(runner)
    if (values.get("LoadState") != "loaded"
            or values.get("Restart") != "no"
            or values.get("UnitFileState") != "disabled"):
        raise edge.EdgeError("CrowdSec Worker boot containment differs from the accepted policy")

    active_state = values.get("ActiveState")
    if active_state == "active":
        if (values.get("MainPID") in ("0", "", None)
                or not crowdsec_worker_policy.runtime_policy_healthy(paths, runner)):
            raise edge.EdgeError("Already-running Worker lacks trustworthy current-invocation policy")
        started = False
    elif active_state == "inactive":
        if values.get("MainPID") != "0":
            raise edge.EdgeError("Inactive Worker unexpectedly has a main process")
        # The approved one-shot token and source-policy attestation owners
        # remain inside the existing CLI implementation.
        edge.start_remediation(paths=paths, runner=runner)
        started = True
    else:
        # "failed" must not be silently reset or restarted by a boot unit.
        # An unexpected crash is a real failure, unlike a verified manual stop.
        raise edge.EdgeError("Worker is neither cleanly inactive nor validly active; manual diagnosis required")

    proof = cloudflare_route_mode.ensure_fail_open(paths=paths, runner=runner)
    cloudflare_route_mode.wait_owned_route_stable(proof.route_id)
    if (proof.invocation_id != edge._service_invocation_id(runner)
            or not crowdsec_worker_policy.runtime_policy_healthy(paths, runner)):
        raise edge.EdgeError("Cloudflare Worker invocation changed during boot reconciliation")
    return BootResult(
        invocation_id=proof.invocation_id,
        started=started,
        cloudflare_route_updated=proof.changed,
    )
