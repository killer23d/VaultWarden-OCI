"""Appliance-style project update orchestration built on the immutable updater."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterator, Mapping

from . import (
    cli,
    durability,
    host_packages,
    install,
    notification,
    recovery,
    release_artifact,
    restore_transaction,
    runtime,
    secrets,
    storage,
    update,
    update_guard,
    update_recovery,
    update_unit_migration,
)
from .update_candidate import PRESTART_FAILURE
from .update_versions import (
    RESOLVED_STATE,
    FrozenVersions,
    UpdateError,
    frozen_versions_toml,
    record_frozen,
    resolve_latest,
    resolve_pinned_file,
)

PROJECT_RELEASES_URL = (
    "https://api.github.com/repos/killer23d/VaultWarden-OCI/releases?per_page=100&page={page}"
)
MAX_RELEASE_PAGES = 10
UPDATE_STATE = Path("/var/lib/vaultwarden-oci/state/update-check.json")
MAX_RELEASE_BYTES = 64 * 1024 * 1024
MIN_FREE_BYTES = 1024 * 1024 * 1024
_UPDATE_TIMER = "vaultwarden-oci-update-check.timer"
_APPLICATION_SERVICE = "vaultwarden-oci.service"
_QUARANTINE_TARGET = Path("recovery-required")
_LATEST_MARKER = ".latest."
SOURCE_OVERRIDE_ENV = "VWOCI_SOURCE_OVERRIDE"
NO_STABLE_PROJECT_RELEASE_REASON = "no stable VaultWarden-OCI project release has been published yet"
_SEMVER = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class ProjectRelease:
    tag: str
    tarball_url: str
    published_at: str
    proof: release_artifact.Proof | None = None


@dataclass(frozen=True)
class PreparedPlan:
    plan: update.UpdatePlan
    project_release: ProjectRelease | None
    use_latest: bool
    available: bool = True
    availability_reason: str = ""


class NoStableProjectRelease(UpdateError):
    """The release catalog was read successfully but has no stable candidate."""


class PersistentStateFailure(UpdateError):
    """Candidate may have touched persistent state; data+code rollback is required."""

    def __init__(
        self,
        message: str,
        *,
        plan: update.UpdatePlan,
        verified: recovery.VerifiedRecovery,
        services_stopped: bool,
        recovery_guard_required: bool = False,
    ) -> None:
        super().__init__(message)
        self.plan = plan
        self.verified = verified
        self.services_stopped = services_stopped
        self.recovery_guard_required = recovery_guard_required


Runner = Callable[..., cli.CommandResult]
JsonGetter = Callable[[str], object]
CandidateActivator = Callable[[Path, Path, Runner], None]


def _detail(result: cli.CommandResult) -> str:
    return result.stderr.strip() or result.stdout.strip() or result.kind


def _json_get(url: str) -> object:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "vaultwarden-oci-update"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.geturl() != url or response.status != 200:
                raise UpdateError(f"project release lookup returned HTTP {response.status}")
            raw = response.read(1024 * 1024 + 1)
    except (OSError, TimeoutError) as exc:
        raise UpdateError(f"project release lookup failed: {exc}") from exc
    if len(raw) > 1024 * 1024:
        raise UpdateError("project release lookup response was unexpectedly large")
    try:
        return release_artifact.unique_json(raw)
    except (UnicodeError, ValueError) as exc:
        raise UpdateError("project release lookup returned invalid JSON") from exc


def _stable_from_page(payload: object) -> list[ProjectRelease]:
    """Validate every eligible entry; release publication order is not version order."""
    if not isinstance(payload, list) or len(payload) > 100:
        raise UpdateError("project release lookup returned an invalid release list")
    releases: list[ProjectRelease] = []
    for item in payload:
        if not isinstance(item, dict):
            raise UpdateError("project release lookup returned an invalid release entry")
        # Reject invalid flag representations even on excluded entries. Only
        # explicit booleans can distinguish stable, draft and prerelease.
        if any(key in item and type(item[key]) is not bool for key in ("draft", "prerelease")):
            raise UpdateError("project release lookup returned invalid release eligibility flags")
        if item.get("draft") is True or item.get("prerelease") is True:
            continue
        tag = item.get("tag_name")
        tarball = item.get("tarball_url")
        published = item.get("published_at") or item.get("created_at") or ""
        if not (
            item.get("draft") is False and item.get("prerelease") is False
            and isinstance(tag, str)
            and tag
            and tag.strip() == tag
            and not any(c.isspace() for c in tag)
            and isinstance(tarball, str)
            and tarball == "https://api.github.com/repos/killer23d/VaultWarden-OCI/tarball/" + tag
            and isinstance(published, str)
        ):
            raise UpdateError("project release lookup returned invalid stable release metadata")
        _, prerelease = _parse_semver(tag.removeprefix("v"))
        if prerelease is not None:
            raise UpdateError("project release marked stable has a prerelease version")
        releases.append(ProjectRelease(tag, tarball, published))
    return releases


def _select_newest_stable(releases: list[ProjectRelease]) -> ProjectRelease:
    by_version: dict[tuple[int, int, int], ProjectRelease] = {}
    for release in releases:
        version, _ = _parse_semver(release.tag.removeprefix("v"))
        if version in by_version:
            raise UpdateError("project release catalog contains duplicate stable versions")
        by_version[version] = release
    if not by_version:
        raise NoStableProjectRelease(NO_STABLE_PROJECT_RELEASE_REASON)
    return by_version[max(by_version)]


def select_stable_release(payload: object) -> ProjectRelease:
    """Select the greatest unambiguous stable semantic version in one page."""
    return _select_newest_stable(_stable_from_page(payload))


def latest_project_release(*, getter: JsonGetter = _json_get) -> ProjectRelease:
    """Select the greatest stable version across a complete bounded catalog."""
    releases: list[ProjectRelease] = []
    for page in range(1, MAX_RELEASE_PAGES + 1):
        payload = getter(PROJECT_RELEASES_URL.format(page=page))
        releases.extend(_stable_from_page(payload))
        assert isinstance(payload, list)
        if len(payload) < 100:
            return _select_newest_stable(releases)
    raise UpdateError("project release catalog exceeds the supported pagination bound")


def _download(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "vaultwarden-oci-update"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read(MAX_RELEASE_BYTES + 1)
    except (OSError, TimeoutError) as exc:
        raise UpdateError(f"project release download failed: {exc}") from exc
    if len(raw) > MAX_RELEASE_BYTES:
        raise UpdateError("project release archive exceeds the allowed size")
    return raw


@contextmanager
def candidate_source(
    source: Path | None,
    *,
    getter: JsonGetter = _json_get,
    downloader: Callable[[str], bytes] = _download,
) -> Iterator[tuple[Path, ProjectRelease | None]]:
    """Yield a trusted stable release or an explicitly source-override-gated local tree."""
    if source is not None:
        if os.environ.get(SOURCE_OVERRIDE_ENV) != "1":
            raise UpdateError(
                f"--source is an explicit developer/test override; set {SOURCE_OVERRIDE_ENV}=1"
            )
        root = source.resolve()
        update._validate_source(root)
        if not (root / "vaultwarden_oci/update_candidate.py").is_file():
            raise UpdateError("developer source is missing the candidate-owned update interface")
        yield root, None
        return
    release = latest_project_release(getter=getter)
    raw, proof = release_artifact.authenticate(release.tag, getter, downloader)
    with tempfile.TemporaryDirectory(prefix="vwoci-project-release-") as directory:
        root = release_artifact.materialize(raw, proof, Path(directory))
        update._validate_source(root)
        if not (root / "vaultwarden_oci/update_candidate.py").is_file():
            raise UpdateError("project release is missing the candidate-owned update interface")
        if update.resolve_pinned(root).project_version != release.tag.removeprefix("v"):
            raise UpdateError("authenticated release tag does not match versions.toml")
        release_artifact.predecessors(root)
        yield root, replace(release, proof=proof)


def _base_project_version(release: str) -> str:
    return release.split(_LATEST_MARKER, 1)[0]


def _parse_semver(value: str) -> tuple[tuple[int, int, int], tuple[str, ...] | None]:
    match = _SEMVER.fullmatch(value)
    if match is None:
        raise UpdateError(
            f"project release version {value!r} is not comparable semantic version syntax"
        )
    prerelease = tuple(match.group(4).split(".")) if match.group(4) is not None else None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3))), prerelease


def _compare_prerelease(left: tuple[str, ...] | None, right: tuple[str, ...] | None) -> int:
    if left is None and right is None:
        return 0
    if left is None:
        return 1
    if right is None:
        return -1
    for one, two in zip(left, right):
        if one == two:
            continue
        one_num, two_num = one.isdigit(), two.isdigit()
        if one_num and two_num:
            return 1 if int(one) > int(two) else -1
        if one_num != two_num:
            return -1 if one_num else 1
        return 1 if one > two else -1
    if len(left) == len(right):
        return 0
    return 1 if len(left) > len(right) else -1


def compare_project_versions(left: str, right: str) -> int:
    left_core, left_pre = _parse_semver(left)
    right_core, right_pre = _parse_semver(right)
    if left_core != right_core:
        return 1 if left_core > right_core else -1
    return _compare_prerelease(left_pre, right_pre)


def _recommended_availability(current_release: str, candidate_version: str) -> tuple[bool, str]:
    current_base = _base_project_version(current_release)
    ordering = compare_project_versions(candidate_version, current_base)
    if ordering > 0:
        return True, "newer stable project release"
    if ordering < 0:
        return False, "discovered stable release is older than the installed project release; downgrade refused"
    if _LATEST_MARKER in current_release:
        return (
            False,
            "active --use-latest snapshot is based on this stable project release; returning to its tested pins would be an implicit component downgrade",
        )
    return False, "already at the newest stable project release"


def prepare_plan(
    source_root: Path,
    *,
    project_release: ProjectRelease | None = None,
    use_latest: bool = False,
    root: Path = Path("/"),
    machine: str | None = None,
    runner: Runner = cli.run_command,
) -> PreparedPlan:
    """Create a coherent plan with explicit project applicability before downgrade checks."""
    defer_component_check = use_latest or project_release is not None
    base = update.plan_update(
        source_root,
        root=root,
        machine=machine,
        runner=runner,
        enforce_component_downgrades=not defer_component_check,
    )
    source_frozen = update.resolve_pinned(source_root, machine=machine)
    source_version = source_frozen.project_version
    if project_release is not None:
        normalized = project_release.tag.removeprefix("v")
        if normalized != source_version:
            raise UpdateError(
                f"stable project release tag {project_release.tag!r} does not match its versions.toml project version {source_version!r}"
            )

    if use_latest:
        if project_release is not None:
            raise UpdateError("public --use-latest is disabled by the tested predecessor policy; use pinned releases")
        current_base = _base_project_version(base.current_release)
        if compare_project_versions(source_version, current_base) < 0:
            raise UpdateError(
                "--use-latest candidate is based on an older project release than the installed appliance; downgrade refused"
            )
        frozen = resolve_latest(source_root, machine=machine)
        current_dir = install.Layout(base.root).path(install.INSTALL_ROOT) / base.current_target
        update._reject_component_downgrades(current_dir, frozen)
        plan = update.UpdatePlan(
            source_root=source_root.resolve(),
            root=base.root,
            current_target=base.current_target,
            current_release=base.current_release,
            target_release=frozen.project_version,
            frozen=frozen,
        )
        available = plan.target_release != plan.current_release
        reason = (
            "new exact --use-latest snapshot"
            if available
            else "the exact --use-latest snapshot is already active"
        )
    else:
        plan = base
        if project_release is not None:
            available, reason = _recommended_availability(base.current_release, source_version)
            if available:
                current_dir = install.Layout(base.root).path(install.INSTALL_ROOT) / base.current_target
                update._reject_component_downgrades(current_dir, source_frozen)
                if project_release.proof is None:
                    raise UpdateError("public update requires authenticated release proof")
                release_artifact.verify_source(source_root, project_release.proof)
                available, reason = release_artifact.eligible(
                    source_root, current_dir, base.current_release, source_frozen.architecture
                )
        else:
            available = not plan.already_active
            reason = "developer source differs from active release" if available else "developer source is already active"
    return PreparedPlan(
        plan=plan,
        project_release=project_release,
        use_latest=use_latest,
        available=available,
        availability_reason=reason,
    )


def _tree_bytes(root: Path) -> int:
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise UpdateError(f"candidate release contains an unsafe symlink: {path}")
        if path.is_file():
            total += path.stat().st_size
    return total


def _existing_ancestor(path: Path) -> Path:
    current = path
    while not current.exists() and current != current.parent:
        current = current.parent
    return current


def _disk_space(source_root: Path, layout: install.Layout, *, runner: Runner) -> None:
    required = max(MIN_FREE_BYTES, _tree_bytes(source_root) * 3)
    targets = {
        layout.path(install.INSTALL_ROOT).parent,
        layout.path(install.STATE_ROOT),
    }
    docker = runner(["docker", "info", "--format", "{{.DockerRootDir}}"])
    if not docker.ok:
        raise UpdateError(f"cannot inspect Docker image/build storage: {_detail(docker)}")
    docker_root = docker.stdout.strip()
    if not docker_root or not Path(docker_root).is_absolute():
        raise UpdateError("Docker reported an invalid image/build storage root")
    targets.add(Path(docker_root))
    for target in targets:
        probe = _existing_ancestor(target)
        try:
            free = shutil.disk_usage(probe).free
        except OSError as exc:
            raise UpdateError(f"cannot inspect free disk space at {probe}: {exc}") from exc
        if free < required:
            raise UpdateError(
                f"insufficient free disk space at {probe}: need at least {required} bytes, have {free}"
            )


def _candidate_error(label: str, result: cli.CommandResult) -> UpdateError:
    detail = _detail(result)
    try:
        payload = json.loads(result.stdout)
    except (TypeError, json.JSONDecodeError):
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("error"), str):
        detail = str(payload["error"])
    return UpdateError(f"{label}: {detail}")


def _prepare_candidate_release(exact_source: Path, render_root: Path, *, runner: Runner) -> None:
    result = runner(
        [
            str(exact_source / "vwctl"),
            "__update-candidate",
            "prepare",
            "--versions",
            str(exact_source / "versions.toml"),
            "--render-root",
            str(render_root),
        ],
        cwd=exact_source,
    )
    if not result.ok:
        raise _candidate_error("candidate-owned pre-stage failed", result)


def _activate_candidate_release(release_dir: Path, render_root: Path, runner: Runner) -> None:
    result = runner(
        [
            str(release_dir / "vwctl"),
            "__update-candidate",
            "activate",
            "--versions",
            str(release_dir / "versions.toml"),
            "--render-root",
            str(render_root),
        ],
        cwd=release_dir,
    )
    if result.ok:
        return
    # Only the candidate's explicit PRESTART code proves that runtime start was
    # never attempted. Unknown exits (signal, OOM, crash) are conservatively
    # treated as potentially state-changing so old code is never auto-launched.
    state_change_possible = result.returncode != PRESTART_FAILURE
    detail = _detail(result)
    try:
        payload = json.loads(result.stdout)
    except (TypeError, json.JSONDecodeError):
        payload = None
    if isinstance(payload, dict):
        if isinstance(payload.get("error"), str):
            detail = str(payload["error"])
        if payload.get("state_change_possible") is True:
            state_change_possible = True
    raise update.RuntimeActivationError(detail, state_change_possible=state_change_possible)


def _stop_candidate_locked(release_dir: Path, runner: Runner) -> bool:
    result = runner(
        [str(release_dir / "vwctl"), "__update-candidate", "stop"],
        cwd=release_dir,
    )
    if not result.ok:
        return False
    try:
        payload = json.loads(result.stdout)
    except (TypeError, json.JSONDecodeError):
        return True
    return not isinstance(payload, dict) or payload.get("stopped") is True


def _settle_systemd_stopped(layout: install.Layout, runner: Runner) -> bool:
    """After the updater lock is released, make systemd's service state truthful."""
    if layout.root != Path("/"):
        return True
    stopped = runner(["systemctl", "stop", _APPLICATION_SERVICE])
    active = runner(["systemctl", "is-active", "--quiet", _APPLICATION_SERVICE])
    return stopped.ok and not active.ok


