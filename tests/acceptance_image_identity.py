"""Bind an exact Docker save archive to its local image configuration and scan."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile


DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def digest(stream) -> str:
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(chunk)
    return "sha256:" + h.hexdigest()


def read_member(archive, name, limit=16 * 1024 * 1024):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe archive member reference")
    try:
        member = archive.getmember(name)
    except KeyError as exc:
        raise ValueError("required archive member missing") from exc
    if not member.isfile() or member.size > limit:
        raise ValueError("unexpected manifest/config member")
    with archive.extractfile(member) as stream:
        return stream.read()


def prove_oci_target(archive, expected_id, config_id, layer_names, arch):
    """For containerd image stores, bind a target digest through the OCI graph.

    No semantic equality fallback: every traversed descriptor is checked against
    its raw bytes, and its final config and layers must be the Docker save entry.
    """
    index_raw = read_member(archive, "index.json")
    index = json.loads(index_raw)
    if index.get("schemaVersion") != 2:
        raise ValueError("invalid OCI save index")
    def desc_bytes(desc):
        target = desc.get("digest", "")
        if not DIGEST.fullmatch(target):
            raise ValueError("invalid OCI descriptor digest")
        name = "blobs/sha256/" + target.split(":")[1]
        raw = read_member(archive, name)
        if "sha256:" + hashlib.sha256(raw).hexdigest() != target or len(raw) != desc.get("size"):
            raise ValueError("OCI descriptor bytes mismatch")
        return raw

    def eligible(desc):
        platform = desc.get("platform")
        return not platform or (platform.get("architecture") == arch and platform.get("os") == "linux")

    def walk(obj, chain, depth):
        if depth > 4 or obj.get("schemaVersion") != 2:
            raise ValueError("invalid OCI manifest graph")
        if "manifests" in obj:
            for desc in obj["manifests"]:
                if eligible(desc):
                    yield from walk(json.loads(desc_bytes(desc)), chain + [desc["digest"]], depth + 1)
        elif "config" in obj and "layers" in obj:
            if obj["config"].get("digest") != config_id:
                return
            desc_bytes(obj["config"])
            names = []
            for layer in obj["layers"]:
                d = layer.get("digest", "")
                if not DIGEST.fullmatch(d):
                    raise ValueError("invalid OCI layer digest")
                name = "blobs/sha256/" + d.split(":")[1]
                member = archive.getmember(name)
                if not member.isfile() or member.size != layer.get("size"):
                    raise ValueError("OCI layer descriptor size mismatch")
                names.append(name)
            if names == layer_names:
                yield chain

    if "sha256:" + hashlib.sha256(index_raw).hexdigest() == expected_id:
        paths = list(walk(index, [expected_id], 0))
    else:
        roots = [d for d in index.get("manifests", []) if d.get("digest") == expected_id and eligible(d)]
        if len(roots) != 1:
            raise ValueError("Docker target digest not uniquely present in OCI save index")
        paths = list(walk(json.loads(desc_bytes(roots[0])), [expected_id], 0))
    if len(paths) != 1:
        raise ValueError("Docker target does not uniquely bind the saved config and layers")
    return paths[0]


def inspect_archive(path: Path, expected_id: str, expected_layers: list[str], arch: str) -> dict:
    if not DIGEST.fullmatch(expected_id) or not all(DIGEST.fullmatch(x) for x in expected_layers):
        raise ValueError("invalid Docker image identity")
    with tarfile.open(path, "r:*") as archive:
        members = archive.getmembers()
        if len({m.name for m in members}) != len(members):
            raise ValueError("duplicate Docker archive member")
        manifest = json.loads(read_member(archive, "manifest.json"))
        if not isinstance(manifest, list) or len(manifest) != 1:
            raise ValueError("exactly one Docker image expected")
        entry = manifest[0]
        raw = read_member(archive, entry["Config"])
        actual_id = "sha256:" + hashlib.sha256(raw).hexdigest()
        config = json.loads(raw)
        layers = entry["Layers"]
        ids = config["rootfs"]["diff_ids"]
        print(f"DOCKER_INSPECT_ID={expected_id}")
        print(f"ARCHIVE_RAW_CONFIG_ID={actual_id}")
        print("DOCKER_ROOTFS_DIFF_IDS_MATCH=" + str(ids == expected_layers).upper())
        if ids != expected_layers:
            raise ValueError("Docker rootfs identity differs from the saved archive")
        target_chain = []
        if actual_id != expected_id:
            target_chain = prove_oci_target(archive, expected_id, actual_id, layers, arch)
            print("DOCKER_OCI_TARGET_CHAIN=" + ",".join(target_chain))
        if config.get("architecture") != arch or config.get("os") != "linux":
            raise ValueError("Docker archive platform mismatch")
        if len(layers) != len(ids) or not layers:
            raise ValueError("Docker archive layer coverage mismatch")
        for name, diffid in zip(layers, ids, strict=True):
            path_ref = PurePosixPath(name)
            if path_ref.is_absolute() or ".." in path_ref.parts:
                raise ValueError("unsafe layer member reference")
            member = archive.getmember(name)
            if not member.isfile():
                raise ValueError("nonregular image layer")
            # Docker's OCI-style save uses content-addressed blob paths.
            if len(path_ref.parts) == 3 and path_ref.parts[:2] == ("blobs", "sha256"):
                with archive.extractfile(member) as stream:
                    if digest(stream) != "sha256:" + path_ref.name:
                        raise ValueError("layer blob digest mismatch")
            # Compare uncompressed layer bytes to rootfs DiffID (tar or gzip).
            with archive.extractfile(member) as stream:
                magic = stream.read(4)
            with archive.extractfile(member) as stream:
                if magic.startswith(b"\x1f\x8b"):
                    with gzip.GzipFile(fileobj=stream) as uncompressed:
                        observed = digest(uncompressed)
                elif magic == b"\x28\xb5\x2f\xfd":
                    raise ValueError("zstd layer verification not supported; no silent acceptance")
                else:
                    observed = digest(stream)
            if observed != diffid:
                raise ValueError("layer uncompressed DiffID mismatch")
    with path.open("rb") as stream:
        archive_id = digest(stream)
    return {"docker_image_id": expected_id, "oci_target_chain": target_chain,
            "image_config_digest": actual_id, "archive_digest": archive_id,
            "architecture": arch, "diff_ids": ids, "config": config}


def scan_identity(receipt: dict, scan: dict, archive: Path) -> None:
    with archive.open("rb") as stream:
        if digest(stream) != receipt["archive_digest"]:
            raise ValueError("scanned archive changed")
    metadata = scan.get("Metadata", {})
    expected = receipt["image_config_digest"]
    observed = metadata.get("ImageID")
    print(f"SCAN_IMAGE_ID={observed}")
    print(f"SCAN_CONFIG_EXPECTED={expected}")
    print("SCAN_CONFIG_JSON_EQUAL=" + str(metadata.get("ImageConfig") == receipt["config"]).upper())
    print("SCAN_DIFF_IDS_EQUAL=" + str(metadata.get("DiffIDs") == receipt["diff_ids"]).upper())
    # Preserve the original strict identity rule; additional records diagnose
    # discrepancies but never turn an identity mismatch into a passing scan.
    if observed != expected:
        raise ValueError("scanner image identity mismatch")
    results = scan.get("Results")
    if not isinstance(results, list) or not results or not any(result.get("Packages") for result in results):
        raise ValueError("scanner reported no package inventory")
    counts: dict[str, int] = {}
    for result in results:
        for vuln in result.get("Vulnerabilities") or []:
            severity = vuln.get("Severity", "UNKNOWN")
            counts[severity] = counts.get(severity, 0) + 1
    print("SCAN_COUNTS=" + json.dumps(counts, sort_keys=True))
    print("SCAN_IDENTITY=PASS; SECURITY_DISPOSITION=PENDING_REVIEW")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("image_id")
    parser.add_argument("layers_json")
    parser.add_argument("architecture", choices=("amd64", "arm64"))
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--scan", type=Path)
    args = parser.parse_args()
    if args.scan:
        receipt = json.loads(args.receipt.read_text())
        if (receipt["docker_image_id"] != args.image_id or receipt["architecture"] != args.architecture
                or receipt["diff_ids"] != json.loads(args.layers_json)):
            raise ValueError("receipt not bound to expected Docker image")
        scan_identity(receipt, json.loads(args.scan.read_text()), args.archive)
    else:
        receipt = inspect_archive(args.archive, args.image_id, json.loads(args.layers_json), args.architecture)
        args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        print(f"ARCHIVE_CONFIG_ID={receipt['image_config_digest']}")
        print(f"ARCHIVE_DIGEST={receipt['archive_digest']}")
        print(f"ARCHIVE_LAYER_COUNT={len(receipt['diff_ids'])}")
        print("DOCKER_ARCHIVE_IDENTITY=PASS")


if __name__ == "__main__":
    main()
