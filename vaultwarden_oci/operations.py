"""Read-only appliance operations summary, timer inspection, and sanitized support bundle."""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from . import cli, durability, edge, notification, recovery, runtime, secrets, storage, update_guard, update_status

AUTOMATION_TARGET = "vaultwarden-oci.target"
TIMER_UNITS = (
    "vaultwarden-oci-health.timer",
    "vaultwarden-oci-backup.timer",
    "vaultwarden-oci-maintenance.timer",
    "vaultwarden-oci-update-check.timer",
)
TIMER_AUXILIARY_UNITS = {
    "vaultwarden-oci-health.timer": ("vaultwarden-oci-dns.service",),
}
SUPPORT_ROOT = runtime.RUN / "support"
_RECOVERY_WARN_AGE = 36 * 60 * 60
_DISK_WARN_PERCENT = 85
_MIN_EXACT_SECRET_LENGTH = 6
# Journal history is advisory evidence, never a substitute for current unit,
# storage, policy or runtime checks. Keep each read bounded even on busy hosts.
_JOURNAL_LINES = 256
_JOURNAL_BYTES = 512_000
_JOURNAL_TIMEOUT = 3
_BOOT_UNIT = "vaultwarden-oci-crowdsec-boot.service"
_JOB_MAX_AGE = {
    "vaultwarden-oci-health.service": 30 * 60,
    "vaultwarden-oci-dns.service": 30 * 60,
    "vaultwarden-oci-backup.service": 36 * 60 * 60,
    "vaultwarden-oci-maintenance.service": 36 * 60 * 60,
    "vaultwarden-oci-update-check.service": 48 * 60 * 60,
    _BOOT_UNIT: 7 * 24 * 60 * 60,
}
# Stable systemd catalog IDs. Success here is the oneshot's completed runtime
# cycle, not just a start job which may have skipped an unmet Condition=.
_UNIT_STARTING = "7d4958e842da4a758f6c1cdc7b36dcc5"
_UNIT_STARTED = "39f53479d3a045ac8e11786248231fbf"
_UNIT_SUCCESS = "7ad2d189f7e94e70a38c781354912448"
_UNIT_FAILED = "be02cf6855d2428ba40df7e9d022f03d"
_UNIT_FAILURE = "d9b373ed55a64feb8242e02dbe79a49c"
_REDACTIONS = (
    re.compile(r"(?i)(authorization)([ \t]*[:=][ \t]*)[^\r\n]*"),
    re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)(password|passphrase|secret|token|api[_-]?key)(\s*[:=]\s*)[^\s,;]+"),
    re.compile(r"AGE-SECRET-KEY(?:-PQ)?-1[A-Z0-9]+"),
)


class OperationsError(RuntimeError):
    """Raised for bounded read-model/support-bundle failures."""


def _now() -> float:
    return time.time()


def _age(iso_value: object) -> int | None:
    if not isinstance(iso_value, str) or not iso_value or iso_value == "-":
        return None
    try:
        when = datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
        if when.tzinfo is None:
            return None
        age = _now() - when.timestamp()
    except (ValueError, OSError, OverflowError):
        return None
    return int(age) if age >= 0 else None


def _timer_next_event(unit: str) -> str | None:
    """Read native numeric D-Bus timer deadlines; no assumed schedule."""
    if unit not in TIMER_UNITS:
        return None
    object_name = "".join(c if c.isascii() and c.isalnum() else f"_{ord(c):02x}" for c in unit)
    argv = [
        "busctl", "--system", "--no-pager", "--timeout=2s", "get-property",
        "org.freedesktop.systemd1", "/org/freedesktop/systemd1/unit/" + object_name,
        "org.freedesktop.systemd1.Timer", "NextElapseUSecRealtime",
        "NextElapseUSecMonotonic", "WakeSystem",
    ]
    try:
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                   text=True, check=False, timeout=3)
        if completed.returncode != 0:
            return None
        match = re.fullmatch(r"t ([0-9]+)\nt ([0-9]+)\nb (true|false)\s*", completed.stdout)
        if not match:
            return None
        realtime, monotonic = int(match[1]), int(match[2])
        deadlines: list[int] = []
        infinity = (1 << 64) - 1
        if 0 < realtime < infinity:
            deadlines.append(realtime * 1000)
        if 0 < monotonic < infinity:
            clock = time.CLOCK_BOOTTIME if match[3] == "true" else time.CLOCK_MONOTONIC
            # Translate the monotonic deadline using the current wall clock.
            # This is a snapshot, not a guarantee of future clock/suspend state.
            deadlines.append(time.time_ns() + monotonic * 1000 - time.clock_gettime_ns(clock))
        if not deadlines:
            return None
        return datetime.fromtimestamp(min(deadlines) / 1e9, timezone.utc).strftime("%a %Y-%m-%d %H:%M:%S UTC")
    except (OSError, ValueError, OverflowError, AttributeError, UnicodeError, subprocess.TimeoutExpired):
        return None


def _systemd_properties(unit: str, *, timeout_seconds: float | None = None) -> dict[str, object]:
    argv = [
        "systemctl", "show", unit, "--no-pager",
        "--property=LoadState,ActiveState,SubState,Result,UnitFileState,NextElapseUSecRealtime,LastTriggerUSec,ExecMainStartTimestamp,ExecMainExitTimestamp,InvocationID",
    ]
    environment = {**os.environ, "LC_ALL": "C", "TZ": "UTC"}
    if timeout_seconds is None:
        result = cli.run_command(argv, env=environment)
    else:
        try:
            if type(timeout_seconds) not in {int, float} or not 0 < timeout_seconds < float("inf"):
                raise ValueError("invalid property-read timeout")
            completed = subprocess.run(
                argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                check=False, timeout=timeout_seconds, env=environment,
            )
            result = cli.CommandResult(tuple(argv), "success" if completed.returncode == 0 else "nonzero",
                                       completed.returncode, completed.stdout, completed.stderr)
        except (OSError, UnicodeError, ValueError, subprocess.TimeoutExpired):
            result = cli.CommandResult(tuple(argv), "unavailable", None, "", "")
    if not result.ok:
        return {
            "unit": unit,
            "load_state": "unknown",
            "active_state": "unknown",
            "sub_state": "unknown",
            "result": "unknown",
            "enabled": "unknown",
            "next": None,
            "last_trigger": None,
            "last_started": None,
            "last_exited": None,
            "invocation_id": None,
        }
    values: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return {
        "unit": unit,
        "load_state": values.get("LoadState", "unknown"),
        "active_state": values.get("ActiveState", "unknown"),
        "sub_state": values.get("SubState", "unknown"),
        "result": values.get("Result", "unknown"),
        "enabled": values.get("UnitFileState", "unknown"),
        "next": _timer_next_event(unit) if values.get("ActiveState") == "active" and values.get("SubState") == "waiting" else None,
        "last_trigger": values.get("LastTriggerUSec") or None,
        "last_started": values.get("ExecMainStartTimestamp") or None,
        "last_exited": values.get("ExecMainExitTimestamp") or None,
        "invocation_id": values.get("InvocationID") or None,
    }


