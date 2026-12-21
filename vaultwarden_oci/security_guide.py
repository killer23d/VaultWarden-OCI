"""Human security review and consent; existing owners perform every mutation."""
from __future__ import annotations

import hashlib
from typing import Callable, Sequence

from . import restore_transaction
from . import (
    cli, cloudflare_route_mode, crowdsec_boot, crowdsec_worker_policy, edge,
    install, operations, storage, update_guard,
)

_FOUNDATIONS = ("config.toml", "secrets.custody", "secrets.decrypt")
_CROWDSEC = ("crowdsec.engine", "crowdsec.hub", "crowdsec.firewall")


class Blocked(RuntimeError):
    pass


class Cancelled(RuntimeError):
    pass


class Failed(RuntimeError):
    pass


def _consent(prompt: str, word: str) -> None:
    if input(f"{prompt} Type {word} to continue (anything else cancels): ").strip() != word:
        raise Cancelled("Requested operation was not authorized.")


def _fingerprint() -> tuple[str, str]:
    return tuple(hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in (install.CONFIG_PATH, install.SECRETS_PATH))


def _observe() -> dict:
    payload = operations.status_payload()
    worker = crowdsec_boot.worker_properties()
    storage_ok = payload["storage"]["state"] in {"ok", "warning"}
    invocation = edge._service_invocation_id(edge.run_command) if storage_ok else None
    paths = edge.EdgePaths()
    return {
        "payload": payload, "worker": worker, "invocation": invocation,
        "policy": (crowdsec_worker_policy.runtime_policy_healthy(paths, edge.run_command)
                   if invocation is not None else False),
        "confirmed": edge._fail_open_confirmed(paths.fail_open_confirmation, invocation) if storage_ok else False,
    }


def _show(observed: dict) -> None:
    payload, worker = observed["payload"], observed["worker"]
    for row in payload["doctor"]["checks"]:
        if row["id"].startswith(("edge.", "crowdsec.")):
            print(f"{row['status']}: {row['id']}: {row['message']}")
    print(f"Worker state: {worker.get('ActiveState', 'unknown')}; boot: {worker.get('UnitFileState', 'unknown')}; Restart={worker.get('Restart', 'unknown')}")
    print(f"Current Worker invocation: {observed['invocation'] or 'not observed'}")
    print("Current local-only source attestation: " + ("verified" if observed["policy"] else "not established"))
    print("Fail Open evidence: " + (
        "recorded for this invocation; this overview has not queried Cloudflare"
        if observed["confirmed"] else "not established for this invocation"
    ))
    boot = payload["operational"]["crowdsec"]["boot_reconciliation"]
    print(f"Optional boot reconciliation: {boot.get('enabled', 'unknown')}; last observed outcome: {boot.get('state', 'unknown')}")
    print(f"Boot outcome evidence: {boot.get('source', 'systemd properties')}; scope: {boot.get('boot_scope', 'unknown')}; freshness: {boot.get('freshness', 'unknown')}")
    print("Local diagnostics do not prove public ingress or current provider state. Historical boot success does not prove the next boot will succeed.")
    print("A disarmed Worker needs a deliberate start and fresh invocation-bound Fail Open verification. A failed or unattested Worker needs diagnosis; this guide will not reset or restart it.")


def _basics(observed: dict, *, crowdsec: bool = True) -> None:
    payload = observed["payload"]
    if payload["storage"]["state"] not in {"ok", "warning"}:
        raise Blocked("Dedicated storage is not verified.")
    if payload["operational"]["update_guard"]["state"] != "absent":
        raise Blocked("Complete recorded update recovery before security changes.")
    checks = {row["id"]: row["status"] for row in payload["doctor"]["checks"]}
    for name in (*_FOUNDATIONS, *(_CROWDSEC if crowdsec else ())):
        if checks.get(name) != "PASS":
            raise Blocked(f"Prerequisite {name} is not PASS; inspect Doctor and the supported configuration/setup owner.")


