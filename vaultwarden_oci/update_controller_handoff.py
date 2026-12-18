"""One bounded update-controller handoff for the supported direct predecessor.

The selected/running appliance remains on the predecessor release. Only
``vwctl update ...`` is temporarily routed through the pre-staged exact target
release so the supported predecessor can benefit from target-owned update
orchestration that did not exist in the immutable predecessor code. All other
operator commands continue to execute from ``/opt/vaultwarden-oci/current``.
"""
from __future__ import annotations

import contextlib
import json
import os
import stat
from pathlib import Path
from typing import Sequence

from . import cli, durability, install, update, update_versions
from .update_versions import UpdateError

_PREDECESSOR = "0.1.0-dev.16"
_TARGET = "0.1.0-dev.17"
_LATEST_MARKER = ".latest."
_STATE = Path("/var/lib/vaultwarden-oci/state/update-controller-handoff.json")
_SCHEMA_VERSION = 1

HANDOFF_ACTION = (
    "ACTION: exact target update controller was staged before recovery; "
    "rerun the same 'sudo vwctl update apply ...' command. The selected/running "
    "appliance remains on the supported predecessor until the verified update transaction begins."
)


class HandoffRequired(UpdateError):
    """The caller must rerun the same update command through the staged controller."""


def _base_release(value: str) -> str:
    return value.split(_LATEST_MARKER, 1)[0]


def _required(current_release: str, target_release: str) -> bool:
    return (
        _base_release(current_release) == _PREDECESSOR
        and _base_release(target_release) == _TARGET
    )


def _state_path(layout: install.Layout) -> Path:
    return layout.path(_STATE)


def _controller_path(layout: install.Layout, target_release: str) -> Path:
    return layout.path(install.RELEASES_DIR) / target_release / "vwctl"


def _canonical_launcher_target(layout: install.Layout) -> Path:
    return layout.path(install.CURRENT_LINK) / "vwctl"


def _launcher(layout: install.Layout) -> Path:
    return layout.path(install.VWCTL_LINK)


def _read_symlink(path: Path, label: str) -> Path:
    try:
        info = path.lstat()
    except OSError as exc:
        raise UpdateError(f"cannot inspect {label} {path}: {exc}") from exc
    if not stat.S_ISLNK(info.st_mode):
        raise UpdateError(f"{label} is not the expected symlink: {path}")
    try:
        return Path(os.readlink(path))
    except OSError as exc:
        raise UpdateError(f"cannot read {label} {path}: {exc}") from exc


def _payload(
    current_release: str,
    target_release: str,
    controller: Path,
) -> dict[str, object]:
    return {
        "schema_version": _SCHEMA_VERSION,
        "predecessor_release": current_release,
        "target_release": target_release,
        "controller": str(controller),
    }