def _timer_health(timer: dict[str, object], service: dict[str, object]) -> tuple[bool, list[str]]:
    problems: list[str] = []
    if timer.get("load_state") != "loaded":
        problems.append(f"timer load={timer.get('load_state')}")
    if timer.get("active_state") != "active":
        problems.append(f"timer active={timer.get('active_state')}")
    if service.get("load_state") != "loaded":
        problems.append(f"trigger load={service.get('load_state')}")
    if service.get("active_state") == "failed":
        problems.append("trigger active=failed")
    result = service.get("result")
    if result not in {"success", ""}:
        problems.append(f"trigger result={result}")
    return not problems, problems


def _automation_target() -> dict[str, object]:
    target = _systemd_properties(AUTOMATION_TARGET)
    problems: list[str] = []
    if target.get("load_state") != "loaded":
        problems.append(f"target load={target.get('load_state')}")
    if target.get("active_state") != "active":
        problems.append(f"target active={target.get('active_state')}")
    if target.get("enabled") not in {"enabled", "enabled-runtime"}:
        problems.append(f"target enabled={target.get('enabled')}")
    target["health"] = "PASS" if not problems else "FAIL"
    target["problems"] = problems
    return target


def timer_rows() -> list[dict[str, object]]:
    """Return required timers with truthful triggered-service health."""
    rows: list[dict[str, object]] = []
    for unit in TIMER_UNITS:
        timer = _systemd_properties(unit)
        trigger_unit = unit.removesuffix(".timer") + ".service"
        service = _systemd_properties(trigger_unit)
        healthy, problems = _timer_health(timer, service)
        auxiliaries: list[dict[str, object]] = []
        for auxiliary_unit in TIMER_AUXILIARY_UNITS.get(unit, ()):
            auxiliary = _systemd_properties(auxiliary_unit)
            auxiliaries.append(auxiliary)
            if auxiliary.get("load_state") != "loaded":
                problems.append(
                    f"auxiliary {auxiliary_unit} load={auxiliary.get('load_state')}"
                )
            if auxiliary.get("active_state") == "failed":
                problems.append(f"auxiliary {auxiliary_unit} active=failed")
            auxiliary_result = auxiliary.get("result")
            if auxiliary_result not in {"success", ""}:
                problems.append(
                    f"auxiliary {auxiliary_unit} result={auxiliary_result}"
                )
        healthy = not problems
        timer.update(
            {
                "trigger_unit": trigger_unit,
                "trigger_load_state": service.get("load_state"),
                "trigger_active_state": service.get("active_state"),
                "trigger_result": service.get("result"),
                "trigger_last_started": service.get("last_started"),
                "trigger_last_exited": service.get("last_exited"),
                "trigger_invocation_id": service.get("invocation_id"),
                "auxiliary_units": auxiliaries,
                "health": "PASS" if healthy else "FAIL",
                "failed": not healthy,
                "problems": problems,
            }
        )
        rows.append(timer)
    return rows


def automation_snapshot() -> dict[str, object]:
    target = _automation_target()
    timers = timer_rows()
    healthy_timers = sum(1 for row in timers if row.get("health") == "PASS")
    overall = (
        "PASS"
        if target.get("health") == "PASS"
        and len(timers) == len(TIMER_UNITS)
        and healthy_timers == len(TIMER_UNITS)
        else "FAIL"
    )
    return {
        "overall": overall,
        "target": target,
        "healthy": healthy_timers,
        "expected": len(TIMER_UNITS),
        "timers": timers,
    }


def timers_command(*, machine: bool = False) -> int:
    snapshot = automation_snapshot()
    target = snapshot["target"]
    assert isinstance(target, dict)
    rows = snapshot["timers"]
    assert isinstance(rows, list)
    if machine:
        print(json.dumps({"schema_version": 1, **snapshot}, indent=2, sort_keys=True))
    else:
        target_problems = "; ".join(str(item) for item in target.get("problems", [])) or "healthy"
        print(
            f"[{target.get('health')}] {AUTOMATION_TARGET}: "
            f"{target.get('active_state')} enabled={target.get('enabled')} ({target_problems})"
        )
        for row in rows:
            problems = "; ".join(str(item) for item in row.get("problems", [])) or "healthy"
            print(
                f"[{row['health']}] {row['unit']}: "
                f"{row.get('active_state')}/{row.get('sub_state')} unit-file={row.get('enabled')} "
                f"next={row.get('next') or '-'} last={row.get('last_trigger') or '-'} "
                f"trigger={row.get('trigger_active_state')}/{row.get('trigger_result')} ({problems})"
            )
    return 0 if snapshot["overall"] == "PASS" else 1


def _storage_status() -> dict[str, object]:
    try:
        identity = storage.verify()
        usage = shutil.disk_usage(storage.STATE_ROOT)
        used_percent = int(round((usage.used / usage.total) * 100)) if usage.total else 100
        warning = used_percent >= _DISK_WARN_PERCENT
        return {
            "state": "warning" if warning else "ok",
            "mount": identity.mount,
            "source": identity.source,
            "fs_type": identity.fs_type,
            "uuid": identity.uuid,
            "transport": identity.transport,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "used_percent": used_percent,
            "warning": warning,
        }
    except (storage.StorageError, OSError) as exc:
        return {
            "state": "failure",
            "mount": str(storage.STATE_ROOT),
            "warning": True,
            "error": str(exc),
        }


def _recovery_status() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for raw in recovery.status_rows():
        row: dict[str, object] = dict(raw)
        seconds = _age(raw.get("verified_at"))
        row["age_seconds"] = seconds
        row["stale"] = seconds is None or seconds > _RECOVERY_WARN_AGE
        rows.append(row)
    return rows


def _check(checks: Sequence[cli.DoctorCheck], check_id: str) -> dict[str, str]:
    for check in checks:
        if check.check_id == check_id:
            return check.as_dict()
    return {
        "id": check_id,
        "status": "FAIL",
        "message": f"required doctor check {check_id} is unavailable",
    }


def _doctor_group(checks: Sequence[cli.DoctorCheck], prefix: str) -> dict[str, object]:
    grouped = [check for check in checks if check.check_id.startswith(prefix)]
    return {
        "overall": cli.doctor_overall(grouped) if grouped else "FAIL",
        "checks": [check.as_dict() for check in grouped],
    }


def _update_status(*, storage_ok: bool = True) -> dict[str, object]:
    return update_status.snapshot(now=_now(), state_verified=storage_ok)


