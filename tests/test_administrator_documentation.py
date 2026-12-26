"""Check actual documented public command routes without executing operations."""
from __future__ import annotations

import argparse
import io
import re
import shlex
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from vaultwarden_oci import automation, cli, operations, recovery_ux, update_cli

ROOT = Path(__file__).resolve().parents[1]
MANUALS = (
    "README.md", "docs/INSTALL.md", "docs/OPERATIONS.md",
    "docs/RECOVERY.md", "docs/CONFIGURATION.md", "docs/TROUBLESHOOTING.md",
    "docs/SECURITY.md", "development/acceptance/HOST-ACCEPTANCE.md",
)


def active_manual(name: str) -> str:
    text = (ROOT / name).read_text(encoding="utf-8")
    if name == "development/acceptance/HOST-ACCEPTANCE.md":
        # Historical acceptance transcripts are evidence, not current commands.
        text = text.split("## Acceptance record\n", 1)[1]
    return text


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
            manual = active_manual(name)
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

    def test_documented_activation_uses_separate_guarded_alternatives(self) -> None:
        protected = {operations.AUTOMATION_TARGET, *operations.TIMER_UNITS}
        for name in ("docs/INSTALL.md", "docs/OPERATIONS.md", "development/acceptance/HOST-ACCEPTANCE.md"):
            with self.subTest(manual=name):
                blocks = re.findall(r"```bash\n(.*?)```", active_manual(name), re.DOTALL)
                guide_blocks, enable_blocks = [], []
                for index, block in enumerate(blocks):
                    commands = [shlex.split(line, comments=True)
                                for line in block.replace("\\\n", " ").splitlines()]
                    for command in commands:
                        if command[:1] == ["sudo"]:
                            command = command[1:]
                        if command[:1] == ["systemctl"] and protected.intersection(command):
                            self.assertFalse({"start", "enable", "restart"}.intersection(command), command)
                        if command[:3] == ["vwctl", "guide", "automation"]:
                            cli._parser().parse_args(command[1:])
                            guide_blocks.append(index)
                        if command[:3] == ["vwctl", "automation", "enable"]:
                            args = cli._parser().parse_args(command[1:])
                            self.assertTrue(args.yes, "advanced activation must carry explicit consent")
                            enable_blocks.append(index)
                            with mock.patch.object(automation, "enable") as enable, redirect_stdout(io.StringIO()):
                                self.assertEqual(update_cli.main(command[1:]), 0)
                                enable.assert_called_once()
                                enable.reset_mock()
                                self.assertEqual(update_cli.main([value for value in command[1:] if value != "--yes"]), 2)
                                enable.assert_not_called()
                    if index in enable_blocks:
                        # A copyable advanced activation example must not also
                        # dispatch apt, DNS, another activation or other work.
                        self.assertEqual(len([command for command in commands if command]), 1)
                self.assertTrue(guide_blocks)
                self.assertTrue(enable_blocks)
                self.assertTrue(set(guide_blocks).isdisjoint(enable_blocks))


if __name__ == "__main__":
    unittest.main()