def _load_state(path: Path) -> dict[str, object] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise UpdateError(f"cannot inspect update-controller handoff state {path}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise UpdateError(f"update-controller handoff state is not a regular file: {path}")
    if stat.S_IMODE(info.st_mode) != 0o600 or info.st_uid != os.geteuid():
        raise UpdateError(f"update-controller handoff state has incompatible ownership/mode: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise UpdateError(f"update-controller handoff state is unreadable: {exc}") from exc
    if not isinstance(value, dict) or value.get("schema_version") != _SCHEMA_VERSION:
        raise UpdateError("update-controller handoff state has an unsupported schema")
    for key in ("predecessor_release", "target_release", "controller"):
        if not isinstance(value.get(key), str) or not value[key]:
            raise UpdateError(f"update-controller handoff state has invalid {key}")
    return value


def _state_matches(
    state: dict[str, object],
    *,
    current_release: str,
    target_release: str,
    controller: Path,
) -> bool:
    return state == _payload(current_release, target_release, controller)


def _recorded_controller(layout: install.Layout, state: dict[str, object]) -> Path:
    release = str(state["target_release"])
    recorded = Path(str(state["controller"]))
    expected = _controller_path(layout, release)
    if recorded != expected:
        raise UpdateError("update-controller handoff state has an inconsistent controller path")
    return recorded


def _supersedable_state(
    layout: install.Layout,
    state: dict[str, object],
    *,
    current_release: str,
    target_release: str,
) -> Path | None:
    """Recognize an older unselected latest snapshot of this same target.

    ``--use-latest`` snapshots have exact immutable identities. If candidate
    source bytes change while a pre-recovery handoff is active, the selected
    predecessor is still authoritative. A newer exact snapshot may supersede
    only that temporary latest-snapshot controller handoff; the older immutable
    directory remains untouched and unselected.
    """
    recorded_target = str(state["target_release"])
    if (
        str(state["predecessor_release"]) != current_release
        or _base_release(current_release) != _PREDECESSOR
        or _base_release(recorded_target) != _TARGET
        or _base_release(target_release) != _TARGET
        or _LATEST_MARKER not in recorded_target
        or _LATEST_MARKER not in target_release
        or recorded_target == target_release
    ):
        return None
    return _recorded_controller(layout, state)


def _is_prior_target_controller(
    layout: install.Layout,
    controller: Path,
    *,
    target_release: str,
) -> bool:
    releases = layout.path(install.RELEASES_DIR)
    try:
        relative = controller.relative_to(releases)
    except ValueError:
        return False
    return (
        len(relative.parts) == 2
        and relative.parts[1] == "vwctl"
        and _LATEST_MARKER in relative.parts[0]
        and _LATEST_MARKER in target_release
        and _base_release(relative.parts[0]) == _TARGET
        and relative.parts[0] != target_release
    )


def _write_state(path: Path, payload: dict[str, object]) -> None:
    durability.atomic_write(
        path,
        (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"),
        0o600,
    )


def _restore_state(path: Path, previous: dict[str, object] | None) -> None:
    if previous is None:
        durability.unlink(path, missing_ok=True)
    else:
        _write_state(path, previous)


def _validate_controller(controller: Path) -> None:
    try:
        info = controller.lstat()
    except OSError as exc:
        raise UpdateError(f"cannot inspect staged update controller {controller}: {exc}") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise UpdateError(f"staged update controller is not a regular file: {controller}")
    if not (info.st_mode & stat.S_IXUSR):
        raise UpdateError(f"staged update controller is not executable: {controller}")


def _handoff_context(
    layout: install.Layout,
    state: dict[str, object] | None,
    launcher_target: Path,
    *,
    current_release: str,
    target_release: str,
    controller: Path,
    canonical: Path,
) -> tuple[bool, Path | None]:
    """Validate current handoff state and return (already_target, prior_controller)."""
    if state is None:
        if launcher_target != canonical:
            raise UpdateError(
                f"installed vwctl launcher changed outside the supported handoff: {launcher_target}"
            )
        return False, None

    if _state_matches(
        state,
        current_release=current_release,
        target_release=target_release,
        controller=controller,
    ):
        allowed = {canonical, controller}
        # A crash while superseding an older exact snapshot can leave the new
        # durable state published just before the launcher moves.
        if _is_prior_target_controller(
            layout,
            launcher_target,
            target_release=target_release,
        ):
            allowed.add(launcher_target)
        if launcher_target not in allowed:
            raise UpdateError(
                f"installed vwctl launcher changed outside the supported handoff: {launcher_target}"
            )
        return launcher_target == controller, None

    prior = _supersedable_state(
        layout,
        state,
        current_release=current_release,
        target_release=target_release,
    )
    if prior is None:
        raise UpdateError("another update-controller handoff is already recorded")
    if launcher_target not in {canonical, prior}:
        raise UpdateError(
            f"installed vwctl launcher changed outside the supported handoff: {launcher_target}"
        )
    return False, prior


def prepare_if_required(
    target_release: str,
    source_root: Path,
    *,
    current_release: str | None = None,
    root: Path = Path("/"),
) -> bool:
    """Pre-stage and route only update commands through the exact target controller.

    Returns ``True`` only when this call newly publishes/repairs the handoff and
    the caller must stop before recovery so the operator can rerun the exact
    same update command through the staged controller.
    """
    layout = install.Layout(root.resolve())
    if current_release is None:
        current_release = update._current(layout)[1]
    if not _required(current_release, target_release):
        return False
    if layout.root == Path("/") and os.geteuid() != 0:
        raise UpdateError("supported predecessor update-controller handoff must run as root")

    actual_current = update._current(layout)[1]
    if actual_current != current_release:
        raise UpdateError("current release changed before update-controller handoff")

    source_root = source_root.resolve()
    try:
        source_version = cli.load_versions(source_root / "versions.toml").version
    except cli.VersionsError as exc:
        raise UpdateError(f"cannot validate update-controller source version: {exc}") from exc
    if source_version != target_release:
        raise UpdateError(
            f"update-controller source version {source_version} does not match target {target_release}"
        )

    controller = _controller_path(layout, target_release)
    launcher = _launcher(layout)
    canonical = _canonical_launcher_target(layout)
    state_path = _state_path(layout)
    expected = _payload(current_release, target_release, controller)
    state = _load_state(state_path)
    launcher_target = _read_symlink(launcher, "installed vwctl launcher")
    already_target, _ = _handoff_context(
        layout,
        state,
        launcher_target,
        current_release=current_release,
        target_release=target_release,
        controller=controller,
        canonical=canonical,
    )

    # Always re-run immutable staging, even when the handoff is already active.
    # Existing identical content is accepted idempotently; changed source bytes
    # under the same exact release identity fail before recovery.
    lock_path = install.ensure_lock_path(layout)
    changed = not already_target or state != expected
    with cli.mutation_lock(lock_path):
        from . import restore_transaction
        if restore_transaction.pending(layout.path(restore_transaction.PATH)):
            raise UpdateError("ordinary restore transaction unresolved; update handoff blocked")
        if update._current(layout)[1] != current_release:
            raise UpdateError("current release changed while staging update controller")

        state = _load_state(state_path)
        launcher_target = _read_symlink(launcher, "installed vwctl launcher")
        already_target, _ = _handoff_context(
            layout,
            state,
            launcher_target,
            current_release=current_release,
            target_release=target_release,
            controller=controller,
            canonical=canonical,
        )
        changed = changed or not already_target or state != expected

        release_dir = install.stage_release(source_root, layout, target_release)
        if release_dir != controller.parent:
            raise UpdateError("staged update-controller release path is inconsistent")
        _validate_controller(controller)

        previous_state = state
        if state != expected:
            _write_state(state_path, expected)

        if _read_symlink(launcher, "installed vwctl launcher") != controller:
            try:
                durability.atomic_symlink(launcher, controller)
            except Exception:
                # State is published before the launcher so a crash never
                # exposes an unrecorded controller. On an ordinary publication
                # failure restore the exact previous handoff record instead of
                # discarding a still-valid predecessor controller handoff.
                try:
                    _restore_state(state_path, previous_state)
                except OSError:
                    pass
                raise

    if _read_symlink(launcher, "installed vwctl launcher") != controller:
        raise UpdateError("update-controller launcher handoff could not be proven")
    state = _load_state(state_path)
    if state is None or not _state_matches(
        state,
        current_release=current_release,
        target_release=target_release,
        controller=controller,
    ):
        raise UpdateError("update-controller handoff state could not be proven")
    return changed


def _controller_for_this_process(controller_vwctl: Path | None) -> Path:
    if controller_vwctl is not None:
        return controller_vwctl.resolve()
    return (Path(__file__).resolve().parents[1] / "vwctl").resolve()


def delegate_non_update_if_handoff(
    argv: Sequence[str],
    *,
    root: Path = Path("/"),
    controller_vwctl: Path | None = None,
) -> bool:
    """Delegate ordinary commands to the selected predecessor during handoff.

    This path deliberately does not read the root-only handoff state file so
    ordinary read-only ``vwctl`` commands remain usable by the same users as
    before the handoff. The installed launcher target itself proves whether
    this exact controller is currently acting as the temporary dispatcher.
    """
    if argv and argv[0] in {"update", "__update-candidate"}:
        return False
    layout = install.Layout(root.resolve())
    controller = _controller_for_this_process(controller_vwctl)
    launcher = _launcher(layout)
    try:
        launcher_target = _read_symlink(launcher, "installed vwctl launcher")
    except UpdateError:
        # Source-checkout/test invocation has no installed launcher. A dangling
        # or incompatible installed launcher remains a fail-closed condition.
        if not launcher.exists() and not launcher.is_symlink():
            return False
        raise
    if launcher_target != controller:
        return False

    _, current_release, current_dir = update._current(layout)
    target_release = controller.parent.name
    if current_release == target_release:
        return False
    if not _required(current_release, target_release):
        raise UpdateError(
            "installed vwctl launcher points to a controller outside the supported predecessor handoff"
        )

    current_vwctl = current_dir / "vwctl"
    _validate_controller(current_vwctl)
    os.execv(str(current_vwctl), [str(current_vwctl), *argv])
    return True


def finalize_if_target_current(
    *,
    root: Path = Path("/"),
    controller_vwctl: Path | None = None,
) -> bool:
    """Restore the canonical launcher only after the target is selected successfully."""
    layout = install.Layout(root.resolve())
    state_path = _state_path(layout)
    state = _load_state(state_path)
    if state is None:
        return False

    controller = Path(str(state["controller"])).resolve()
    if _controller_for_this_process(controller_vwctl) != controller:
        return False

    _, current_release, _ = update._current(layout)
    if current_release != str(state["target_release"]):
        return False

    launcher = _launcher(layout)
    canonical = _canonical_launcher_target(layout)
    launcher_target = _read_symlink(launcher, "installed vwctl launcher")
    if launcher_target not in {controller, canonical}:
        raise UpdateError(
            f"installed vwctl launcher changed outside the supported handoff: {launcher_target}"
        )

    lock_path = install.ensure_lock_path(layout)
    with cli.mutation_lock(lock_path):
        from . import restore_transaction
        if restore_transaction.pending(layout.path(restore_transaction.PATH)):
            raise UpdateError("ordinary restore transaction unresolved; update handoff blocked")
        if update._current(layout)[1] != current_release:
            raise UpdateError("current release changed while finalizing update-controller handoff")
        if _read_symlink(launcher, "installed vwctl launcher") != canonical:
            durability.atomic_symlink(launcher, canonical)
        durability.unlink(state_path, missing_ok=True)
    return True


def _prepare_handoff_from_candidate_versions(
    versions_path: Path,
    *,
    root: Path,
) -> bool:
    source_root = versions_path.parent.resolve()
    try:
        original_target = cli.load_versions(versions_path).version
    except cli.VersionsError as exc:
        raise UpdateError(f"cannot read candidate prepare target version: {exc}") from exc

    layout = install.Layout(root.resolve())
    current_release = update._current(layout)[1]

    if _LATEST_MARKER not in original_target:
        return prepare_if_required(
            original_target,
            source_root,
            current_release=current_release,
            root=root,
        )

    corrected = update_versions.rekey_latest_frozen_source(source_root, versions_path)
    target_release = corrected.project_version
    if target_release == original_target:
        return prepare_if_required(
            target_release,
            source_root,
            current_release=current_release,
            root=root,
        )

    # The parent may be the immutable predecessor-era/older handoff controller
    # and therefore may have frozen a legacy component-only snapshot identity.
    # Build a second temporary source with the same exact components/digests but
    # the source-aware target identity. The update intentionally stops before
    # recovery after publishing this newer exact controller; the next identical
    # command is then planned entirely by that corrected controller.
    versions_toml = update_versions.frozen_versions_toml(corrected)
    with install._frozen_source(source_root, versions_toml) as corrected_source:
        return prepare_if_required(
            target_release,
            corrected_source,
            current_release=current_release,
            root=root,
        )


def post_command(
    exit_code: int,
    argv: Sequence[str],
    *,
    root: Path = Path("/"),
) -> int:
    """Apply hidden-prepare handoff or successful-update cleanup at entrypoint exit."""
    if exit_code != 0:
        return exit_code

    if len(argv) >= 2 and argv[0] == "__update-candidate" and argv[1] == "prepare":
        try:
            index = list(argv).index("--versions")
            versions_path = Path(argv[index + 1])
        except (ValueError, IndexError) as exc:
            raise UpdateError("candidate prepare did not provide a usable --versions path") from exc
        if _prepare_handoff_from_candidate_versions(versions_path, root=root):
            raise HandoffRequired(HANDOFF_ACTION)
        return exit_code

    # Only apply can publish a new target. A normal read-only update check must
    # not require access to the root-only handoff state merely to return 0.
    if len(argv) >= 2 and argv[0] == "update" and argv[1] == "apply":
        finalize_if_target_current(root=root)
    return exit_code