def _object(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _check_status(payload: dict[str, object], check_id: str) -> str:
    checks = _object(payload.get("doctor")).get("checks")
    for row in checks if isinstance(checks, list) else []:
        if isinstance(row, dict) and row.get("id") == check_id:
            return str(row.get("status", "UNKNOWN"))
    return "UNKNOWN"


def _config_snapshot() -> runtime.RuntimeConfig | None:
    try:
        return runtime.load_config()
    except (runtime.RuntimeConfigError, OSError):
        return None


def _receipt_status(receipt: dict[str, object]) -> dict[str, object]:
    row = dict(receipt)
    age = _age(row.get("verified_at"))
    row["age_seconds"] = age
    if row.get("state") == "verified":
        row["state"] = "unknown" if age is None else "stale" if age > _RECOVERY_WARN_AGE else "current"
    return row


def _job_result(unit: dict[str, object]) -> str:
    if unit.get("load_state") != "loaded":
        return "unknown"
    result, active = unit.get("result"), unit.get("active_state")
    if active == "failed" or result not in {"success", "", None, "unknown"}:
        return "failed"
    if active in {"activating", "active", "deactivating"}:
        return "running_or_active"
    if active != "inactive" or result != "success":
        return "unknown"
    if unit.get("last_exited") in {None, "", "n/a", "0", "-"}:
        return "not_recorded"
    return "success_recorded"


def _identity(value: object) -> str | None:
    return value if (isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value)
                     and value != "0" * 32) else None


def _boot_id() -> str | None:
    try:
        return _identity(Path("/proc/sys/kernel/random/boot_id").read_text().strip().replace("-", ""))
    except OSError:
        return None


