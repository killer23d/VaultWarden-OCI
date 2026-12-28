"""Check actual documented public command routes without executing operations."""
from __future__ import annotations

from hybrid_recipients import OFFLINE as FIXTURE_OFFLINE

import argparse
import collections
import io
import re
import shlex
import subprocess
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from vaultwarden_oci import automation, cli, install, operations, operator_settings, recovery_ux, runtime, setup, update_cli

ROOT = Path(__file__).resolve().parents[1]
MANUALS = (
    "README.md", "docs/INSTALL.md", "docs/OPERATIONS.md",
    "docs/RECOVERY.md", "docs/CONFIGURATION.md", "docs/TROUBLESHOOTING.md",
    "docs/SECURITY.md", "development/acceptance/HOST-ACCEPTANCE.md",
    *(str(path.relative_to(ROOT)) for folder in ("runbooks", "reference")
      for path in sorted((ROOT / "docs" / folder).glob("*.md"))),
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
        manual = (ROOT / "docs/reference/COMMANDS.md").read_text(encoding="utf-8")
        documented = set(re.findall(r"\bsudo vwctl guide ([a-z][a-z-]*)", manual))
        self.assertEqual(expected, documented)
        for topic in documented:
            self.assertEqual(cli._parser().parse_args(["guide", topic]).workflow, topic)

    def test_primary_install_does_not_select_preserved_baseline(self) -> None:
        for name in ("README.md", "docs/runbooks/02-INSTALLATION.md"):
            manual = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("git clone --branch " + "v" + "2", manual)
            self.assertIn("immutable", manual)
            self.assertIn("sudo vwctl guide setup", manual)
            self.assertIn("sudo vwctl handover", manual)

    def test_documented_activation_uses_separate_guarded_alternatives(self) -> None:
        protected = {operations.AUTOMATION_TARGET, *operations.TIMER_UNITS}
        for name in MANUALS:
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
                if name in ("docs/runbooks/02-INSTALLATION.md", "development/acceptance/HOST-ACCEPTANCE.md"):
                    self.assertTrue(guide_blocks)
                    self.assertTrue(enable_blocks)
                self.assertTrue(set(guide_blocks).isdisjoint(enable_blocks))

    def test_fenced_examples_parse_without_execution(self) -> None:
        import yaml

        for name in MANUALS:
            if name.startswith("development/"):
                continue
            for language, block in re.findall(r"^```(\w*)\n(.*?)^```$", active_manual(name), re.M | re.S):
                with self.subTest(manual=name, language=language, block=block[:100]):
                    if language == "toml":
                        tomllib.loads(block)
                    elif language == "yaml":
                        yaml.safe_load(block)
                    elif language == "bash":
                        subprocess.run(["bash", "-n"], input=block, text=True, check=True)
                        for line in block.replace("\\\n", " ").splitlines():
                            command = shlex.split(line, comments=True)
                            if command[:1] == ["sudo"]:
                                command = command[1:]
                            if command[:1] == ["./setup.sh"]:
                                setup._parser(collect_site=True).parse_args(command[1:])
                            if command[:1] != ["vwctl"]:
                                continue
                            args = command[1:]
                            if args[0] in {"restore", "recovery", "recovery-kit"}:
                                recovery_ux._parser().parse_args(args)
                            elif args[0] == "update":
                                update_cli._update_parser().parse_args(args[1:])
                            elif args[0] == "host-upgrade":
                                update_cli._host_parser().parse_args(args[1:])
                            else:
                                cli._parser().parse_args(args)

    def test_internal_links_and_heading_anchors(self) -> None:
        def anchors(path):
            counts = collections.Counter()
            result = set()
            for heading in re.findall(r"^#{1,6} (.*)$", path.read_text(encoding="utf-8"), re.M):
                slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
                result.add(slug + (f"-{counts[slug]}" if counts[slug] else ""))
                counts[slug] += 1
            return result

        files = [ROOT / "README.md", ROOT / "RELEASE-NOTES.md", ROOT / "AGENTS.md",
                 *sorted((ROOT / "docs").rglob("*.md")), *sorted((ROOT / "development").rglob("*.md")),
                 ROOT / "tests/host-acceptance/README.md"]
        for path in files:
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if target.startswith(("https://", "http://", "mailto:")):
                    continue
                filename, _, anchor = target.partition("#")
                resolved = (path.parent / filename).resolve() if filename else path
                with self.subTest(manual=path.relative_to(ROOT), target=target):
                    self.assertTrue(resolved.is_relative_to(ROOT))
                    self.assertTrue(resolved.exists())
                    if anchor and resolved.suffix == ".md":
                        self.assertIn(anchor, anchors(resolved))

    def test_offline_identity_instructions_match_pinned_age_tooling(self) -> None:
        manual = (ROOT / "docs/runbooks/02-INSTALLATION.md").read_text(encoding="utf-8")
        for arch in ("amd64", "arm64"):
            self.assertIn(setup.AGE_ASSETS[arch]["archive"], manual)
        self.assertIn(setup.AGE_URL.format(version=setup.AGE_VERSION, arch="amd64"), manual)
        config = mock.Mock(domain="vault.example.com", offline_recovery_recipient=FIXTURE_OFFLINE)
        self.assertIn(f"Age {setup.AGE_VERSION} or a later hybrid-capable release", recovery_ux._kit_readme(config))

    def test_reference_vaultwarden_catalog_defaults_and_ranges(self) -> None:
        manual = active_manual("docs/reference/CONFIGURATION.md")
        for setting in operator_settings.VAULTWARDEN_SETTINGS:
            default = ('true' if setting.default else 'false') if setting.kind == "bool" else (
                f'"{setting.default}"' if setting.kind == "string" else str(setting.default))
            allowed = ("true / false" if setting.kind == "bool" else
                       f"{setting.minimum}–{setting.maximum}" if setting.kind == "int" else
                       "all, none or comma-separated email list" if setting.name == "org_creation_users"
                       else "Nonempty string")
            self.assertIn(f"| `{setting.name}` | `{default}` | {allowed} |", manual)
        config = tomllib.loads(install.CONFIG_TEMPLATE)
        # Public fixture key only; no protected identity or real credentials.
        config["secrets"]["offline_recovery_recipient"] = FIXTURE_OFFLINE
        runtime.parse_config(config)


if __name__ == "__main__":
    unittest.main()
