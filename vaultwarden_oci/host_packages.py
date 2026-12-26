"""Shared Ubuntu upgrade semantics and fail-closed simulation interpretation."""
from __future__ import annotations

import re
from dataclasses import dataclass

UPGRADE_OPTIONS = ("--with-new-pkgs", "--no-remove")
_SUMMARY = re.compile(
    r"^(\d+) upgraded, (\d+) newly installed, (\d+) to remove and (\d+) not upgraded\.$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class UpgradePreview:
    upgraded: int
    added: int
    held: int

    @property
    def available(self) -> int:
        return self.upgraded + self.added


def upgrade_command(*, simulate: bool, cached: bool = False) -> list[str]:
    if cached and not simulate:
        raise ValueError("cached mode is simulation-only")
    return [
        "apt-get", "-s" if simulate else "-y", *UPGRADE_OPTIONS,
        *(["-o", "Debug::NoLocking=1"] if cached else []), "upgrade",
    ]


def parse_preview(stdout: str) -> UpgradePreview:
    """APT C-locale summary and transaction rows must agree, with no removals."""
    summaries = _SUMMARY.findall(stdout)
    if len(summaries) != 1:
        raise ValueError("Ubuntu package simulation summary is missing or ambiguous")
    upgraded, added, removed, held = map(int, summaries[0])
    if removed or any(line.startswith(("Remv ", "Purg ")) for line in stdout.splitlines()):
        raise ValueError("Ubuntu package simulation would remove packages; no upgrade permitted")
    installed = [line.split()[1] for line in stdout.splitlines()
                 if re.match(r"^Inst\s+\S+", line)]
    if len(installed) != upgraded + added or len(set(installed)) != len(installed):
        raise ValueError("Ubuntu package simulation summary and install rows disagree")
    return UpgradePreview(upgraded, added, held)