def _start_previous_service(layout: install.Layout, previous: Path, runner: Runner) -> None:
    if layout.root == Path("/"):
        started = runner(["systemctl", "start", _APPLICATION_SERVICE])
        if not started.ok:
            raise UpdateError(f"previous release systemd start failed: {_detail(started)}")
        active = runner(["systemctl", "is-active", "--quiet", _APPLICATION_SERVICE])
        if not active.ok:
            raise UpdateError("previous release systemd service could not be proven active")
        return
    started = runner([str(previous / "vwctl"), "start"], cwd=previous)
    if not started.ok:
        raise UpdateError(f"previous release failed to start after coherent data restore: {_detail(started)}")


def _switch_current(layout: install.Layout, target: Path) -> None:
    """Atomically and durably publish the appliance current-code selection."""
    current = layout.path(install.CURRENT_LINK)
    try:
        durability.atomic_symlink(current, target)
    except OSError as exc:
        raise UpdateError(f"cannot durably publish current release selection {target}: {exc}") from exc


def _quarantine_current(layout: install.Layout) -> None:
    """Fail closed: normal vwctl/systemd start paths resolve to no application code."""
    _switch_current(layout, _QUARANTINE_TARGET)


def _guard_path(layout: install.Layout) -> Path:
    return layout.path(update_guard.RECOVERY_REQUIRED_STATE)


