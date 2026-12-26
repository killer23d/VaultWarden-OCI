import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout

from acceptance_image_identity import inspect_archive, scan_identity


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class ImageIdentityTests(unittest.TestCase):
    def fixture(self, root, *, compressed=False, corrupt_layer=False, oci=False, corrupt_manifest=False, index_target=False):
        layer = b"synthetic layer bytes"
        stored = gzip.compress(layer) if compressed else layer
        layer_name = "blobs/sha256/" + sha(stored).split(":")[1]
        config = json.dumps({"architecture": "arm64", "os": "linux",
                             "rootfs": {"type": "layers", "diff_ids": [sha(layer)]}}).encode()
        config_name = "blobs/sha256/" + sha(config).split(":")[1]
        manifest = json.dumps([{"Config": config_name, "Layers": [layer_name]}]).encode()
        entries = [("manifest.json", manifest), (config_name, config),
                   (layer_name, stored + (b"x" if corrupt_layer else b""))]
        expected = sha(config)
        if oci:
            def desc(raw):
                return {"digest": sha(raw), "size": len(raw)}
            image_manifest = json.dumps({"schemaVersion": 2, "config": desc(config),
                                         "layers": [desc(stored)]}).encode()
            image_desc = desc(image_manifest)
            target = image_manifest
            if index_target:
                target = json.dumps({"schemaVersion": 2, "manifests": [
                    dict(image_desc, platform={"os": "linux", "architecture": "arm64"})]}).encode()
                entries.append(("blobs/sha256/" + sha(target).split(":")[1], target))
            index = json.dumps({"schemaVersion": 2, "manifests": [desc(target)]}).encode()
            entries.extend([("index.json", index), ("blobs/sha256/" + sha(image_manifest).split(":")[1],
                              image_manifest + (b" " if corrupt_manifest else b""))])
            expected = sha(target)
        path = root / "image.tar"
        with tarfile.open(path, "w") as archive:
            for name, data in entries:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        return path, expected, [sha(layer)]

    def test_exact_archive_and_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            for compressed in (False, True):
                path, image, layers = self.fixture(Path(tmp), compressed=compressed)
                receipt = inspect_archive(path, image, layers, "arm64")
                with redirect_stdout(io.StringIO()):
                    scan_identity(receipt, {"Metadata": {"ImageID": image}, "Results": [
                        {"Packages": [{"Name": "fixture"}], "Vulnerabilities": []}]}, path)

    def test_oci_manifest_and_index_targets_are_cryptographically_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index_target in (False, True):
                path, image, layers = self.fixture(Path(tmp), oci=True, index_target=index_target)
                receipt = inspect_archive(path, image, layers, "arm64")
                self.assertEqual(receipt["docker_image_id"], image)
                self.assertEqual(len(receipt["oci_target_chain"]), 2 if index_target else 1)
                self.assertNotEqual(receipt["image_config_digest"], image)
                results = [{"Packages": [{"Name": "fixture"}]}]
                scan_identity(receipt, {"Metadata": {"ImageID": receipt["image_config_digest"]},
                              "Results": results}, path)
                with self.assertRaises(ValueError):
                    scan_identity(receipt, {"Metadata": {"ImageID": image}, "Results": results}, path)
            path, image, layers = self.fixture(Path(tmp), oci=True, corrupt_manifest=True)
            with self.assertRaisesRegex(ValueError, "OCI descriptor bytes mismatch"):
                inspect_archive(path, image, layers, "arm64")

    def test_fail_closed_archive_identity_and_layer_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, image, layers = self.fixture(Path(tmp))
            for expected, expected_layers, arch in ((sha(b"other"), layers, "arm64"),
                                                      (image, [sha(b"other")], "arm64"),
                                                      (image, layers, "amd64")):
                with self.assertRaises(ValueError):
                    inspect_archive(path, expected, expected_layers, arch)
            path, image, layers = self.fixture(Path(tmp), corrupt_layer=True)
            with self.assertRaises(ValueError):
                inspect_archive(path, image, layers, "arm64")

    def test_scanner_mismatch_or_empty_or_modified_archive_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, image, layers = self.fixture(Path(tmp))
            receipt = inspect_archive(path, image, layers, "arm64")
            results = [{"Packages": [{"Name": "fixture"}]}]
            with redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError, "scanner image identity mismatch"):
                    scan_identity(receipt, {"Metadata": {"ImageID": sha(b"other"),
                                  "ImageConfig": receipt["config"], "DiffIDs": layers}, "Results": results}, path)
                with self.assertRaisesRegex(ValueError, "no package inventory"):
                    scan_identity(receipt, {"Metadata": {"ImageID": image}, "Results": []}, path)
                with path.open("ab") as stream:
                    stream.write(b"changed")
                with self.assertRaisesRegex(ValueError, "archive changed"):
                    scan_identity(receipt, {"Metadata": {"ImageID": image}, "Results": results}, path)
