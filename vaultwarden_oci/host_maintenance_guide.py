"""Human Ubuntu maintenance and reboot review over the existing owners."""
from __future__ import annotations

import os
import re
import sys
from typing import Callable

from . import cli, edge, install, operations, recovery, runtime, storage, update_appliance
from .update_versions import UpdateError


class Hold(RuntimeError):
    pass


def _interactive() -> None:
    if os.geteuid() != 0 or not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise Hold("use an interactive sudo vwctl terminal; explicit host-upgrade commands remain available for automation")


def _observe(ensure_selected: Callable) -> dict:
    ensure_selected()
    payload = operations.status_payload()
    ensure_selected()
    if (not isinstance(payload, dict) or type(payload.get("reboot_required")) is not bool):
        raise Hold("reboot-required evidence is missing or malformed; no host readiness is inferred")
    return payload


def _show(payload: dict) -> None:
    operational = payload["operational"]
    automation = operational["automation"]
    boot = operational["crowdsec"]["boot_reconciliation"]
    worker = operational["crowdsec"]["worker"]
    print(f"Application: {payload['runtime']['overall']}; Doctor: {payload['doctor']['overall']}")
    print(f"Dedicated storage: {payload['storage']['state']}; update recovery guard: {operational['update_guard']['state']}")
    reboot = payload.get("reboot_required")
    print("Ubuntu reboot required: " + ("yes" if reboot is True else "no" if reboot is False else "not established"))
    print(f"Scheduling: {automation.get('activation', 'unknown')}; boot persistence: {automation.get('boot_persistence', 'unknown')}")
    print(f"Local application backup receipt: {operational['backup']['local'].get('state', 'unknown')}; no fresh decryption performed by this view")
    print(f"Optional Worker boot reconciliation: {boot.get('enabled', 'unknown')}; recorded outcome: {boot.get('state', 'unknown')}; boot scope: {boot.get('boot_scope', 'unknown')}")
    print(f"Worker Fail Open evidence: {worker.get('fail_open_confirmation', 'not_established')}; recorded local evidence, not a fresh provider readback")
    print("Application .vwrec recovery cannot undo Ubuntu, kernel, Docker or other package changes.")


def _readiness(ensure_selected: Callable) -> dict:
    ensure_selected()
    ready = operations.readiness_payload()
    ensure_selected()
    expected = set(operations._REQUIRED_FOUNDATIONS) | {
        "diagnostics.overall", "runtime.running", "update.guard", "automation.required",
        "automation.persistence", "automation.execution", "recovery.local_receipt", "https.loopback",
    }
    rows = ready.get("required") if isinstance(ready, dict) else None
    if (not isinstance(ready, dict) or type(ready.get("schema_version")) is not int
            or ready["schema_version"] != 1 or ready.get("overall") not in {"PASS", "HOLD", "FAIL"}
            or ready.get("scope") != "local_machine_foundations_only"
            or not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows)):
        raise Hold("local readiness evidence is malformed; no verification success is inferred")
    checks = {row.get("id"): row.get("status") for row in rows}
    if (len(checks) != len(rows) or not expected <= checks.keys()
            or any(value not in {"PASS", "WARN", "FAIL", "UNKNOWN", "SKIP"} for value in checks.values())
            or (ready["overall"] == "PASS" and set(checks.values()) != {"PASS"})):
        raise Hold("local readiness result is missing or contradicts its required checks")
    print(f"Local machine verification: {ready['overall']} ({ready['scope']})")
    for row in ready["required"]:
        if row["status"] != "PASS":
            print(f"{row['status']}: {row['id']}: {row['message']}")
    print("Public ingress, provider state, current remote object and off-host custody remain separate evidence.")
    return ready