def _checked_recovery_guard(
    path: Path,
    expected: Mapping[str, str],
    *,
    required: bool = False,
) -> dict[str, str] | None:
    """Refuse a missing required guard or a different recorded transaction."""
    try:
        state = update_guard.load(path=path)
        if state is None:
            if required:
                raise UpdateError("the recorded update recovery guard is no longer present")
            return None
        binding = update_guard.recovery_binding(state)
    except update_guard.UpdateGuardError as exc:
        raise UpdateError(str(exc)) from exc
    if binding != expected:
        raise UpdateError("update recovery guard does not match this recovery transaction; refusing to replace it")
    return binding


def _engage_transaction_guard(
    plan: update.UpdatePlan,
    verified: recovery.VerifiedRecovery,
    path: Path,
) -> None:
    update_guard.engage(
        candidate_release=plan.target_release,
        previous_release=plan.current_release,
        recovery_artifact=str(verified.artifact),
        recovery_sha256=verified.sha256,
        path=path,
    )


def _clear_transaction_guard(
    plan: update.UpdatePlan,
    verified: recovery.VerifiedRecovery,
    path: Path,
) -> None:
    """Clear only this transaction's exact guard metadata."""
    state = update_guard.load(path=path)
    if state is None:
        return
    expected = {
        "candidate_release": plan.target_release,
        "previous_release": plan.current_release,
        "recovery_artifact": str(verified.artifact),
        "recovery_sha256": verified.sha256,
    }
    if any(state.get(key) != value for key, value in expected.items()):
        raise UpdateError("update recovery guard changed during the transaction; refusing to clear it")
    update_guard.clear(path=path)


def _current_target(layout: install.Layout) -> Path:
    current = layout.path(install.CURRENT_LINK)
    if not current.is_symlink():
        raise UpdateError(f"installed current release symlink is missing or invalid: {current}")
    target = Path(os.readlink(current))
    if target.is_absolute():
        raise UpdateError(f"installed current release target is unsafe: {target}")
    return target


