"""CI evidence: exact installed Alpine origin corrections, signed branch only."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vaultwarden_oci.update_versions import CADDY_ALPINE_REPOSITORY, resolve_pinned_file

REVIEWED_FIXES = {
    "busybox": {
        "1.37.0-r32": {"CVE-2026-140044"},
        "1.37.0-r33": {"CVE-2026-38754"},
        "1.37.0-r34": {"CVE-2026-38753"},
        "1.37.0-r35": {"CVE-2025-60876", "CVE-2026-124747", "CVE-2026-38755"},
    },
    "openssl": {
        "3.5.9-r1": {"CVE-2026-88822", "CVE-2026-88823", "CVE-2026-95691", "CVE-2026-95692", "CVE-2026-107496"},
        "3.5.9-r2": {"CVE-2026-107493", "CVE-2026-124709"},
        "3.5.10-r0": {"CVE-2026-84785", "CVE-2026-84786", "CVE-2026-107494", "CVE-2026-120666", "CVE-2026-121482"},
    },
    "zlib": {"1.4-r0": {"CVE-2026-4738"}},
}
ORIGIN_PACKAGES = {
    "busybox": ("busybox", "busybox-binsh", "ssl_client"),
    "openssl": ("libcrypto3", "libssl3"),
    "zlib": ("zlib",),
}


def inventory(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([A-Za-z0-9_.+-]+?)-([0-9][A-Za-z0-9_.+-]*-r[0-9]+)", line)
        if not match or match[1] in result:
            raise ValueError("unexpected or duplicate APK inventory row")
        result[match[1]] = match[2]
    if not result:
        raise ValueError("APK inventory absent")
    return result


def check_inventories(before: dict, after: dict, pins: dict) -> None:
    if set(pins) != {p for names in ORIGIN_PACKAGES.values() for p in names}:
        raise ValueError("reviewed Alpine package profile incomplete")
    if set(before) != set(after) or not pins.keys() <= before.keys():
        raise ValueError("Alpine package membership changed unexpectedly")
    expected = {**before, **pins}
    if after != expected:
        raise ValueError("Alpine runtime does not match exact reviewed correction")


def check_repositories(text: str) -> None:
    rows = {line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")}
    if (CADDY_ALPINE_REPOSITORY not in rows
            or not rows <= {CADDY_ALPINE_REPOSITORY, CADDY_ALPINE_REPOSITORY.removesuffix("main") + "community"}):
        raise ValueError("unsupported Alpine repository")


def check_advisories(data: dict, pins: dict, compare) -> list[dict]:
    if data.get("distroversion") != "v3.24":
        raise ValueError("wrong official Alpine security database branch")
    origins = {row["pkg"]["name"]: row["pkg"]["secfixes"] for row in data["packages"]}
    results = []
    for origin, fixes in REVIEWED_FIXES.items():
        for floor, advisories in fixes.items():
            if not advisories <= set(origins.get(origin, {}).get(floor, [])):
                raise ValueError(f"official advisory data changed for {origin} {floor}")
            for name in ORIGIN_PACKAGES[origin]:
                if compare(pins[name], floor) not in {"=", ">"}:
                    raise ValueError(f"installed {name} below official fix {floor}")
            results.extend({"origin": origin, "advisory": adv, "fix": floor} for adv in sorted(advisories))
    return results


def output(image: str, *argv: str) -> str:
    return subprocess.run(["docker", "run", "--rm", "--entrypoint", argv[0], image, *argv[1:]],
                          check=True, text=True, capture_output=True).stdout


def main() -> None:
    image, arch, directory = sys.argv[1:]
    out = Path(directory)
    frozen = resolve_pinned_file(ROOT / "versions.toml", machine=arch)
    pins = dict(frozen.caddy_alpine_packages)
    base = frozen.caddy_runtime_image.reference
    raw_before, raw_after = output(base, "apk", "info", "-v"), output(image, "apk", "info", "-v")
    before, after = inventory(raw_before), inventory(raw_after)
    (out / "alpine-base-packages.json").write_text(json.dumps(before, indent=2, sort_keys=True) + "\n")
    (out / "alpine-custom-packages.json").write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")
    check_inventories(before, after, pins)
    for name, target in (("base", base), ("custom", image)):
        branch = output(target, "cat", "/etc/alpine-release").strip()
        if not re.fullmatch(r"3\.24\.[0-9]+", branch):
            raise ValueError("unexpected Alpine runtime release")
        repos = output(target, "cat", "/etc/apk/repositories")
        check_repositories(repos)
        (out / f"alpine-{name}-repositories.txt").write_text(repos)
    data = json.loads((out / "alpine-secdb-main.json").read_text())
    records = check_advisories(data, after, lambda a, b: output(image, "apk", "version", "-t", a, b).strip())
    (out / "alpine-reviewed-fixes.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
    print(f"ALPINE_PACKAGE_CORRECTIONS=PASS reviewed_origin_advisories={len(records)} architecture={arch}")


if __name__ == "__main__":
    main()
