"""Mount topology contracts for hardened production storage verification."""
from __future__ import annotations

import json
import os
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from unittest import mock

from vaultwarden_oci import storage

ROOT = str(storage.STATE_ROOT)
ALIAS = ROOT + "/state"
DEVICE = "/dev/sdb"
UUID = "f35ba206-998a-4afc-9f03-9bea127ebce6"
HOST = f"20 1 8:16 / {ROOT} rw,relatime shared:9 - ext4 {DEVICE} rw\n"
LOCAL = (f"30 2 8:16 / {ROOT} ro,relatime - ext4 {DEVICE} rw\n"
         f"31 30 8:16 /state {ALIAS} rw,relatime - ext4 {DEVICE} rw\n")


class NamespaceTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.host = HOST
        self.local = LOCAL
        self.namespace = (0, 2)
        self.targets = [ALIAS, ROOT]  # Exact native lsblk representation.
        self.row = {"path": DEVICE, "type": "disk", "ro": False, "mountpoints": self.targets}
        for name, value in (
            ("_real_device", mock.Mock(side_effect=lambda x: x)),
            ("reject_boot_related", mock.Mock()),
            ("_block_number", mock.Mock(return_value=(8, 16))),
            ("_mount_namespace", mock.Mock(side_effect=lambda p: (0, 1) if p == "1" else self.namespace)),
            ("_mountinfo", mock.Mock(side_effect=lambda p: storage._parse_mountinfo(self.host if p == "1" else self.local))),
            ("_transport", mock.Mock(return_value=("local", None))),
        ):
            self.stack.enter_context(mock.patch.object(storage, name, value))
        self.stack.enter_context(mock.patch.object(Path, "is_symlink", return_value=False))
        self.stack.enter_context(mock.patch.object(Path, "is_dir", return_value=True))
        self.stat = self.stack.enter_context(mock.patch.object(os, "stat", return_value=os.stat_result((0, 123, 2048, 0, 0, 0, 0, 0, 0, 0))))
        self.runner = lambda args: storage.CommandResult(tuple(args), 0, json.dumps({"blockdevices": [self.row]}), "")

    def selected(self, runtime=True):
        return storage._selected_device(DEVICE, runner=self.runner, runtime=runtime, require_mount=True)

    def test_exact_native_alias_and_readonly_namespace_root(self):
        self.assertEqual(self.selected(), (DEVICE, "local", None))
        self.stat.assert_any_call("/proc/1/root" + ALIAS)

    def test_full_root_readwrite_without_alias(self):
        self.local = HOST
        self.row["mountpoints"] = [ROOT]
        self.assertEqual(self.selected(False), (DEVICE, "local", None))

    def test_alias_not_allowed_during_setup(self):
        with self.assertRaises(storage.StorageError):
            self.selected(False)

    def test_alias_not_allowed_in_host_namespace(self):
        self.namespace = (0, 1)
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_host_bind_even_if_hidden_from_service(self):
        self.host += f"21 20 8:16 /state {ALIAS} rw - ext4 {DEVICE} rw\n"
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_alias_layout_and_identity_fail_closed(self):
        for bad in (
            LOCAL.replace("/state " + ALIAS, "/other " + ALIAS),
            LOCAL.replace("31 30", "31 2"),
            LOCAL.replace("31 30 8:16", "31 30 8:17"),
            LOCAL.replace(f"{ALIAS} rw", f"{ALIAS} ro"),
            LOCAL.replace(f"{ALIAS} rw,relatime - ext4 {DEVICE} rw", f"{ALIAS} rw - xfs {DEVICE} rw"),
            LOCAL.replace(f"{ROOT} ro", f"{ROOT} rw").replace("8:16 / ", "8:16 /other "),
            LOCAL + f"32 31 0:25 / {ALIAS}/unexpected rw - tmpfs tmpfs rw\n",
            LOCAL + f"32 31 8:16 /state {ALIAS} rw - ext4 {DEVICE} rw\n",
            LOCAL + f"32 2 8:16 / /mnt/other rw - ext4 {DEVICE} rw\n",
            LOCAL.replace(f"{DEVICE} rw", f"{DEVICE} ro"),
            LOCAL.replace("31 30", "30 30"),
            LOCAL + "invalid\n",
        ):
            with self.subTest(bad=bad), self.assertRaises(storage.StorageError):
                self.local = bad
                self.selected()

    def test_alias_inode_difference(self):
        self.stat.side_effect = [os.stat_result((0, 123, 2048, 0, 0, 0, 0, 0, 0, 0)),
                                 os.stat_result((0, 456, 2048, 0, 0, 0, 0, 0, 0, 0))]
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_host_readonly(self):
        self.host = HOST.replace(f"{ROOT} rw", f"{ROOT} ro")
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_readonly_local_root_without_writable_alias(self):
        self.local = LOCAL.splitlines()[0] + "\n"
        self.row["mountpoints"] = [ROOT]
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_malformed_lsblk(self):
        for mounts in (None, ROOT, [], [ROOT, None], [ROOT, ROOT], [None], [ALIAS], [ROOT, ALIAS, "/mnt/other"]):
            with self.subTest(mounts=mounts), self.assertRaises(storage.StorageError):
                self.row["mountpoints"] = mounts
                self.selected()

    def test_missing_host_evidence(self):
        self.host = ""
        with self.assertRaises(storage.StorageError):
            self.selected()

    def test_wrong_uuid_and_missing_marker_still_fail_after_alias(self):
        self.selected()
        actual = storage.StorageIdentity(UUID, "ext4", DEVICE)
        with mock.patch.object(storage, "_identity_from_mount", return_value=actual):
            with mock.patch.object(storage, "load_identity", return_value=replace(actual, uuid="aaaa-bbbb")):
                with self.assertRaisesRegex(storage.StorageError, "wrong filesystem"):
                    storage.verify()
            with mock.patch.object(storage, "load_identity", return_value=actual), mock.patch.object(storage, "load_volume_marker", side_effect=storage.StorageError("missing marker")):
                with self.assertRaisesRegex(storage.StorageError, "missing marker"):
                    storage.verify()

    def test_escaped_mount_paths(self):
        self.assertEqual(storage._mount_path(r"/a\040b\134c"), "/a b\\c")
        for path in (r"/a\999b", "/a/../b", "relative"):
            with self.assertRaises(ValueError):
                storage._mount_path(path)


if __name__ == "__main__":
    unittest.main()
