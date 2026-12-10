"""Bounded automatic alerts over the existing notification and systemd owners.

This is suppression metadata, not a queue. Health observes local receipts and
requests the existing notify template after releasing its mutation lock. That
process re-observes the facts and sends at most one message through the unchanged
transport owner. No dashboard visit, new timer, provider read or retry loop is
needed for backup freshness observation.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shlex
import stat
import subprocess
import sys
import time
from pathlib import Path

from . import automation, cli, durability, install, notification, operations, runtime, secrets, storage
from .troubleshooting import Issue, backup_issues

STATE_PATH = Path("/var/lib/vaultwarden-oci/state/alerts.json")
LOCK_PATH = install.RUNTIME_ROOT / "alerts.lock"
REMINDER_SECONDS = 24 * 3600
BACKUP_EVENT = "backup-freshness"
_BACKUP_IDS = {"backup.local", "backup.offsite", "backup.policy"}
_UNIT_IDS = {name: "unit." + name.removeprefix("vaultwarden-oci-").removesuffix(".service")
             for name in operations._JOB_MAX_AGE}
_KEYS = _BACKUP_IDS | set(_UNIT_IDS.values())
_SEVERITY = {"INFO": 0, "WARNING": 1, "CRITICAL": 2}


class AlertError(RuntimeError):
    pass


def _selected() -> str:
    source = Path(__file__).resolve().parents[1]
    if source.parent == install.RELEASES_DIR and install.CURRENT_LINK.resolve(strict=True) != source:
        raise AlertError("Selected release changed; reopen the current vwctl before notification.")
    return str(source)


def _verify_storage() -> None:
    # Bound the complete subprocess portion of this local verification, not
    # each command independently. Existing storage identity rules are unchanged.
    deadline = time.monotonic() + 2

    def run(argv):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise storage.StorageError("storage verification budget expired")
        try:
            result = subprocess.run(argv, check=False, capture_output=True, text=True,
                                    stdin=subprocess.DEVNULL, timeout=remaining)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise storage.StorageError("bounded storage verification failed") from exc
        return storage.CommandResult(tuple(argv), result.returncode, result.stdout, result.stderr)

    storage.verify(runner=run)


def _binding() -> tuple[str, str]:
    return _selected(), automation.configuration_identity()


def _recheck(expected: tuple[str, str]) -> None:
    _verify_storage()
    if _binding() != expected:
        raise AlertError("Selected source, configuration or credentials changed; notification was not completed.")


def _parent(*, create: bool = False) -> None:
    if create:
        STATE_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = STATE_PATH.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise AlertError("Alert state directory ownership is unsafe; inspect it before retrying.")


def _load(now: float) -> dict[str, dict[str, object]]:
    try:
        _parent()
        fd = os.open(STATE_PATH, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_size > 65536):
            raise AlertError("Alert suppression state is unsafe; inspect its ownership, mode and size.")
        raw = os.read(fd, 65537)
    finally:
        os.close(fd)
    try:
        value = json.loads(raw) if len(raw) <= 65536 else None
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise AlertError("Alert suppression state is invalid; no delivery was assumed.") from exc
    if (not isinstance(value, dict) or set(value) != {"schema_version", "issues"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or not isinstance(value["issues"], dict) or not set(value["issues"]) <= _KEYS):
        raise AlertError("Alert suppression state has an unsupported schema.")
    for row in value["issues"].values():
        if (not isinstance(row, dict)
                or set(row) != {"scope", "severity", "observed_at", "last_attempt", "outcome"}
                or not isinstance(row["scope"], str) or re.fullmatch(r"[0-9a-f]{64}", row["scope"]) is None
                or not isinstance(row["severity"], str) or row["severity"] not in _SEVERITY
                or not isinstance(row["outcome"], str) or row["outcome"] not in {"success", "failure", "incomplete"}
                or any(type(row[key]) not in {int, float} or not math.isfinite(row[key])
                       or not 0 < row[key] <= now for key in ("observed_at", "last_attempt"))
                or row["observed_at"] > row["last_attempt"]):
            raise AlertError("Alert suppression evidence or timestamps are invalid; no successful delivery was assumed.")
    return value["issues"]


def _save(rows: dict[str, dict[str, object]], expected: tuple[str, str]) -> None:
    _recheck(expected)
    _parent(create=True)
    durability.atomic_write(STATE_PATH, (json.dumps(
        {"schema_version": 1, "issues": rows}, sort_keys=True, separators=(",", ":"),
    ) + "\n").encode(), 0o600)


def backup_check_needed() -> bool:
    """Called only after scheduled health's verified-storage locked preflight."""
    config = runtime.load_config()
    if not getattr(config, "notification_provider", None):
        return False
    evidence = operations.backup_freshness_evidence(config, True)
    # Existing metadata also needs a subsequent healthy observation to clear an
    # exception. The notification process validates the file before reading it.
    return bool(backup_issues(evidence)) or STATE_PATH.exists() or STATE_PATH.is_symlink()


