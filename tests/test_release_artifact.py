"""Public archive authentication and predecessor policy; all inputs isolated."""
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from vaultwarden_oci import release_artifact as a
from vaultwarden_oci.update_versions import UpdateError


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.repo), *args])
        self.git = git
        git("init", "-q")
        (self.repo / "directory").mkdir()
        (self.repo / "directory/file").write_bytes(b"verified bytes\n")
        (self.repo / "program").write_bytes(b"#!/bin/sh\n")
        (self.repo / "program").chmod(0o755)
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")
        self.commit = git("rev-parse", "HEAD").decode().strip()
        self.tree = git("rev-parse", "HEAD^{tree}").decode().strip()
        rows = []
        for line in git("ls-tree", "-r", "-t", "HEAD").decode().splitlines():
            meta, path = line.split("\t")
            mode, kind, oid = meta.split()
            rows.append(dict(path=path, mode=mode, type=kind, sha=oid))
        self.inventory = dict(sha=self.tree, truncated=False, tree=rows)
        self.raw = gzip.compress(git("-c", "tar.umask=0022", "archive", "--prefix=source/", "HEAD"), mtime=0)
        self.tag = "v1.0.0"
        self.url = a.WEB + "/releases/download/" + self.tag + "/" + a.ASSET
        self.release = dict(tag_name=self.tag, immutable=True, draft=False, prerelease=False,
                            assets=[dict(name=a.ASSET, state="uploaded", browser_download_url=self.url,
                                         size=len(self.raw), digest="sha256:"+hashlib.sha256(self.raw).hexdigest())])
        self.ref = dict(ref="refs/tags/"+self.tag, object=dict(type="commit", sha=self.commit))
        self.record = dict(sha=self.commit, tree=dict(sha=self.tree))

    def authenticate(self, raw=None):
        getter = mock.Mock(side_effect=[self.release, self.ref, self.record, self.inventory])
        download = mock.Mock(return_value=self.raw if raw is None else raw)
        data, proof = a.authenticate(self.tag, getter, download)
        download.assert_called_once_with(self.url)
        return data, proof

    def test_real_git_archive_roundtrip_and_mutation(self):
        raw, proof = self.authenticate()
        root = a.materialize(raw, proof, self.root)
        a.verify_source(root, proof)
        self.assertEqual((root / "directory/file").read_bytes(), b"verified bytes\n")
        (root / "program").chmod(0o644)
        with self.assertRaisesRegex(UpdateError, "changed"):
            a.verify_source(root, proof)

    def test_digest_mismatch(self):
        with self.assertRaisesRegex(UpdateError, "digest or size"):
            self.authenticate(self.raw[:-1]+b"x")

    def test_mutable_release(self):
        self.release["immutable"] = False
        download = mock.Mock()
        with self.assertRaisesRegex(UpdateError, "immutable"):
            a.authenticate(self.tag, mock.Mock(return_value=self.release), download)
        download.assert_not_called()

    def test_wrong_tag_and_truncated_tree(self):
        self.ref["object"]["type"] = "tag"
        with self.assertRaises(UpdateError):
            self.authenticate()
        self.ref["object"]["type"] = "commit"
        self.inventory["truncated"] = True
        with self.assertRaises(UpdateError):
            self.authenticate()

    def test_changed_tree_hash(self):
        self.inventory["tree"][-1]["sha"] = "a"*40
        with self.assertRaisesRegex(UpdateError, "tree hash"):
            self.authenticate()

    def test_archive_even_with_matching_digest_rejects_wrong_blob_and_link(self):
        _, proof = self.authenticate()
        for kind in ("blob", "link", "traversal", "duplicate", "missing"):
            with self.subTest(kind=kind):
                buffer = io.BytesIO()
                with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
                    entry = tarfile.TarInfo("source/directory/file")
                    data = b"wrong" if kind == "blob" else b"verified bytes\n"
                    entry.size = len(data)
                    if kind == "link":
                        entry.type = tarfile.SYMTYPE
                        entry.linkname = "/etc/passwd"
                    if kind == "traversal":
                        entry.name = "source/../outside"
                    tar.addfile(entry, io.BytesIO(data))
                    if kind == "duplicate":
                        tar.addfile(entry, io.BytesIO(data))
                raw = buffer.getvalue()
                with self.assertRaises(UpdateError):
                    a.verified_contents(raw, replace(proof, digest=hashlib.sha256(raw).hexdigest()))

    def test_unlisted_asset_and_duplicate_json(self):
        self.release["assets"].append(self.release["assets"][0])
        with self.assertRaises(UpdateError):
            self.authenticate()
        with self.assertRaises(ValueError):
            a.unique_json('{"digest":"a","digest":"b"}')


