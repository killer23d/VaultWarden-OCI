#!/usr/bin/env python3
"""Build and validate an exact Git source archive; never publishes anything."""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from vaultwarden_oci import release_artifact as artifact


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    commit = artifact._oid(args.commit)
    tree = artifact._oid(args.tree)
    if git("rev-parse", commit + "^{commit}").decode().strip() != commit:
        parser.error("commit identity mismatch")
    if git("rev-parse", commit + "^{tree}").decode().strip() != tree:
        parser.error("tree identity mismatch")
    entries = []
    for row in git("ls-tree", "-r", "-t", "-z", commit).split(b"\0"):
        if not row:
            continue
        info, path = row.split(b"\t", 1)
        mode, kind, oid = info.decode().split()
        entries.append(dict(path=path.decode(), mode=mode, type=kind, sha=oid))
    inventory = artifact.tree_inventory(dict(sha=tree, truncated=False, tree=entries), tree)
    archive = gzip.compress(git("-c", "tar.umask=0022", "archive", "--format=tar",
                                "--prefix=source/", commit), mtime=0)
    digest = hashlib.sha256(archive).hexdigest()
    proof = artifact.Proof(commit, tree, digest, inventory)
    artifact.verified_contents(archive, proof)
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / artifact.ASSET
    metadata = args.output / "source-release-evidence.json"
    if target.exists() or metadata.exists():
        parser.error("refusing to overwrite existing release evidence")
    with target.open("xb") as file:
        file.write(archive)
    record = dict(commit=commit, tree=tree, sha256=digest, size=len(archive),
                  files=len(inventory), asset=artifact.ASSET)
    with metadata.open("x") as file:
        json.dump(record, file, indent=2, sort_keys=True)
        file.write("\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
