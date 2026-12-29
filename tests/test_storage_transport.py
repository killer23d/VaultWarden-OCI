"""Provider-neutral storage admission and fail-closed boot/reconnection fixtures."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from vaultwarden_oci import diagnostics, operations, recovery, runtime, storage

UUID = "aabbccdd-1234-1234-1234-aabbccddeeff"
OTHER = "99887766-1234-1234-1234-998877665544"
DEVICE = "/dev/sdz"
ALIAS = "/dev/disk/by-id/fixture-data"


def result(argv, stdout="", rc=0, stderr=""):
    return storage.CommandResult(tuple(argv), rc, stdout, stderr)


class KernelEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.blocks = self.root / "class/block"
        self.sessions = self.root / "class/iscsi_session"
        self.blocks.mkdir(parents=True)
        self.sessions.mkdir()
        self.stack.enter_context(mock.patch.object(storage, "SYS_BLOCK", self.blocks))
        self.stack.enter_context(mock.patch.object(storage, "SYS_ISCSI", self.sessions))
        self.stack.enter_context(mock.patch.object(storage, "_real_device",
                                   side_effect=lambda dev: DEVICE if dev == ALIAS else dev))

    def block(self, name, session=None, state="LOGGED_IN"):
        if session:
            ancestor = self.root / f"devices/platform/host8/session{session}"
            kernel = ancestor / f"target8:0:0/8:0:0:0/block/{name}"
            session_dir = ancestor / f"iscsi_session/session{session}"
            session_dir.mkdir(parents=True, exist_ok=True)
            (session_dir / "state").write_text(state)
            link = self.sessions / f"session{session}"
            if not link.exists():
                link.symlink_to(session_dir)
        else:
            # A paravirtualized SCSI device can have an sd* name and SCSI
            # ancestry without any iSCSI session object.
            kernel = self.root / f"devices/pci0000:00/virtio2/host8/target8:0:0/block/{name}"
        kernel.mkdir(parents=True, exist_ok=True)
        (self.blocks / name).symlink_to(kernel)
        return kernel

    def lineage(self, *devices):
        def run(argv):
            self.assertEqual(argv[:4], ["lsblk", "-s", "-n", "-o"])
            return result(argv, "\n".join(devices))
        return run

    def test_paravirtualized_scsi_is_not_iscsi(self):
        self.block("sdz")
        self.assertEqual(storage._transport(DEVICE, runner=self.lineage(DEVICE)), ("local", None))

    def test_iscsi_partition_uses_kernel_ancestor_and_class(self):
        disk = self.block("sdz", "42")
        part = disk / "sdz1"
        part.mkdir()
        (self.blocks / "sdz1").symlink_to(part)
        self.assertEqual(storage._transport("/dev/sdz1", runner=self.lineage("/dev/sdz1", DEVICE)),
                         ("iscsi", "42"))

    def test_missing_session_class_or_state_is_not_local(self):
        self.block("sdz", "42")
        (self.sessions / "session42").unlink()
        with self.assertRaisesRegex(storage.StorageError, "evidence is unavailable"):
            storage._transport(DEVICE, runner=self.lineage(DEVICE))

    def test_failed_session_never_implies_usable_disk(self):
        self.block("sdz", "42", "FAILED")
        with self.assertRaisesRegex(storage.StorageError, "not logged in"):
            storage._transport(DEVICE, runner=self.lineage(DEVICE))

    def test_unrelated_session_object_is_not_evidence(self):
        self.block("sdz", "42")
        other = self.root / "devices/platform/other/session42/iscsi_session/session42"
        other.mkdir(parents=True)
        (other / "state").write_text("LOGGED_IN")
        (self.sessions / "session42").unlink()
        (self.sessions / "session42").symlink_to(other)
        with self.assertRaisesRegex(storage.StorageError, "does not match"):
            storage._transport(DEVICE, runner=self.lineage(DEVICE))

    def test_mixed_or_multiple_sessions_refused(self):
        self.block("sdz", "42")
        self.block("sdy", "43")
        self.block("sdx")
        for other in ("/dev/sdy", "/dev/sdx"):
            with self.subTest(other=other), self.assertRaisesRegex(storage.StorageError, "ambiguous or mixed"):
                storage._transport(DEVICE, runner=self.lineage(DEVICE, other))

    def test_kernel_disk_sequence_changes_on_reused_name(self):
        disk = self.block("sdz", "42")
        (disk / "diskseq").write_text("123")
        self.assertEqual(storage._disk_sequence(DEVICE), 123)
        (disk / "diskseq").write_text("124")
        self.assertEqual(storage._disk_sequence(DEVICE), 124)
        (disk / "diskseq").unlink()
        with self.assertRaisesRegex(storage.StorageError, "cannot safely bind the selected device"):
            storage._disk_sequence(DEVICE)

    def test_no_kernel_lineage_is_not_local(self):
        with self.assertRaisesRegex(storage.StorageError, "evidence is unavailable"):
            storage._transport(DEVICE, runner=self.lineage(DEVICE))


class DeviceAdmissionTests(unittest.TestCase):
    def test_alias_resolves_to_real_block_and_local_requires_no_iscsi_tools(self):
        row = {"path": DEVICE, "type": "disk", "ro": False, "mountpoints": [None]}
        unrelated = storage._parse_mountinfo("1 2 8:16 / / rw - ext4 /dev/sdb1 rw\n")
        with (mock.patch.object(storage, "_real_device", return_value=DEVICE),
              mock.patch.object(storage, "_block_number", return_value=(8, 0)),
              mock.patch.object(storage, "_mountinfo", return_value=unrelated),
              mock.patch.object(storage, "reject_boot_related"),
              mock.patch.object(storage, "_transport", return_value=("local", None)),
              mock.patch.object(storage, "_disk_sequence", return_value=123),
              mock.patch.object(storage, "_require_persistent_iscsi") as persistent):
            for mounts in ([None], []):
                with self.subTest(mounts=mounts):
                    row["mountpoints"] = mounts
                    self.assertEqual(storage.preflight(ALIAS, runner=lambda a: result(a, json.dumps({"blockdevices":[row]}))), storage.StorageSelection(ALIAS, DEVICE, "local", None, 123))
        persistent.assert_not_called()

    def test_unsafe_selected_device_shapes_fail_before_transport(self):
        base = {"path": DEVICE, "type": "disk", "ro": False, "mountpoints": [None]}
        for rows in ([], [base, base], [{**base, "ro": True}], [{**base, "type": "mpath"}],
                     [{**base, "children": [base]}], [{**base, "mountpoints": ["/mnt/other"]}]):
            with (self.subTest(rows=rows),
                mock.patch.object(storage, "_real_device", return_value=DEVICE),
                mock.patch.object(storage, "reject_boot_related"),
                mock.patch.object(storage, "_transport") as transport,
            ):
                with self.assertRaises(storage.StorageError):
                    storage.preflight(DEVICE, runner=lambda a: result(a, json.dumps({"blockdevices": rows})))
                transport.assert_not_called()

    def test_observed_native_blank_shape_and_iscsi_persistence(self):
        row = {"path": DEVICE, "type": "disk", "ro": False, "mountpoints": []}
        unrelated = storage._parse_mountinfo("1 2 8:16 / / rw - ext4 /dev/sdb1 rw\n")
        with (mock.patch.object(storage, "_real_device", return_value=DEVICE),
              mock.patch.object(storage, "reject_boot_related"),
              mock.patch.object(storage, "_block_number", return_value=(8, 0)),
              mock.patch.object(storage, "_mountinfo", return_value=unrelated),
              mock.patch.object(storage, "_transport", return_value=("iscsi", "42")),
              mock.patch.object(storage, "_disk_sequence", return_value=9),
              mock.patch.object(storage, "_require_persistent_iscsi") as persistent):
            runner = lambda a: result(a, json.dumps({"blockdevices":[row]}))
            self.assertEqual(storage.preflight(ALIAS, runner=runner),
                             storage.StorageSelection(ALIAS, DEVICE, "iscsi", "42", 9))
            persistent.assert_called_once_with("42", runner=runner)
            persistent.side_effect = storage.StorageError("private fixture")
            with self.assertRaises(storage.StorageError) as cm:
                storage.preflight(ALIAS, runner=runner)
            self.assertEqual(cm.exception.predicate, "iscsi_persistence")

    def test_mountpoint_schema_and_exact_predicate(self):
        base = {"path": DEVICE, "type": "disk", "ro": False, "mountpoints": []}
        cases = [(None, "mountpoints_schema"), ("", "mountpoints_schema"),
                 ([""], "mountpoints_targets"), ([None, None], "mountpoints_targets"),
                 ([None, str(storage.STATE_ROOT)], "mountpoints_targets"),
                 ([str(storage.STATE_ROOT)] * 2, "mountpoints_targets")]
        for mounts, predicate in cases:
            with self.subTest(mounts=mounts), mock.patch.object(storage, "_real_device", return_value=DEVICE), mock.patch.object(storage, "reject_boot_related"), mock.patch.object(storage, "_transport") as transport:
                with self.assertRaises(storage.StorageError) as cm:
                    storage.preflight(DEVICE, runner=lambda a: result(a, json.dumps({"blockdevices":[dict(base, mountpoints=mounts)]})))
                self.assertEqual(cm.exception.predicate, predicate)
                transport.assert_not_called()
        for key, value, predicate in (("ro", 0, "selected_read_only"), ("children", None, "selected_children"),
                                       ("type", [], "selected_type"), ("path", None, "selected_path")):
            with self.subTest(key=key), mock.patch.object(storage, "_real_device", return_value=DEVICE), mock.patch.object(storage, "reject_boot_related"):
                with self.assertRaises(storage.StorageError) as cm:
                    storage.preflight(DEVICE, runner=lambda a: result(a, json.dumps({"blockdevices":[dict(base, **{key:value})]})))
                self.assertEqual(cm.exception.predicate, predicate)
        with mock.patch.object(storage, "_real_device", return_value=DEVICE), mock.patch.object(storage, "reject_boot_related"):
            duplicate = '{"blockdevices":[{"path":"/dev/sdz","type":"disk","ro":true,"ro":false,"mountpoints":[]}]}'
            with self.assertRaises(storage.StorageError) as cm:
                storage.preflight(DEVICE, runner=lambda a: result(a, duplicate))
            self.assertEqual(cm.exception.predicate, "lsblk_schema")

    def test_missing_or_ambiguous_uuid_fails_even_with_matching_direct_probe(self):
        with mock.patch.object(storage, "_real_device", side_effect=lambda dev: dev):
            for inventory in ("", "/dev/sdy " + UUID, f"{DEVICE} {UUID}\n/dev/sdy {UUID}"):
                with self.subTest(inventory=inventory), self.assertRaisesRegex(storage.StorageError, "absent or ambiguous"):
                    storage._unique_uuid(DEVICE, UUID, runner=lambda a: result(a, inventory))

    def test_failed_blkid_is_not_blank_media(self):
        for rc in (None, 1, 4, 8):
            with self.subTest(rc=rc), self.assertRaisesRegex(storage.StorageError, "do not format"):
                storage._blkid(DEVICE, "TYPE", runner=lambda a: result(a, rc=rc))

    def test_persistent_node_query_is_session_scoped_and_redacted(self):
        calls = []
        secret = "PRIVATE-CHAP-FIXTURE"
        def runner(argv):
            calls.append(tuple(argv))
            return result(argv, f"node.startup = automatic\nnode.session.auth.password = {secret}\n"
                          if argv[0] == "iscsiadm" else "enabled\n" if argv[1]=="is-enabled" else "active\n")
        storage._require_persistent_iscsi("42", runner=runner)
        self.assertEqual(calls, [("iscsiadm", "-m", "session", "-r", "42", "-o", "show"),
                                 ("systemctl", "is-enabled", "open-iscsi.service"),
                                 ("systemctl", "is-active", "open-iscsi.service")])
        for text, rc in ((secret, 1), ("node.startup = manual\n" + secret, 0),
                         ("node.startup = automatic\nnode.startup = automatic\n" + secret, 0)):
            with self.subTest(rc=rc), self.assertRaises(storage.StorageError) as err:
                storage._require_persistent_iscsi("42", runner=lambda a: result(a, text, rc, secret))
            self.assertNotIn(secret, str(err.exception))

    def test_persistent_service_cannot_be_disabled_or_unknown(self):
        for state, rc in (("disabled", 1), ("enabled-runtime", 0), ("", None)):
            with self.subTest(state=state), self.assertRaisesRegex(storage.StorageError, "not enabled persistently"):
                storage._require_persistent_iscsi("42", runner=lambda a: result(a, "node.startup = automatic" if a[0] == "iscsiadm" else state, 0 if a[0] == "iscsiadm" else rc))

    def test_real_missing_device_and_regular_file_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data"
            with self.assertRaisesRegex(storage.StorageError, "cannot resolve"):
                storage._real_device(str(path))
            path.touch()
            with self.assertRaisesRegex(storage.StorageError, "not a usable block device"):
                storage._real_device(str(path))


class ProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.tmp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.root = self.tmp / "state"
        self.root.mkdir()
        self.expected_path = self.tmp / "identity"
        self.marker_path = self.root / "marker"
        self.fstab = self.tmp / "fstab"
        self.calls = []
        self.mounted = False
        self.transport = "iscsi"
        self.fs = "ext4"
        self.uuid = UUID
        self.selected = (DEVICE, self.transport, "42")
        for name, value in (("STATE_ROOT", self.root), ("HOST_IDENTITY_FILE", self.expected_path),
                            ("VOLUME_MARKER", self.marker_path)):
            self.stack.enter_context(mock.patch.object(storage, name, value))
        self.stack.enter_context(mock.patch.object(storage.Path, "is_mount", side_effect=lambda: self.mounted))
        self.stack.enter_context(mock.patch.object(storage, "_selected_device", side_effect=lambda *a, **kw: self.selected))
        self.stack.enter_context(mock.patch.object(storage, "_require_persistent_iscsi"))
        self.stack.enter_context(mock.patch.object(storage, "_blkid", side_effect=lambda d, f, **kw: self.fs if f=="TYPE" else self.uuid))
        self.stack.enter_context(mock.patch.object(storage, "_signature_types", side_effect=lambda *a, **kw: {self.fs} if self.fs else set()))
        self.stack.enter_context(mock.patch.object(storage, "_unique_uuid"))
        self.stack.enter_context(mock.patch.object(storage, "_disk_sequence", return_value=123))
        self.stack.enter_context(mock.patch.object(storage, "_selected_identity", side_effect=lambda *a, **kw: self.identity()))
        self.stack.enter_context(mock.patch.object(storage, "_identity_from_mount", side_effect=lambda **kw: self.identity()))
        self.stack.enter_context(mock.patch.object(storage, "load_identity", side_effect=lambda: storage._load_identity(self.expected_path, "host")))
        self.stack.enter_context(mock.patch.object(storage, "load_volume_marker", side_effect=lambda: storage._load_identity(self.marker_path, "marker")))
        self.stack.enter_context(mock.patch.object(storage, "write_identity", side_effect=lambda i: storage._write_identity(self.expected_path, i, "host")))
        self.stack.enter_context(mock.patch.object(storage, "write_volume_marker", side_effect=lambda i: storage._write_identity(self.marker_path, i, "marker")))
        self.stack.enter_context(mock.patch.object(storage, "_fstab_preflight", side_effect=lambda i: storage._fstab_update(i, self.fstab.read_text() if self.fstab.exists() else "")))
        real_fstab = storage.ensure_fstab
        self.stack.enter_context(mock.patch.object(storage, "ensure_fstab", side_effect=lambda i: real_fstab(i, path=self.fstab)))
        self.stack.enter_context(mock.patch.object(storage, "ensure_docker_guard"))

    def identity(self, uuid=None):
        return storage.StorageIdentity(uuid or self.uuid, self.fs or "ext4", DEVICE, str(self.root), self.transport)

    def run_command(self, argv):
        self.calls.append(tuple(argv))
        if argv[0] == "mount":
            self.mounted = True
        elif argv[0] == "mkfs.ext4":
            self.fs = "ext4"
        return result(argv)

    def provision(self, **kwargs):
        return storage.provision(ALIAS, runner=self.run_command, **kwargs)

    def existing(self):
        self.expected_path.write_text(json.dumps(self.identity().as_dict()))
        self.marker_path.write_text(json.dumps(self.identity().as_dict()))
        self.mounted = True

    def test_acknowledged_existing_iscsi_and_rerun_keep_data(self):
        selection = storage.preflight(ALIAS, runner=self.run_command)
        first = self.provision(selection=selection, acknowledge_existing=True)
        before = self.fstab.read_bytes(), self.marker_path.read_bytes(), self.expected_path.read_bytes()
        self.assertEqual(first, self.provision(acknowledge_format=True))
        self.assertEqual(before, (self.fstab.read_bytes(), self.marker_path.read_bytes(), self.expected_path.read_bytes()))
        self.assertEqual(sum(c[0] == "mount" for c in self.calls), 1)
        self.assertFalse(any(c[0] == "mkfs.ext4" for c in self.calls))

    def test_known_host_cannot_format_blank_replacement(self):
        self.expected_path.write_text(json.dumps(self.identity().as_dict()))
        self.fs = ""
        with self.assertRaisesRegex(storage.StorageError, "refusing to format"):
            self.provision(acknowledge_format=True)
        self.assertEqual(self.calls, [])

    def test_wrong_uuid_before_adoption_or_mount(self):
        self.expected_path.write_text(json.dumps(self.identity(OTHER).as_dict()))
        with self.assertRaisesRegex(storage.StorageError, "refusing replacement"):
            self.provision(acknowledge_existing=True)
        self.assertEqual(self.calls, [])

    def test_missing_marker_never_self_authenticates(self):
        self.existing()
        self.marker_path.unlink()
        with self.assertRaises(storage.StorageError):
            self.provision(acknowledge_format=True)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.marker_path.exists())

    def test_blank_confirmation_race_never_formats(self):
        self.fs = ""
        with mock.patch.object(storage, "_selected_device", side_effect=[self.selected, ("/dev/sdy", "iscsi", "43")]):
            with self.assertRaisesRegex(storage.StorageError, "changed during confirmation"):
                self.provision(acknowledge_format=True)
        self.assertEqual(self.calls, [])

    def test_reused_kernel_disk_name_during_confirmation_never_formats(self):
        self.fs = ""
        with mock.patch.object(storage, "_disk_sequence", side_effect=[123, 124]):
            with self.assertRaisesRegex(storage.StorageError, "changed during confirmation"):
                self.provision(acknowledge_format=True)
        self.assertEqual(self.calls, [])

    def test_custody_interval_disk_replacement_never_formats(self):
        self.fs = ""
        selection = storage.preflight(ALIAS, runner=self.run_command)
        for changed in ((DEVICE, "iscsi", "42"), ("/dev/sdy", "iscsi", "43")):
            with (self.subTest(changed=changed),
                  mock.patch.object(storage, "_selected_device", return_value=changed),
                  mock.patch.object(storage, "_disk_sequence", return_value=124)):
                with self.assertRaisesRegex(storage.StorageError, "changed after setup preflight"):
                    self.provision(selection=selection, acknowledge_format=True)
        self.assertEqual(self.calls, [])

    def test_first_blank_explicit_format_only_once(self):
        self.fs = ""
        selection = storage.preflight(ALIAS, runner=self.run_command)
        self.provision(selection=selection, acknowledge_format=True)
        self.provision(acknowledge_format=True)
        self.assertEqual(sum(c[0]=="mkfs.ext4" for c in self.calls), 1)

    def test_unmounted_nonempty_root_directory_refused(self):
        (self.root / "stray").touch()
        with self.assertRaisesRegex(storage.StorageError, "unmounted state directory"):
            self.provision(acknowledge_format=True)
        self.assertEqual(self.calls, [])

    def test_root_state_appearing_during_confirmation_is_not_hidden(self):
        for filesystem in ("", "ext4"):
            with self.subTest(filesystem=filesystem):
                self.fs = filesystem
                def confirm(*args, **kwargs):
                    (self.root / "stray").write_text("preserve")
                with mock.patch.object(storage, "_confirm", side_effect=confirm):
                    with self.assertRaisesRegex(storage.StorageError, "unmounted state directory"):
                        self.provision(acknowledge_format=True, acknowledge_existing=True)
                self.assertEqual(self.calls, [])
                self.assertEqual((self.root / "stray").read_text(), "preserve")
                (self.root / "stray").unlink()


class LifecycleStorageTests(unittest.TestCase):
    def test_device_rename_preserves_uuid_but_transport_drift_does_not(self):
        expected = storage.StorageIdentity(UUID, "ext4", DEVICE, transport="iscsi")
        changed = storage.StorageIdentity(UUID, "ext4", "/dev/sdy", transport="iscsi")
        with (mock.patch.object(storage, "_identity_from_mount", return_value=changed),
              mock.patch.object(storage, "load_identity", return_value=expected),
              mock.patch.object(storage, "load_volume_marker", return_value=expected)):
            self.assertEqual(storage.verify(), changed)
        with (mock.patch.object(storage, "_identity_from_mount", return_value=storage.StorageIdentity(UUID, "ext4", DEVICE)),
              mock.patch.object(storage, "load_identity", return_value=expected)):
            with self.assertRaisesRegex(storage.StorageError, "transport differs"):
                storage.verify()

    def test_device_disappearance_during_mount_probe_is_actionable(self):
        with mock.patch.object(storage, "_identity_from_mount", side_effect=OSError("device disappeared")):
            with self.assertRaisesRegex(storage.StorageError, "reconnect the expected data volume"):
                storage.verify()

    def test_recovery_and_runtime_refuse_session_loss_before_mutation(self):
        for transport in ("local", "iscsi"):
            with (self.subTest(transport=transport),
                mock.patch.object(storage, "verify", side_effect=storage.StorageError(f"{transport} evidence unavailable")),
                mock.patch.object(runtime.os, "geteuid", return_value=0),
                mock.patch.object(runtime, "validate_service_identities"),
                mock.patch.object(runtime, "mutation_lock"),
                mock.patch.object(runtime, "ensure_paths") as ensure,
            ):
                with self.assertRaisesRegex(runtime.RuntimeOperationError, "activation blocked"):
                    runtime.lifecycle("start")
                ensure.assert_not_called()
                with self.assertRaisesRegex(recovery.RecoveryError, "storage cannot be verified"):
                    recovery._verify_production_storage(recovery.RecoveryPaths())

    def test_diagnostics_transport_is_current_not_reboot_proof(self):
        identity = storage.StorageIdentity(UUID, "ext4", DEVICE, transport="iscsi")
        with (mock.patch.object(storage, "verify", return_value=identity),
              mock.patch.object(operations.shutil, "disk_usage", return_value=mock.Mock(total=100, used=10, free=90))):
            status = operations._storage_status()
        self.assertEqual(status["transport"], "iscsi")
        diagnostic = diagnostics._platform_and_storage_results({"storage": status})[0]
        self.assertEqual(diagnostic.status, "PASS")
        self.assertIn("not a reboot test", diagnostic.observed)
        with mock.patch.object(storage, "verify", side_effect=storage.StorageError("session evidence unavailable")):
            failed = operations._storage_status()
        self.assertEqual(failed["state"], "failure")
        self.assertIn("session evidence unavailable", failed["error"])
        self.assertNotIn("uuid", failed)
        diagnostic = diagnostics._platform_and_storage_results({"storage": failed})[0]
        self.assertEqual(diagnostic.status, "FAIL")
        self.assertIn("session", diagnostic.next_step)


class NativeGeneratorTests(unittest.TestCase):
    def test_fstab_generator_outputs_local_and_network_units(self):
        generator = Path("/usr/lib/systemd/system-generators/systemd-fstab-generator")
        if not generator.is_file():
            self.skipTest("native systemd fstab generator unavailable")
        for transport in ("local", "iscsi"):
            with self.subTest(transport=transport), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                dirs = [root / name for name in ("normal", "early", "late")]
                for directory in dirs:
                    directory.mkdir()
                identity = storage.StorageIdentity(UUID, "ext4", DEVICE, transport=transport)
                fstab = root / "fstab"
                storage.ensure_fstab(identity, path=fstab)
                completed = subprocess.run([str(generator), *map(str, dirs)],
                    env={**os.environ, "SYSTEMD_FSTAB": str(fstab), "SYSTEMD_IN_INITRD": "0"},
                    capture_output=True, text=True, timeout=15)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                unit = (dirs[0] / storage.MOUNT_UNIT).read_text()
                self.assertIn(f"What=/dev/disk/by-uuid/{UUID}", unit)
                target = "remote-fs" if transport == "iscsi" else "local-fs"
                self.assertTrue((dirs[0] / f"{target}.target.wants" / storage.MOUNT_UNIT).is_symlink())
                self.assertFalse((dirs[0] / f"{target}.target.requires" / storage.MOUNT_UNIT).exists())
                self.assertIn("ReadWriteOnly=yes", unit)
                self.assertIn("x-systemd.device-bound", unit)
                if transport == "iscsi":
                    self.assertIn("Requires=open-iscsi.service", unit)
                    self.assertIn("After=open-iscsi.service", unit)
                    network = list(dirs[0].glob("*.device.d/*netdev-dependencies.conf"))
                    self.assertEqual(len(network), 1)
                    self.assertIn("After=network-online.target", network[0].read_text())
                else:
                    self.assertNotIn("open-iscsi", unit)
                    self.assertNotIn("_netdev", unit)
                timeout = list(dirs[0].glob("*.device.d/*device-timeout.conf"))
                self.assertEqual(len(timeout), 1)
                self.assertIn("JobRunningTimeoutSec=" + ("120s" if transport=="iscsi" else "30s"), timeout[0].read_text())

    def test_fstab_conflicting_entries_are_not_overwritten(self):
        identity = storage.StorageIdentity(UUID, "ext4", DEVICE, transport="iscsi")
        for previous in (f"UUID={OTHER} {storage.STATE_ROOT} ext4 defaults 0 2\n",
                         f"UUID={UUID} /mnt/other ext4 defaults 0 2\n",
                         (storage._fstab_line(identity)+"\n")*2):
            with self.subTest(previous=previous), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "fstab"
                path.write_text(previous)
                with self.assertRaises(storage.StorageError):
                    storage.ensure_fstab(identity, path=path)
                self.assertEqual(path.read_text(), previous)

    def test_docker_restart_guard_uses_authoritative_storage_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "guard"
            identity = storage.StorageIdentity(UUID, "ext4", DEVICE, transport="iscsi")
            storage.ensure_docker_guard(identity, path=path, installed=True)
            text = path.read_text()
            self.assertIn("BindsTo=" + storage.MOUNT_UNIT, text)
            self.assertIn("After=" + storage.MOUNT_UNIT, text)
            self.assertIn("ExecStartPre=/usr/bin/python3 -B -I " + str(storage.CURRENT_STORAGE), text)
            self.assertIn("UUID=" + UUID, text)


if __name__ == "__main__":
    unittest.main()
