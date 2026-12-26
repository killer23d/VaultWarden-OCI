"""Custom-build metadata admission, using synthetic build-info text."""
import io
import tempfile
from dataclasses import replace
from pathlib import Path
import unittest
from contextlib import redirect_stdout

from acceptance_caddy_config import check_build_security
from vaultwarden_oci import cli, update_versions


REVIEWED = {
    "golang.org/x/net": "v0.64.0",
    "github.com/klauspost/compress": "v1.20.2",
    "github.com/go-chi/chi/v5": "v5.5.0",
    "github.com/smallstep/certificates": "v0.31.0",
    "go.opentelemetry.io/otel": "v1.47.0",
    "go.opentelemetry.io/otel/log": "v1.47.0",
    "go.opentelemetry.io/otel/metric": "v1.47.0",
    "go.opentelemetry.io/otel/sdk": "v1.47.0",
    "go.opentelemetry.io/otel/sdk/log": "v1.47.0",
    "go.opentelemetry.io/otel/sdk/metric": "v1.47.0",
    "go.opentelemetry.io/otel/trace": "v1.47.0",
}
LATEST_REVIEWED = {
    **REVIEWED,
    "golang.org/x/net": "v0.65.0",
    "github.com/klauspost/compress": "v1.21.0",
    **{name: "v1.48.0" for name in REVIEWED if name.startswith("go.opentelemetry.io/otel")},
}
LINKED = {
    **REVIEWED,
    "github.com/go-jose/go-jose/v4": "v4.1.9",
    "go.step.sm/crypto": "v0.95.0",
}


def build_info(modules=None):
    return "go\tgo1.27.5\n" + "".join(
        f"dep\t{name}\t{version}\n" for name, version in (LINKED if modules is None else modules).items()
    )


class CaddyBuildSecurityTests(unittest.TestCase):
    def test_floor_pass(self):
        with redirect_stdout(io.StringIO()):
            check_build_security(build_info())

    def test_same_module_replacement_verified_from_actual_build_info(self):
        with redirect_stdout(io.StringIO()):
            check_build_security(build_info().replace(
                "dep\tgolang.org/x/net\tv0.64.0\n",
                "dep\tgolang.org/x/net\tv0.60.0\n=>\tgolang.org/x/net\tv0.64.0\n",
            ).replace(
                "dep\tgithub.com/klauspost/compress\tv1.20.2\n",
                "dep\tgithub.com/klauspost/compress\tv1.20.1\n=>\tgithub.com/klauspost/compress\tv1.20.2\n",
            ).replace(
                "dep\tgithub.com/smallstep/certificates\tv0.31.0\n",
                "dep\tgithub.com/smallstep/certificates\tv0.30.2\n=>\tgithub.com/smallstep/certificates\tv0.31.0\n",
            ))

    def test_pins_frozen_reproducible_and_build_identity_changes(self):
        root = Path(__file__).resolve().parents[1]
        for arch in ("amd64", "arm64"):
            frozen = update_versions.resolve_pinned(root, machine=arch)
            self.assertEqual(dict(frozen.caddy_module_replacements), LATEST_REVIEWED)
            self.assertNotEqual(frozen.caddy_image, replace(frozen, caddy_module_replacements=()).caddy_image)
            self.assertEqual(frozen.as_dict()["caddy_module_replacements"], LATEST_REVIEWED)
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "versions.toml"
                path.write_text(update_versions.frozen_versions_toml(frozen))
                self.assertEqual(update_versions.resolve_pinned_file(path, machine=arch), frozen)
                good = update_versions.frozen_versions_toml(frozen)
                entry = '"golang.org/x/net" = "v0.65.0"'
                for invalid in (
                    good.replace(entry, '"unexpected/module" = "v0.64.0"'),
                    good.replace(entry, '"golang.org/x/net" = "main"'),
                    good.replace(entry, '"golang.org/x/net" = "v0.64.0;echo"'),
                    good.replace(entry, ""),
                    good.replace('"go.opentelemetry.io/otel/sdk/log" = "v1.48.0"', ""),
                    good.replace('"github.com/smallstep/certificates" = "v0.31.0"', ""),
                ):
                    path.write_text(invalid)
                    with self.assertRaises(cli.VersionsError):
                        cli.load_versions(path, require_components=True)

    def test_missing_vulnerable_and_unverified_replacement_hold(self):
        base = build_info()
        for data in (
            base.replace("go1.27.5", "go1.27.3"),
            base.replace("v0.64.0", "v0.60.0"),
            base.replace("v1.20.2", "v1.20.1"),
            base.replace("dep\tgolang.org/x/net\tv0.64.0\n", ""),
            base.replace("v0.64.0\n", "v0.64.0\n=>\t../unverified\t(devel)\n"),
            base.replace("v5.5.0", "v5.4.0"),
            base.replace("v0.31.0", "v0.30.2"),
            base.replace("v4.1.9", "v4.1.5"),
            base.replace("v0.95.0", "v0.91.0"),
            base.replace("dep\tgo.opentelemetry.io/otel/sdk/log\tv1.47.0\n", "dep\tgo.opentelemetry.io/otel/sdk/log\tv0.22.0\n"),
            base.replace("dep\tgo.opentelemetry.io/otel/sdk/log\tv1.47.0\n", ""),
        ):
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "HOLD"):
                check_build_security(data)

    def test_exact_reviewed_replacement_versions_must_be_linked(self):
        current = build_info({**LINKED, **LATEST_REVIEWED})
        with redirect_stdout(io.StringIO()):
            check_build_security(current, expected_replacements=LATEST_REVIEWED)
        for data in (
            current.replace("v0.65.0", "v0.64.0"),
            current.replace("v1.21.0", "v1.21.1"),
            current.replace("dep\tgo.opentelemetry.io/otel/log\tv1.48.0\n", ""),
        ):
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "HOLD"):
                check_build_security(data, expected_replacements=LATEST_REVIEWED)

    def test_fixed_jose_v4_cannot_mask_linked_v3(self):
        for module in ("github.com/go-jose/go-jose", "github.com/go-jose/go-jose/v3"):
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "HOLD"):
                check_build_security(build_info() + f"dep\t{module}\tv3.0.5\n")
