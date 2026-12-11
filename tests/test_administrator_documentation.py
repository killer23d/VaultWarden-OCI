"""Check actual documented public command routes without executing operations."""
from __future__ import annotations

import argparse
import re
import unittest
from pathlib import Path

from vaultwarden_oci import cli, recovery_ux, update_cli

ROOT = Path(__file__).resolve().parents[1]
MANUALS = (
    "README.md", "docs/INSTALL.md", "docs/OPERATIONS.md",
    "docs/RECOVERY.md", "docs/CONFIGURATION.md", "docs/TROUBLESHOOTING.md",
    "docs/SECURITY.md",
)


def children(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices
    return {}


class AdministratorDocumentationTests(unittest.TestCase):
    def test_documented_command_routes_match_authoritative_parsers(self) -> None:
        base = children(cli._parser())
        routes = dict(base)
        routes.update(children(recovery_ux._parser()))
        routes["update"] = update_cli._update_parser()
        routes["host-upgrade"] = update_cli._host_parser()
        for name in MANUALS:
            manual = (ROOT / name).read_text(encoding="utf-8")
            for match in re.finditer(r"\bsudo vwctl[ \t]+([a-z][a-z-]*(?:[ \t]+[a-z][a-z-]*){0,2})", manual):
                tokens = match.group(1).split()
                with self.subTest(manual=name, route=" ".join(tokens)):
                    self.assertIn(tokens[0], routes)
                    parser = routes[tokens[0]]
                    for token in tokens[1:]:
                        subcommands = children(parser)
                        if not subcommands:
                            break
                        self.assertIn(token, subcommands)
                        parser = subcommands[token]

    def test_documented_guide_topics_cover_parser_choices(self) -> None:
        guide = children(cli._parser())["guide"]
        expected = set(next(action.choices for action in guide._actions if action.dest == "workflow"))
        manual = (ROOT / "docs/OPERATIONS.md").read_text(encoding="utf-8")
        documented = set(re.findall(r"\bsudo vwctl guide ([a-z][a-z-]*)", manual))
        self.assertEqual(expected, documented)
        for topic in documented:
            self.assertEqual(cli._parser().parse_args(["guide", topic]).workflow, topic)

    def test_primary_install_does_not_select_preserved_baseline(self) -> None:
        for name in ("README.md", "docs/INSTALL.md"):
            manual = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("git clone --branch " + "v" + "2", manual)
            self.assertIn("immutable", manual)
            self.assertIn("sudo vwctl guide setup", manual)
            self.assertIn("sudo vwctl handover", manual)


if __name__ == "__main__":
    unittest.main()