def _contained(observed: dict) -> None:
    worker = observed["worker"]
    if (worker.get("LoadState") != "loaded" or worker.get("UnitFileState") != "disabled"
            or worker.get("Restart") != "no"):
        raise Blocked("Worker containment must be loaded, boot-disabled and Restart=no; inspect CrowdSec setup.")


def _current(observed: dict, invocation: str | None = None) -> str:
    _basics(observed)
    _contained(observed)
    current = observed["invocation"]
    if (observed["worker"].get("ActiveState") != "active" or not current
            or observed["worker"].get("MainPID") in {None, "", "0"}
            or not observed["policy"]):
        raise Blocked("Current active Worker and local-only invocation attestation are not proven.")
    if invocation is not None and current != invocation:
        raise Blocked("Worker invocation changed since review; inspect the new invocation before continuing.")
    return current


def _persistent_gate() -> None:
    storage.verify()
    if restore_transaction.pending() or update_guard.load() is not None:
        raise Blocked("Recorded update recovery is required.")


def main(*, run: Callable, ensure_selected: Callable) -> int:
    """Show local evidence first; each external or persistent change is opt-in."""
    print("Purpose: review security, re-arm a disarmed Worker, or choose future boot reconciliation.")
    print("Prerequisites: the installed immutable appliance, verified storage and current configuration.")
    print("Impact: a Worker start can create a Cloudflare Route. API assistance can change that exact Route. Boot opt-in permits one such reconciliation on future boots.")

    def observe() -> dict:
        ensure_selected()
        value = _observe()
        ensure_selected()
        return value

    def recheck(binding: tuple[str, str]) -> dict:
        current = observe()
        if _fingerprint() != binding:
            raise Blocked("Configuration or credentials changed since review; review the current settings.")
        return current

    def command(args: Sequence[str]) -> None:
        ensure_selected()
        result = run(args)
        ensure_selected()
        if result.returncode != 0:
            raise Failed("Owner did not complete: vwctl " + " ".join(args) + "; inspect its result before retrying.")

    try:
        observed = observe()
        _show(observed)
        print("1) Re-arm or verify Worker  2) Enable future boot reconciliation  3) Disable future boot reconciliation")
        print("4) Configure CrowdSec prerequisites on a stopped appliance  0) Finish review")
        choice = input("Choose [0]: ").strip() or "0"
        if choice == "0":
            print("INFO: local security review completed; no change requested.")
            return 0
        if choice not in {"1", "2", "3", "4"}:
            raise Cancelled("Invalid selection; no operation selected.")
        if choice == "3":
            _consent("Disable only future boot reconciliation? This does not stop the current Worker or clear a failure.", "BOOT-DISABLE")
            ensure_selected()
            result = crowdsec_boot.configure(enabled=False)
            ensure_selected()
            print(f"PASS: future boot reconciliation is {result.unit_file_state}; current Worker and recorded failures remain observable.")
            return 0

        _basics(observed, crowdsec=choice != "4")
        binding = _fingerprint()
        if choice == "4":
            def stopped(value: dict) -> None:
                _basics(value, crowdsec=False)
                runtime = value["payload"]["runtime"]
                services = runtime.get("services", [])
                worker = value["worker"]
                if (runtime.get("overall") != "stopped" or len(services) != 2
                        or any(row.get("state") != "absent" for row in services)
                        or worker.get("LoadState") not in {"loaded", "not-found"}
                        or worker.get("ActiveState") != "inactive"
                        or worker.get("MainPID") not in {"0", None}
                        or (worker.get("LoadState") == "loaded"
                            and (worker.get("MainPID") != "0" or worker.get("Result") not in {"", "success"}))):
                    raise Blocked("CrowdSec setup requires absent application containers and an inactive Worker; no setup replay on a running or uncertain appliance.")
            stopped(observed)
            _consent("Configure the supported CrowdSec engine, Hub collections and INPUT-only firewall bouncer?", "SECURITY")
            stopped(recheck(binding))
            command(["crowdsec", "setup"])
            _basics(observe())
            print("PASS: CrowdSec prerequisites verified. Worker start and Route confirmation remain separate choices.")
            return 0

        _contained(observed)
        if choice == "1" and observed["worker"].get("ActiveState") == "inactive":
            if observed["worker"].get("MainPID") != "0" or observed["worker"].get("Result") not in {"", "success"}:
                raise Blocked("Inactive Worker is not cleanly stopped; diagnose its recorded result.")
            _consent("Start exactly one Worker invocation, which may create a managed Cloudflare Route?", "START-WORKER")
            current = recheck(binding)
            _basics(current)
            _contained(current)
            if (current["worker"].get("ActiveState") != "inactive" or current["worker"].get("MainPID") != "0"
                    or current["worker"].get("Result") not in {"", "success"}):
                raise Blocked("Worker state changed since review; no start requested.")
            command(["crowdsec", "remediation-start"])
            observed = recheck(binding)
        invocation = _current(observed)

        if choice == "2":
            if not observed["confirmed"]:
                raise Blocked("Verify Fail Open for this invocation before choosing boot opt-in.")
            print("API-dependent capability: the experimental Fail Open field must be independently readable now and on each future boot. Unsupported provider behavior requires manual recovery.")
            _consent("Enable one-shot future boot re-arm and Route Fail Open reconciliation? A GET-only Route check runs now; no reboot or Worker restart.", "BOOT-ENABLE")
            _current(recheck(binding), invocation)
            result = crowdsec_boot.configure(enabled=True, expected_invocation=invocation)
            ensure_selected()
            print(f"PASS: future boot reconciliation is {result.unit_file_state}. Its future execution and reboot resilience still require observed evidence.")
            return 0

        print("Manual verification records the administrator's observation. API assistance independently reads back the exact managed Route and may issue one Fail Open change; the provider field is experimental.")
        method = input("Choose MANUAL or API; anything else finishes without new verification: ").strip()
        if method not in {"MANUAL", "API"}:
            if observed["confirmed"]:
                print("INFO: existing current-invocation confirmation retained; no new provider verification requested.")
                return 0
            raise Blocked("Worker is active but current-invocation Fail Open verification is incomplete. Use manual confirmation if API assistance is unavailable.")
        if method == "MANUAL":
            _consent("In Cloudflare, set and verify Fail Open on every bouncer-created Route for this invocation, then acknowledge the observation.", "FAIL-OPEN")
        else:
            _consent("Authorize API-assisted Fail Open for the exact current managed Route?", "SET-FAIL-OPEN")
        _current(recheck(binding), invocation)
        with cli.mutation_lock():
            _persistent_gate()
            _current(recheck(binding), invocation)
            if method == "MANUAL":
                edge.confirm_fail_open(expected_invocation=invocation)
            else:
                try:
                    cloudflare_route_mode.ensure_fail_open(expected_invocation=invocation)
                except edge.EdgeError as exc:
                    raise Failed(f"API-assisted verification did not complete: {exc}. Inspect the current Route and use MANUAL on a new review if the provider capability is unavailable.") from exc
        verified = observe()
        _current(verified, invocation)
        if not verified["confirmed"]:
            raise Blocked("Current-invocation confirmation could not be observed after the operation.")
        print("PASS: " + ("administrator Fail Open observation recorded for this invocation; not independent provider proof."
                          if method == "MANUAL" else "exact Route Fail Open independently read back for this invocation."))
        print("Next action: review Doctor; opt into future boot reconciliation separately if desired.")
        return 0
    except Cancelled as exc:
        print(f"CANCELLED: {exc} Earlier completed operations remain applied.")
        return 2
    except (EOFError, KeyboardInterrupt):
        print("INCOMPLETE: interrupted; completed owner operations may remain applied. Review current state before resuming.")
        return 2
    except Failed as exc:
        print(f"FAIL: {exc}")
        return 1
    except (Blocked, edge.EdgeError, cli.LockBusyError, storage.StorageError, update_guard.UpdateGuardError) as exc:
        print(f"BLOCKED: {exc}")
        return 2
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(f"INCOMPLETE: security evidence unavailable ({type(exc).__name__}); inspect Doctor before continuing.")
        return 2
