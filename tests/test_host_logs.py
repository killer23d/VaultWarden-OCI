"""Security-log lifecycle and fail-closed host path contracts."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import edge, host_logs, runtime, storage, update_candidate


class HostSecurityLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name)
        self.root = self.parent / "host-logs"
        self.uid, self.gid = os.geteuid(), os.getegid()
        self.kw = dict(root=self.root, uid=self.uid, gid=self.gid,
                       vaultwarden_uid=self.uid, vaultwarden_gid=self.gid,
                       caddy_uid=self.uid, caddy_gid=self.gid)

    def test_canonical_paths_and_acquisition_match_runtime_contract(self):
        paths = runtime.Paths()
        self.assertEqual(paths.caddy_log_path, edge.CADDY_LOG.parent)
        self.assertEqual(paths.vaultwarden_log_file, edge.VAULTWARDEN_LOG)
        for path in (edge.CADDY_LOG, edge.VAULTWARDEN_LOG):
            self.assertTrue(path.is_relative_to(host_logs.ROOT))
            self.assertFalse(path.is_relative_to(storage.STATE_ROOT))
        text = edge.acquisition_text()
        self.assertIn(str(edge.VAULTWARDEN_LOG), text)
        self.assertIn(str(edge.CADDY_LOG), text)
        self.assertIn("type: Vaultwarden", text)
        self.assertIn("type: caddy", text)
        self.assertIn("_SYSTEMD_UNIT=ssh.service", text)
        self.assertIn("_TRANSPORT=kernel", text)
        self.assertNotIn(str(storage.STATE_ROOT), text)
        self.assertIn(str(edge.VAULTWARDEN_LOG), edge.vaultwarden_logrotate_text())
        candidate = update_candidate._candidate_paths(self.parent / "candidate")
        self.assertEqual(candidate.caddy_log_path, paths.caddy_log_path)
        self.assertEqual(candidate.vaultwarden_log_file, paths.vaultwarden_log_file)

    def test_secure_idempotent_preparation_and_read_only_health(self):
        self.assertFalse(host_logs.healthy(**self.kw))
        self.assertFalse(self.root.exists())
        host_logs.prepare(**self.kw)
        log = self.root / "vaultwarden" / host_logs.VAULTWARDEN.name
        log.write_text("existing security log\n")
        before = log.stat()
        host_logs.prepare(**self.kw)
        self.assertEqual(log.read_text(), "existing security log\n")
        self.assertEqual(log.stat().st_ino, before.st_ino)
        for path in (self.root, log.parent, self.root / "caddy"):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600)
        self.assertTrue(host_logs.healthy(**self.kw))

    def test_refuses_device_alias_before_creating_root(self):
        with self.assertRaises(host_logs.HostLogError):
            host_logs.prepare(**self.kw, forbidden_device=self.parent.stat().st_dev)
        self.assertFalse(self.root.exists())
        self.assertFalse(host_logs.healthy(**self.kw, forbidden_device=self.parent.stat().st_dev))

    def test_refuses_unsafe_existing_owner_mode_symlink_and_hardlink(self):
        target = self.parent / "preserve"
        target.mkdir(mode=0o700)
        self.root.symlink_to(target, target_is_directory=True)
        with self.assertRaises(host_logs.HostLogError):
            host_logs.prepare(**self.kw)
        self.assertEqual(list(target.iterdir()), [])
        self.root.unlink()
        self.root.mkdir(mode=0o777)
        self.root.chmod(0o777)
        with self.assertRaises(host_logs.HostLogError):
            host_logs.prepare(**self.kw)
        self.assertEqual(stat.S_IMODE(self.root.stat().st_mode), 0o777)
        self.root.chmod(0o700)
        host_logs.prepare(**self.kw)
        log = self.root / "vaultwarden" / host_logs.VAULTWARDEN.name
        original = self.parent / "original"
        original.write_text("do not modify")
        original.chmod(0o600)
        log.unlink()
        log.hardlink_to(original)
        with self.assertRaises(host_logs.HostLogError):
            host_logs.prepare(**self.kw)
        self.assertFalse(host_logs.healthy(**self.kw))
        self.assertEqual(original.read_text(), "do not modify")
        log.unlink()
        log.symlink_to(original)
        with self.assertRaises(host_logs.HostLogError):
            host_logs.prepare(**self.kw)
        self.assertFalse(host_logs.healthy(**self.kw))

    def test_live_web_log_handles_are_off_dedicated_device(self):
        # A real second filesystem fixture when available; no mounts created.
        shm = Path("/dev/shm")
        if not shm.is_dir() or shm.stat().st_dev == self.parent.stat().st_dev:
            self.skipTest("two existing filesystem devices unavailable")
        with tempfile.TemporaryDirectory(dir=shm) as dedicated:
            dedicated_device = Path(dedicated).stat().st_dev
            host_logs.prepare(**self.kw, forbidden_device=dedicated_device)
            with (
                (self.root / "vaultwarden" / host_logs.VAULTWARDEN.name).open("r") as vw,
                (self.root / "caddy" / host_logs.CADDY.name).open("r") as caddy,
            ):
                for handle in (vw, caddy):
                    self.assertNotEqual(os.fstat(handle.fileno()).st_dev, dedicated_device)
                self.assertTrue(host_logs.healthy(**self.kw, forbidden_device=dedicated_device))

    def test_crowdsec_setup_fails_before_package_changes_on_bad_storage(self):
        with (mock.patch.object(storage, "verify", side_effect=storage.StorageError("missing")),
              mock.patch.object(edge, "_download_installer") as installer,
              mock.patch.object(edge, "run_command") as runner,
              mock.patch.object(edge.os, "geteuid", return_value=0)):
            with self.assertRaises(edge.EdgeError):
                edge.setup_crowdsec(runner=runner)
        installer.assert_not_called()
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
