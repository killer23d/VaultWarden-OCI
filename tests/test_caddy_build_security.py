"""Actual custom-build metadata admission, using synthetic build-info text."""
import io
import tempfile
from dataclasses import replace
from pathlib import Path
import unittest
from contextlib import redirect_stdout

from acceptance_caddy_config import check_build_security
from vaultwarden_oci import cli, update_versions


class CaddyBuildSecurityTests(unittest.TestCase):
    def test_floor_pass(self):
        with redirect_stdout(io.StringIO()):
            check_build_security("go\tgo1.27.5\ndep\tgolang.org/x/net\tv0.64.0\ndep\tgithub.com/klauspost/compress\tv1.20.2\n")

    def test_same_module_replacement_verified_from_actual_build_info(self):
        with redirect_stdout(io.StringIO()):
            check_build_security(
                "go\tgo1.27.5\n"
                "dep\tgolang.org/x/net\tv0.60.0\n=>\tgolang.org/x/net\tv0.64.0\n"
                "dep\tgithub.com/klauspost/compress\tv1.20.1\n=>\tgithub.com/klauspost/compress\tv1.20.2\n"
            )

    def test_pins_frozen_reproducible_and_build_identity_changes(self):
        root = Path(__file__).resolve().parents[1]
        for arch in ("amd64", "arm64"):
            frozen = update_versions.resolve_pinned(root, machine=arch)
            self.assertEqual(dict(frozen.caddy_module_replacements),
                             {"golang.org/x/net": "v0.64.0", "github.com/klauspost/compress": "v1.20.2"})
            self.assertNotEqual(frozen.caddy_image, replace(frozen, caddy_module_replacements=()).caddy_image)
            self.assertEqual(frozen.as_dict()["caddy_module_replacements"], dict(frozen.caddy_module_replacements))
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "versions.toml"
                path.write_text(update_versions.frozen_versions_toml(frozen))
                self.assertEqual(update_versions.resolve_pinned_file(path, machine=arch), frozen)
                good = update_versions.frozen_versions_toml(frozen)
                entry = '"golang.org/x/net" = "v0.64.0"'
                for invalid in (
                    good.replace(entry, '"unexpected/module" = "v0.64.0"'),
                    good.replace(entry, '"golang.org/x/net" = "main"'),
                    good.replace(entry, '"golang.org/x/net" = "v0.64.0;echo"'),
                    good.replace(entry, ""),
                ):
                    path.write_text(invalid)
                    with self.assertRaises(cli.VersionsError):
                        cli.load_versions(path, require_components=True)

    def test_missing_vulnerable_and_unverified_replacement_hold(self):
        base = "go\tgo1.27.5\ndep\tgolang.org/x/net\tv0.64.0\ndep\tgithub.com/klauspost/compress\tv1.20.2\n"
        for data in (
            base.replace("go1.27.5", "go1.27.3"),
            base.replace("v0.64.0", "v0.60.0"),
            base.replace("v1.20.2", "v1.20.1"),
            base.replace("dep\tgolang.org/x/net\tv0.64.0\n", ""),
            base.replace("v0.64.0\n", "v0.64.0\n=>\t../unverified\t(devel)\n"),
        ):
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "HOLD"):
                check_build_security(data)
