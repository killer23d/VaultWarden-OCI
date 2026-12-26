"""Inventory an exact checked-out implementation without running operations.

Run from the clean source checkout:
PYTHONPATH=. python /path/to/generate-inventory.py --output /safe/inventory.json
The destination must not exist. No production paths or providers are accessed.
"""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import tomllib
from pathlib import Path

from vaultwarden_oci import cli, install, operator_settings, recovery_ux, runtime, secrets, setup, update_cli


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def parser_inventory(parser: argparse.ArgumentParser) -> tuple[list, list]:
    routes, arguments = [parser.prog], []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                child_routes, child_arguments = parser_inventory(child)
                routes.extend(child_routes)
                arguments.extend(child_arguments)
        elif action.help != argparse.SUPPRESS:
            arguments.append({
                "route": parser.prog,
                "argument": " ".join(action.option_strings) or action.dest,
                "required": action.required,
                "default": str(action.default),
                "choices": list(action.choices) if action.choices else None,
                "nargs": action.nargs,
                "help": action.help,
            })
    return routes, arguments


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--output", type=Path, required=True)
    args = command.parse_args()
    if git("status", "--porcelain"):
        command.error("inventory requires a clean reviewed checkout")
    if args.output.exists():
        command.error("refusing to overwrite evidence")
    files = []
    for name in git("ls-files").splitlines():
        path = Path(name)
        item = {"path": name, "blob": git("hash-object", name)}
        if path.suffix == ".py":
            tree = ast.parse(path.read_text())
            item["definitions"] = [
                {"symbol": node.name, "line": node.lineno, "end": node.end_lineno}
                for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
            ]
        files.append(item)
    routes, arguments = [], []
    for parser in (cli._parser(), recovery_ux._parser(), update_cli._update_parser(),
                   update_cli._host_parser(), setup._parser()):
        subroutes, subargs = parser_inventory(parser)
        routes.extend(subroutes)
        arguments.extend(subargs)
    manifest = {
        "commit": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
        "parser_routes": sorted(set(routes)), "arguments": arguments,
        "template": tomllib.loads(install.CONFIG_TEMPLATE),
        "vaultwarden_settings": [vars(setting) for setting in operator_settings.VAULTWARDEN_SETTINGS],
        "secret_categories": {key: getattr(secrets, key)
                              for key in ("REQUIRED", "OPTIONAL", "TRANSIENT_ONLY", "DERIVED")},
        "managed_paths": {key: str(value) for key, value in vars(runtime.Paths()).items()},
        "systemd": {path.name: path.read_text() for path in sorted(Path("systemd").glob("*"))},
        "versions": tomllib.loads(Path("versions.toml").read_text()), "files": files,
    }
    with args.output.open("x") as handle:
        json.dump(manifest, handle, indent=2, default=str)
        handle.write("\n")


if __name__ == "__main__":
    main()
