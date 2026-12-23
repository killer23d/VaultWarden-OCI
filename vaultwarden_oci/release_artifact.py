"""Installed-owner authentication of the public source release.

GitHub's fixed repository REST origin is the trust anchor: immutable release
metadata binds the uploaded archive SHA-256 and the tag binds a commit/tree.
No candidate-owned code participates in these checks.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import stat
import tarfile
from dataclasses import dataclass
from pathlib import Path

from .update_versions import UpdateError

API = "https://api.github.com/repos/killer23d/VaultWarden-OCI"
WEB = "https://github.com/killer23d/VaultWarden-OCI"
ASSET = "vaultwarden-oci-source.tar.gz"
LIMIT = 64 * 1024 * 1024
MAX_ENTRIES = 4096
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
STABLE = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def _oid(value):
    if not isinstance(value, str) or not HEX40.fullmatch(value):
        raise UpdateError("invalid Git object identity")
    return value


def _path(value):
    if (not isinstance(value, str) or not value or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(p in ("", ".", "..", ".git") for p in value.split("/"))):
        raise UpdateError("unsafe release inventory path")
    return value


def _object_hash(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


@dataclass(frozen=True)
class Proof:
    commit: str
    tree: str
    digest: str
    files: tuple[tuple[str, str, str], ...]


def tree_inventory(payload, tree):
    if (not isinstance(payload, dict) or payload.get("sha") != tree
            or payload.get("truncated") is not False or not isinstance(payload.get("tree"), list)
            or len(payload["tree"]) > MAX_ENTRIES):
        raise UpdateError("incomplete or mismatched Git tree")
    entries = {}
    for entry in payload["tree"]:
        if not isinstance(entry, dict):
            raise UpdateError("invalid Git tree entry")
        path = _path(entry.get("path"))
        mode, kind, oid = entry.get("mode"), entry.get("type"), _oid(entry.get("sha"))
        if path in entries or (mode, kind) not in {("040000", "tree"), ("100644", "blob"), ("100755", "blob")}:
            raise UpdateError("duplicate or unsupported Git tree entry")
        entries[path] = (mode, oid)
    children = {"": []}
    for path, (mode, oid) in entries.items():
        parent, _, name = path.rpartition("/")
        if parent and entries.get(parent, ("", ""))[0] != "040000":
            raise UpdateError("Git tree parent missing")
        if mode == "040000":
            children.setdefault(path, [])
        children.setdefault(parent, []).append((name, mode, oid))
    for path, rows in children.items():
        # Git tree order compares directories as if a slash follows the name.
        raw = b"".join(mode.lstrip("0").encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid)
                       for name, mode, oid in sorted(rows, key=lambda row: (row[0] + ("/" if row[1] == "040000" else "")).encode()))
        expected = entries[path][1] if path else tree
        if _object_hash("tree", raw) != expected:
            raise UpdateError("Git tree hash mismatch")
    return tuple(sorted((p, m, o) for p, (m, o) in entries.items() if m != "040000"))


def authenticate(tag, getter, downloader):
    if not isinstance(tag, str) or not STABLE.fullmatch(tag.removeprefix("v")):
        raise UpdateError("invalid stable release tag")
    release = getter(API + "/releases/tags/" + tag)
    if (not isinstance(release, dict) or release.get("tag_name") != tag
            or release.get("immutable") is not True or release.get("draft") is not False
            or release.get("prerelease") is not False):
        raise UpdateError("stable release is not authenticated immutable metadata")
    assets = release.get("assets")
    if not isinstance(assets, list) or len(assets) != 1 or not isinstance(assets[0], dict):
        raise UpdateError("expected exactly one immutable source asset")
    asset = assets[0]
    url = WEB + "/releases/download/" + tag + "/" + ASSET
    digest, size = asset.get("digest"), asset.get("size")
    if (asset.get("name") != ASSET or asset.get("state") != "uploaded"
            or asset.get("browser_download_url") != url
            or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
            or type(size) is not int or not 0 < size <= LIMIT):
        raise UpdateError("invalid independent source asset digest or metadata")
    ref = getter(API + "/git/ref/tags/" + tag)
    if not isinstance(ref, dict) or ref.get("ref") != "refs/tags/" + tag:
        raise UpdateError("release tag identity mismatch")
    obj = ref.get("object")
    # Require a direct immutable commit tag, not an ambiguous tag chain.
    if not isinstance(obj, dict) or obj.get("type") != "commit":
        raise UpdateError("release tag must directly identify a commit")
    commit = _oid(obj.get("sha"))
    record = getter(API + "/git/commits/" + commit)
    if not isinstance(record, dict) or record.get("sha") != commit or not isinstance(record.get("tree"), dict):
        raise UpdateError("release commit identity mismatch")
    tree = _oid(record["tree"].get("sha"))
    files = tree_inventory(getter(API + "/git/trees/" + tree + "?recursive=1"), tree)
    raw = downloader(url)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest[7:]:
        raise UpdateError("source asset digest or size mismatch")
    return raw, Proof(commit, tree, digest[7:], files)


def verified_contents(raw, proof):
    """Validate the entire archive before writing any candidate bytes."""
    if len(raw) > LIMIT or hashlib.sha256(raw).hexdigest() != proof.digest:
        raise UpdateError("source archive digest mismatch")
    expected = {path: (mode, oid) for path, mode, oid in proof.files}
    dirs = {"source"}
    for path in expected:
        parts = path.split("/")
        dirs.update("source/" + "/".join(parts[:i]) for i in range(1, len(parts)))
    seen = set()
    contents = {}
    total = 0
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
            expanded = compressed.read(LIMIT + 1)
        if len(expanded) > LIMIT:
            raise UpdateError("expanded source archive exceeds allowed size")
        with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
            for member in archive:
                name = _path(member.name)
                if name in seen or len(seen) >= MAX_ENTRIES:
                    raise UpdateError("duplicate or excessive source archive entry")
                seen.add(name)
                if member.isdir():
                    if name not in dirs or member.mode & 0o7000:
                        raise UpdateError("unexpected source archive directory")
                    continue
                if not member.isreg() or not name.startswith("source/") or getattr(member, "sparse", None):
                    raise UpdateError("unsupported source archive entry")
                path = name[7:]
                mode, oid = expected.get(path, ("", ""))
                total += member.size
                if (not mode or member.size < 0 or total > LIMIT
                        or member.mode & 0o7777 != int(mode[-3:], 8)):
                    raise UpdateError("source archive path, size or mode mismatch")
                stream = archive.extractfile(member)
                if stream is None:
                    raise UpdateError("source archive member unreadable")
                data = stream.read()
                if len(data) != member.size or _object_hash("blob", data) != oid:
                    raise UpdateError("source archive blob mismatch")
                contents[path] = (data, int(mode[-3:], 8))
    except (OSError, tarfile.TarError, EOFError, ValueError) as exc:
        raise UpdateError("invalid source archive") from exc
    if set(contents) != set(expected):
        raise UpdateError("source archive inventory incomplete")
    return contents


def materialize(raw, proof, destination):
    files = verified_contents(raw, proof)
    root = destination / "source"
    root.mkdir(mode=0o700)
    for name, (data, mode) in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
        path.chmod(mode)
    return root


def verify_source(root, proof):
    """Recheck the exact private source tree immediately before planning/apply."""
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise UpdateError("authenticated source root is not a directory")
    expected = {p: (m, o) for p, m, o in proof.files}
    seen = set()
    for path in root.rglob("*"):
        info = path.lstat()
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            if not any(p.startswith(name + "/") for p in expected):
                raise UpdateError("unexpected source directory")
            continue
        if not stat.S_ISREG(info.st_mode) or name not in expected:
            raise UpdateError("unexpected source entry")
        mode, oid = expected[name]
        if stat.S_IMODE(info.st_mode) != int(mode[-3:], 8) or _object_hash("blob", path.read_bytes()) != oid:
            raise UpdateError("authenticated source changed")
        seen.add(name)
    if seen != set(expected):
        raise UpdateError("authenticated source incomplete")


def predecessors(root):
    """Strict, authenticated manifest; absence is never a wildcard."""
    try:
        policy = unique_json((root / "release-predecessors.json").read_bytes())
    except (OSError, ValueError) as exc:
        raise UpdateError("invalid or missing authenticated predecessor policy") from exc
    if (not isinstance(policy, dict) or set(policy) != {"schema_version", "predecessors"}
            or type(policy["schema_version"]) is not int or policy["schema_version"] != 1
            or not isinstance(policy["predecessors"], list)):
        raise UpdateError("unsupported predecessor policy")
    rows = set()
    for row in policy["predecessors"]:
        if not isinstance(row, dict) or set(row) != {"version", "architecture", "installed_sha256"}:
            raise UpdateError("invalid predecessor row")
        version, arch, digest = row["version"], row["architecture"], row["installed_sha256"]
        if (not isinstance(version, str) or not STABLE.fullmatch(version)
                or arch not in ("arm64", "amd64") or not isinstance(digest, str)
                or not HEX64.fullmatch(digest)):
            raise UpdateError("invalid predecessor identity")
        identity = (version, arch, digest)
        if identity in rows:
            raise UpdateError("duplicate predecessor identity")
        rows.add(identity)
    return rows


def installed_fingerprint(root):
    """Bind the complete installed immutable release, including canonical pins."""
    rows = []
    for path in [root, *sorted(root.rglob("*"))]:
        info = path.lstat()
        mode = stat.S_IMODE(info.st_mode)
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode) and mode == 0o555:
            rows.append([name, "directory", mode])
        elif stat.S_ISREG(info.st_mode) and mode in (0o444, 0o555):
            rows.append([name, "file", mode, hashlib.sha256(path.read_bytes()).hexdigest()])
        else:
            raise UpdateError("predecessor contains unexpected type or writable mode")
    return hashlib.sha256(json.dumps(rows, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def eligible(source, installed, version, arch):
    rows = predecessors(source)
    if not STABLE.fullmatch(version):
        return False, "historical prerelease or developer snapshot has no public upgrade path; use a supported fresh installation and recovery"
    candidates = {digest for v, a, digest in rows if (v, a) == (version, arch)}
    if not candidates:
        return False, "installed release and architecture are not declared supported predecessors"
    if installed_fingerprint(installed) not in candidates:
        return False, "installed release does not match a declared predecessor inventory"
    return True, "newer authenticated stable release with an exact supported predecessor"