def request_backup_check() -> None:
    """Request the existing template without waiting for delivery or holding locks."""
    try:
        result = subprocess.run(
            ["systemctl", "--no-block", "start", f"vaultwarden-oci-notify@{BACKUP_EVENT}.service"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        print("WARN: backup alert observation could not be dispatched; inspect the notification journal.", file=sys.stderr)
        return
    if result.returncode != 0:
        print("WARN: systemd did not accept backup alert observation; inspect the notification journal.", file=sys.stderr)


def _unit_evidence(unit: str, old: dict[str, object] | None, now: float,
                   rows: list[dict[str, object]]) -> tuple[bool, float]:
    """One bounded journal read; a failed invocation alone is not a new episode.

    A genuine completed success after the original failure observation resets
    suppression even when a second failure occurred before the next health poll.
    Default systemd success, a start without completion, and DNS deferral do not.
    """
    latest = operations._journal_job(unit, rows)
    stamp = latest.get("observed_timestamp")
    valid_stamp = type(stamp) in {int, float} and 0 < stamp <= now
    recovered = False
    if old:
        for index, row in enumerate(rows):
            if row.get("_PID") != "1" or row.get("MESSAGE_ID") not in {operations._UNIT_STARTED, operations._UNIT_SUCCESS}:
                continue
            completed = operations._journal_job(unit, rows[:index + 1])
            when = completed.get("observed_timestamp")
            if (completed.get("state") == "success_recorded" and type(when) in {int, float}
                    and old["observed_at"] < when <= now):
                recovered = True
                break
    observed = stamp if valid_stamp and latest.get("state") == "failed" else now
    # The supplied OnFailure event is new negative evidence. A previous journal
    # success cannot cancel it: its corresponding failure may not be flushed to
    # the journal yet. A proven intervening success only resets the old episode.
    return recovered, float(observed)


def _unit_issue(event: str) -> Issue:
    routes = {
        "vaultwarden-oci-backup.service": ("Backup attempt", "backup"),
        "vaultwarden-oci-maintenance.service": ("Scheduled security maintenance", "security"),
        "vaultwarden-oci-dns.service": ("DNS synchronization", "security"),
        "vaultwarden-oci-crowdsec-boot.service": ("Optional Worker boot reconciliation", "security"),
        "vaultwarden-oci-update-check.service": ("Application update discovery", "update"),
    }
    title, guide = routes.get(event, ("Appliance service", "troubleshoot"))
    return Issue(
        _UNIT_IDS.get(event, "unit.unclassified"), "CRITICAL", f"{title} reported failure",
        (f"systemd failure event: {event}.", "This event does not establish current application health or the state of existing recovery points."),
        "The reported operation did not establish successful completion; inspect its current outcome before retrying.",
        f"Review sudo vwctl guide {guide}; inspect sudo journalctl -u {shlex.quote(event)} --no-pager -n 100.",
        "Verify dedicated storage and any recorded recovery guard. Keep existing security controls and recovery points intact.", guide,
    )


def _summary(issues: tuple[Issue, ...]) -> str:
    lines = ["Current local evidence requires administrator review.",
             "No repair, backup, provider change or restart was performed by this notification."]
    for issue in issues:
        lines.extend(("", f"{issue.severity}: {issue.title}", *issue.evidence,
                      f"Impact: {issue.impact}", f"Next action: {issue.next_action}",
                      f"Prerequisites: {issue.prerequisites}"))
    return "\n".join(lines)


def notify(event: str) -> int:
    """The common parsed and installed notify authority; never sends recursively."""
    if not cli._EVENT.fullmatch(event):
        print("FAIL: --event must be a bounded systemd event identifier", file=sys.stderr)
        return 2
    try:
        _verify_storage()
        _selected()
        config = runtime.load_config()
        if not config.notification_provider:
            print("SKIP: operational notifications are not configured")
            return 0
        expected = _binding()
        supported = event == BACKUP_EVENT or event in _UNIT_IDS
        # Only the relevant unit's bounded journal is read, outside the short
        # metadata transaction. No network operation holds either local lock.
        journal = operations._journal_history(event)[0] if event in _UNIT_IDS else []
        with cli.mutation_lock(LOCK_PATH, wait_seconds=5):
            _recheck(expected)
            config = runtime.load_config()
            if not config.notification_provider:
                print("SKIP: operational notifications are not configured")
                return 0
            now = time.time()
            if not math.isfinite(now) or now <= 0:
                raise AlertError("Current time cannot establish alert freshness.")
            state = _load(now) if supported else {}
            original = dict(state)
            observed = now
            if event == BACKUP_EVENT:
                evidence = operations.backup_freshness_evidence(config, True)
                issues = backup_issues(evidence)
                if evidence["local"].get("state") == "current":
                    state.pop("backup.local", None)
                if evidence["policy"] == "local_only" or evidence["offsite"].get("state") == "current":
                    state.pop("backup.offsite", None)
                if evidence["policy"] in {"local_only", "offsite_enabled"}:
                    state.pop("backup.policy", None)
            else:
                issues = (_unit_issue(event),)
                if supported:
                    recovered, observed = _unit_evidence(event, state.get(issues[0].id), now, journal)
                    if recovered:
                        state.pop(issues[0].id, None)
            due: list[Issue] = []
            scopes = {}
            for issue in issues:
                policy = config.offsite_remote if issue.id == "backup.offsite" else "local"
                scopes[issue.id] = hashlib.sha256((expected[1] + "\0" + str(policy)).encode()).hexdigest()
                old = state.get(issue.id)
                if (not supported or old is None or old["scope"] != scopes[issue.id]
                        or _SEVERITY[issue.severity] > _SEVERITY[old["severity"]]
                        or now - old["last_attempt"] >= REMINDER_SECONDS):
                    due.append(issue)
            if not due:
                if state != original:
                    _save(state, expected)
                failed = any(state.get(issue.id, {}).get("outcome") != "success" for issue in issues)
                print(("FAIL: " if failed else "PASS: ") + ("duplicate alert suppressed; previous delivery is incomplete or failed"
                      if failed else "duplicate alert suppressed; no new delivery was attempted" if issues
                      else "observed alert scope is clear; no notification required"))
                return 1 if failed else 0
            _recheck(expected)
            for issue in due:
                old = state.get(issue.id)
                if supported:
                    state[issue.id] = {"scope": scopes[issue.id], "severity": issue.severity,
                                       "observed_at": old["observed_at"] if old and old["scope"] == scopes[issue.id] else observed,
                                       "last_attempt": now, "outcome": "incomplete"}
            if supported:
                # A process interruption after a send must not cause a poll-rate
                # delivery storm. Incomplete never means successfully delivered.
                _save(state, expected)
            reserved = {issue.id: dict(state[issue.id]) for issue in due} if supported else {}
        # Reservation survives an interrupted/failed attempt, suppressing only
        # its own duplicate. A different issue can be reserved and sent now.
        values = secrets.load(config.offline_recovery_recipient)
        _recheck(expected)
        from . import operator_cosmetics

        result = operator_cosmetics._deliver_with_transport_context(
            event_id=event, config=config, values=values,
            subject="[VaultWarden-OCI] " + ("backup protection needs attention" if event == BACKUP_EVENT else f"service failure: {event}"),
            service="Backup protection" if event == BACKUP_EVENT else event,
            event="local backup freshness observation" if event == BACKUP_EVENT else "systemd OnFailure",
            summary=_summary(tuple(due)), checks=("sudo vwctl guide troubleshoot", "sudo vwctl doctor"),
            before_persist=lambda: _recheck(expected),
        )
        if supported:
            with cli.mutation_lock(LOCK_PATH, wait_seconds=5):
                _recheck(expected)
                state = _load(time.time())
                changed = False
                for issue in due:
                    if state.get(issue.id) == reserved[issue.id]:
                        state[issue.id]["outcome"] = "success" if result.outcome == "success" else "failure"
                        changed = True
                if changed:
                    _save(state, expected)
        print(f"{'PASS' if result.outcome == 'success' else 'FAIL'}: operational notification "
              f"provider={result.provider} transport={result.transport} category={result.category}")
        return 0 if result.outcome == "success" else 1
    except (AlertError, cli.LockBusyError, storage.StorageError, runtime.RuntimeConfigError,
            notification.NotificationError, secrets.SecretsError, OSError, ValueError, RuntimeError) as exc:
        detail = str(exc) if isinstance(exc, AlertError) else "local prerequisites, delivery or protected state could not be established; inspect the notification journal and Doctor"
        print(f"FAIL: operational notification could not be completed: {detail}", file=sys.stderr)
        return 1
