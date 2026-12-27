"""Operator CLI glue for appliance updates, recovery, and dedicated-storage gates."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from pathlib import Path
from typing import Sequence

from . import cli, host_packages, install, operator_output, storage, update, update_appliance, update_guard
from .update_versions import UpdateError, resolve_pinned_file

RELEASE_ROOT = Path(__file__).resolve().parents[1]

_STORAGE_REQUIRED = {"start", "restart", "backup", "restore", "recovery", "edge", "dns", "crowdsec", "notify", "notification"}
_STORAGE_DOCTOR_ID = "storage.dedicated"
if _STORAGE_DOCTOR_ID not in cli.DOCTOR_CHECK_IDS:
    position = cli.DOCTOR_CHECK_IDS.index("runtime.paths") + 1
    cli.DOCTOR_CHECK_IDS = (
        *cli.DOCTOR_CHECK_IDS[:position],
        _STORAGE_DOCTOR_ID,
        *cli.DOCTOR_CHECK_IDS[position:],
    )


class UI:
    def __init__(self, *, color: bool | None = None) -> None:
        if color is None:
            color = operator_output.color_enabled(sys.stdout)
        self.color = color

    def _line(self, label: str, text: str, code: str) -> None:
        prefix = f"\033[{code}m{label}\033[0m" if self.color else label
        print(f"{prefix} {text}")

    def ok(self, text: str) -> None:
        self._line("PASS", text, "32")

    def warn(self, text: str) -> None:
        self._line("WARN", text, "33")

    def info(self, text: str) -> None:
        self._line("INFO", text, "36")

    def action(self, text: str) -> None:
        self._line("ACTION", text, "34")


def _update_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vwctl update", description="Safe immutable project update")
    commands = parser.add_subparsers(dest="update_command", required=True)
    for name in ("check", "apply", "guide"):
        command = commands.add_parser(name)
        command.add_argument("--source", type=Path, help=argparse.SUPPRESS)
        command.add_argument(
            "--use-latest",
            action="store_true",
            help="developer source override only: freeze currently available upstream component/addon versions",
        )
        if name == "guide":
            command.set_defaults(json=False, yes=False, rollback_identity=None)
            continue
        command.add_argument("--json", action="store_true", help="machine-readable uncolored output")
        if name == "check":
            command.add_argument("--timer", action="store_true", help=argparse.SUPPRESS)
        else:
            command.add_argument("--yes", action="store_true", help="confirm the displayed update plan noninteractively")
            command.add_argument(
                "--rollback-identity",
                type=Path,
                help="explicitly authorize coherent .vwrec+previous-release rollback on post-start failure",
            )
    rollback = commands.add_parser(
        "rollback",
        help="coherently restore a recorded pre-update .vwrec and previous immutable release",
    )
    rollback.add_argument("--recovery-artifact", type=Path, required=True)
    rollback.add_argument("--recovery-sha256", required=True)
    rollback.add_argument("--previous-release", required=True)
    rollback.add_argument(
        "--candidate-release",
        required=True,
        help="failed immutable candidate recorded by update apply",
    )
    rollback.add_argument("--identity", type=Path, required=True)
    rollback.add_argument("--yes", action="store_true")
    rollback.add_argument("--json", action="store_true")
    commands.add_parser(
        "recover", help="review the active recovery guard and choose a secure offline identity interactively",
    ).set_defaults(json=False)
    return parser


def _host_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vwctl host-upgrade", description="Separate Ubuntu host package maintenance")
    commands = parser.add_subparsers(dest="host_command", required=True)
    check = commands.add_parser("check")
    check.add_argument("--json", action="store_true")
    apply = commands.add_parser("apply")
    apply.add_argument("--yes", action="store_true")
    apply.add_argument("--json", action="store_true")
    return parser


def _require_storage(*, machine: bool = False) -> bool:
    try:
        storage.verify()
        return True
    except storage.StorageError as exc:
        if machine:
            print(
                json.dumps(
                    {
                        "schema_version": 1,
                        "error": f"dedicated production storage is not ready: {exc}",
                        "action": (
                            f"restore/mount the filesystem recorded by {storage.HOST_IDENTITY_FILE} "
                            f"at {storage.STATE_ROOT}, then retry"
                        ),
                    },
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
        else:
            print(f"FAIL: dedicated production storage is not ready: {exc}", file=sys.stderr)
            print(
                f"ACTION: restore/mount the filesystem recorded by {storage.HOST_IDENTITY_FILE} "
                f"at {storage.STATE_ROOT}, then retry.",
                file=sys.stderr,
            )
        return False


def _guard_state() -> dict[str, object] | None:
    try:
        return update_guard.load()
    except update_guard.UpdateGuardError as exc:
        raise UpdateError(str(exc)) from exc


def _guard_recovery_command(state: dict[str, object]) -> str | None:
    try:
        binding = update_guard.recovery_binding(state)
    except update_guard.UpdateGuardError:
        return None
    return shlex.join([
        str(install.RELEASES_DIR / binding["candidate_release"] / "vwctl"), "update", "rollback",
        "--recovery-artifact", binding["recovery_artifact"], "--recovery-sha256", binding["recovery_sha256"],
        "--previous-release", binding["previous_release"], "--candidate-release", binding["candidate_release"],
        "--identity", "/path/to/offline-age-identity.txt", "--yes",
    ])


def _guard_guide_command(state: dict[str, object]) -> str | None:
    try:
        binding = update_guard.recovery_binding(state)
    except update_guard.UpdateGuardError:
        return None
    return shlex.join([str(install.RELEASES_DIR / binding["candidate_release"] / "vwctl"), "update", "recover"])


def _guard_error(*, machine: bool) -> bool:
    state = _guard_state()
    if state is None:
        return False
    command = _guard_recovery_command(state)
    guide_command = _guard_guide_command(state)
    message = "coherent update recovery is required before this mutation is allowed"
    if machine:
        payload: dict[str, object] = {
            "schema_version": 1,
            "error": message,
            "recovery_required": True,
        }
        if command is not None:
            payload["recovery_command"] = command
            payload["guided_recovery_command"] = guide_command
        print(json.dumps(payload, sort_keys=True), file=sys.stderr)
    else:
        print(f"FAIL: {message}", file=sys.stderr)
        if command is not None:
            print(f"ACTION: guided recovery: sudo {guide_command}", file=sys.stderr)
            print(f"ACTION: {command}", file=sys.stderr)
        else:
            print("ACTION: use the recorded failed-update recovery instructions before starting or restoring application state", file=sys.stderr)
    return True


def _current_frozen(plan: update.UpdatePlan):
    layout = install.Layout(plan.root.resolve())
    _, _, current = update._current(layout)
    return resolve_pinned_file(current / "versions.toml", machine=plan.frozen.architecture)


def _plan_payload(prepared: update_appliance.PreparedPlan) -> dict[str, object]:
    plan = prepared.plan
    current = _current_frozen(plan)
    return {
        "schema_version": 1,
        "current": {
            "project": plan.current_release,
            "vaultwarden": current.vaultwarden,
            "caddy": current.caddy,
            "caddy_dns_cloudflare": current.caddy_dns_cloudflare,
            "caddy_cloudflare_ip": current.caddy_cloudflare_ip,
            "caddy_combine_ip_ranges": current.caddy_combine_ip_ranges,
            "caddy_ratelimit": current.caddy_ratelimit,
        },
        "candidate": {
            "project": plan.target_release,
            "vaultwarden": plan.frozen.vaultwarden,
            "caddy": plan.frozen.caddy,
            "caddy_dns_cloudflare": plan.frozen.caddy_dns_cloudflare,
            "caddy_cloudflare_ip": plan.frozen.caddy_cloudflare_ip,
            "caddy_combine_ip_ranges": plan.frozen.caddy_combine_ip_ranges,
            "caddy_ratelimit": plan.frozen.caddy_ratelimit,
        },
        "architecture": plan.frozen.architecture,
        "use_latest": prepared.use_latest,
        "available": prepared.available,
        "availability_reason": prepared.availability_reason,
        "already_active": plan.already_active,
        "project_release_tag": prepared.project_release.tag if prepared.project_release else None,
        "project_release_commit": prepared.project_release.proof.commit if prepared.project_release and prepared.project_release.proof else None,
        "project_release_tree": prepared.project_release.proof.tree if prepared.project_release and prepared.project_release.proof else None,
        "project_release_sha256": prepared.project_release.proof.digest if prepared.project_release and prepared.project_release.proof else None,
    }


def _print_plan(prepared: update_appliance.PreparedPlan, ui: UI) -> None:
    payload = _plan_payload(prepared)
    current = payload["current"]
    candidate = payload["candidate"]
    assert isinstance(current, dict) and isinstance(candidate, dict)
    ui.info(f"architecture: {payload['architecture']}")
    if payload["project_release_commit"]:
        ui.info(f"authenticated release commit: {payload['project_release_commit']}")
        ui.info(f"authenticated release tree: {payload['project_release_tree']}")
        ui.info(f"authenticated source SHA-256: {payload['project_release_sha256']}")
    labels = (
        ("project", "VaultWarden-OCI"),
        ("vaultwarden", "Vaultwarden"),
        ("caddy", "Caddy"),
        ("caddy_dns_cloudflare", "xcaddy caddy-dns/cloudflare"),
        ("caddy_cloudflare_ip", "xcaddy cloudflare-ip"),
        ("caddy_combine_ip_ranges", "xcaddy combine-ip-ranges"),
        ("caddy_ratelimit", "xcaddy rate-limit"),
    )
    for key, label in labels:
        before, after = current[key], candidate[key]
        marker = "=" if before == after else "->"
        print(f"  {label}: {before} {marker} {after}")
    if prepared.use_latest:
        ui.warn(
            "--use-latest bypasses the project's tested release pins; this exact resolved snapshot will be frozen for this update."
        )
    if not prepared.available:
        ui.ok(prepared.availability_reason)
        return
    ui.info("rollback boundary: before candidate start, old code/systemd is restored and health-proved automatically")
    ui.info(
        "after candidate start, old code is never launched against possibly-new data; coherent rollback requires the verified pre-update .vwrec plus the previous immutable release"
    )


def _confirm(prompt: str, *, yes: bool) -> bool:
    if yes:
        return True
    if not sys.stdin.isatty():
        print("FAIL: noninteractive operation requires --yes", file=sys.stderr)
        return False
    try:
        return input(prompt).strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def _human_terminal() -> None:
    if os.geteuid() != 0:
        raise UpdateError("guided update operations require root; use sudo vwctl")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise UpdateError("guided update operations require an interactive terminal; use the explicit update CLI for automation")


def _guided_source(*, candidate: str | None = None) -> None:
    """Keep ordinary guides selected; permit only the recorded recovery controller."""
    if RELEASE_ROOT.parent != install.RELEASES_DIR:
        raise UpdateError("use the installed immutable vwctl for guided update operations")
    if candidate is not None:
        # Quarantine deliberately has no current/vwctl. This exception belongs
        # only to update recover, after the active guard has been validated.
        if RELEASE_ROOT != install.RELEASES_DIR / candidate:
            raise UpdateError("use the recorded candidate's vwctl update recover; this source does not own the recovery guard")
        return
    _, _, selected = update._current(install.Layout(Path("/")))
    if selected != RELEASE_ROOT:
        raise UpdateError("selected release changed; reopen the installed vwctl before reviewing an update")
    if not install.VWCTL_LINK.is_symlink() or Path(os.readlink(install.VWCTL_LINK)) != install.CURRENT_LINK / "vwctl":
        raise UpdateError("the installed launcher is not canonical; finish its recorded controller handoff using the same explicit update apply command")


def _guided_update_review(ui: UI) -> bool:
    from . import update_status

    _human_terminal()
    _guided_source()
    if not _require_storage() or _guard_error(machine=False):
        return False
    observed = update_status.snapshot()
    ui.info("Purpose: review one exact application update, its recovery boundary and the interruption to access.")
    ui.info(f"Selected project release: {observed['installed']}")
    ui.info(f"Scheduled check: {observed['check_state']}; age seconds: {observed['check_age_seconds']}")
    if observed["check_state"] == "current":
        ui.info(str(observed.get("availability_reason") or (
            f"candidate recorded at that check: {observed['candidate']}" if observed["available"]
            else "no update recorded at that check"
        )))
    else:
        ui.warn("Scheduled history does not establish current update availability. A fresh lookup may still find no stable project release.")
    ui.info("Discovery reads the release catalog and stages temporary source. It does not update the scheduled-check receipt or apply an update.")
    ui.info("After review, separate consent permits pre-staging, one verified pre-update recovery point and a brief runtime interruption.")
    ui.info("Keep the offline recovery identity or its encrypted credential kit available. Ubuntu packages and reboot remain separate operations.")
    try:
        approved = input("Type REVIEW to discover and review an exact candidate (anything else cancels): ").strip() == "REVIEW"
    except EOFError:
        approved = False
    if not approved:
        ui.action("update review cancelled; no candidate lookup or application change was requested")
        return False
    _guided_source()
    return True


def _recover_interactively(failure: update_appliance.PersistentStateFailure, ui: UI) -> int:
    from . import recovery_ux, runtime

    ui.warn("Coherent rollback replaces application data/config with the recorded pre-update recovery point and selects the previous immutable release.")
    ui.info(f"Previous release: {failure.plan.current_release}; failed candidate: {failure.plan.target_release}")
    ui.info(f"Recovery point: {failure.verified.artifact}; SHA-256: {failure.verified.sha256}")
    ui.warn("Later application changes will be lost. Ubuntu packages and kernel state are outside this rollback.")
    ui.info("The offline identity chooser verifies decryption before final ROLLBACK consent. Original encrypted recovery points and kits are preserved.")
    config = runtime.load_config()
    with recovery_ux.acquire_offline_identity(config.offline_recovery_recipient) as identity:
        if identity is None:
            ui.action("coherent rollback cancelled before mutation; the recovery guard remains in place")
            return 2
        # Key/ZIP entry can take minutes. Recheck the mount before even the
        # temporary plaintext verification workspace touches the data path.
        storage.verify()
        verified = recovery_ux.verify_local(failure.verified.artifact, identity, record=False)
        if (verified.artifact, verified.sha256, verified.size) != (
            failure.verified.artifact, failure.verified.sha256, failure.verified.size
        ):
            raise UpdateError("recorded recovery point changed during offline verification; no rollback requested")
        ui.ok("offline identity decrypted the exact recovery point and its encrypted secrets; no live state has been replaced")
        word = f"ROLLBACK {failure.plan.current_release}"
        try:
            approved = input(f"Type {word} to restore this application state and release (anything else cancels): ").strip() == word
        except EOFError:
            approved = False
        if not approved:
            ui.action("coherent rollback cancelled after verification; the recovery guard remains in place")
            return 2
        # The transaction owner revalidates the exact guard, artifact and
        # selection before staging and again inside its existing mutation lock.
        update_appliance.coherent_rollback(failure, identity)
    ui.ok("pre-update application state and previous immutable release restored; previous stack is healthy")
    ui.action("reopen sudo vwctl menu; review readiness and automation. Historical jobs do not prove execution on the restored source")
    return 0


def _guided_recover(ui: UI) -> int:
    from . import recovery, recovery_ux, runtime, sevenzip_secure

    _human_terminal()
    if not _require_storage():
        return 1
    failure = update_appliance.guarded_failure()
    _guided_source(candidate=failure.plan.target_release)
    try:
        return _recover_interactively(failure, ui)
    except EOFError:
        ui.action("coherent recovery cancelled during identity entry; inspect the recorded guard before retrying")
        return 2
    except (recovery.RecoveryError, recovery_ux.RecoveryUXError, runtime.RuntimeConfigError,
            sevenzip_secure.SevenZipError) as exc:
        raise UpdateError(str(exc)) from exc


def _persistent_payload(
    failure: update_appliance.PersistentStateFailure,
    *,
    rollback_attempted: bool,
    rollback_succeeded: bool,
    rollback_error: str | None = None,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "error": str(failure),
        "possible_persistent_state_change": True,
        "old_code_auto_started": False,
        "services_stopped": failure.services_stopped,
        "recovery_artifact": str(failure.verified.artifact),
        "recovery_sha256": failure.verified.sha256,
        "previous_release": failure.plan.current_release,
        "candidate_release": failure.plan.target_release,
        "recovery_command": update_appliance.recovery_command(failure),
        "rollback_attempted": rollback_attempted,
        "rollback_succeeded": rollback_succeeded,
        "rollback_error": rollback_error,
    }


def _handle_persistent_failure(
    failure: update_appliance.PersistentStateFailure,
    *,
    identity: Path | None,
    ui: UI,
    machine: bool = False,
) -> int:
    if machine:
        if identity is None:
            print(
                json.dumps(
                    _persistent_payload(
                        failure,
                        rollback_attempted=False,
                        rollback_succeeded=False,
                    ),
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
            return 1
        try:
            update_appliance.coherent_rollback(failure, identity)
        except Exception as exc:
            print(
                json.dumps(
                    _persistent_payload(
                        failure,
                        rollback_attempted=True,
                        rollback_succeeded=False,
                        rollback_error=str(exc),
                    ),
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
            return 1
        print(
            json.dumps(
                _persistent_payload(
                    failure,
                    rollback_attempted=True,
                    rollback_succeeded=True,
                ),
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 1

    print(f"FAIL: {failure}", file=sys.stderr)
    print(f"ACTION: {update_appliance.recovery_command(failure)}", file=sys.stderr)
    if identity is not None:
        try:
            update_appliance.coherent_rollback(failure, identity)
            ui.ok("coherent rollback restored pre-update application state and previous immutable code; previous stack is healthy")
            return 1
        except Exception as exc:
            print(f"FAIL: coherent rollback failed: {exc}", file=sys.stderr)
            return 1
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print(
            "ACTION: no data restore was attempted noninteractively; candidate services remain stopped/failed safe for troubleshooting.",
            file=sys.stderr,
        )
        return 1
    try:
        answer = input(
            "Candidate may have changed persistent state. [1] coherent rollback  [2] leave safely stopped for troubleshooting: "
        ).strip()
    except EOFError:
        answer = "2"
    if answer != "1":
        ui.action("services remain safely stopped/failed safe; no destructive data restore was attempted")
        return 1
    try:
        _recover_interactively(failure, ui)
    except Exception as exc:
        print(f"FAIL: coherent rollback failed: {exc}", file=sys.stderr)
    return 1


def _rollback_command(args: argparse.Namespace, ui: UI) -> int:
    if not _require_storage(machine=args.json):
        return 1
    if args.json and not args.yes:
        print(
            json.dumps(
                {"schema_version": 1, "error": "--yes is required with --json update rollback"},
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2
    if not args.json and not _confirm(
        "Restore this exact pre-update .vwrec and previous immutable release now? [y/N]: ",
        yes=args.yes,
    ):
        ui.action("coherent rollback cancelled before data mutation")
        return 2
    failure = update_appliance.reconstruct_failure(
        args.recovery_artifact,
        args.recovery_sha256,
        args.previous_release,
        args.candidate_release,
    )
    update_appliance.coherent_rollback(failure, args.identity)
    if args.json:
        print(
            json.dumps(
                {
                    "schema_version": 1,
                    "result": "rolled_back",
                    "recovery_artifact": str(args.recovery_artifact),
                    "recovery_sha256": args.recovery_sha256,
                    "previous_release": args.previous_release,
                    "candidate_release": args.candidate_release,
                },
                sort_keys=True,
            )
        )
    else:
        ui.ok("pre-update application state and previous immutable release restored; previous stack is healthy")
    return 0


def _no_stable_release_result(args: argparse.Namespace, current: str, ui: UI, reason: str) -> int:
    if args.use_latest:
        if args.json:
            print(json.dumps({"schema_version": 1, "error": "--use-latest requires a published stable VaultWarden-OCI project release"}, sort_keys=True), file=sys.stderr)
        else:
            print("FAIL: --use-latest requires a published stable VaultWarden-OCI project release", file=sys.stderr)
        return 1
    payload = {
        "schema_version": 1,
        "current": {"project": current},
        "candidate": None,
        "available": False,
        "availability_reason": reason,
        "project_release_tag": None,
        "use_latest": False,
    }
    if args.update_command == "check" and getattr(args, "timer", False):
        update_appliance.record_check(
            current=current,
            candidate=None,
            available=False,
            availability_reason=reason,
            error=None,
        )
    if args.json:
        print(json.dumps(payload, sort_keys=True))
    else:
        ui.ok(reason)
    return 0


def _update_command(argv: Sequence[str]) -> int:
    args = _update_parser().parse_args(argv)
    ui = UI(color=False if args.json else None)
    current_for_error = "unknown"
    guided = args.update_command == "guide"
    try:
        if args.update_command == "recover":
            return _guided_recover(ui)
        if guided:
            if not _guided_update_review(ui):
                return 2
            # Keep discovery, plan, consent and apply in this single scope.
            # A second call to update apply would resolve another candidate.
            args.update_command = "apply"
        if args.update_command == "rollback":
            return _rollback_command(args, ui)
        if not _require_storage(machine=args.json):
            return 1
        if args.update_command == "apply" and _guard_error(machine=args.json):
            return 1
        try:
            current_for_error = update._current(install.Layout(Path("/")))[1]
        except Exception:
            pass
        expected_configuration = None
        if guided:
            from . import automation
            expected_configuration = automation.configuration_identity()
        with update_appliance.candidate_source(args.source) as (source, project_release):
            prepared = update_appliance.prepare_plan(
                source,
                project_release=project_release,
                use_latest=args.use_latest,
            )
            payload = _plan_payload(prepared)
            if args.json:
                print(json.dumps(payload, sort_keys=True))
            else:
                _print_plan(prepared, ui)
            if args.update_command == "check":
                if args.timer:
                    update_appliance.record_check(
                        current=prepared.plan.current_release,
                        candidate=prepared.plan.target_release,
                        available=prepared.available,
                        availability_reason=prepared.availability_reason,
                        error=None,
                    )
                return 0
            if not prepared.available:
                return 0
            if guided:
                _guided_source()
                if automation.configuration_identity() != expected_configuration:
                    raise UpdateError("configuration or credentials changed while preparing the plan; review the new state before applying")
                ui.info("Exact image references for this reviewed plan:")
                for pin in (prepared.plan.frozen.vaultwarden_image, prepared.plan.frozen.caddy_builder_image,
                            prepared.plan.frozen.caddy_runtime_image):
                    print(f"  {pin.reference}")
                ui.info("If an existing owner reports a prerequisite, stop and follow that action. A cancelled or failed attempt is not an applied update.")
            if args.json and not args.yes:
                print(
                    json.dumps(
                        {"schema_version": 1, "error": "--yes is required with --json apply"},
                        sort_keys=True,
                    ),
                    file=sys.stderr,
                )
                return 2
            if not args.json and not _confirm(
                "Apply this exact update now? A verified .vwrec will be created before the short maintenance boundary. [y/N]: ",
                yes=args.yes,
            ):
                ui.action("update cancelled before mutation")
                return 2
            if guided:
                _guided_source()
                if automation.configuration_identity() != expected_configuration:
                    raise UpdateError("configuration or credentials changed since consent; review the new state before applying")
                ui.info("Preparing exact content and verified recovery; the transaction owner will health-check the selected release before reporting success.")
            try:
                release = update_appliance.apply_prepared(
                    prepared, **({"expected_configuration": expected_configuration} if guided else {}),
                )
            except update_appliance.PersistentStateFailure as failure:
                return _handle_persistent_failure(
                    failure,
                    identity=args.rollback_identity,
                    ui=ui,
                    machine=args.json,
                )
            if args.json:
                print(
                    json.dumps(
                        {"schema_version": 1, "result": "applied", "release": str(release)},
                        sort_keys=True,
                    )
                )
            else:
                ui.ok(f"activated and health-gated immutable release {release}")
                if guided:
                    ui.action("reopen sudo vwctl menu, then review readiness and automation; completed historical jobs do not establish execution on the new source")
            return 0
    except update_appliance.NoStableProjectRelease as exc:
        return _no_stable_release_result(args, current_for_error, ui, str(exc))
    except (UpdateError, update_guard.UpdateGuardError, install.InstallError, cli.LockBusyError, storage.StorageError, OSError) as exc:
        if args.update_command == "check" and getattr(args, "timer", False):
            try:
                update_appliance.record_check(
                    current=current_for_error,
                    candidate=None,
                    available=False,
                    error=str(exc),
                )
            except Exception:
                pass
        if args.json:
            print(json.dumps({"schema_version": 1, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        else:
            print(f"FAIL: {exc}", file=sys.stderr)
        return 1


def _host_upgrade_command(argv: Sequence[str]) -> int:
    args = _host_parser().parse_args(argv)
    ui = UI(color=False if args.json else None)
    try:
        if args.host_command == "check":
            count, reboot, simulation = update_appliance.host_upgrade_check()
            preview = host_packages.parse_preview(simulation)
            payload = {
                "schema_version": 1,
                "packages_available": count,
                "packages_to_upgrade": preview.upgraded,
                "packages_to_install": preview.added,
                "packages_not_upgraded": preview.held,
                "reboot_required_now": reboot,
                "package_indexes_refreshed": True,
            }
            if args.json:
                print(json.dumps(payload, sort_keys=True))
            else:
                ui.info(f"Ubuntu packages: {preview.upgraded} upgrades, {preview.added} new dependencies, {preview.held} not upgraded")
                print(simulation.rstrip())
                ui.info(f"reboot currently required: {'yes' if reboot else 'no'}")
                ui.warn(
                    "host package changes are separate from the application update transaction; .vwrec cannot roll back apt, kernel, Docker, or other system packages"
                )
            return 0
        if _guard_error(machine=args.json):
            return 1
        if not _require_storage(machine=args.json):
            return 1
        if args.json and not args.yes:
            print(
                json.dumps(
                    {"schema_version": 1, "error": "--yes is required with --json host-upgrade apply"},
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
            return 2
        expected_identity = update_appliance.host_upgrade_identity()
        if not args.json:
            ui.warn("Ubuntu host packages will be upgraded separately from VaultWarden-OCI application code.")
            ui.warn(
                "The verified .vwrec created first can restore application data/config only; it cannot undo apt/kernel/system package changes."
            )
            ui.info("No reboot will be performed automatically.")
            if not _confirm("Apply Ubuntu upgrades including new dependencies (no removals) now? [y/N]: ", yes=args.yes):
                return 2
        verified, reboot = update_appliance.host_upgrade_apply(expected_identity=expected_identity)
        payload = {
            "schema_version": 1,
            "result": "applied",
            "application_recovery_artifact": str(verified.artifact),
            "application_recovery_sha256": verified.sha256,
            "reboot_required": reboot,
            "auto_rebooted": False,
        }
        if args.json:
            print(json.dumps(payload, sort_keys=True))
        else:
            ui.ok(
                f"Ubuntu package upgrade completed; application recovery point: {verified.artifact} sha256={verified.sha256}"
            )
            ui.info(f"reboot required: {'yes' if reboot else 'no'}; the appliance was not rebooted automatically")
            ui.info("Review remaining held or phased packages with sudo vwctl host-upgrade check.")
        return 0
    except (UpdateError, install.InstallError, cli.LockBusyError, storage.StorageError, OSError) as exc:
        if args.json:
            print(json.dumps({"schema_version": 1, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        else:
            print(f"FAIL: {exc}", file=sys.stderr)
        return 1


def _doctor_command(args: Sequence[str]) -> int:
    try:
        identity = storage.verify()
    except (storage.StorageError, OSError) as exc:
        checks = cli.doctor_checks(persistent_state_verified=False)
        storage_check = cli.DoctorCheck(_STORAGE_DOCTOR_ID, "FAIL", str(exc))
    else:
        checks = cli.doctor_checks()
        storage_check = cli.DoctorCheck(
            _STORAGE_DOCTOR_ID,
            "PASS",
            f"dedicated state filesystem UUID={identity.uuid} mounted at {identity.mount} (transport={identity.transport})",
        )
    checks.insert(cli.DOCTOR_CHECK_IDS.index(_STORAGE_DOCTOR_ID), storage_check)
    payload = cli.doctor_payload(checks)
    if "--json" in args:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for check in checks:
            print(f"[{check.status}] {check.check_id}: {check.message}")
        print(f"Overall: {payload['overall']}")
    return 1 if payload["overall"] == "FAIL" else 0


def _versions_command(args: Sequence[str]) -> int:
    code = cli.main(args)
    if code != 0:
        return code
    try:
        frozen = resolve_pinned_file(Path(__file__).resolve().parents[1] / "versions.toml")
    except UpdateError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"architecture {frozen.architecture}")
    for label, pin in (
        ("vaultwarden_image", frozen.vaultwarden_image),
        ("caddy_builder", frozen.caddy_builder_image),
        ("caddy_runtime", frozen.caddy_runtime_image),
    ):
        print(f"{label} {pin.reference}")
    return 0


def _print_top_help() -> int:
    code = cli.main([])
    print(
        "\nEnhanced recovery:\n"
        "  recovery {protection,configure,backup,list,verify,retention,prune,offsite}\n"
        "                                backup evidence, guided policy, verification and retention\n"
        "  restore                       guided TTY picker or explicit restore\n"
        "  recovery-kit export           complete AES-256 credential handoff"
    )
    print(
        "\nSafe project updates:\n"
        "  update guide                  interactively review one exact plan before applying\n"
        "  update check                  discover newest stable project release without mutation\n"
        "  update apply                  pre-stage exact runtime, verify recovery, then activate\n"
        "  update recover                guided recovery bound to the active recorded guard\n"
        "  update rollback               coherent recorded .vwrec + previous-release recovery\n"
        "  update ... --use-latest       developer source override only"
    )
    print(
        "\nSeparate Ubuntu maintenance:\n"
        "  host-upgrade {check,apply}     apt/package maintenance; never claims .vwrec can undo OS changes"
    )
    return code


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["scheduled"]:
        from . import scheduling

        return scheduling.main(args[1:])
    if args[:1] == ["__update-candidate"]:
        from . import update_candidate

        return update_candidate.main(args[1:])
    if not args or args in (["--help"], ["-h"]):
        return _print_top_help()
    if args[0] in {"menu", "guide"}:
        # Opening the console must work on an incomplete or guarded host.
        # Operations chosen inside it re-enter this authoritative CLI and its
        # existing storage, recovery, and consent gates.
        return cli.main(args)
    if args[0] == "doctor":
        if any(flag in args[1:] for flag in ("--help", "-h")):
            return cli.main(args)
        return _doctor_command(args[1:])
    if args[0] == "update":
        return _update_command(args[1:])
    if args[0] == "host-upgrade":
        return _host_upgrade_command(args[1:])

    help_requested = any(flag in args[1:] for flag in ("--help", "-h"))
    if help_requested:
        if args[0] in {"restore", "recovery", "recovery-kit"}:
            from . import recovery_ux

            return recovery_ux.main(args)
        if args[0] == "install":
            return install.main(args[1:])
        return cli.main(args)

    from . import restore_transaction
    if args[0] in {"start", "restart", "restore", "install"} and restore_transaction.pending():
        print("FAIL: ordinary restore transaction unresolved; keep services stopped; "
              "run sudo vwctl recovery reconcile --confirm RECONCILE", file=sys.stderr)
        return 1
    if args[0] in {"start", "restart", "restore", "install"} and _guard_error(machine=False):
        return 1
    if args[0] == "install":
        if not _require_storage():
            return 1
        return install.main(args[1:])
    if args[0] == "versions":
        return _versions_command(args)
    if args[0] in {"restore", "recovery", "recovery-kit"}:
        from . import recovery_ux

        if args[0] in {"restore", "recovery"} and not _require_storage():
            return 1
        return recovery_ux.main(args)
    if args[0] == "crowdsec" and len(args) > 1 and args[1] in {"decisions", "unban", "boot-disable"}:
        return cli.main(args)
    if args[0] in _STORAGE_REQUIRED and not _require_storage():
        return 1
    return cli.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
