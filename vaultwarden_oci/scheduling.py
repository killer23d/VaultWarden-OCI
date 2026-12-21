"""Bounded coordination for the existing systemd health/maintenance/backup jobs.

systemd still owns dispatch and failure notification. This entrypoint runs one
existing owner once, after the global mutation lock becomes available; it does
not retry work, create a queue, or reinterpret lock contention as completion.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from . import restore_transaction
from . import alerts, cli, install, runtime, storage, update_guard

# Existing unit timeouts include these waits plus their execution budgets.
# An overlong update/backup remains an explicit inability to observe/execute,
# and systemd OnFailure remains responsible for the resulting real failure.
LOCK_WAIT_SECONDS = {"health": 180, "maintenance": 180, "backup": 600}


class SchedulingError(RuntimeError):
    pass


def _selected_release() -> str:
    source = Path(__file__).resolve().parents[1]
    if source.parent == install.RELEASES_DIR:
        try:
            current = install.CURRENT_LINK.resolve(strict=True)
        except OSError as exc:
            raise SchedulingError("selected immutable release cannot be verified") from exc
        if current != source:
            raise SchedulingError(
                "selected immutable release changed while this job waited; "
                "no operation was started by the old release; inspect the update outcome"
            )
    return cli.load_versions(source / "versions.toml").version


def _preflight() -> str:
    # All observations occur under the acquired lock. Never read persistent
    # guards or receipts from the root filesystem if the dedicated mount moved.
    storage.verify()
    if restore_transaction.pending() or update_guard.load() is not None:
        raise SchedulingError("update recovery is required; scheduled work is blocked")
    release = _selected_release()
    runtime.load_config()
    return release


def _run(job: str) -> int:
    if job == "backup":
        # The saved offsite/retention policy is loaded here, after waiting.
        # Recovery and retention retain their own validation inside this same
        # lock. A failure is returned once, without producing a second backup.
        return cli.main(["backup"])
    if job == "maintenance":
        from . import update_cli

        code = cli.main(["edge", "refresh"])
        return code if code else update_cli.main(["doctor"])
    code = cli.main(["status"])
    if code:
        return code
    # Human status keeps its historical stopped=0 contract. A scheduled health
    # success requires running services and never blesses an unattended pause.
    overall, _ = runtime.status()
    if overall != "running":
        print("FAIL: scheduled health requires both managed containers running and healthy", file=sys.stderr)
        return 1
    return 0


def _result(job: str, outcome: str, release: str | None) -> None:
    payload: dict[str, object] = {"schema_version": 1, "job": job, "outcome": outcome}
    if release is not None:
        payload["release"] = release
    # systemd reports the triggering timer on supported hosts, on a best-effort
    # basis. Absence does not prove a manual start. The journal reader binds this
    # report to the service invocation and independent manager completion.
    trigger = os.environ.get("TRIGGER_UNIT")
    if trigger == f"vaultwarden-oci-{job}.timer":
        payload["trigger_unit"] = trigger
    print("VWOCI_JOB " + json.dumps(payload, sort_keys=True), flush=True)


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="vwctl scheduled", description="Internal bounded systemd job entrypoint")
    parser.add_argument("job", choices=tuple(LOCK_WAIT_SECONDS))
    args = parser.parse_args(argv)
    release: str | None = None
    started = False
    backup_observation = False
    try:
        if os.geteuid() != 0:
            raise SchedulingError("scheduled jobs require sudo/root")
        wait = LOCK_WAIT_SECONDS[args.job]
        print(f"INFO: scheduled {args.job} allows up to {wait}s for an existing mutation to finish", flush=True)
        with cli.mutation_lock(wait_seconds=wait, allow_nested=True):
            release = _preflight()
            started = True
            code = _run(args.job)
            if args.job == "health":
                try:
                    backup_observation = alerts.backup_check_needed()
                except Exception:
                    print("WARN: bounded backup freshness observation is unavailable; inspect Doctor and the health journal.", file=sys.stderr)
        if backup_observation:
            try:
                alerts.request_backup_check()
            except Exception:
                print("WARN: backup alert dispatch is unavailable; health outcome is unchanged.", file=sys.stderr)
        _result(args.job, "completed" if code == 0 else "failed", release)
        return code
    except KeyboardInterrupt:
        print("FAIL: scheduled operation interrupted; completion is not established", file=sys.stderr)
        _result(args.job, "interrupted", release)
        return 130
    except (cli.LockBusyError, cli.VersionsError, storage.StorageError,
            runtime.RuntimeConfigError, update_guard.UpdateGuardError,
            RuntimeError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        _result(args.job, "failed" if started else "blocked", release)
        return 1