def _journal_history(unit: str) -> tuple[list[dict[str, object]], str]:
    """Read a bounded local journal window, returning no raw text to operators."""
    if unit not in _JOB_MAX_AGE:
        return [], "unavailable"
    fields = (
        "MESSAGE_ID,UNIT,INVOCATION_ID,_SYSTEMD_UNIT,_SYSTEMD_INVOCATION_ID,"
        "_BOOT_ID,_PID,__REALTIME_TIMESTAMP,MESSAGE,JOB_TYPE,JOB_RESULT"
    )
    try:
        result = subprocess.run(
            ["journalctl", "--no-pager", "--quiet", f"--unit={unit}",
             "--since=-7 days", f"--lines={_JOURNAL_LINES}", "--output=json",
             f"--output-fields={fields}"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            timeout=_JOURNAL_TIMEOUT, env={**os.environ, "LC_ALL": "C", "TZ": "UTC"},
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        return [], "unavailable"
    if result.returncode != 0 or len(result.stdout) > _JOURNAL_BYTES:
        return [], "unavailable"
    rows: list[dict[str, object]] = []
    for line in result.stdout.splitlines():
        try:
            row = json.loads(line)
        except (ValueError, UnicodeError, RecursionError):
            return [], "invalid"
        if not isinstance(row, dict):
            return [], "invalid"
        rows.append(row)
        if len(rows) > _JOURNAL_LINES:
            return [], "invalid"
    return rows, "available" if rows else "empty"


def _job_time(value: object) -> float | None:
    """Parse UTC show timestamps; never interpret LastTriggerUSecMonotonic."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"[A-Za-z]{3} (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?) UTC", value)
    try:
        if match:
            return datetime.fromisoformat("T".join(match.groups()) + "+00:00").timestamp()
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.timestamp() if parsed.tzinfo is not None else None
    except (ValueError, OSError, OverflowError):
        return None


def _journal_job(unit: str, rows: list[dict[str, object]]) -> dict[str, object]:
    """Reconcile the latest observed invocation, not the last convenient PASS.

    PID 1 supplies the independent completion event. Application records may
    qualify that event as deferred/blocked; they can never declare a successful
    service cycle on their own. Unknown records and messages are not displayed.
    """
    # Clock correction between boots cannot make older-boot history outrank an
    # observed current-boot invocation. Within a boot journalctl orders entries.
    current_boot = _boot_id()
    current_rows = [row for row in rows if current_boot is not None and row.get("_BOOT_ID") == current_boot
                    and (row.get("_SYSTEMD_UNIT") == unit or (
                        row.get("_PID") == "1" and row.get("UNIT") == unit
                        and isinstance(row.get("MESSAGE_ID"), str)
                        and row["MESSAGE_ID"] in {_UNIT_STARTING, _UNIT_STARTED, _UNIT_SUCCESS, _UNIT_FAILED, _UNIT_FAILURE}
                    ))]
    latest: dict[str, object] = {}
    for row in current_rows or rows:
        manager = row.get("_PID") == "1" and row.get("UNIT") == unit
        application = row.get("_SYSTEMD_UNIT") == unit
        message_id = row.get("MESSAGE_ID")
        event = message_id if manager and isinstance(message_id, str) and message_id in {
            _UNIT_STARTING, _UNIT_STARTED, _UNIT_SUCCESS, _UNIT_FAILED, _UNIT_FAILURE,
        } else None
        if not application and event is None:
            continue
        boot = _identity(row.get("_BOOT_ID"))
        invocation = _identity(row.get("INVOCATION_ID" if manager else "_SYSTEMD_INVOCATION_ID"))
        # Failure/start records without an invocation remain useful negative
        # evidence; a success without one cannot establish completed execution.
        if boot is None or (invocation is None and event not in {_UNIT_STARTING, _UNIT_FAILED, _UNIT_FAILURE}):
            continue
        fresh_invocation = latest.get("boot_id") != boot or (
            invocation is not None and latest.get("invocation_id") not in {None, invocation}
        )
        if fresh_invocation or event == _UNIT_STARTING or (
            invocation is None and event in {_UNIT_FAILED, _UNIT_FAILURE}
        ):
            latest = {"state": "incomplete", "boot_id": boot, "invocation_id": invocation,
                      "completion": False, "application_outcome": None,
                      "dispatch": "not_established", "release": None}
        elif invocation is not None:
            latest["invocation_id"] = invocation
        stamp = row.get("__REALTIME_TIMESTAMP")
        if isinstance(stamp, str) and len(stamp) <= 20 and stamp.isdecimal():
            latest["observed_timestamp"] = int(stamp) / 1_000_000
        else:
            latest["observed_timestamp"] = None
        if event in {_UNIT_FAILED, _UNIT_FAILURE}:
            latest["state"] = "failed"
            latest["application_outcome"] = "failed"
            latest["manager_failure"] = True
        elif event == _UNIT_SUCCESS:
            latest["service_success"] = True
        elif event == _UNIT_STARTED and row.get("JOB_TYPE") == "start" and row.get("JOB_RESULT") == "done":
            latest["start_job_done"] = True
        elif application:
            message = row.get("MESSAGE")
            if not isinstance(message, str):
                continue
            if message.startswith("VWOCI_JOB "):
                try:
                    marker = json.loads(message.removeprefix("VWOCI_JOB "))
                except (ValueError, RecursionError):
                    marker = None
                expected_job = unit.removeprefix("vaultwarden-oci-").removesuffix(".service")
                if (isinstance(marker, dict) and type(marker.get("schema_version")) is int
                        and marker["schema_version"] == 1 and marker.get("job") == expected_job
                        and isinstance(marker.get("outcome"), str)
                        and marker.get("outcome") in {"completed", "failed", "blocked", "interrupted"}):
                    latest["application_outcome"] = marker["outcome"]
                    release = marker.get("release")
                    if isinstance(release, str) and re.fullmatch(r"[A-Za-z0-9.+-]{1,80}", release):
                        latest["release"] = release
                    timer = unit.removesuffix(".service") + ".timer"
                    if timer in TIMER_UNITS and marker.get("trigger_unit") == timer:
                        latest["dispatch"] = "timer_reported"
            elif unit == "vaultwarden-oci-dns.service":
                # Existing DNS timer stdout has a deliberate exit-zero deferral
                # contract. Only its current trusted invocation can qualify it.
                if message.startswith(("SKIP: DNS synchronization deferred", "WARN: transient DNS synchronization failure")):
                    latest["application_outcome"] = "deferred"
                elif message.startswith(("PASS: DNS already current:", "PASS: DNS updated and verified:")):
                    latest["application_outcome"] = "completed"
                elif message.startswith("FAIL: DNS operation failed:"):
                    latest["application_outcome"] = "failed"
        outcome = latest.get("application_outcome")
        latest["completion"] = bool(latest.get("service_success") and latest.get("start_job_done"))
        if latest.get("manager_failure"):
            latest["state"] = "failed"
        elif outcome in {"failed", "blocked", "deferred", "interrupted"}:
            latest["state"] = "incomplete" if outcome == "interrupted" else outcome
        elif latest.get("completion"):
            latest["state"] = (
                "success_recorded" if unit != "vaultwarden-oci-dns.service" or outcome == "completed"
                else "not_recorded"
            )
    return latest


def job_execution_evidence(
    unit: dict[str, object], *, timer: dict[str, object] | None = None,
) -> dict[str, object]:
    """Read-only service evidence, including unloaded oneshots and prior boots.

    A service invocation is not proof of a timer dispatch. Only systemd's
    best-effort trigger metadata reported by an invocation can establish that
    narrower fact. Receipt policy and current protection remain separate.
    """
    name = str(unit.get("unit", ""))
    rows, journal_state = _journal_history(name)
    history = _journal_job(name, rows)
    current = _job_result(unit)
    current_invocation = _identity(unit.get("invocation_id"))
    current_exit = _job_time(unit.get("last_exited"))
    journal_at = history.get("observed_timestamp")
    different_invocation = bool(history and current_invocation
                                and current_invocation != history.get("invocation_id"))
    unrecorded_current = different_invocation and current_exit is None
    use_properties = current in {"failed", "running_or_active"} or unrecorded_current or (
        current == "success_recorded" and (
            not history or (current_invocation and current_invocation != history.get("invocation_id")
                            and current_exit is not None and isinstance(journal_at, (int, float))
                            and current_exit > journal_at)
        )
    )
    selected = dict(history) if history and not use_properties else {
        "state": current, "invocation_id": current_invocation,
        "observed_timestamp": current_exit, "boot_id": _boot_id(),
        "dispatch": "not_established", "release": None,
    }
    if unrecorded_current and current not in {"failed", "running_or_active"}:
        selected["state"] = "not_recorded"
    if name == "vaultwarden-oci-dns.service" and use_properties and current == "success_recorded":
        # An exit-zero DNS service can be a deliberate lock/transient deferral.
        selected["state"] = "not_recorded"
    timestamp = selected.get("observed_timestamp")
    age = (
        int(_now() - timestamp) if isinstance(timestamp, (int, float)) and 0 < timestamp <= _now() else None
    )
    current_boot, recorded_boot = _boot_id(), selected.get("boot_id")
    try:
        installed = cli.load_versions().version
    except cli.VersionsError:
        installed = None
    release = selected.get("release")
    return {
        **unit, "state": selected.get("state", current),
        "source": "journal" if history and not use_properties else "systemd_properties",
        "journal": journal_state,
        "invocation_id": selected.get("invocation_id"),
        "observed_at": datetime.fromtimestamp(timestamp, timezone.utc).isoformat()
        if isinstance(timestamp, (int, float)) and age is not None else None,
        "age_seconds": age,
        "freshness": "unknown" if age is None else "stale" if age > _JOB_MAX_AGE.get(name, 0) else "current",
        "boot_scope": "not_established" if not recorded_boot or not current_boot
        else "current_boot" if recorded_boot == current_boot else "previous_boot",
        "dispatch": selected.get("dispatch", "not_established"),
        "timer_last_trigger": timer.get("last_trigger") if timer else None,
        "release": release,
        "source_relevance": "not_established" if not release or not installed
        else "current_release" if release == installed else "different_release",
        "policy_relevance": "not_established",
        "latest_journal": {
            key: history.get(key) for key in ("state", "invocation_id", "boot_id", "dispatch", "release")
        } if history else None,
    }


def _job_evidence(payload: dict[str, object]) -> dict[str, object]:
    jobs: dict[str, object] = {}
    timers = payload.get("timers")
    for timer in timers if isinstance(timers, list) else []:
        if not isinstance(timer, dict) or not isinstance(timer.get("unit"), str):
            continue
        trigger = {
            "unit": timer.get("trigger_unit"),
            "load_state": timer.get("trigger_load_state"),
            "active_state": timer.get("trigger_active_state"),
            "result": timer.get("trigger_result"),
            "last_exited": timer.get("trigger_last_exited"),
            "last_started": timer.get("trigger_last_started"),
            "invocation_id": timer.get("trigger_invocation_id"),
        }
        trigger_name = timer.get("trigger_unit")
        if isinstance(trigger_name, str):
            jobs[trigger_name] = job_execution_evidence(trigger, timer=timer)
        auxiliaries = timer.get("auxiliary_units")
        for unit in auxiliaries if isinstance(auxiliaries, list) else []:
            if isinstance(unit, dict) and isinstance(unit.get("unit"), str):
                jobs[unit["unit"]] = job_execution_evidence(unit)
    return jobs


def backup_freshness_evidence(
    config: runtime.RuntimeConfig | None, storage_ok: bool,
    *, paths: recovery.RecoveryPaths | None = None,
) -> dict[str, object]:
    """Read at most one small local receipt; never run rclone or probe a provider.

    The caller establishes storage before inspecting persistent state. This is
    also the narrow observation used by scheduled health; it shares the existing
    36-hour classification and exact saved-destination matching with the UI.
    """
    paths = paths or recovery.RecoveryPaths()
    remote = config.offsite_remote if config is not None else None
    policy = "unknown" if config is None else "offsite_enabled" if remote else "local_only"
    unknown = {"state": "unknown", "verified_at": None}
    receipts = {"local": unknown, "offsite": unknown}
    if storage_ok:
        state: dict[str, object] = {"schema_version": 1, "state_error": True}
        try:
            descriptor = os.open(paths.state_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                info = os.fstat(descriptor)
                if stat.S_ISREG(info.st_mode) and info.st_size <= 65536:
                    raw = os.read(descriptor, 65537)
                    decoded = recovery._decode_state(raw) if len(raw) <= 65536 else None
                    if isinstance(decoded, dict):
                        state = decoded
            finally:
                os.close(descriptor)
        except FileNotFoundError:
            state = {"schema_version": 1}
        except (OSError, ValueError, UnicodeError, RecursionError, recovery.RecoveryError):
            pass
        receipts = recovery.backup_receipt_evidence(remote, paths, state=state)
    local = _receipt_status(receipts["local"])
    offsite_history = _receipt_status(receipts["offsite"])
    if config is None or not storage_ok:
        offsite_state = "unknown"
    elif remote is None:
        offsite_state = "local_only"
    elif offsite_history.get("state") == "never_verified":
        offsite_state = "never_verified"
    elif offsite_history.get("matches_destination") is True:
        offsite_state = str(offsite_history["state"])
    elif offsite_history.get("state") in {"current", "stale"}:
        offsite_state = "never_verified"
    else:
        offsite_state = "unknown"
    return {
        "policy": policy, "destination": remote, "local": local,
        "offsite": {"state": offsite_state, "historical_receipt": offsite_history},
        "freshness_seconds": _RECOVERY_WARN_AGE,
        "remote_current_presence": "not_established", "offline_decryption": "not_established",
    }


def _backup_evidence(
    config: runtime.RuntimeConfig | None, storage_ok: bool, jobs: dict[str, object],
) -> dict[str, object]:
    evidence = backup_freshness_evidence(config, storage_ok)
    remote, policy = evidence["destination"], evidence["policy"]
    destination_state = "not_configured" if policy == "local_only" else "not_established"
    if storage_ok and remote:
        ok, _ = recovery.rclone_local_diagnostics(remote)
        destination_state = "configured_locally" if ok else "not_established"
    job = _object(jobs.get("vaultwarden-oci-backup.service"))
    return {
        **evidence,
        "destination_state": destination_state,
        "destination_connectivity": "not_established",
        "scheduled_job": job.get("state", "unknown"),
        "scheduled_job_dispatch": job.get("dispatch", "not_established"),
    }


def _notification_evidence(
    config: runtime.RuntimeConfig | None, payload: dict[str, object], storage_ok: bool,
) -> dict[str, object]:
    history = dict(_object(payload.get("notification"))) if storage_ok else {"state": "unknown"}
    if config is None:
        route = "unknown"
    elif config.notification_provider is None:
        route = "not_configured"
    elif all(_check_status(payload, check) == "PASS" for check in ("notification.provider", "notification.api_secret")):
        route = "configured"
    else:
        route = "attention"
    smtp = (
        "configured"
        if config is not None and _check_status(payload, "secrets.decrypt") == "PASS"
        else "not_established"
    )
    return {
        "application_smtp": smtp,
        "smtp_delivery": "not_established",
        "operational_route": route,
        "delivery_history": history,
        "history_provider_match": (
            notification.history_provider_match(config.notification_provider, history)
            if route == "configured" and config is not None else "not_established"
        ),
        "current_route_delivery": "not_established",
    }


# Keep the legacy timer exit contract separate from execution evidence.
_REQUIRED_JOBS = tuple(unit.removesuffix(".timer") + ".service" for unit in TIMER_UNITS) + tuple(
    auxiliary for units in TIMER_AUXILIARY_UNITS.values() for auxiliary in units
)


def _automation_evidence(payload: dict[str, object], jobs: dict[str, object]) -> dict[str, object]:
    automation = _object(payload.get("automation"))
    enabled = _object(automation.get("target")).get("enabled")
    persistence = (
        "persistent" if enabled == "enabled" else "runtime_only" if enabled == "enabled-runtime"
        else "disabled" if enabled in {"disabled", "masked", "masked-runtime", "static"} else "unknown"
    )
    timers = payload.get("timers")
    rows = {row.get("unit"): row for row in timers if isinstance(row, dict)} if isinstance(timers, list) else {}
    masked = [name for name in TIMER_UNITS if _object(rows.get(name)).get("enabled") in {"masked", "masked-runtime"}]
    states = {name: _object(jobs.get(name)).get("state", "unknown") for name in _REQUIRED_JOBS}
    failed = [name for name, state in states.items() if state in {"failed", "blocked"}]
    stale = [name for name in _REQUIRED_JOBS if _object(jobs.get(name)).get("freshness") == "stale"]
    pending = [name for name, state in states.items() if state not in {"success_recorded", "failed", "blocked"}
               or state == "success_recorded" and _object(jobs.get(name)).get("freshness") != "current"]
    return {
        "activation": automation.get("overall", "UNKNOWN"),
        "boot_persistence": persistence,
        "masked_timers": masked,
        "execution": "failed" if failed else "not_established" if pending else "success_recorded",
        "failed_jobs": failed, "unverified_jobs": pending,
        "stale_jobs": stale,
        "previous_boot_jobs": [name for name in _REQUIRED_JOBS
                               if _object(jobs.get(name)).get("boot_scope") == "previous_boot"],
        "timer_dispatch_not_established": [name for name in _REQUIRED_JOBS
                                           if _object(jobs.get(name)).get("dispatch") != "timer_reported"],
        "source_unbound_jobs": [name for name in _REQUIRED_JOBS
                                if _object(jobs.get(name)).get("source_relevance") != "current_release"],
    }


def automation_command(*, machine: bool = False) -> int:
    """Present activation and recorded execution without changing any unit."""
    snapshot = automation_snapshot()
    payload = {"automation": snapshot, "timers": snapshot["timers"]}
    jobs = _job_evidence(payload)
    execution = _automation_evidence(payload, jobs)
    boot = job_execution_evidence(_systemd_properties(_BOOT_UNIT))
    activation_ready = (
        execution["activation"] == "PASS" and execution["boot_persistence"] == "persistent"
        and not execution["masked_timers"]
    )
    overall = (
        "FAIL" if not activation_ready or execution["execution"] == "failed"
        else "PASS" if execution["execution"] == "success_recorded" else "HOLD"
    )
    report = {
        "schema_version": 1, **snapshot, "overall": overall,
        "activation": snapshot["overall"], "jobs": jobs, "execution": execution, "boot": boot,
        "current_runtime_protection": "not_established", "current_provider_state": "not_established",
    }
    if machine:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Required automation: {overall}")
        target = _object(snapshot.get("target"))
        print(f"Target: {target.get('active_state', 'unknown')}; boot persistence={execution['boot_persistence']}")
        for timer in snapshot["timers"]:
            print(f"[{timer.get('health', 'UNKNOWN')}] {timer['unit']}: "
                  f"{timer.get('active_state', 'unknown')}; enabled={timer.get('enabled', 'unknown')}; "
                  f"next={timer.get('next') or '-'}")
        print("Recorded service execution:")
        for name in _REQUIRED_JOBS:
            row = _object(jobs.get(name))
            print(f"  {name}: {row.get('state', 'unknown')}; freshness={row.get('freshness', 'unknown')}; "
                  f"source={row.get('source', 'not_established')}; boot={row.get('boot_scope', 'not_established')}; "
                  f"dispatch={row.get('dispatch', 'not_established')}; "
                  f"source relevance={row.get('source_relevance', 'not_established')}; "
                  f"observed={row.get('observed_at') or '-'}")
        print(f"Optional Worker boot reconciliation: enabled={boot.get('enabled', 'unknown')}; "
              f"{boot.get('state', 'unknown')}; freshness={boot.get('freshness', 'unknown')}; "
              f"source={boot.get('source', 'not_established')}; boot={boot.get('boot_scope', 'not_established')}")
        print("Service history does not establish current runtime protection or provider state; use Doctor and readiness.")
        print("A service run alone does not prove timer dispatch. timer_reported is systemd's best-effort trigger evidence.")
    return 0 if overall == "PASS" else 1


def _operational_classification(
    payload: dict[str, object], backup: dict[str, object], guard: dict[str, str],
    mail: dict[str, object], config: runtime.RuntimeConfig | None,
    automation_evidence: dict[str, object],
    boot: dict[str, object] | None = None,
) -> dict[str, object]:
    storage_state = _object(payload.get("storage")).get("state")
    runtime_state = _object(payload.get("runtime")).get("overall")
    doctor_state = _object(payload.get("doctor")).get("overall")
    if storage_state not in {"ok", "warning"}:
        return {"state": "CRITICAL", "reason": "dedicated storage is not verified; persistent evidence cannot be trusted"}
    if guard["state"] != "absent":
        return {"state": "RECOVERY REQUIRED", "reason": guard["detail"]}
    checks = _object(payload.get("doctor")).get("checks")
    failed = [str(row.get("id")) for row in checks if isinstance(row, dict) and row.get("status") == "FAIL"] if isinstance(checks, list) else []
    if failed or doctor_state == "FAIL" or runtime_state not in {"running", "stopped"}:
        return {"state": "CRITICAL", "reason": "doctor or runtime reports failure or unavailable state"
                + (": " + ", ".join(failed) if failed else "")}
    missing = [check for check in _REQUIRED_FOUNDATIONS if _check_status(payload, check) != "PASS"]
    if runtime_state == "stopped":
        if config is None or any(check in missing for check in ("config.toml", "runtime.paths", "secrets.custody", "secrets.decrypt")):
            return {"state": "SETUP INCOMPLETE", "reason": "stopped stack with unestablished setup foundations; intent is unknown"}
        return {"state": "MAINTENANCE / STOPPED", "reason": "services are stopped; administrator intent is unknown"}
    attention: list[str] = []
    if config is None or missing or doctor_state not in {"PASS", "WARN"}:
        attention.append("required foundations not established: " + (", ".join(missing) or "configuration or diagnostics"))
    if automation_evidence.get("activation") != "PASS":
        attention.append("required automation is not healthy")
    if automation_evidence.get("boot_persistence") != "persistent" or automation_evidence.get("masked_timers"):
        attention.append("persistent boot automation is not established")
    if automation_evidence.get("execution") != "success_recorded":
        attention.append("required service execution needs attention")
    if _object(backup.get("local")).get("state") != "current":
        attention.append("current verified local backup receipt is not established")
    if backup.get("scheduled_job") == "failed":
        attention.append("scheduled backup service reported failure")
    if backup.get("policy") == "offsite_enabled" and (
        _object(backup.get("offsite")).get("state") != "current"
        or backup.get("destination_state") != "configured_locally"
    ):
        attention.append("configured offsite protection needs attention")
    update = _object(payload.get("update"))
    if update.get("check_state") != "current" or update.get("available"):
        attention.append("update check needs attention")
    if mail.get("operational_route") == "attention" or (
        mail.get("operational_route") == "configured"
        and (
            _object(mail.get("delivery_history")).get("state") != "success"
            or mail.get("history_provider_match") != "matches_configured_provider"
        )
    ):
        attention.append("operational notifications need attention")
    if boot is not None and boot.get("state", _job_result(boot)) in {"failed", "blocked"}:
        attention.append("CrowdSec boot reconciliation reported failure")
    if payload.get("reboot_required") or storage_state == "warning":
        attention.append("host maintenance or disk usage needs attention")
    return {
        "state": "ATTENTION" if attention else "OPERATIONAL",
        "reason": "; ".join(attention) if attention else "required observed operations are healthy; external evidence is separate",
    }


def operational_snapshot(payload: dict[str, object]) -> dict[str, object]:
    """Add policy-aware, read-only evidence; never change the legacy status exit."""
    storage_ok = _object(payload.get("storage")).get("state") in {"ok", "warning"}
    config = _config_snapshot()
    jobs = _job_evidence(payload)
    backup = _backup_evidence(config, storage_ok, jobs)
    guard = (
        update_guard.status_snapshot()
        if storage_ok else {"state": "unknown", "detail": "dedicated storage is not verified"}
    )
    mail = _notification_evidence(config, payload, storage_ok)
    boot = job_execution_evidence(_systemd_properties(_BOOT_UNIT))
    automation = _automation_evidence(payload, jobs)
    return {
        **_operational_classification(payload, backup, guard, mail, config, automation, boot),
        "automation": automation,
        "backup": backup,
        "update_guard": guard,
        "notification": mail,
        "jobs": jobs,
        "crowdsec": {
            "boot_reconciliation": boot,
            "worker": edge.worker_invocation_snapshot() if storage_ok else {
                "invocation_observed": None, "fail_open_confirmation": "not_established",
            },
        },
        "maintenance_intent": "unknown",
    }


def status_payload() -> dict[str, object]:
    storage_state = _storage_status()
    storage_ok = storage_state.get("state") in {"ok", "warning"}
    runtime_overall, service_rows = runtime.status()
    doctor_checks = cli.doctor_checks() if storage_ok else cli.doctor_checks(persistent_state_verified=False)
    if not storage_ok:
        doctor_checks = [check for check in doctor_checks if check.check_id != "storage.dedicated"]
    if not any(check.check_id == "storage.dedicated" for check in doctor_checks):
        storage_check = cli.DoctorCheck(
            "storage.dedicated",
            "PASS" if storage_state.get("state") != "failure" else "FAIL",
            "dedicated production storage is mounted and verified" + (f" (transport={storage_state['transport']})" if storage_state.get("transport") in {"local", "iscsi"} else "")
            if storage_state.get("state") != "failure"
            else str(storage_state.get("error", "dedicated storage is not ready")),
        )
        insert_at = next(
            (i + 1 for i, check in enumerate(doctor_checks) if check.check_id == "runtime.paths"),
            len(doctor_checks),
        )
        doctor_checks.insert(insert_at, storage_check)
    automation = automation_snapshot()
    timers = automation["timers"]
    assert isinstance(timers, list)
    failed_timers = [str(row["unit"]) for row in timers if isinstance(row, dict) and row.get("health") != "PASS"]
    payload = {
        "schema_version": 1,
        "runtime": {"overall": runtime_overall, "services": service_rows},
        "doctor": cli.doctor_payload(doctor_checks),
        "storage": storage_state,
        "recovery": _recovery_status() if storage_ok else [
            {"kind": kind, "state": "unknown", "verified_at": "-", "location": "-", "age_seconds": None, "stale": True}
            for kind in ("local", "offsite")
        ],
        "rclone": _check(doctor_checks, "recovery.rclone"),
        "edge": _doctor_group(doctor_checks, "edge."),
        "crowdsec": _doctor_group(doctor_checks, "crowdsec."),
        "admin": _check(doctor_checks, "edge.admin.protection"),
        "timers": timers,
        "automation": {
            "overall": automation["overall"],
            "target": automation["target"],
            "healthy": automation["healthy"],
            "expected": automation["expected"],
        },
        "failed_timers": failed_timers,
        "notification": dict(notification.status_row()) if storage_ok else {
            "kind": "notification", "state": "unknown", "transport": "-", "detail": "dedicated storage is not verified",
        },
        "update": _update_status(storage_ok=storage_ok),
        "reboot_required": Path("/var/run/reboot-required").exists(),
    }
    payload["operational"] = operational_snapshot(payload)
    return payload


def status_command() -> int:
    payload = status_payload()
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 1 if payload["doctor"]["overall"] == "FAIL" or payload["automation"]["overall"] == "FAIL" else 0


# Explicit readiness only: never add TLS requests to the periodic health service.
_REQUIRED_FOUNDATIONS = (
    "host.os", "host.architecture", "config.toml", "versions.toml",
    "runtime.docker", "runtime.compose", "runtime.paths", "storage.dedicated",
    "secrets.custody", "secrets.decrypt", "notification.catalog",
    "edge.caddy.trusted_proxy", "edge.admin.protection", "edge.caddy.health",
    "edge.cloudflare.cidrs", "edge.cloudflare.iptables",
    "crowdsec.engine", "crowdsec.hub", "crowdsec.firewall", "crowdsec.cloudflare",
)


def _local_https(config: runtime.RuntimeConfig, admin: dict[str, object]) -> dict[str, str]:
    """One bounded, unauthenticated loopback HTTPS probe; not ingress proof."""
    if admin.get("status") != "PASS":
        return {"status": "UNKNOWN", "message": "admin policy is not established"}
    host = config.domain
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        return {"status": "UNKNOWN", "message": "configured hostname is invalid"}
    admin_code = "404" if "disabled" in str(admin.get("message", "")).lower() else "401"
    for endpoint, expected in (("/", "200"), ("/api/config", "200"), ("/admin/", admin_code)):
        argv = [
            "curl", "-q", "--noproxy", "*", "--proto", "=https",
            "--cacert", "/etc/ssl/certs/ca-certificates.crt",
            "--resolve", f"{host}:443:127.0.0.1",
            "--connect-timeout", "3", "--max-time", "5",
            "--silent", "--output", "/dev/null", "--write-out", "%{http_code}",
            f"https://{host}{endpoint}",
        ]
        try:
            response = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=8)
        except (OSError, subprocess.TimeoutExpired):
            return {"status": "UNKNOWN", "message": "bounded loopback HTTPS probe unavailable or timed out"}
        if response.returncode != 0:
            return {"status": "UNKNOWN", "message": f"loopback TLS/HTTPS not verified ({endpoint})"}
        if response.stdout.strip() != expected:
            return {"status": "FAIL", "message": f"unexpected local HTTPS response ({endpoint})"}
    return {"status": "PASS", "message": "loopback HTTPS root, API and unauthenticated admin boundary verified"}


def readiness_payload() -> dict[str, object]:
    """Assess local foundations without applying configuration or testing providers."""
    payload = status_payload()
    operational = _object(payload.get("operational"))
    storage_ok = _object(payload.get("storage")).get("state") in {"ok", "warning"}
    checks = _object(payload.get("doctor")).get("checks")
    by_id = {
        row["id"]: row for row in checks if isinstance(row, dict) and isinstance(row.get("id"), str)
    } if isinstance(checks, list) else {}
    required = [
        dict(by_id.get(check_id, {"id": check_id, "status": "UNKNOWN", "message": "required check unavailable"}))
        for check_id in _REQUIRED_FOUNDATIONS
    ]
    runtime_ok = _object(payload.get("runtime")).get("overall") == "running"
    guard = _object(operational.get("update_guard"))
    backup = _object(operational.get("backup"))
    local = _object(backup.get("local"))
    auto = _object(operational.get("automation"))
    config = _config_snapshot() if storage_ok and runtime_ok and guard.get("state") == "absent" else None
    tls = (
        _local_https(config, _object(payload.get("admin")))
        if config is not None else {"status": "UNKNOWN", "message": "verified storage, valid config and running stack required"}
    )
    doctor_overall = _object(payload.get("doctor")).get("overall")
    required.extend((
        {"id": "diagnostics.overall", "status": "PASS" if doctor_overall in {"PASS", "WARN"} else "FAIL" if doctor_overall == "FAIL" else "UNKNOWN",
         "message": "doctor aggregate must be available without failures"},
        {"id": "runtime.running", "status": "PASS" if runtime_ok else "FAIL", "message": "running stack required"},
        {"id": "update.guard", "status": "PASS" if guard.get("state") == "absent" else "FAIL", "message": guard.get("detail", "guard not established")},
        {"id": "automation.required", "status": "PASS" if auto.get("activation") == "PASS" else "FAIL", "message": "active target and required timers"},
        {"id": "automation.persistence", "status": "PASS" if auto.get("boot_persistence") == "persistent" and not auto.get("masked_timers") else "FAIL", "message": "persistent target enablement and unmasked timers required"},
        {"id": "automation.execution", "status": "PASS" if auto.get("execution") == "success_recorded" else "FAIL" if auto.get("execution") == "failed" else "UNKNOWN", "message": "required service completion records; includes independent DNS service"},
        {"id": "recovery.local_receipt", "status": "PASS" if local.get("state") == "current" else "FAIL" if local.get("state") == "failed" else "WARN", "message": "current local receipt and recorded file size; no fresh cryptographic verification"},
        {"id": "https.loopback", **tls},
    ))
    if not storage_ok:
        required = [row if row["id"] != "storage.dedicated" else {
            "id": "storage.dedicated", "status": "FAIL", "message": "dedicated storage is not verified",
        } for row in required]
    # Include every real doctor failure even if it belongs to an optional feature.
    required.extend(dict(row) for key, row in by_id.items() if key not in _REQUIRED_FOUNDATIONS and row.get("status") == "FAIL")
    mail = _object(operational.get("notification"))
    recommended = [
        {"id": "recovery.offsite", "state": _object(backup.get("offsite")).get("state", "unknown"),
         "destination_state": backup.get("destination_state", "not_established"),
         "destination_connectivity": "not_established"},
        {"id": "notification.operational", "state": mail.get("operational_route", "unknown")},
        {"id": "update.check", "state": _object(payload.get("update")).get("check_state", "unknown")},
        {"id": "crowdsec.boot_reconciliation",
         "state": _object(_object(operational.get("crowdsec")).get("boot_reconciliation")).get("state", "unknown"),
         "enablement": _object(_object(operational.get("crowdsec")).get("boot_reconciliation")).get("enabled", "unknown")},
    ]
    statuses = {row.get("status") for row in required}
    if _object(payload.get("doctor")).get("overall") == "FAIL":
        statuses.add("FAIL")
    return {
        "schema_version": 1,
        "overall": "FAIL" if "FAIL" in statuses else "PASS" if statuses == {"PASS"} else "HOLD",
        "scope": "local_machine_foundations_only",
        "operational": operational,
        "required": required,
        "recommended": recommended,
        "administrator_attestations": [
            {"id": item, "state": "not_established"} for item in (
                "offline_identity_custody", "off_host_recovery_kit", "smtp_mailbox_receipt", "restore_drill",
            )
        ],
        "external_verification": [
            {"id": item, "state": "not_established"} for item in (
                "public_https", "non_cloudflare_origin_denial", "provider_network_policy", "current_remote_object", "current_provider_fail_open",
            )
        ],
        "deployment_approval": "not_established",
    }


def readiness_command(*, machine: bool = False) -> int:
    payload = readiness_payload()
    if machine:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"Local machine readiness: {payload['overall']} (not deployment approval)")
        for row in payload["required"]:
            print(f"[{row['status']}] {row['id']}: {row['message']}")
        for row in payload["recommended"]:
            print(f"RECOMMENDED: {row['id']}: {row['state']}")
        for key in ("administrator_attestations", "external_verification"):
            for row in payload[key]:
                print(f"NOT ESTABLISHED: {row['id']}")
    return 0 if payload["overall"] == "PASS" else 1


def _known_secret_values() -> tuple[list[str], str | None]:
    try:
        config = runtime.load_config()
        values = secrets.load(config.offline_recovery_recipient)
    except (runtime.RuntimeConfigError, secrets.SecretsError, OSError) as exc:
        return [], str(exc)
    known = sorted(
        (value for value in values.values() if len(value) >= _MIN_EXACT_SECRET_LENGTH),
        key=len,
        reverse=True,
    )
    if any(len(value) < _MIN_EXACT_SECRET_LENGTH for value in values.values()):
        return known, (
            "one or more configured secret values are too short for safe exact-value journal redaction; "
            "journal collection is disabled for this support bundle"
        )
    return known, None


def redact(text: str, known: Sequence[str] = ()) -> str:
    redacted = text
    for value in known:
        redacted = redacted.replace(value, "[REDACTED]")
    for pattern in _REDACTIONS:
        if pattern.groups >= 2:
            redacted = pattern.sub(
                lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]",
                redacted,
            )
        else:
            redacted = pattern.sub("[REDACTED]", redacted)
    return redacted


def _bounded_journal() -> str:
    result = cli.run_command(
        [
            "journalctl",
            "--no-pager",
            "--since=-24 hours",
            "--lines=500",
            "-u",
            "vaultwarden-oci.service",
            "-u",
            "vaultwarden-oci-health.service",
            "-u",
            "vaultwarden-oci-backup.service",
            "-u",
            "vaultwarden-oci-maintenance.service",
            "-u",
            "vaultwarden-oci-update-check.service",
        ]
    )
    return (result.stdout + ("\n" + result.stderr if result.stderr else ""))[:512_000]


def _versions_text() -> str:
    vwctl = Path(__file__).resolve().parents[1] / "vwctl"
    result = cli.run_command([str(vwctl), "versions"])
    return result.stdout if result.ok else f"versions unavailable: {result.kind}\n"


def _support_output(output: Path | None) -> Path:
    if SUPPORT_ROOT.is_symlink():
        raise OperationsError(f"support runtime path must not be a symlink: {SUPPORT_ROOT}")
    SUPPORT_ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(SUPPORT_ROOT, 0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if output is None:
        final = SUPPORT_ROOT / f"vaultwarden-oci-support-{stamp}.tar.gz"
    else:
        final = output if output.is_absolute() else Path.cwd() / output
        if final.parent.is_symlink() or not final.parent.is_dir():
            raise OperationsError(f"support-bundle output parent must be an existing directory: {final.parent}")
    if final.exists() or final.is_symlink():
        raise OperationsError(f"support-bundle output already exists; refusing overwrite: {final}")
    return final


def support_bundle(output: Path | None = None) -> Path:
    if os.geteuid() != 0:
        raise OperationsError("support-bundle must run as root")
    final = _support_output(output)
    known, secret_error = _known_secret_values()
    with tempfile.TemporaryDirectory(prefix="vwoci-support-", dir=str(SUPPORT_ROOT)) as directory:
        root = Path(directory)
        status = status_payload()
        payloads: dict[str, str] = {
            "status.json": json.dumps(status, indent=2, sort_keys=True) + "\n",
            "doctor.json": json.dumps(status["doctor"], indent=2, sort_keys=True) + "\n",
            "timers.json": json.dumps(status["timers"], indent=2, sort_keys=True) + "\n",
            "versions.txt": _versions_text(),
            "systemd-failed.txt": cli.run_command(["systemctl", "--failed", "--no-pager"]).stdout,
            "disk.txt": cli.run_command(["df", "-h", str(storage.STATE_ROOT)]).stdout,
        }
        if secret_error is None:
            payloads["journal.txt"] = _bounded_journal()
        else:
            payloads["journal-omitted.txt"] = (
                "Recent journal output was omitted because configured secret values could not be safely prepared "
                "for exact-value redaction. Structured diagnostics remain included.\n"
            )
        for name, content in payloads.items():
            path = root / name
            path.write_text(redact(content, known), encoding="utf-8")
            os.chmod(path, 0o600)

        descriptor, temp_name = tempfile.mkstemp(
            prefix=f".{final.name}.", suffix=".tmp", dir=str(final.parent)
        )
        os.close(descriptor)
        temporary = Path(temp_name)
        try:
            with tarfile.open(temporary, "w:gz") as archive:
                for path in sorted(root.iterdir()):
                    archive.add(path, arcname=path.name, recursive=False)
            os.chmod(temporary, 0o600)
            durability.fsync_file(temporary)
            try:
                os.link(temporary, final, follow_symlinks=False)
            except FileExistsError as exc:
                raise OperationsError(f"support-bundle output already exists; refusing overwrite: {final}") from exc
            except OSError as exc:
                raise OperationsError(f"cannot publish support bundle {final}: {exc}") from exc
            durability.fsync_file_and_parent(final)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"PASS: sanitized support bundle created: {final}")
    return final