def main(*, run: Callable, ensure_selected: Callable) -> int:
    """Review packages, then obtain separate consent for index and package writes."""
    del run  # Package execution stays in the same authoritative existing owner.
    package_started = False
    try:
        _interactive()
        print("Purpose: review and explicitly apply Ubuntu package maintenance.")
        print("Impact: index refresh contacts Ubuntu repositories and writes the package cache. Applying can restart host services and needs a maintenance window.")
        print("A verified application snapshot is created before package changes. No automatic reboot is performed.")
        _show(_observe(ensure_selected))
        if input("Enter 1 to review available packages; Enter finishes the local review: ").strip() != "1":
            print("INFO: local review complete; package indexes and packages were not changed.")
            return 0
        binding = update_appliance.host_upgrade_identity()
        print(f"Selected application release: {binding[0]}")
        if input("Type REFRESH to refresh Ubuntu indexes and simulate upgrades (anything else cancels): ").strip() != "REFRESH":
            print("CANCELLED: no index refresh or package upgrade started.")
            return 2
        ensure_selected()
        count, reboot, simulation = update_appliance.host_upgrade_check(expected_identity=binding)
        ensure_selected()
        print(f"Ubuntu package simulation: {count} package change(s) available (upgrades plus new dependencies; no removals); reboot required now: {'yes' if reboot else 'no'}")
        print(simulation.rstrip())
        print("This is a current simulation, not a frozen package transaction. Apply refreshes Ubuntu indexes and repeats the same no-removal simulation; versions can change. Review any held or phased packages in the preview.")
        print("Application recovery covers application data and configuration only. Keep independent host recovery and offline identity custody available.")
        if input("Type HOST-UPGRADE to create a verified application snapshot and apply Ubuntu upgrades now (anything else finishes review): ").strip() != "HOST-UPGRADE":
            print("INFO: index refresh and package review completed; no package upgrade requested.")
            return 0
        ensure_selected()
        package_started = True
        verified, reboot = update_appliance.host_upgrade_apply(expected_identity=binding)
        ensure_selected()
        print(f"PASS: Ubuntu package upgrade owner completed; application recovery artifact: {verified.artifact}; sha256={verified.sha256}")
        print(f"Reboot required: {'yes' if reboot else 'no'}; no automatic reboot performed.")
        print("Review remaining held or phased packages with the same package review workflow.")
        ready = _readiness(ensure_selected)
        print("Next action: use 'sudo vwctl guide reboot' to review a separate operator-controlled reboot, or resolve the displayed diagnostics first.")
        return 0 if ready["overall"] == "PASS" else 1 if ready["overall"] == "FAIL" else 2
    except (EOFError, KeyboardInterrupt):
        print("INCOMPLETE: maintenance interaction interrupted; " + (
            "a recovery snapshot or package changes may exist. Inspect apt/dpkg, application status and recovery history before retrying."
            if package_started else "an index refresh may have completed. Review current state before continuing."
        ))
        return 2
    except (Hold, cli.LockBusyError) as exc:
        print(f"HOLD: {exc}")
        return 2
    except (UpdateError, install.InstallError, storage.StorageError, recovery.RecoveryError,
            runtime.RuntimeConfigError, OSError) as exc:
        print(f"FAIL: {exc}")
        return 1
    except (RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(f"INCOMPLETE: maintenance evidence unavailable ({type(exc).__name__}); inspect current state before continuing.")
        return 2


def _boot_identity(value: str | None) -> str:
    normalized = (value or "").replace("-", "").lower()
    if not re.fullmatch(r"[0-9a-f]{32}", normalized) or normalized == "0" * 32:
        raise Hold("a valid boot identity is required; do not infer that a reboot completed")
    return normalized


def _worker_invocation() -> str | None:
    value = edge._service_invocation_id(edge.run_command)
    return value if (isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value)
                     and value != "0" * 32) else None


def _show_jobs(operational: dict) -> list[str]:
    pending = []
    jobs = operational["jobs"]
    for name in operations._REQUIRED_JOBS:
        row = jobs.get(name, {})
        state, scope = row.get("state", "unknown"), row.get("boot_scope", "not_established")
        print(f"{name}: {state}; {scope}; freshness={row.get('freshness', 'unknown')}; source={row.get('source_relevance', 'not_established')}; dispatch={row.get('dispatch', 'not_established')}")
        if state != "success_recorded" or scope != "current_boot" or row.get("freshness") != "current":
            pending.append(name)
    print("Successful manual service execution does not prove natural timer dispatch; source-unbound history does not prove execution of the current release.")
    return pending