def _rollback_selection(layout: install.Layout, plan: update.UpdatePlan) -> Path:
    """Accept only the recorded failed candidate, previous release, or quarantine."""
    target = _current_target(layout)
    allowed = {
        Path("releases") / plan.target_release,
        Path("releases") / plan.current_release,
        _QUARANTINE_TARGET,
    }
    if target not in allowed:
        raise UpdateError(
            f"current selection changed outside the recorded update recovery set: {target}"
        )
    return target


def _preflight(
    exact_source: Path,
    plan: update.UpdatePlan,
    render_root: Path,
    *,
    runner: Runner,
) -> runtime.RuntimeConfig:
    if plan.root == Path("/"):
        storage.verify()
    layout = install.Layout(plan.root.resolve())
    update._gate_current(layout, runner)
    config = runtime.load_config()
    secrets.load(config.offline_recovery_recipient, runner=runner)
    _disk_space(exact_source, layout, runner=runner)
    _prepare_candidate_release(exact_source, render_root, runner=runner)
    return config


def _prove_previous(layout: install.Layout, runner: Runner) -> None:
    update._gate_current(layout, runner)


def _start_update_timer(layout: install.Layout, runner: Runner) -> None:
    if layout.root != Path("/"):
        return
    started = runner(["systemctl", "start", _UPDATE_TIMER])
    if not started.ok:
        raise UpdateError(f"update-check timer failed to start: {_detail(started)}")
    active = runner(["systemctl", "is-active", "--quiet", _UPDATE_TIMER])
    if not active.ok:
        raise UpdateError("update-check timer could not be proven active after upgrade")


def _durable_recovery_artifact(verified: recovery.VerifiedRecovery) -> None:
    try:
        durability.fsync_file_and_parent(verified.artifact)
    except OSError as exc:
        raise UpdateError(f"cannot durably commit verified pre-update recovery artifact: {exc}") from exc


def _durable_release(release_dir: Path) -> None:
    try:
        durability.fsync_tree(release_dir)
        durability.fsync_directory(release_dir.parent)
    except OSError as exc:
        raise UpdateError(f"cannot durably commit immutable application release {release_dir}: {exc}") from exc


def _activate_previous_while_guarded(
    controller_release: Path,
    previous_release: Path,
    runner: Runner,
) -> None:
    """Start/prove the restored previous runtime without weakening normal guard checks.

    The hidden candidate-owned interface is already the lock-aware update
    controller.  It can activate the previous release's exact pins while the
    recovery-required guard remains present; normal ``vwctl start`` and systemd
    entrypoints remain blocked until this runtime has passed HTTPS/status/doctor.
    """
    with tempfile.TemporaryDirectory(prefix="vwoci-rollback-runtime-") as directory:
        render_root = Path(directory)
        controller = controller_release / "vwctl"
        versions = previous_release / "versions.toml"
        prepared = runner(
            [
                str(controller),
                "__update-candidate",
                "prepare",
                "--versions",
                str(versions),
                "--render-root",
                str(render_root),
            ],
            cwd=controller_release,
        )
        if not prepared.ok:
            raise _candidate_error("guarded previous-runtime prepare failed", prepared)
        activated = runner(
            [
                str(controller),
                "__update-candidate",
                "activate",
                "--versions",
                str(versions),
                "--render-root",
                str(render_root),
            ],
            cwd=controller_release,
        )
        if not activated.ok:
            raise _candidate_error("guarded previous-runtime activation failed", activated)