class PredecessorTests(unittest.TestCase):
    def test_exact_arch_version_and_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            installed = root / "current"
            installed.mkdir()
            file = installed / "versions.toml"
            file.write_text("canonical pins")
            file.chmod(0o444)
            installed.chmod(0o555)
            digest = a.installed_fingerprint(installed)
            manifest = root / "release-predecessors.json"
            try:
                manifest.write_text(json.dumps({"schema_version":1,"predecessors":[
                    {"version":"1.0.0","architecture":"arm64","installed_sha256":digest}]}))
                self.assertTrue(a.eligible(root, installed, "1.0.0", "arm64")[0])
                for version, arch in (("1.0.0", "amd64"), ("1.0.0-rc.33", "arm64"),
                                      ("1.0.0.latest.abcdef","arm64"), ("0.9.0","arm64")):
                    self.assertFalse(a.eligible(root, installed, version, arch)[0])
                file.chmod(0o644)
                with self.assertRaises(UpdateError):
                    a.eligible(root, installed, "1.0.0", "arm64")
                file.write_text("modified")
                file.chmod(0o444)
                self.assertFalse(a.eligible(root, installed, "1.0.0", "arm64")[0])
            finally:
                installed.chmod(0o755)
                file.chmod(0o644)

    def test_empty_policy_fresh_install_only_and_missing_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(UpdateError):
                a.predecessors(root)
            (root / "release-predecessors.json").write_text('{"schema_version":1,"predecessors":[]}')
            self.assertFalse(a.eligible(root, root / "not-accessed", "1.0.0", "arm64")[0])


class PublicPlanTests(unittest.TestCase):
    def test_newer_public_source_requires_proof_and_supported_predecessor(self):
        from vaultwarden_oci import update_appliance as owner, update
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            (source / "release-predecessors.json").write_text('{"schema_version":1,"predecessors":[]}')
            frozen = mock.Mock(project_version="1.0.0", architecture="arm64")
            base = update.UpdatePlan(source, root, Path("releases/0.1.0-rc.33"),
                                     "0.1.0-rc.33", "1.0.0", frozen)
            release = owner.ProjectRelease("v1.0.0", "", "")
            with (mock.patch.object(update, "plan_update", return_value=base),
                  mock.patch.object(update, "resolve_pinned", return_value=frozen),
                  mock.patch.object(update, "_reject_component_downgrades"),
                  mock.patch.object(a, "verify_source") as verify):
                with self.assertRaisesRegex(UpdateError, "authenticated release proof"):
                    owner.prepare_plan(source, project_release=release)
                proof = a.Proof("a"*40, "b"*40, "c"*64, ())
                result = owner.prepare_plan(source, project_release=replace(release, proof=proof))
                self.assertFalse(result.available)
                self.assertIn("no public upgrade path", result.availability_reason)
                verify.assert_called_once_with(source, proof)
                with self.assertRaisesRegex(UpdateError, "public --use-latest"):
                    owner.prepare_plan(source, project_release=replace(release, proof=proof), use_latest=True)