def reboot_main(*, run: Callable, ensure_selected: Callable) -> int:
    """Read-only pre/post reboot walkthrough; never reboot or enable protection."""
    del run
    try:
        _interactive()
        print("Purpose: review readiness before a separately chosen reboot, or verify observations after reconnecting.")
        print("This guide never reboots, changes scheduling, re-arms a Worker, contacts Cloudflare or sends mail.")
        current_boot = _boot_identity(operations._boot_id())
        payload = _observe(ensure_selected)
        invocation = _worker_invocation()
        if _boot_identity(operations._boot_id()) != current_boot:
            raise Hold("boot identity changed while local state was being inspected; reopen the guide")
        _show(payload)
        print(f"Current boot identity: {current_boot}")
        print(f"Locally observed active Worker invocation: {invocation or 'not established'}")
        choice = input("1) Before reboot  2) After reboot  Enter) Finish local review: ").strip()
        if choice not in {"1", "2"}:
            print("INFO: local reboot review complete; no change requested.")
            return 0
        if choice == "2":
            prior = _boot_identity(input("Enter the boot identity recorded before the reboot (Enter cancels): ").strip())
            if prior == current_boot:
                raise Hold("boot identity is unchanged; a new boot has not been established")
            print("PASS: current boot identity differs from the operator-supplied prior boot identity.")
        ready = _readiness(ensure_selected)
        if _boot_identity(operations._boot_id()) != current_boot:
            raise Hold("boot identity changed during readiness verification; reopen the guide")
        if invocation is None or _worker_invocation() != invocation:
            raise Hold("an unchanged active Worker invocation was not proven during verification; inspect current protection and reopen the guide")
        operational = ready["operational"]
        worker = operational["crowdsec"]["worker"]
        if (worker.get("invocation_observed") is not True
                or worker.get("fail_open_confirmation") != "recorded_for_observed_invocation"):
            raise Hold("current-invocation Worker confirmation is not established; use the supported security review without resetting or restarting it")
        pending = _show_jobs(operational)
        boot = operational["crowdsec"]["boot_reconciliation"]
        if choice == "1":
            print(f"Record this boot identity off-host before reboot: {current_boot}")
            print("Review the required diagnostics, persistent target/timers, independent recovery custody, maintenance window and an available host console.")
            print("Reboot is a separate administrator action. After reconnecting, reopen 'sudo vwctl guide reboot' and select After reboot.")
            if boot.get("enabled") != "enabled":
                raise Hold("automatic Worker boot reconciliation is not enabled; arrange supported manual re-arm and fresh invocation-bound Fail Open verification, or review the separate explicit boot opt-in in 'vwctl guide security'")
        else:
            if boot.get("enabled") == "enabled" and (
                    boot.get("state") != "success_recorded" or boot.get("boot_scope") != "current_boot"
                    or boot.get("freshness") != "current"):
                raise Hold("enabled Worker boot reconciliation has no current-boot completion proof; inspect its journal without resetting or restarting it")
            if pending:
                print("Daily backup/maintenance and other long-interval jobs can retain previous-boot history until their next normal schedule. That history remains useful, but is not a current-boot result.")
                raise Hold("current-boot completion is not established for every scheduled job. Observe their normal schedule; preserve previous-boot evidence and do not run duplicate backups merely to fill this screen")
            print("Current-boot job completion is observed. The displayed source and natural-dispatch limitations remain; independent provider verification is separate.")
        if ready["overall"] != "PASS":
            raise Hold("local machine readiness is not PASS; resolve its diagnostics before claiming reboot readiness or recovery")
        print("PASS: local " + ("pre-reboot review" if choice == "1" else "post-reboot observations") + " complete within the displayed evidence scope; no reboot or deployment approval is implied.")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("CANCELLED: reboot review interrupted; no reboot or protection change was requested.")
        return 2
    except (Hold, cli.LockBusyError) as exc:
        print(f"HOLD: {exc}")
        return 2
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(f"INCOMPLETE: reboot evidence unavailable ({type(exc).__name__}); no reboot was requested.")
        return 2