def apply_prepared(
    prepared: PreparedPlan,
    *,
    runner: Runner = cli.run_command,
    activator: CandidateActivator = _activate_candidate_release,
    record_path: Path | None = None,
    recovery_creator: Callable[..., recovery.VerifiedRecovery] = recovery.create_recovery,
    expected_configuration: str | None = None,
) -> Path:
    """Prepare while healthy, then mutate under one short appliance lock boundary."""
    plan = prepared.plan
    layout = install.Layout(plan.root.resolve())
    guard_path = _guard_path(layout)
    if layout.root != Path("/") and (
        runner is cli.run_command or activator is _activate_candidate_release
    ):
        raise UpdateError("non-production update roots are test-only; inject test runner and activator")
    if layout.root == Path("/") and os.geteuid() != 0:
        raise UpdateError("vwctl update apply must run as root")

    def revalidate() -> None:
        if restore_transaction.pending(layout.path(restore_transaction.PATH)):
            raise UpdateError("ordinary restore transaction unresolved; reconcile before updating")
        if update_guard.load(path=guard_path) is not None:
            raise UpdateError("coherent update recovery is required; refusing to replace the existing guard")
        if expected_configuration is not None:
            from . import automation
            if automation.configuration_identity() != expected_configuration:
                raise UpdateError("configuration or credentials changed since update review; prepare a fresh plan")

    revalidate()
    current_target, current_release, previous_release = update._current(layout)
    if (current_target, current_release) != (plan.current_target, plan.current_release):
        raise UpdateError("current release changed since update check")
    if not prepared.available:
        return previous_release

    def revalidate_public() -> None:
        if prepared.project_release is None:
            return
        proof = prepared.project_release.proof
        if proof is None or prepared.use_latest:
            raise UpdateError("public update requires authenticated pinned release proof")
        release_artifact.verify_source(plan.source_root, proof)
        pinned = update.resolve_pinned(plan.source_root, machine=plan.frozen.architecture)
        if pinned != plan.frozen or pinned.project_version != prepared.project_release.tag.removeprefix("v"):
            raise UpdateError("public release plan does not match authenticated pins")
        allowed, reason = release_artifact.eligible(
            plan.source_root, previous_release, plan.current_release, plan.frozen.architecture
        )
        if not allowed:
            raise UpdateError(reason)

    revalidate_public()
    if prepared.project_release is not None:
        dependency = runner(["/usr/bin/python3", "-I", "-c", "import yaml"])
        if not dependency.ok:
            raise UpdateError("required installed python3-yaml dependency unavailable; no update attempted")
    versions_text = frozen_versions_toml(plan.frozen)
    with install._frozen_source(plan.source_root, versions_text) as exact_source:
        update._validate_source(exact_source)
        with tempfile.TemporaryDirectory(prefix="vwoci-update-prepared-") as render_directory:
            render_root = Path(render_directory)
            config = _preflight(exact_source, plan, render_root, runner=runner)
            revalidate()
            verified = recovery_creator(config.offline_recovery_recipient, runner=runner)
            if not verified.artifact.is_file() or verified.size <= 0:
                raise UpdateError("verified pre-update recovery did not produce a usable .vwrec artifact")
            _durable_recovery_artifact(verified)
            if recovery._sha256(verified.artifact) != verified.sha256:
                raise UpdateError("verified pre-update recovery digest changed before mutation")
            update._gate_current(layout, runner)

            lock_path = install.ensure_lock_path(layout)
            try:
                with cli.mutation_lock(lock_path):
                    if update._current(layout)[0] != current_target:
                        raise UpdateError("current release changed after pre-update recovery")
                    if plan.root == Path("/"):
                        storage.verify()
                    # Refuse drift before staging or entering rollback cleanup:
                    # another transaction's guard must never be overwritten.
                    revalidate()
                    revalidate_public()
                    # The prior snapshot owner released the lock. Revalidate
                    # the exact recovery bytes under our lock before binding.
                    _durable_recovery_artifact(verified)
                    if recovery._sha256(verified.artifact) != verified.sha256:
                        raise UpdateError("verified recovery point changed before guard publication")
                    snapshot: dict[Path, tuple[bytes, int]] | None = None
                    switched = False
                    state_change_possible = False
                    release_dir: Path | None = None
                    try:
                        release_dir = install.stage_release(exact_source, layout, plan.target_release)
                        _durable_release(release_dir)
                        update._verify_coherent(release_dir, exact_source)
                        # The .vwrec is durable first, then this exact guard is
                        # durably published on /var/lib before /etc or /opt
                        # boot-visible state can change.
                        _engage_transaction_guard(plan, verified, guard_path)
                        snapshot = update_unit_migration.install_units(
                            release_dir,
                            previous_release,
                            layout,
                        )
                        _switch_current(layout, Path("releases") / plan.target_release)
                        switched = True
                        update._daemon_reload(layout, runner)
                        try:
                            activator(release_dir, render_root, runner)
                        except update.RuntimeActivationError as exc:
                            state_change_possible = exc.state_change_possible
                            raise
                        except (Exception, KeyboardInterrupt):
                            # An interrupted/abnormal candidate activation is an
                            # unknown state boundary; fail closed as post-start.
                            state_change_possible = True
                            raise
                        else:
                            state_change_possible = True
                        update._gate_activated(layout, runner)
                        crowdsec = runner(
                            [
                                str(layout.path(install.CURRENT_LINK) / "vwctl"),
                                "crowdsec",
                                "status",
                            ]
                        )
                        if not crowdsec.ok:
                            raise UpdateError(f"activated CrowdSec/origin gate failed: {_detail(crowdsec)}")
                        _start_update_timer(layout, runner)
                        resolved_state = record_path or layout.path(RESOLVED_STATE)
                        record_frozen(plan.frozen, resolved_state)
                        durability.fsync_file_and_parent(resolved_state)
                        _clear_transaction_guard(plan, verified, guard_path)
                        return release_dir
                    except (Exception, KeyboardInterrupt) as exc:
                        if state_change_possible:
                            stopped = (
                                release_dir is not None
                                and _stop_candidate_locked(release_dir, runner)
                            )
                            guard_detail = "recovery-required start guard engaged"
                            try:
                                _engage_transaction_guard(plan, verified, guard_path)
                            except Exception as guard_exc:
                                guard_detail = f"recovery guard failed ({guard_exc}); current quarantined"
                                try:
                                    _quarantine_current(layout)
                                except Exception as quarantine_exc:
                                    guard_detail += f"; quarantine also failed ({quarantine_exc})"
                            action = (
                                f"coherent rollback requires recovery artifact {verified.artifact} "
                                f"sha256={verified.sha256} plus previous release {plan.current_release}"
                            )
                            raise PersistentStateFailure(
                                f"{exc}; old code was not auto-started against possibly-new persistent state; "
                                f"candidate containers {'were stopped and removal was proven' if stopped else 'could not be proven stopped'}; "
                                f"{guard_detail}; {action}",
                                plan=plan,
                                verified=verified,
                                services_stopped=bool(stopped),
                            ) from exc

                        rollback_errors: list[str] = []
                        candidate_target = Path("releases") / plan.target_release
                        current_was_candidate = switched
                        try:
                            current_was_candidate = update._current(layout)[0] == candidate_target
                        except Exception as rollback_exc:
                            # If the pointer cannot be inspected, restoring the
                            # recorded previous target is the safe pre-start action.
                            current_was_candidate = True
                            rollback_errors.append(f"current selection inspection: {rollback_exc}")
                        if current_was_candidate:
                            try:
                                _switch_current(layout, current_target)
                            except Exception as rollback_exc:
                                rollback_errors.append(f"current symlink: {rollback_exc}")

                        units_touched = snapshot is not None
                        if snapshot is not None:
                            try:
                                update_unit_migration.restore_units(snapshot)
                            except Exception as rollback_exc:
                                rollback_errors.append(f"systemd units: {rollback_exc}")
                        elif release_dir is not None:
                            try:
                                # Covers an interrupt after install_units returned
                                # but before its snapshot was assigned to this frame.
                                update_unit_migration.converge_units(
                                    previous_release,
                                    (release_dir, previous_release),
                                    layout,
                                )
                                units_touched = True
                            except Exception as rollback_exc:
                                rollback_errors.append(f"systemd unit convergence: {rollback_exc}")

                        if current_was_candidate or units_touched:
                            try:
                                update._daemon_reload(layout, runner)
                            except Exception as rollback_exc:
                                rollback_errors.append(f"daemon-reload: {rollback_exc}")
                        if not rollback_errors and (current_was_candidate or units_touched):
                            try:
                                _prove_previous(layout, runner)
                            except Exception as rollback_exc:
                                rollback_errors.append(f"previous health proof: {rollback_exc}")
                        if not rollback_errors:
                            try:
                                _clear_transaction_guard(plan, verified, guard_path)
                            except Exception as rollback_exc:
                                rollback_errors.append(f"recovery guard: {rollback_exc}")
                        message = str(exc) or exc.__class__.__name__
                        if rollback_errors:
                            message += "; rollback incomplete: " + "; ".join(rollback_errors)
                        elif current_was_candidate or units_touched:
                            message += "; previous release/systemd resources restored and previous stack proved healthy"
                        raise UpdateError(message) from exc
            except PersistentStateFailure as failure:
                systemd_stopped = _settle_systemd_stopped(layout, runner)
                fully_stopped = failure.services_stopped and systemd_stopped
                if fully_stopped:
                    raise PersistentStateFailure(
                        f"{failure}; systemd application service is inactive and candidate containers are absent",
                        plan=failure.plan,
                        verified=failure.verified,
                        services_stopped=True,
                    ) from failure
                raise PersistentStateFailure(
                    f"{failure}; failed to prove both inactive systemd state and absent candidate containers; normal start/restart remains guarded or current is quarantined",
                    plan=failure.plan,
                    verified=failure.verified,
                    services_stopped=False,
                ) from failure


