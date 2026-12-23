"""RS-03 receipt convergence and concurrent writer regression."""
import hashlib
import json
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from vaultwarden_oci import cli, recovery, recovery_ux
from test_recovery_ux import paths_for


class ReceiptConsistencyTests(TestCase):
    def test_malformed_history_archived_before_new_receipt(self):
        for raw in (b"not JSON", b"[]", b'{"schema_version":1,"local": {},"local": {}}'):
            with self.subTest(raw=raw), TemporaryDirectory() as tmp:
                paths = paths_for(Path(tmp))
                paths.state_file.parent.mkdir()
                paths.state_file.write_bytes(raw)
                item = recovery.VerifiedRecovery(paths.backups / "archive", "a"*64, 100, recovery._utc_now())
                with cli.mutation_lock(paths.lock):
                    recovery._record_local(paths, item)
                archive = paths.state_file.with_name("recovery.json.invalid-" + hashlib.sha256(raw).hexdigest())
                self.assertEqual(archive.read_bytes(), raw)
                self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
                self.assertEqual(recovery._load_state(paths.state_file)["local"]["sha256"], "a"*64)

    def test_unknown_schema_refuses_replacement(self):
        with TemporaryDirectory() as tmp:
            paths = paths_for(Path(tmp))
            paths.state_file.parent.mkdir()
            raw = b'{"schema_version":2}'
            paths.state_file.write_bytes(raw)
            with cli.mutation_lock(paths.lock), self.assertRaisesRegex(recovery.RecoveryError, "unsupported"):
                recovery._state_for_write(paths.state_file)
            self.assertEqual(paths.state_file.read_bytes(), raw)

    def test_recording_verification_excludes_concurrent_backup_writer(self):
        with TemporaryDirectory() as tmp:
            paths = paths_for(Path(tmp))
            paths.backups.mkdir()
            artifact = paths.backups / "recovery-20261201T000000Z-abc.vwrec"
            artifact.write_bytes(b"ciphertext")
            entered = threading.Event()
            release = threading.Event()
            errors = []
            def validate(*args, **kwargs):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("test handshake timed out")
                return {"created_at": recovery._utc_now()}
            def worker():
                try:
                    recovery_ux.verify_local(artifact, Path(tmp)/"identity", paths=paths)
                except Exception as exc:
                    errors.append(exc)
            with mock.patch.object(recovery, "_decrypt_and_validate", side_effect=validate), mock.patch.object(recovery, "_validate_offline_sops"):
                thread = threading.Thread(target=worker)
                thread.start()
                try:
                    self.assertTrue(entered.wait(5))
                    with self.assertRaises(cli.LockBusyError), cli.mutation_lock(paths.lock):
                        self.fail("concurrent writer entered")
                finally:
                    release.set()
                    thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, [])
            with cli.mutation_lock(paths.lock):
                recovery._record_local(paths, recovery.VerifiedRecovery(artifact, recovery._sha256(artifact), artifact.stat().st_size, recovery._utc_now()))
            state = recovery._load_state(paths.state_file)
            self.assertIn("local", state)
            self.assertIn(str(artifact), state["verified_objects"])

    def test_changed_ciphertext_never_records_verification(self):
        with TemporaryDirectory() as tmp:
            paths = paths_for(Path(tmp))
            paths.backups.mkdir()
            artifact = paths.backups / "artifact"
            artifact.write_bytes(b"ciphertext")
            def validate(*args, **kwargs):
                artifact.write_bytes(b"otherbytes")
                return {"created_at": recovery._utc_now()}
            with mock.patch.object(recovery, "_decrypt_and_validate", side_effect=validate), mock.patch.object(recovery, "_validate_offline_sops"), self.assertRaisesRegex(recovery_ux.RecoveryUXError, "changed"):
                recovery_ux.verify_local(artifact, Path(tmp)/"identity", paths=paths)
            self.assertFalse(paths.state_file.exists())

    def test_incomplete_receipt_agrees_with_read_model(self):
        with TemporaryDirectory() as tmp:
            paths = paths_for(Path(tmp))
            paths.state_file.parent.mkdir()
            paths.state_file.write_text(json.dumps({"schema_version":1,"offsite":{"verified_at":recovery._utc_now()}}))
            self.assertEqual(recovery.backup_receipt_evidence(None, paths)["offsite"]["state"], "unknown")
            self.assertEqual(recovery.status_rows(paths)[1]["state"], "unknown")
