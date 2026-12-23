#!/usr/bin/env python3
"""Exercise an exact historical controller against synthetic stable candidate bytes.

No network, real system state, Docker, or storage changes. Execute in a fresh
Python process per predecessor with PYTHONPATH pointing at its exact source.
"""
from __future__ import annotations

import argparse
import io
import shutil
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

from vaultwarden_oci import cli, install, update, update_appliance


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("predecessor", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    predecessor = args.predecessor.resolve()
    if Path(update_appliance.__file__).resolve().parents[1] != predecessor:
        raise RuntimeError("wrong historical controller import")
    version = cli.load_versions(predecessor / "versions.toml").version
    with tempfile.TemporaryDirectory(prefix="vwoci-legacy-stable-") as directory:
        root = Path(directory)
        source = root / "candidate"
        source.mkdir()
        for name in install.RELEASE_FILES:
            shutil.copy2(candidate / name, source / name)
        for name in install.RELEASE_DIRS:
            shutil.copytree(candidate / name, source / name,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(candidate / "release-predecessors.json", source / "release-predecessors.json")
        pins = source / "versions.toml"
        current_version = cli.load_versions(pins).version
        pins.write_text(pins.read_text().replace(f'version = "{current_version}"', 'version = "0.1.0"', 1))
        host = root / "host"
        installed = install.install_layout(predecessor, root=host, systemd_reload=False,
                                           require_all_architectures=True)
        assert Path(installed).name == version
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as tar:
            tar.add(source, arcname="synthetic-stable")
        tag = "v0.1.0"
        url = "https://api.github.com/repos/killer23d/VaultWarden-OCI/tarball/" + tag

        def no_external(*_a, **_kw):
            raise AssertionError("unexpected external command")

        # Old public controller really discovers/extracts/offers the fixture.
        # The candidate runs its own code in a separate module namespace.
        with update_appliance.candidate_source(
            None, getter=lambda _: [{"tag_name": tag, "tarball_url": url,
                                     "draft": False, "prerelease": False}],
            downloader=lambda _: archive.getvalue(),
        ) as (extracted, release):
            with mock.patch.object(update, "_gate_current"):
                offered = update_appliance.prepare_plan(extracted, project_release=release,
                                                        root=host, runner=no_external)
            assert offered.available, offered.availability_reason
            # Historical staging copies only installed source, not policy JSON.
            with install._frozen_source(extracted, pins.read_text()) as staged:
                render = root / "render"
                probe = """
import sys
from unittest import mock
from vaultwarden_oci import update_candidate
def effect(*args, **kwargs):
    raise RuntimeError("fixture reached first preparation operation")
with mock.patch.object(update_candidate, "_ensure_compose_features", side_effect=effect):
    raise SystemExit(update_candidate.main(sys.argv[1:]))
"""

                def runner(argv, **_kwargs):
                    if argv[:3] != [str(staged / "vwctl"), "__update-candidate", "prepare"]:
                        raise AssertionError("unexpected historical command")
                    completed = subprocess.run(
                        [sys.executable, "-B", "-c", probe, *argv[2:]],
                        cwd=staged, env={**os.environ, "PYTHONPATH": str(staged)},
                        capture_output=True, text=True, timeout=30, check=False,
                    )
                    return cli.CommandResult(tuple(argv), "nonzero", completed.returncode,
                                             completed.stdout, completed.stderr)

                try:
                    update_appliance._prepare_candidate_release(staged, render, runner=runner)
                except update_appliance.UpdateError as exc:
                    expected = ("fixture reached first preparation operation" if args.baseline
                                else "fresh installation")
                    assert expected in str(exc), str(exc)
                else:
                    raise AssertionError("candidate prepare unexpectedly succeeded")
                assert not render.exists()
        print(f"HISTORICAL_CONTROLLER={version} OFFERED=YES "
              f"CANDIDATE={'REACHED_PREPARE_OPERATION' if args.baseline else 'REJECTED_BEFORE_PREPARE_OPERATIONS'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