def coherent_rollback(
    failure: PersistentStateFailure,
    identity: Path,
    *,
    runner: Runner = cli.run_command,
) -> None:
    """Restore pre-update data and previous immutable code as one crash-safe lock transaction."""
    storage.verify()
    plan = failure.plan
    layout = install.Layout(plan.root.resolve())
    guard_path = _guard_path(layout)
    expected_guard = {
        "candidate_release": plan.target_release,
        "previous_release": plan.current_release,
        "recovery_artifact": str(failure.verified.artifact),
        "recovery_sha256": failure.verified.sha256,
    }
    if restore_transaction.pending(layout.path(restore_transaction.PATH)):
        raise UpdateError("ordinary restore transaction unresolved; reconcile before update rollback")
    original_guard = _checked_recovery_guard(
        guard_path, expected_guard, required=failure.recovery_guard_required,
    )
    _durable_recovery_artifact(failure.verified)
    if recovery._sha256(failure.verified.artifact) != failure.verified.sha256:
        raise UpdateError("pre-update recovery artifact digest no longer matches the recorded verified digest")

    expected_previous = layout.path(install.RELEASES_DIR) / plan.current_release
    candidate_path = layout.path(install.RELEASES_DIR) / plan.target_release
    candidate_target = Path("releases") / plan.target_release
    if not expected_previous.is_dir() or expected_previous.is_symlink():
        raise UpdateError("previous immutable application release is unavailable for coherent rollback")
    if not candidate_path.is_dir() or candidate_path.is_symlink():
        raise UpdateError("failed candidate immutable application release is unavailable for coherent rollback")
    original_target = _rollback_selection(layout, plan)

    completed = False
    mutation_started = False
    lock_path = install.ensure_lock_path(layout)
    try:
        with update_recovery.prepare_restore(
            failure.verified.artifact,
            identity,
            runner=runner,
        ) as prepared_restore:
            with cli.mutation_lock(lock_path):
                if restore_transaction.pending(layout.path(restore_transaction.PATH)):
                    raise UpdateError("ordinary restore transaction unresolved; reconcile before update rollback")
                if _rollback_selection(layout, plan) != original_target:
                    raise UpdateError("current selection changed while coherent rollback was being prepared")
                if plan.root == Path("/"):
                    storage.verify()
                if _checked_recovery_guard(guard_path, expected_guard) != original_guard:
                    raise UpdateError("update recovery guard changed while coherent rollback was being prepared")
                if any(path.is_symlink() or not path.is_dir() for path in (expected_previous, candidate_path)):
                    raise UpdateError("immutable recovery release path changed while coherent rollback was being prepared")
                if recovery._sha256(failure.verified.artifact) != failure.verified.sha256:
                    raise UpdateError("pre-update recovery artifact changed while coherent rollback was being prepared")
                mutation_started = True
                try:
                    _engage_transaction_guard(plan, failure.verified, guard_path)
                except (Exception, KeyboardInterrupt) as guard_exc:
                    try:
                        _quarantine_current(layout)
                    except Exception as quarantine_exc:
                        raise UpdateError(
                            f"coherent rollback recovery guard failed and current could not be quarantined: {guard_exc}; quarantine failure: {quarantine_exc}"
                        ) from guard_exc
                    raise UpdateError(
                        f"coherent rollback recovery guard failed; current was quarantined before releasing the mutation lock: {guard_exc}"
                    ) from guard_exc

                if _current_target(layout) != candidate_target:
                    try:
                        _switch_current(layout, candidate_target)
                    except (Exception, KeyboardInterrupt) as switch_exc:
                        try:
                            _quarantine_current(layout)
                        except Exception as quarantine_exc:
                            raise UpdateError(
                                f"could not select guard-aware candidate before recovery promotion: {switch_exc}; quarantine failure: {quarantine_exc}"
                            ) from switch_exc
                        raise UpdateError(
                            f"could not select guard-aware candidate before recovery promotion; current was quarantined: {switch_exc}"
                        ) from switch_exc

                if not _stop_candidate_locked(candidate_path, runner):
                    raise UpdateError(
                        "candidate containers could not be proven stopped; refusing destructive recovery promotion while recovery guard remains active"
                    )

                data_promoted = False
                switched_old = False
                try:
                    # Keep guard-aware candidate code selected until old data is
                    # durably promoted across every affected filesystem.
                    prepared_restore.promote_locked(runner=runner)
                    data_promoted = True
                    update_unit_migration.converge_units(
                        expected_previous,
                        (candidate_path, expected_previous),
                        layout,
                    )
                    _switch_current(layout, plan.current_target)
                    switched_old = True
                    update._daemon_reload(layout, runner)

                    # The recovery-required guard remains present here.  Start
                    # the previous release only through the explicit hidden
                    # update controller, prove HTTPS + status/doctor, then clear
                    # the exact guard. Normal systemd/vwctl start remains blocked
                    # until the complete rollback has been health-proven.
                    _activate_previous_while_guarded(candidate_path, expected_previous, runner)
                    _prove_previous(layout, runner)
                    _clear_transaction_guard(plan, failure.verified, guard_path)
                except update_recovery.PromotionError as exc:
                    try:
                        _quarantine_current(layout)
                    except Exception as quarantine_exc:
                        raise UpdateError(
                            f"coherent rollback data promotion failed and current could not be quarantined: {exc}; quarantine failure: {quarantine_exc}"
                        ) from exc
                    if exc.rollback_complete:
                        raise UpdateError(
                            f"coherent rollback data promotion failed; original live data was restored and current was quarantined for a safe retry: {exc}"
                        ) from exc
                    raise UpdateError(
                        f"coherent rollback promotion failed with unproven live-data state; current was quarantined and services remain stopped: {exc}"
                    ) from exc
                except (Exception, KeyboardInterrupt) as exc:
                    if data_promoted and not switched_old:
                        try:
                            _quarantine_current(layout)
                        except Exception as quarantine_exc:
                            raise UpdateError(
                                f"pre-update data was restored but previous-code selection failed, and current could not be quarantined: {exc}; quarantine failure: {quarantine_exc}"
                            ) from exc
                        raise UpdateError(
                            f"pre-update data was restored but previous-code selection did not complete; current was quarantined and services remain stopped: {exc}"
                        ) from exc
                    if data_promoted and switched_old:
                        stopped = _stop_candidate_locked(candidate_path, runner)
                        guard_detail = "recovery guard retained"
                        try:
                            # Covers failures after a clear() unlink reached the
                            # VFS but its durability barrier failed.
                            _checked_recovery_guard(guard_path, expected_guard)
                            _engage_transaction_guard(plan, failure.verified, guard_path)
                        except Exception as guard_exc:
                            guard_detail = f"recovery guard could not be re-engaged ({guard_exc}); current quarantined"
                            try:
                                _quarantine_current(layout)
                            except Exception as quarantine_exc:
                                guard_detail += f"; quarantine also failed ({quarantine_exc})"
                        raise UpdateError(
                            f"pre-update data and previous code were durably selected, but guarded previous-runtime activation/health/guard-clear did not complete: {exc}; "
                            f"runtime containers {'were stopped' if stopped else 'could not be proven stopped'}; {guard_detail}"
                        ) from exc
                    raise UpdateError(
                        f"coherent rollback failed before data promotion; guard-aware candidate selection remains blocked from normal start: {exc}"
                    ) from exc
                completed = True
    except (Exception, KeyboardInterrupt):
        if mutation_started and layout.root == Path("/"):
            _settle_systemd_stopped(layout, runner)
        raise

    if not completed:
        raise UpdateError("coherent rollback did not reach a complete data+code state")

    # The previous runtime has already passed its guarded HTTPS/status/doctor
    # proof. Reconcile systemd's oneshot/RemainAfterExit state after guard clear.
    # If this final administrative step fails, restore the exact guard before
    # returning so a later ordinary start/restart cannot bypass the failure.
    try:
        _start_previous_service(layout, expected_previous, runner)
        _prove_previous(layout, runner)
    except (Exception, KeyboardInterrupt) as exc:
        guard_error: Exception | None = None
        try:
            with cli.mutation_lock(lock_path):
                _checked_recovery_guard(guard_path, expected_guard)
                _engage_transaction_guard(plan, failure.verified, guard_path)
        except Exception as reengage_exc:
            guard_error = reengage_exc
            try:
                _quarantine_current(layout)
            except Exception as quarantine_exc:
                guard_error = UpdateError(f"{reengage_exc}; quarantine also failed: {quarantine_exc}")
        if layout.root == Path("/"):
            _settle_systemd_stopped(layout, runner)
        detail = f"; recovery guard re-engagement failed: {guard_error}" if guard_error else "; recovery guard was re-engaged"
        raise UpdateError(f"previous runtime was health-proven before guard clear, but final systemd reconciliation failed: {exc}{detail}") from exc


