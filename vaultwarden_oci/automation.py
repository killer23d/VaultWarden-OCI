"""Explicit appliance scheduling controls over the existing systemd units."""
from __future__ import annotations

import hashlib
import os
import subprocess
import time
from pathlib import Path
from typing import Callable, Sequence

from . import restore_transaction
from . import cli, dns_publication, install, operations, runtime, storage, update_guard

BOOT_SERVICE = "vaultwarden-oci-crowdsec-boot.service"
AUTOMATION_CHECKS = {"automation.required", "automation.persistence", "automation.execution"}
DRAIN_SECONDS = 120
RELEASE_ROOT = Path(__file__).resolve().parents[1]
# Serializes only explicit enable/suspend control transactions. Job execution
# never takes this lock, so waiting for systemd cannot block its runtime owner.
CONTROL_LOCK = install.RUNTIME_ROOT / "automation.lock"


class AutomationError(RuntimeError):
    """The requested state was not established; partial changes stay visible."""


def configuration_identity() -> str:
    digest = hashlib.sha256()
    for path in (install.CONFIG_PATH, install.SECRETS_PATH):
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def pre_activation(readiness: dict, *, before_backup: bool = False) -> None:
    """Check foundations without requiring automation already to be active."""
    rows = readiness["required"]
    checks = {row["id"]: row for row in rows}
    expected = set(operations._REQUIRED_FOUNDATIONS) | {
        "diagnostics.overall", "runtime.running", "update.guard", "recovery.local_receipt",
        "https.loopback", *AUTOMATION_CHECKS,
    }
    if not expected <= checks.keys() or len(checks) != len(rows):
        raise AutomationError("Readiness evidence is incomplete.")
    for name, row in checks.items():
        if name in AUTOMATION_CHECKS:
            continue
        if name == "recovery.local_receipt" and before_backup and row["status"] == "WARN":
            print("WARN: current verified local recovery receipt remains required before automation.")
            continue
        if row["status"] != "PASS":
            raise AutomationError(f"Pre-activation prerequisite not PASS: {name}; inspect readiness.")


def _selected() -> None:
    if RELEASE_ROOT.parent == install.RELEASES_DIR and install.CURRENT_LINK.resolve(strict=True) != RELEASE_ROOT:
        raise AutomationError("Selected release changed; reopen the current vwctl before changing automation.")


