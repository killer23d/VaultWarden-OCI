"""Synthetic complete lifecycle; no OCI, SSH, or production contact."""
import contextlib
import hashlib
import io
import json
import os
import runpy
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_psm_native_preparation import CHECK, Hold, NATIVE, host

OFFHOST = runpy.run_path(str(NATIVE / "native-offhost.py"))
D = "d" * 64
CANDIDATE = "a" * 40
TREE = "b" * 40


class SequentialNativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.base = self.home / "evidence"
        self.base.mkdir(mode=0o700)
        self.hosts = {r: host(r, n) for n, r in enumerate(("P", "I", "RP", "RI"), 1)}
        self.approval = self.json("approval", {"authorization": "DISPOSABLE-PSM-NATIVE-ONLY",
                                                "hosts": {r: self.hosts[r] for r in ("P", "I")}})
        self.scope = dict(candidate=CANDIDATE, tree=TREE, artifact_sha256=D,
                          approval_sha256=CHECK["sha"](self.approval))
        self.key = self.json("key", {})
        self.known = self.json("known", {})
        self.previous = None
        self.begin = None
        self.pins = []
        self.on_ssh = []
        self.args = []
        self.addCleanup(patch.stopall)
        patch.dict(CHECK["run"].__globals__, {"source_guard": lambda *_: None,
                                              "guard_command": self.fake_ssh}).start()
        # Real instruments enter with umask 077.
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)

    def json(self, name, value):
        path = self.home / (name + ".json")
        path.write_text(json.dumps(value))
        path.chmod(0o600)
        return path

    def fake_ssh(self, argv, **kwargs):
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn("BatchMode=yes", argv)
        role, mode, uuid = self.ssh_plan
        self.on_ssh.append(role)
        self.assertIn(self.hosts[role]["ssh_address"], argv)
        return json.dumps(dict(verdict="PASS_SCOPED", candidate=CANDIDATE, tree=TREE,
                               mode=mode, transport=self.hosts[role]["transport"], uuid=uuid)).encode()

    def invoke(self, batch, phase, *extra, pinned=True):
        args = [batch, phase, "--candidate", CANDIDATE, "--tree", TREE, "--artifact", str(self.key),
                "--artifact-sha256", D, "--approval", str(self.approval), "--approval-sha256",
                self.scope["approval_sha256"], "--evidence-base", str(self.base)]
        if self.previous:
            args += ["--previous", str(self.previous[0]), "--previous-manifest-sha256", self.previous[1]]
        if phase != "begin":
            args += ["--begin", str(self.begin[0]), "--begin-manifest-sha256", self.begin[1]]
        if pinned:
            for pin in self.pins:
                args += ["--event-sha256", pin]
        args += list(map(str, extra))
        with patch.object(sys, "argv", ["native-checkpoint.py", *args]), contextlib.redirect_stdout(io.StringIO()) as out:
            result = CHECK["run"](CHECK["parse"]())
        rows = dict(line.split("=", 1) for line in out.getvalue().splitlines() if "=" in line)
        self.assertEqual(result, 2 if phase == "begin" else 0, rows)
        return Path(rows["EVIDENCE_DIR"]), rows.get("EVENT_SHA256", rows.get("MANIFEST_SHA256"))

    def observe(self, batch, role, mode="installed", uuid=None, **kwargs):
        uuid = uuid or (None if mode == "blank" else "uuid-" + role)
        self.ssh_plan = role, mode, uuid
        extra = ["--role", role, "--mode", mode, "--ssh-key", self.key, "--known-hosts", self.known,
                 "--known-hosts-sha256", CHECK["sha"](self.known)]
        if uuid:
            extra += ["--uuid", uuid]
        return self.invoke(batch, "observe", *extra, **kwargs)

    def close(self, batch, observations):
        receipt = self.json("case-" + batch, {"synthetic": True})
        cases = self.json("cases-" + batch, {k: {"status": "PASS", "file": receipt.name,
                                                 "sha256": CHECK["sha"](receipt)} for k in CHECK["CASES"][batch]})
        args = ["--cases", cases, "--cases-sha256", CHECK["sha"](cases)]
        for directory, pin in observations:
            args += ["--observation", directory, pin]
        self.previous = self.invoke(batch, "close", *args)

    def start_e(self):
        for batch in "ABCD":
            self.begin = self.invoke(batch, "begin")
            self.close(batch, [self.observe(batch, role, "blank" if batch == "A" else "installed") for role in ("P", "I")])
        self.begin = self.invoke("E", "begin")
        with self.assertRaises(Hold):
            self.invoke("E", "begin")

    def transition_scope(self, step):
        return CHECK["event_scope"](self.scope, self.begin[1], self.pins, step)

    def retire(self, role, *, bad=False):
        observation = self.observe("E", role)
        archive = self.home / (role + ".vwrec")
        archive.write_bytes(("synthetic-" + role).encode())
        archive.chmod(0o600)
        archive_sha = CHECK["sha"](archive)
        offhost = self.json("offhost-" + role, {**self.scope, "begin_manifest_sha256": self.begin[1],
             "source_role": role, "archive_sha256": archive_sha, "verdict": "PASS_SCOPED",
             "hybrid_archive": "PASS", "offline_sops": "PASS", "sqlite_integrity": "FAIL" if bad else "PASS",
             "operational_identity_supplied": False, "manifest_file_count": 3, "custody": "managed-disposable-session",
             "volatile_staging_and_swap_guard": "PASS", "staging_required_bytes": 9000000,
             "offline_recipient_sha256": hashlib.sha256(role.encode()).hexdigest()})
        receipt = self.json("retire-" + role, {**self.transition_scope("retire-" + role),
            "source_role": role, "instance_id": self.hosts[role]["instance_id"], "archive_sha256": archive_sha,
            "authorization": "SEAL-DISPOSABLE-SOURCE-ONLY",
            **{k: "PASS" for k in ("scheduled_backup", "independent_retrieval", "retention", "original_health", "source_quiesced")}})
        directory, pin = self.invoke("E", "retire", "--role", role, "--observation", *observation,
            "--archive", archive, "--archive-sha256", archive_sha, "--offhost-receipt", offhost,
            "--offhost-receipt-sha256", CHECK["sha"](offhost), "--retirement-receipt", receipt,
            "--retirement-receipt-sha256", CHECK["sha"](receipt))
        self.pins.append(pin)
        return directory

    def authorize(self, role, original, *, override=None):
        receipt = self.json("authorize-" + role, {**self.transition_scope("authorize-" + role),
            "authorization": "AUTHORIZE-INDEPENDENT-DISPOSABLE-REPLACEMENT", "role": role,
            "host": self.hosts[role] if override is None else override, "retired_role": original,
            "retired_instance_id": self.hosts[original]["instance_id"], "retired_state": "TERMINATED",
            "independent_review": "INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED", "known_hosts_sha256": CHECK["sha"](self.known)})
        directory, pin = self.invoke("E", "authorize", "--role", role, "--replacement-receipt", receipt,
                                      "--replacement-receipt-sha256", CHECK["sha"](receipt))
        self.pins.append(pin)
        return directory

    def recover(self, role, original, *, bad=False):
        observations = [self.observe("E", role, "existing"), self.observe("E", role)]
        receipt = self.json("restore-" + role, {**self.transition_scope("recover-" + role),
            "role": role, "instance_id": self.hosts[role]["instance_id"], "uuid": "uuid-" + role,
            "archive_sha256": CHECK["sha"](self.home / (original + ".vwrec")),
            "offline_recipient_sha256": hashlib.sha256(original.encode()).hexdigest(),
            "attachment_source_sha256": D, "attachment_restored_sha256": "e" * 64 if bad else D,
            "checks": {k: "PASS" for k in ("adoption_refusal", "marker_preserved", "adoption_rerun", "account_login",
                        "folder_items", "send", "two_factor", "destination_volume", "local_operational_recipient", "isolated_routing")}})
        directory, pin = self.invoke("E", "recover", "--role", role, "--observation", *observations[0],
                                      "--observation", *observations[1], "--restore-receipt", receipt,
                                      "--restore-receipt-sha256", CHECK["sha"](receipt))
        self.pins.append(pin)
        return directory

    def test_complete_sequential_lifecycle_and_historical_reverification(self):
        self.start_e()
        with self.assertRaises(Hold):
            self.observe("E", "RI")
        with self.assertRaises(Hold):
            self.retire("P", bad=True)
        self.retire("P")
        with self.assertRaises(Hold):
            self.observe("E", "P")
        with self.assertRaises(Hold):
            self.observe("E", "I", pinned=False)
        with self.assertRaises(Hold):
            self.authorize("RP", "I")
        for field in ("instance_id", "hostname", "machine_id", "boot_volume_id", "data_volume_id"):
            for original in ("P", "I"):
                with self.subTest(field=field, original=original), self.assertRaises(Hold):
                    self.authorize("RI", "P", override={**self.hosts["RI"], field: self.hosts[original][field]})
        self.authorize("RI", "P")
        self.known.write_text("substituted host keys")
        with self.assertRaises(Hold):
            self.observe("E", "RI", "existing")
        self.known.write_text("{}")
        with self.assertRaises(Hold):
            self.retire("I")
        with self.assertRaises(Hold):
            self.recover("RI", "P", bad=True)
        self.recover("RI", "P")
        self.retire("I")
        with self.assertRaises(Hold):
            self.authorize("RP", "I", override={**self.hosts["RP"], "data_volume_id": self.hosts["RI"]["data_volume_id"]})
        self.authorize("RP", "I")
        self.recover("RP", "I")
        originals = self.on_ssh.count("P") + self.on_ssh.count("I")
        self.close("E", [self.observe("E", role) for role in ("RP", "RI")])
        for batch in "FG":
            self.begin = self.invoke(batch, "begin")
            with self.assertRaises(Hold):
                self.observe(batch, "I")
            self.close(batch, [self.observe(batch, role) for role in ("RP", "RI")])
        self.assertEqual(self.on_ssh.count("P") + self.on_ssh.count("I"), originals)
        self.assertEqual(json.loads((self.previous[0] / "completion.json").read_text())["disposition"], "PASS_SCOPED")
        (self.home / "P.vwrec").write_bytes(b"tamper")
        with self.assertRaises(Hold):
            CHECK["replay_events"](self.base, json.loads((self.previous[0] / "completion.json").read_text())["recovery_begin_sha256"],
                                   self.pins, self.scope, {r: self.hosts[r] for r in ("P", "I")})

    def test_prior_tampering_and_candidate_mismatch_refused(self):
        self.start_e()
        original = self.approval.read_bytes()
        self.approval.write_text("{}")
        with self.assertRaises(Hold):
            self.observe("E", "P")
        self.approval.write_bytes(original)
        pin = self.previous[1]
        self.previous = self.previous[0], "e" * 64
        with self.assertRaises(Hold):
            self.observe("E", "P")
        self.previous = self.previous[0], pin
        self.retire("P")
        with self.assertRaises(Hold):
            CHECK["replay_events"](self.base, self.begin[1], self.pins, {**self.scope, "candidate": "c" * 40},
                                   {r: self.hosts[r] for r in ("P", "I")})
        event = CHECK["event_root"](self.base, self.begin[1]) / "01-retire-P" / "event.json"
        event.write_text("{}")
        with self.assertRaises(Hold):
            self.authorize("RI", "P")