def reconstruct_failure(
    artifact: Path,
    sha256: str,
    previous_release: str,
    candidate_release: str,
    *,
    root: Path = Path("/"),
    require_guard: bool = False,
) -> PersistentStateFailure:
    """Reconstruct an explicit rollback from candidate/previous/quarantined selection."""
    if not _SHA256.fullmatch(sha256):
        raise UpdateError("--recovery-sha256 must be exactly 64 lowercase hexadecimal characters")
    layout = install.Layout(root.resolve())
    previous = install.validate_release_name(previous_release)
    candidate = install.validate_release_name(candidate_release)
    expected_guard = {
        "candidate_release": candidate,
        "previous_release": previous,
        "recovery_artifact": str(artifact),
        "recovery_sha256": sha256,
    }
    original_guard = _checked_recovery_guard(
        _guard_path(layout), expected_guard, required=require_guard,
    )
    expected_previous = layout.path(install.RELEASES_DIR) / previous
    candidate_dir = layout.path(install.RELEASES_DIR) / candidate
    if not expected_previous.is_dir() or expected_previous.is_symlink():
        raise UpdateError("requested previous immutable release is unavailable")
    if not candidate_dir.is_dir() or candidate_dir.is_symlink():
        raise UpdateError("requested failed candidate immutable application release is unavailable")
    _durable_recovery_artifact(
        recovery.VerifiedRecovery(
            artifact=artifact,
            sha256=sha256,
            size=artifact.stat().st_size,
            created_at="explicit-update-rollback",
        )
    )
    if recovery._sha256(artifact) != sha256:
        raise UpdateError("recovery artifact does not match the supplied verified SHA-256")
    frozen = resolve_pinned_file(candidate_dir / "versions.toml")
    if frozen.project_version != candidate:
        raise UpdateError("recorded candidate release does not match its immutable version manifest")
    plan = update.UpdatePlan(
        source_root=candidate_dir,
        root=layout.root,
        current_target=Path("releases") / previous,
        current_release=previous,
        target_release=candidate,
        frozen=frozen,
    )
    _rollback_selection(layout, plan)
    verified = recovery.VerifiedRecovery(
        artifact=artifact,
        sha256=sha256,
        size=artifact.stat().st_size,
        created_at="explicit-update-rollback",
    )
    if _checked_recovery_guard(_guard_path(layout), expected_guard) != original_guard:
        raise UpdateError("update recovery guard changed while its transaction was being inspected")
    return PersistentStateFailure(
        "explicit coherent rollback requested",
        plan=plan,
        verified=verified,
        services_stopped=False,
        recovery_guard_required=original_guard is not None,
    )


def guarded_failure(*, root: Path = Path("/")) -> PersistentStateFailure:
    """Read the exact active guard for human recovery, without inventing bindings."""
    layout = install.Layout(root.resolve())
    if layout.root == Path("/"):
        storage.verify()
    try:
        state = update_guard.load(path=_guard_path(layout))
        if state is None:
            raise UpdateError("no recorded update recovery guard is present")
        binding = update_guard.recovery_binding(state)
    except update_guard.UpdateGuardError as exc:
        raise UpdateError(str(exc)) from exc
    return reconstruct_failure(
        Path(binding["recovery_artifact"]),
        binding["recovery_sha256"],
        binding["previous_release"],
        binding["candidate_release"],
        root=layout.root,
        require_guard=True,
    )


def recovery_command(failure: PersistentStateFailure) -> str:
    layout = install.Layout(failure.plan.root.resolve())
    candidate_vwctl = layout.path(install.RELEASES_DIR) / failure.plan.target_release / "vwctl"
    return " ".join(
        (
            shlex.quote(str(candidate_vwctl)),
            "update rollback",
            "--recovery-artifact",
            shlex.quote(str(failure.verified.artifact)),
            "--recovery-sha256",
            failure.verified.sha256,
            "--previous-release",
            shlex.quote(failure.plan.current_release),
            "--candidate-release",
            shlex.quote(failure.plan.target_release),
            "--identity",
            "/path/to/offline-age-identity.txt",
            "--yes",
        )
    )


