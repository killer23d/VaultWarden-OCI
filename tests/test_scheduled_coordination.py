"""Real flock boundaries and bounded existing-job orchestration."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from fixture_recovery_state import journal_probe
from vaultwarden_oci import cli, dns_publication, edge, offsite, recovery, runtime, scheduling, storage, update_cli, update_guard

ROOT = Path(__file__).resolve().parents[1]
LOCK = cli.mutation_lock


@contextmanager
def held_elsewhere(path: Path):
    child = subprocess.Popen(
        [sys.executable, "-B", "-c",
         "import sys; from pathlib import Path; "
         "from vaultwarden_oci.cli import mutation_lock; "
         "lock=mutation_lock(Path(sys.argv[1])); lock.__enter__(); "
         "print('held', flush=True); sys.stdin.readline(); lock.__exit__(None,None,None)",
         str(path)],
        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert child.stdout is not None
        if child.stdout.readline().strip() != "held":
            raise AssertionError("test lock holder did not start")
        yield child
    finally:
        if child.poll() is None:
            child.terminate()
        child.communicate(timeout=5)


def release(child):
    assert child.stdin is not None
    child.stdin.write("release\n")
    child.stdin.flush()


class MutationCoordinationTests(unittest.TestCase):
    def test_nested_owner_retains_exclusion_until_outer_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with LOCK(path, allow_nested=True):
                with LOCK(path):
                    pass
                outcome = []

                def other_thread():
                    try:
                        with LOCK(path):
                            outcome.append("incorrectly acquired")
                    except cli.LockBusyError:
                        outcome.append("excluded")

                thread = threading.Thread(target=other_thread)
                thread.start()
                thread.join(timeout=2)
                self.assertEqual(outcome, ["excluded"])
            with LOCK(path):
                pass

    def test_default_lock_refuses_same_process_nested_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with LOCK(path):
                for requested in (False, True):
                    with self.subTest(inner_opt_in=requested), self.assertRaises(cli.LockBusyError):
                        with LOCK(path, allow_nested=requested):
                            self.fail("inner caller granted itself the outer owner's lock")
            with LOCK(path):
                pass

    def test_fork_child_never_inherits_permission_or_unlocks_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with LOCK(path, allow_nested=True):
                pid = os.fork()
                if pid == 0:
                    try:
                        with LOCK(path):
                            os._exit(4)
                    except cli.LockBusyError:
                        os._exit(0)
                    except BaseException:
                        os._exit(5)
                _, result = os.waitpid(pid, 0)
                self.assertEqual(os.waitstatus_to_exitcode(result), 0)
                # A child close must not issue LOCK_UN on the parent's flock.
                outcome = []

                def attempt():
                    try:
                        with LOCK(path):
                            outcome.append(False)
                    except cli.LockBusyError:
                        outcome.append(True)

                thread = threading.Thread(target=attempt)
                thread.start()
                thread.join(timeout=2)
                self.assertEqual(outcome, [True])

    def test_wait_acquires_once_after_another_process_releases(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with held_elsewhere(path) as holder:
                timer = threading.Timer(0.12, release, args=(holder,))
                timer.start()
                try:
                    calls = []
                    with LOCK(path, wait_seconds=2):
                        calls.append("one mutation")
                    self.assertEqual(calls, ["one mutation"])
                finally:
                    timer.join(timeout=2)

    def test_timeout_and_interruption_do_not_execute_or_unlock_holder(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with held_elsewhere(path):
                with self.assertRaises(cli.LockBusyError):
                    with LOCK(path, wait_seconds=0.02):
                        self.fail("executed after a timed-out wait")
                with mock.patch.object(cli.time, "sleep", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        with LOCK(path, wait_seconds=1):
                            self.fail("executed after interruption")
                with self.assertRaises(cli.LockBusyError):
                    with LOCK(path):
                        self.fail("another owner was unlocked")
            with LOCK(path):
                pass

    def test_replaced_lock_and_invalid_wait_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            for wait in (-1, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    with LOCK(path, wait_seconds=wait):
                        self.fail("invalid wait")
            with LOCK(path, allow_nested=True):
                path.unlink()
                path.touch(mode=0o600)
                with self.assertRaises(RuntimeError):
                    with LOCK(path):
                        self.fail("reused a different inode")

    def test_waiter_refuses_replaced_inode_after_holder_releases(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with held_elsewhere(path) as holder:
                waiting = threading.Event()
                results = []
                original_sleep = time.sleep

                def observed_sleep(seconds):
                    waiting.set()
                    original_sleep(seconds)

                def waiter():
                    try:
                        with LOCK(path, wait_seconds=2):
                            results.append("incorrectly executed")
                    except RuntimeError:
                        results.append("refused replacement")

                with mock.patch.object(cli.time, "sleep", side_effect=observed_sleep):
                    thread = threading.Thread(target=waiter)
                    thread.start()
                    self.assertTrue(waiting.wait(timeout=1))
                    # The waiter already opened the original inode. A newly
                    # published path is a different lock domain; acquiring the
                    # old inode after release must not authorize any mutation.
                    path.unlink()
                    path.touch(mode=0o600)
                    with LOCK(path):
                        release(holder)
                        thread.join(timeout=3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(results, ["refused replacement"])


class ScheduledJobsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "lock"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.output = io.StringIO()
        self.stack.enter_context(redirect_stdout(self.output))
        self.stack.enter_context(redirect_stderr(self.output))
        self.stack.enter_context(mock.patch.object(cli, "mutation_lock", partial(LOCK, self.path)))
        self.stack.enter_context(mock.patch.object(scheduling.os, "geteuid", return_value=0))
        self.storage = self.stack.enter_context(mock.patch.object(storage, "verify"))
        self.guard = self.stack.enter_context(mock.patch.object(update_guard, "load", return_value=None))
        self.journal = Path(self.directory.name) / "restore-transaction.json"
        self.stack.enter_context(journal_probe(self.journal))
        self.config = self.stack.enter_context(mock.patch.object(runtime, "load_config", return_value=SimpleNamespace()))
        self.release = self.stack.enter_context(mock.patch.object(scheduling, "_selected_release", return_value="candidate"))

    def marker(self):
        lines = self.output.getvalue().splitlines()
        return json.loads([line.removeprefix("VWOCI_JOB ") for line in lines if line.startswith("VWOCI_JOB ")][-1])

    def test_backup_reads_latest_saved_policy_after_wait_and_runs_once(self):
        config = SimpleNamespace(offline_recovery_recipient="age1-test", offsite_remote="old:folder",
                                 local_retention_days=0, remote_retention_days=0)
        self.config.return_value = config
        verified = SimpleNamespace(artifact=Path("/test/verified.vwrec"), sha256="a" * 64)
        with (held_elsewhere(self.path) as holder,
              mock.patch.object(recovery, "create_recovery", return_value=verified) as backup,
              mock.patch.object(recovery, "apply_retention", return_value=((), ()))):
            def change_policy_then_release():
                config.offsite_remote = "new:folder"
                release(holder)
            timer = threading.Timer(0.12, change_policy_then_release)
            timer.start()
            try:
                self.assertEqual(scheduling.main(["backup"]), 0)
            finally:
                timer.join(timeout=2)
        backup.assert_called_once_with("age1-test", remote="new:folder", require_current_remote=True)
        self.assertEqual(self.marker()["outcome"], "completed")

    def test_post_wait_storage_guard_and_invalid_policy_block_backup(self):
        for boundary in ("storage", "guard", "config", "release"):
            with self.subTest(boundary=boundary), held_elsewhere(self.path) as holder:
                self.storage.side_effect = None
                self.guard.return_value = None
                self.config.side_effect = None
                self.release.side_effect = None

                def change_then_release():
                    if boundary == "storage":
                        self.storage.side_effect = storage.StorageError("changed mount")
                    elif boundary == "guard":
                        self.guard.return_value = {"recovery_required": True}
                    elif boundary == "config":
                        self.config.side_effect = runtime.RuntimeConfigError("invalid policy")
                    else:
                        self.release.side_effect = scheduling.SchedulingError("selection changed")
                    release(holder)

                timer = threading.Timer(0.12, change_then_release)
                timer.start()
                try:
                    with mock.patch.object(offsite, "backup") as backup:
                        self.assertEqual(scheduling.main(["backup"]), 1)
                        backup.assert_not_called()
                finally:
                    timer.join(timeout=2)
                self.assertEqual(self.marker()["outcome"], "blocked")

    def test_backup_timeout_is_nonzero_and_never_a_skipped_success(self):
        with (held_elsewhere(self.path),
              mock.patch.dict(scheduling.LOCK_WAIT_SECONDS, backup=0.02),
              mock.patch.object(offsite, "backup") as backup):
            self.assertEqual(scheduling.main(["backup"]), 1)
        backup.assert_not_called()
        self.storage.assert_not_called()
        self.assertEqual(self.marker()["outcome"], "blocked")

    def test_backup_failure_is_never_retried(self):
        with mock.patch.object(offsite, "backup", side_effect=offsite.OffsiteError("upload failed")) as backup:
            self.assertEqual(scheduling.main(["backup"]), 1)
        backup.assert_called_once_with(override=None)
        self.assertEqual(self.marker()["outcome"], "failed")

    def test_manual_service_execution_does_not_invent_timer_dispatch(self):
        with mock.patch.object(offsite, "backup", return_value=0), mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(scheduling.main(["backup"]), 0)
        self.assertNotIn("trigger_unit", self.marker())
        with (mock.patch.object(offsite, "backup", return_value=0),
              mock.patch.dict(os.environ, {"TRIGGER_UNIT": "vaultwarden-oci-backup.timer"})):
            self.assertEqual(scheduling.main(["backup"]), 0)
        self.assertEqual(self.marker()["trigger_unit"], "vaultwarden-oci-backup.timer")

    def test_completed_status_cannot_hide_stopped_or_degraded_runtime(self):
        for state in ("stopped", "degraded", "unavailable"):
            with (self.subTest(state=state), mock.patch.object(cli, "main", return_value=0),
                  mock.patch.object(runtime, "status", return_value=(state, []))):
                self.assertEqual(scheduling.main(["health"]), 1)
                self.assertEqual(self.marker()["outcome"], "failed")

    def test_health_waits_for_intentional_quiescence_but_not_for_real_failure(self):
        for resumed in ("running", "degraded", "stopped"):
            with self.subTest(resumed=resumed), held_elsewhere(self.path) as holder:
                state = ["degraded"]
                observations = []

                def observe():
                    observations.append(state[0])
                    return state[0], []

                def finish_owned_operation():
                    state[0] = resumed
                    release(holder)

                timer = threading.Timer(0.12, finish_owned_operation)
                timer.start()
                try:
                    with (mock.patch.object(cli, "main", return_value=0),
                          mock.patch.object(runtime, "status", side_effect=observe)):
                        self.assertEqual(scheduling.main(["health"]), 0 if resumed == "running" else 1)
                finally:
                    timer.join(timeout=2)
                # The pre-existing backup/update/lifecycle lock protects its
                # temporary pause. Once released, genuine residual failure is
                # observed exactly once and is never broadly retried away.
                self.assertEqual(observations, [resumed])

    def test_health_never_observes_guarded_refresh_and_sees_persistent_failure(self):
        for ending in ("success", "failed", "interrupted"):
            with self.subTest(ending=ending):
                guarded = threading.Event()
                finish = threading.Event()
                policy_active = [True]
                observations = []
                results = {}

                def refresh():
                    policy_active[0] = False
                    guarded.set()
                    if not finish.wait(timeout=3):
                        raise AssertionError("refresh test timed out")
                    if ending == "interrupted":
                        raise KeyboardInterrupt
                    if ending == "failed":
                        raise edge.EdgeError("policy refresh failed closed")
                    policy_active[0] = True
                    return SimpleNamespace(source="test", ipv4=("test",), ipv6=("test",))

                original = cli.main

                def command(args):
                    if args == ["status"]:
                        observations.append(policy_active[0])
                        return 0 if policy_active[0] else 1
                    return original(args)

                with (mock.patch.object(edge, "refresh_origin_policy", side_effect=refresh),
                      mock.patch.object(cli, "main", side_effect=command),
                      mock.patch.object(update_cli, "_doctor_command", return_value=0),
                      mock.patch.object(runtime, "status", return_value=("running", []))):
                    maintenance = threading.Thread(target=lambda: results.update(maintenance=scheduling.main(["maintenance"])))
                    health = threading.Thread(target=lambda: results.update(health=scheduling.main(["health"])))
                    maintenance.start()
                    self.assertTrue(guarded.wait(timeout=2))
                    health.start()
                    time.sleep(0.03)
                    self.assertEqual(observations, [])
                    finish.set()
                    maintenance.join(timeout=3)
                    health.join(timeout=3)
                self.assertFalse(maintenance.is_alive())
                self.assertFalse(health.is_alive())
                self.assertEqual(observations, [ending == "success"])
                self.assertEqual(results["health"], 0 if ending == "success" else 1)
                self.assertEqual(results["maintenance"], {"success": 0, "failed": 1, "interrupted": 130}[ending])

    def test_independent_dns_waits_for_health_lock_even_when_health_fails(self):
        state = dns_publication.DNSState("vault.example.com", "8.8.8.8", "8.8.8.8", True, "record")
        original = cli.main
        for health_code in (0, 1):
            with self.subTest(health_code=health_code):
                entered, finish, attempted = threading.Event(), threading.Event(), threading.Event()
                results = {}

                def command(args):
                    if args == ["status"]:
                        entered.set()
                        if not finish.wait(timeout=3):
                            raise AssertionError("health test timed out")
                        return health_code
                    return original(args)

                def lock(path=self.path, **kwargs):
                    if kwargs.get("wait_seconds") == dns_publication._TIMER_LOCK_WAIT_SECONDS:
                        attempted.set()
                    return LOCK(self.path, **kwargs)

                with (mock.patch.object(cli, "mutation_lock", side_effect=lock),
                      mock.patch.object(cli, "main", side_effect=command),
                      mock.patch.object(runtime, "status", return_value=("running", [])),
                      mock.patch.object(dns_publication, "TIMER_STATE_PATH", self.path.parent / "dns-state.json"),
                      mock.patch.object(dns_publication, "_context",
                                        return_value=(state.domain, state.public_ipv4, "test-token", "zone")) as context,
                      mock.patch.object(dns_publication, "inspect_state", return_value=state) as provider):
                    health = threading.Thread(target=lambda: results.update(health=scheduling.main(["health"])))
                    dns = threading.Thread(target=lambda: results.update(dns=original(["dns", "update", "--timer"])))
                    health.start()
                    try:
                        self.assertTrue(entered.wait(timeout=2))
                        dns.start()
                        self.assertTrue(attempted.wait(timeout=2))
                        context.assert_not_called()
                        provider.assert_not_called()
                    finally:
                        finish.set()
                        health.join(timeout=3)
                        if dns.ident is not None:
                            dns.join(timeout=3)
                    self.assertFalse(health.is_alive())
                    self.assertFalse(dns.is_alive())
                    self.assertEqual(results, {"health": health_code, "dns": 0})
                    context.assert_called_once()
                    provider.assert_called_once()
                    self.assertIn("PASS: DNS already current:", self.output.getvalue())

    def test_dns_timeout_is_deferred_and_interactive_still_refuses(self):
        state_path = self.path.parent / "dns-state.json"
        with (held_elsewhere(self.path),
              mock.patch.object(cli, "mutation_lock",
                                side_effect=lambda path=self.path, **kw: LOCK(self.path, **kw)) as lock,
              mock.patch.object(dns_publication, "TIMER_STATE_PATH", state_path),
              mock.patch.object(dns_publication, "_TIMER_LOCK_WAIT_SECONDS", 0.02),
              mock.patch.object(dns_publication, "_context") as context):
            self.assertEqual(cli.main(["dns", "update", "--timer"]), 0)
            self.assertIn("SKIP: DNS synchronization deferred", self.output.getvalue())
            self.assertEqual(lock.call_args.kwargs["wait_seconds"], 0.02)
            self.assertEqual(cli.main(["dns", "update"]), 1)
            self.assertEqual(lock.call_args.kwargs["wait_seconds"], 0)
            context.assert_not_called()
            self.storage.assert_not_called()
            self.guard.assert_not_called()
            self.assertFalse(state_path.exists())

    def test_dns_revalidates_storage_guard_source_and_config_after_wait(self):
        for boundary in ("storage", "guard", "release", "config"):
            with self.subTest(boundary=boundary), held_elsewhere(self.path) as holder:
                self.storage.side_effect = None
                self.guard.return_value = None
                self.release.side_effect = None
                self.config.side_effect = None

                def invalidate_then_release():
                    if boundary == "storage":
                        self.storage.side_effect = storage.StorageError("changed mount")
                    elif boundary == "guard":
                        self.guard.return_value = {"recovery_required": True}
                    elif boundary == "release":
                        self.release.side_effect = scheduling.SchedulingError("selection changed")
                    else:
                        self.config.side_effect = runtime.RuntimeConfigError("invalid config")
                    release(holder)

                with (mock.patch.object(cli, "mutation_lock",
                                        side_effect=lambda path=self.path, **kw: LOCK(self.path, **kw)),
                      mock.patch.object(dns_publication, "TIMER_STATE_PATH", self.path.parent / "dns-state.json"),
                      mock.patch.object(dns_publication, "_context") as context):
                    timer = threading.Timer(0.12, invalidate_then_release)
                    timer.start()
                    try:
                        self.assertEqual(cli.main(["dns", "update", "--timer"]), 1)
                    finally:
                        timer.join(timeout=2)
                    context.assert_not_called()

    def test_unchanged_systemd_failure_routes_and_wait_budgets(self):
        for job, execution in (("health", 120), ("maintenance", 180), ("backup", 7200)):
            unit = (ROOT / f"systemd/vaultwarden-oci-{job}.service").read_text()
            directives = dict(line.split("=", 1) for line in unit.splitlines() if "=" in line and not line.startswith("#"))
            self.assertEqual(directives["OnFailure"], "vaultwarden-oci-notify@%n.service")
            self.assertGreaterEqual(int(directives["TimeoutStartSec"]), scheduling.LOCK_WAIT_SECONDS[job] + execution)
        dns_unit = (ROOT / "systemd/vaultwarden-oci-dns.service").read_text()
        directives = dict(line.split("=", 1) for line in dns_unit.splitlines() if "=" in line and not line.startswith("#"))
        self.assertEqual(directives["OnFailure"], "vaultwarden-oci-notify@%n.service")
        self.assertGreaterEqual(int(directives["TimeoutStartSec"]), dns_publication._TIMER_LOCK_WAIT_SECONDS + 90)


if __name__ == "__main__":
    unittest.main()
