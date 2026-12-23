"""The candidate boundary must not depend on historical installed controllers."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import update_candidate, release_artifact

ROOT = Path(__file__).resolve().parents[1]


class FirstStableCandidateAdmission(unittest.TestCase):
    def test_stable_and_stable_latest_refused_before_all_prepare_and_activate_operations(self):
        self.assertEqual(release_artifact.predecessors(ROOT), set())
        original = (ROOT / "versions.toml").read_text()
        version = update_candidate.resolve_pinned_file(ROOT / "versions.toml").project_version
        for stable in ("0.1.0", "0.1.0.latest.abcdef012345", "1.0.0"):
            with self.subTest(stable=stable), tempfile.TemporaryDirectory() as work:
                path = Path(work)
                pins = path / "versions.toml"
                pins.write_text(original.replace(f'version = "{version}"', f'version = "{stable}"', 1))
                render = path / "render"
                with (
                    mock.patch.object(update_candidate, "_ensure_compose_features") as features,
                    mock.patch.object(update_candidate.runtime, "load_config") as config,
                    mock.patch.object(update_candidate.secrets, "load") as decrypt,
                    mock.patch.object(update_candidate.predecessor_transition, "prepare_worker_prerequisite") as worker,
                    mock.patch.object(update_candidate, "_load_manifest") as manifest,
                    contextlib.redirect_stdout(io.StringIO()) as output,
                ):
                    for action in ("prepare", "activate"):
                        code = update_candidate.main([action, "--versions", str(pins), "--render-root", str(render)])
                        self.assertEqual(code, update_candidate.PRESTART_FAILURE)
                    for line in output.getvalue().splitlines():
                        value = json.loads(line)
                        self.assertFalse(value["ok"])
                        self.assertFalse(value["state_change_possible"])
                        self.assertIn("fresh installation", value["error"])
                    for effect in (features, config, decrypt, worker, manifest):
                        effect.assert_not_called()
                self.assertFalse(render.exists())


if __name__ == "__main__":
    unittest.main()