def _atomic_state(payload: Mapping[str, object], path: Path = UPDATE_STATE) -> None:
    encoded = (json.dumps(dict(payload), indent=2, sort_keys=True) + "\n").encode("utf-8")
    durability.atomic_write(path, encoded, 0o600)


def _load_state(path: Path = UPDATE_STATE) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _notify(subject: str, text: str) -> None:
    try:
        config = runtime.load_config()
        if config.notification_provider is None:
            return
        values = secrets.load(config.offline_recovery_recipient)
        notification.deliver(
            event_id="update-check",
            config=config,
            secrets=values,
            subject=subject,
            text=text,
        )
    except Exception:
        return


def record_check(
    *,
    current: str,
    candidate: str | None,
    error: str | None,
    available: bool | None = None,
    availability_reason: str | None = None,
    path: Path = UPDATE_STATE,
) -> None:
    old = _load_state(path)
    resolved_available = (
        candidate is not None and candidate != current
        if available is None
        else bool(available)
    )
    resolved_available = resolved_available and error is None
    resolved_reason = availability_reason if error is None and availability_reason else None
    payload = {
        "schema_version": 1,
        "checked_at": int(time.time()),
        "current": current,
        "candidate": candidate,
        "available": resolved_available,
        "availability_reason": resolved_reason,
        "error": error,
    }
    _atomic_state(payload, path)
    if error:
        _notify("[VaultWarden-OCI] update check failed", f"Project update check failed: {error}\n")
    elif resolved_available and (
        old.get("candidate") != candidate or old.get("available") is not True
    ):
        _notify(
            "[VaultWarden-OCI] project update available",
            f"VaultWarden-OCI project update available: {current} -> {candidate}.\nRun: vwctl update check\n",
        )


def _host_lock() -> Path:
    return install.ensure_lock_path(install.Layout(Path("/")))


def host_upgrade_identity() -> tuple[str, str]:
    """Bind host-maintenance consent to selected code and exact configuration."""
    storage.verify()
    if restore_transaction.pending():
        raise UpdateError("ordinary restore transaction unresolved; reconcile before host maintenance")
    try:
        if update_guard.load() is not None:
            raise UpdateError("complete recorded update recovery before host maintenance")
    except update_guard.UpdateGuardError as exc:
        raise UpdateError("update recovery guard cannot be verified; host maintenance is blocked") from exc
    _, _, selected = update._current(install.Layout(Path("/")))
    running = Path(__file__).resolve().parents[1]
    if running.parent == install.RELEASES_DIR and running != selected:
        raise UpdateError("selected release changed; reopen the current vwctl before host maintenance")
    if running.parent == install.RELEASES_DIR and (
            not install.VWCTL_LINK.is_symlink()
            or Path(os.readlink(install.VWCTL_LINK)) != install.CURRENT_LINK / "vwctl"):
        raise UpdateError("installed vwctl launcher is not canonical; finish the supported update handoff before host maintenance")
    digest = hashlib.sha256()
    for path in (install.CONFIG_PATH, install.SECRETS_PATH):
        raw = path.read_bytes()
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
    return str(selected), digest.hexdigest()


def _host_upgrade_recheck(expected: tuple[str, str] | None) -> tuple[str, str]:
    current = host_upgrade_identity()
    if expected is not None and current != expected:
        raise UpdateError("selected release, configuration or encrypted credentials changed since review; review host maintenance again")
    return current


def _host_upgrade_preview(runner: Runner) -> tuple[host_packages.UpgradePreview, str]:
    simulated = runner(host_packages.upgrade_command(simulate=True), env={**os.environ, "LC_ALL": "C"})
    if not simulated.ok:
        raise UpdateError(f"Ubuntu package simulation failed: {_detail(simulated)}")
    try:
        return host_packages.parse_preview(simulated.stdout), simulated.stdout
    except ValueError as exc:
        raise UpdateError(str(exc)) from exc


def host_upgrade_check(
    *, runner: Runner = cli.run_command, expected_identity: tuple[str, str] | None = None,
) -> tuple[int, bool, str]:
    if os.geteuid() != 0:
        raise UpdateError("vwctl host-upgrade check must run as root so Ubuntu indexes can be refreshed")
    identity = _host_upgrade_recheck(expected_identity)
    with cli.mutation_lock(_host_lock()):
        _host_upgrade_recheck(identity)
        refreshed = runner(["apt-get", "update"])
        if not refreshed.ok:
            raise UpdateError(f"Ubuntu package index refresh failed: {_detail(refreshed)}")
        _host_upgrade_recheck(identity)
        preview, simulation = _host_upgrade_preview(runner)
        _host_upgrade_recheck(identity)
    reboot = Path("/var/run/reboot-required").exists()
    return preview.available, reboot, simulation


def host_upgrade_apply(
    *, runner: Runner = cli.run_command, expected_identity: tuple[str, str] | None = None,
) -> tuple[recovery.VerifiedRecovery, bool]:
    if os.geteuid() != 0:
        raise UpdateError("vwctl host-upgrade apply must run as root")
    identity = _host_upgrade_recheck(expected_identity)
    config = runtime.load_config()
    _host_upgrade_recheck(identity)
    verified = recovery.create_recovery(config.offline_recovery_recipient, runner=runner)
    _durable_recovery_artifact(verified)
    with cli.mutation_lock(_host_lock()):
        _host_upgrade_recheck(identity)
        if (verified.artifact.stat().st_size != verified.size
                or recovery._sha256(verified.artifact) != verified.sha256):
            raise UpdateError("verified application recovery artifact changed before Ubuntu maintenance; no package change started")
        refreshed = runner(["apt-get", "update"])
        if not refreshed.ok:
            raise UpdateError(f"Ubuntu package index refresh failed: {_detail(refreshed)}")
        _host_upgrade_recheck(identity)
        # Re-plan after the actual index refresh under the same mutation lock.
        # Reject ambiguous or destructive simulation before any package change.
        _host_upgrade_preview(runner)
        _host_upgrade_recheck(identity)
        applied = runner(host_packages.upgrade_command(simulate=False), env={**os.environ, "LC_ALL": "C"})
        if not applied.ok:
            raise UpdateError(
                f"Ubuntu package upgrade failed: {_detail(applied)}; package changes may be partial. "
                f"Preserve application recovery {verified.artifact} sha256={verified.sha256}; "
                ".vwrec does not roll back Ubuntu packages. Inspect apt/dpkg and appliance health before retrying."
            )
    return verified, Path("/var/run/reboot-required").exists()