class StagingTests(unittest.TestCase):
    def test_capacity_and_uncompressed_tar_guard(self):
        budget, inodes = OFFHOST["staging_budget"](1024 * 1024, 4096)
        self.assertGreater(budget, 2 * 1024 * 1024)
        self.assertGreater(inodes, 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "member"
            target.write_bytes(b"test")
            raw = root / "plain.tar"
            with tarfile.open(raw, "w") as tar:
                tar.add(target, arcname="payload/member")
            OFFHOST["validate_plain_tar"](raw, raw.stat().st_size + 100)
            with self.assertRaises(RuntimeError):
                OFFHOST["validate_plain_tar"](raw, 10)
            zipped = root / "compressed.tar"
            with tarfile.open(zipped, "w:gz") as tar:
                tar.add(target, arcname="payload/member")
            with self.assertRaises(tarfile.TarError):
                OFFHOST["validate_plain_tar"](zipped, zipped.stat().st_size + 100)
            with patch("subprocess.check_output", return_value="tmpfs\ntmpfs\n"), patch.object(Path, "read_text", return_value="Filename Type Size Used Priority\n"), patch("os.statvfs") as fs:
                fs.return_value.f_frsize = fs.return_value.f_bsize = 4096
                fs.return_value.f_bavail = 1
                fs.return_value.f_favail = 10000
                with self.assertRaises(RuntimeError):
                    OFFHOST["volatile_preflight"](root, 1024 * 1024)
                fs.return_value.f_bavail = 100000
                self.assertEqual(OFFHOST["volatile_preflight"](root, 1024 * 1024), budget)
                with patch.object(Path, "read_text", return_value="Filename Type Size Used Priority\nswap file 1 0 1\n"):
                    with self.assertRaises(RuntimeError):
                        OFFHOST["volatile_preflight"](root, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
