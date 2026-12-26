"""Frozen Caddy package policy and evidence gates."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from acceptance_caddy_packages import (
    ORIGIN_PACKAGES, REVIEWED_FIXES, check_advisories, check_inventories,
    check_repositories, inventory,
)
from vaultwarden_oci import cli, update_versions

ROOT = Path(__file__).resolve().parents[1]
PINS = {"busybox": "1.37.0-r35", "busybox-binsh": "1.37.0-r35",
        "ssl_client": "1.37.0-r35", "libssl3": "3.5.10-r0", "libcrypto3": "3.5.10-r0",
        "zlib": "1.4-r0"}
OLD = {**{p: "1.37.0-r31" for p in ORIGIN_PACKAGES["busybox"]},
       **{p: "3.5.9-r0" for p in ORIGIN_PACKAGES["openssl"]},
       "zlib": "1.3.2-r1", "curl": "8.23.0-r0"}


class AlpineSecurityTests(unittest.TestCase):
    def test_frozen_security_profile_participates_in_both_architecture_identities(self):
        for arch in ("amd64", "arm64"):
            f = update_versions.resolve_pinned(ROOT, machine=arch)
            self.assertEqual(dict(f.caddy_alpine_packages), PINS)
            self.assertNotEqual(f.caddy_image, replace(f, caddy_alpine_packages=()).caddy_image)
            self.assertEqual(f.as_dict()["caddy_alpine_security"]["packages"], PINS)
            text = update_versions.frozen_versions_toml(f)
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "versions.toml"
                path.write_text(text)
                self.assertEqual(update_versions.resolve_pinned_file(path, machine=arch), f)
                for invalid in (text.replace('zlib = "1.4-r0"', ""),
                                text.replace('zlib = "1.4-r0"', 'zlib = "1.4-r0;id"'),
                                text.replace('zlib = "1.4-r0"', 'unknown = "1.4-r0"'),
                                text.replace('ssl_client = "1.37.0-r35"', 'ssl_client = "1.37.0-r31"')):
                    path.write_text(invalid)
                    with self.assertRaises(cli.VersionsError):
                        cli.load_versions(path)

    def test_inventory_exact_corrections_no_other_changes(self):
        after = {**OLD, **PINS}
        check_inventories(OLD, after, PINS)
        self.assertEqual(inventory("\n".join(f"{p}-{v}" for p, v in after.items())), after)
        for bad in (OLD, {**after, "curl": "8.24.0-r0"}, {**after, "unknown": "1.0-r0"},
                    {p: v for p, v in after.items() if p != "ssl_client"}):
            with self.assertRaises(ValueError):
                check_inventories(OLD, bad, PINS)

    def test_unsupported_repositories_rejected(self):
        main = update_versions.CADDY_ALPINE_REPOSITORY
        check_repositories(main + "\n" + main.removesuffix("main") + "community\n")
        for raw in ("", main.replace("v3.24", "edge"), main.replace("v3.24", "v3.25"),
                    main + "\nhttps://example.invalid/apk", "@test " + main):
            with self.assertRaises(ValueError):
                check_repositories(raw)

    def test_all_19_reviewed_official_advisories_and_version_floors(self):
        data = {"distroversion": "v3.24", "packages": [
            {"pkg": {"name": name, "secfixes": {v: list(a) for v, a in fixes.items()}}}
            for name, fixes in REVIEWED_FIXES.items()]}
        def compare(a, b):
            parse = lambda v: tuple(map(int, v.replace("-r", ".").split(".")))
            return "=" if parse(a) == parse(b) else ">" if parse(a) > parse(b) else "<"
        self.assertEqual(len(check_advisories(data, PINS, compare)), 19)
        with self.assertRaises(ValueError):
            check_advisories(data, {**PINS, "libssl3": "3.5.9-r0"}, compare)
        with self.assertRaises(ValueError):
            check_advisories({**data, "distroversion": "edge"}, PINS, compare)
        data["packages"][0]["pkg"]["secfixes"] = {}
        with self.assertRaises(ValueError):
            check_advisories(data, PINS, compare)