def _systemctl(*args: str, timeout: float = 30) -> str:
    try:
        result = subprocess.run(
            ["systemctl", *args], check=False, capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AutomationError("systemd operation unavailable or timed out; inspect current state before retrying.") from exc
    if result.returncode != 0:
        raise AutomationError("systemd did not confirm the operation; inspect target, timers and service journals.")
    return result.stdout


def _observation_budget(deadline: float | None) -> float:
    remaining = 3.0 if deadline is None else deadline - time.monotonic()
    if remaining <= 0:
        raise AutomationError("Dispatch disabled; bounded job observation expired. Inspect in-flight work before restoring.")
    return min(3.0, remaining)


def _units(*, deadline: float | None = None) -> dict[str, dict]:
    names = (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS, *operations._REQUIRED_JOBS, BOOT_SERVICE)
    rows = {name: operations._systemd_properties(name, timeout_seconds=_observation_budget(deadline)) for name in names}
    if any(row.get("load_state") != "loaded" for row in rows.values()):
        raise AutomationError("Required systemd unit inventory is missing or unreadable; no state is assumed.")
    return rows


def _activation_checks(expected_identity: str | None) -> str:
    _selected()
    storage.verify()
    if restore_transaction.pending() or update_guard.load() is not None:
        raise AutomationError("Complete recorded update recovery before activating automation.")
    identity = configuration_identity()
    if expected_identity is not None and identity != expected_identity:
        raise AutomationError("Configuration or encrypted credentials changed since consent; review again.")
    runtime.load_config()
    rows = _units()
    for name in (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS):
        if rows[name].get("enabled") not in {"enabled", "enabled-runtime", "disabled"}:
            raise AutomationError(f"Automation unit is masked or unsupported: {name}; diagnose before enabling.")
    pre_activation(operations.readiness_payload())
    if not dns_publication.status().in_sync:
        raise AutomationError("DNS differs from this origin; review and separately publish the intended A record first.")
    if configuration_identity() != identity:
        raise AutomationError("Configuration changed during verification; review again.")
    return identity


def enable(*, expected_identity: str | None = None) -> None:
    """Enable persistent scheduling after consent; never claim jobs have run."""
    if os.geteuid() != 0:
        raise AutomationError("Automation changes require root.")
    with cli.mutation_lock(CONTROL_LOCK):
        _enable(expected_identity)


def _enable(expected_identity: str | None) -> None:
    with cli.mutation_lock():
        identity = _activation_checks(expected_identity)
        _systemctl("enable", operations.AUTOMATION_TARGET)
    # Starting the target can invoke the lifecycle owner, which needs this same
    # mutation lock. Never wait for that service while retaining the lock.
    _selected()
    if configuration_identity() != identity:
        raise AutomationError("Configuration changed before activation; target is enabled but activation is incomplete.")
    storage.verify()
    if restore_transaction.pending() or update_guard.load() is not None:
        raise AutomationError("Recovery guard appeared; target is enabled but activation is blocked.")
    _systemctl("start", operations.AUTOMATION_TARGET, *operations.TIMER_UNITS, timeout=650)
    _selected()
    rows = _units()
    if (rows[operations.AUTOMATION_TARGET].get("enabled") != "enabled"
            or any(rows[name].get("active_state") != "active"
                   for name in (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS))):
        raise AutomationError("Persistent target and all timers were not confirmed active; inspect partial state.")
    print("PASS: persistent target and four timers active. Job completion and current protection require separate evidence.")
    print("INFO: optional Worker boot re-arm retains its explicit opt-in; inspect vwctl guide security.")


def _pending_jobs(*, deadline: float | None = None) -> set[str]:
    names = set(operations._REQUIRED_JOBS) | {BOOT_SERVICE, "vaultwarden-oci.service"}
    pending = set()
    for line in _systemctl("list-jobs", "--no-legend", "--no-pager", timeout=_observation_budget(deadline)).splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[1] in names:
            pending.add(fields[1])
    return pending


def _quiescent(rows: dict[str, dict], *, deadline: float | None = None) -> bool:
    return all(rows[name].get("active_state") in {"inactive", "failed"}
               for name in (*operations._REQUIRED_JOBS, BOOT_SERVICE)) and not _pending_jobs(deadline=deadline)


def suspend(*, wait_seconds: float = DRAIN_SECONDS) -> None:
    """Stop dispatch and let in-flight owners finish; never kill a backup."""
    if os.geteuid() != 0:
        raise AutomationError("Automation changes require root.")
    if not 0 <= wait_seconds <= DRAIN_SECONDS:
        raise AutomationError("Invalid bounded suspension wait.")
    with cli.mutation_lock(CONTROL_LOCK):
        _suspend(wait_seconds)


def _suspend(wait_seconds: float) -> None:
    # Do not acquire the mutation lock before stopping dispatch: a long backup
    # must be allowed to finish, and a scheduled child may be waiting for it.
    _selected()
    _units()
    _systemctl("disable", "--now", *operations.TIMER_UNITS, operations.AUTOMATION_TARGET)
    _systemctl("disable", "--runtime", *operations.TIMER_UNITS, operations.AUTOMATION_TARGET)
    # Future boot re-arm is included in isolation, but the current Worker stays
    # running and its result/attestation is neither cleared nor rewritten.
    _systemctl("disable", BOOT_SERVICE)
    _systemctl("disable", "--runtime", BOOT_SERVICE)
    # The deadline includes every show/list-jobs read, not only polling sleeps.
    # A zero-wait verification still allows one bounded observation.
    deadline = time.monotonic() + (wait_seconds or 3)
    while True:
        rows = _units(deadline=deadline)
        if _quiescent(rows, deadline=deadline):
            break
        if not wait_seconds or time.monotonic() >= deadline:
            raise AutomationError("Dispatch disabled; in-flight work did not finish within 120 seconds. Do not restore yet; inspect and wait, then repeat suspension verification.")
        time.sleep(min(1, max(0, deadline - time.monotonic())))
    with cli.mutation_lock():
        _selected()
        rows = _units(deadline=deadline)
        for name in (operations.AUTOMATION_TARGET, *operations.TIMER_UNITS):
            if rows[name].get("enabled") != "disabled" or rows[name].get("active_state") != "inactive":
                raise AutomationError(f"Scheduling isolation not established for {name}; inspect before restoring.")
        if rows[BOOT_SERVICE].get("enabled") != "disabled" or not _quiescent(rows, deadline=deadline):
            raise AutomationError("Optional boot or in-flight work is not isolated; inspect before restoring.")
        failed = [name for name in (*operations._REQUIRED_JOBS, BOOT_SERVICE)
                  if rows[name].get("active_state") == "failed" or rows[name].get("result") not in {"", "success"}]
        if failed:
            raise AutomationError("Dispatch disabled and jobs quiescent, but failed execution remains visible: " + ", ".join(failed))
    print("PASS: target/timers disabled and inactive, optional boot re-arm disabled, and jobs quiescent.")
    print("INFO: application and current Worker were not stopped. Guided restore performs its own final isolation checks; resume requires explicit activation.")


def guide(*, run: Callable, ensure_selected: Callable) -> int:
    """Human consent over the same explicit automation commands."""
    try:
        ensure_selected()
        print("Automation: review persistent enablement, active timers and actual completion separately.")
        run(["automation", "status"])
        print("1 Review readiness  2 Enable/resume persistent automation  3 Suspend for recovery  Enter Cancel")
        choice = input("Choose: ").strip()
        if choice == "1":
            return run(["readiness"]).returncode
        if choice not in {"2", "3"}:
            print("CANCELLED: no automation change requested.")
            return 2
        identity = configuration_identity() if choice == "2" else None
        if choice == "2":
            config = runtime.load_config()
            print(f"Review: domain={config.domain}; offsite={config.offsite_remote or 'disabled (local-only)'}; retention local={config.local_retention_days}d remote={config.remote_retention_days}d.")
            print("Enabling can immediately dispatch persistent jobs, including backups/pruning under saved policy and DNS synchronization that can move public traffic. It never applies application/host updates.")
            word = "ENABLE"
        else:
            print("Suspension disables the target, all four timers and future optional Worker boot re-arm. It waits up to 120 seconds for running jobs without killing them. Application and current Worker stay running; failures stay visible.")
            word = "SUSPEND"
        if input(f"Type {word} to continue (anything else cancels): ").strip() != word:
            print("CANCELLED: no automation change requested.")
            return 2
        ensure_selected()
        args = ["automation", "enable" if choice == "2" else "suspend", "--yes"]
        if identity is not None:
            args.extend(("--expected-config-sha256", identity))
        return run(args).returncode
    except (EOFError, KeyboardInterrupt):
        print("HOLD: interrupted; inspect automation before retrying. Completed actions may remain applied.")
        return 2
    except (AutomationError, OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(f"HOLD: automation verification failed ({type(exc).__name__}); inspect readiness and journals.")
        return 2
