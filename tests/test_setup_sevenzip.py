"""Verified upstream recovery-kit parser: fail closed without a distro fallback."""
from __future__ import annotations

import hashlib
import io
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import setup, sevenzip_secure


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SevenZipInstallTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.destination = self.root / "installed"
        self.destination.write_bytes(b"previous")
        self.payload = b"fixture binary"

    def archive(self, *, symlink=False, duplicate=False):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:xz") as tar:
            member = tarfile.TarInfo("7zz")
            if symlink:
                member.type = tarfile.SYMTYPE
                member.linkname = "/etc/passwd"
                tar.addfile(member)
            else:
                member.size = len(self.payload)
                tar.addfile(member, io.BytesIO(self.payload))
                if duplicate:
                    tar.addfile(member, io.BytesIO(self.payload))
            other = tarfile.TarInfo("../outside")
            other.size = 1
            tar.addfile(other, io.BytesIO(b"x"))
        return buffer.getvalue()

    def install(self, data, *, archive_sha=None, binary_sha=None):
        def download(argv, label):
            self.assertEqual(argv[:3], ["curl", "-fL", f"https://github.com/ip7z/7zip/releases/download/{setup.SEVENZIP_VERSION}/fixture.tar.xz"])
            Path(argv[-1]).write_bytes(data)
        with (
            mock.patch.dict(setup.SEVENZIP_ASSETS, {"amd64": ("fixture.tar.xz", archive_sha or digest(data), binary_sha or digest(self.payload))}),
            mock.patch.object(setup, "_must", side_effect=download),
        ):
            setup._install_sevenzip("amd64", destination=self.destination)

    def test_install_publishes_only_verified_regular_member(self):
        self.install(self.archive())
        self.assertEqual(self.destination.read_bytes(), self.payload)
        self.assertEqual(stat.S_IMODE(self.destination.stat().st_mode), 0o755)
        self.assertEqual(list(self.root.iterdir()), [self.destination])

    def test_rejects_bad_archive_before_extraction(self):
        with mock.patch.object(setup.tarfile, "open") as opened:
            with self.assertRaisesRegex(setup.SetupError, "archive SHA-256"):
                self.install(b"corrupt", archive_sha="0" * 64)
            opened.assert_not_called()
        self.assertEqual(self.destination.read_bytes(), b"previous")

    def test_rejects_symlink_and_duplicate_member(self):
        for args in ({"symlink": True}, {"duplicate": True}):
            with self.subTest(args=args):
                with self.assertRaisesRegex(setup.SetupError, "bounded regular"):
                    self.install(self.archive(**args))
                self.assertEqual(self.destination.read_bytes(), b"previous")

    def test_rejects_wrong_executable_hash(self):
        with self.assertRaisesRegex(setup.SetupError, "SHA-256"):
            self.install(self.archive(), binary_sha="0" * 64)
        self.assertEqual(self.destination.read_bytes(), b"previous")

    def test_unsupported_architecture_never_downloads(self):
        with mock.patch.object(setup, "_must") as download:
            with self.assertRaisesRegex(setup.SetupError, "unsupported"):
                setup._install_sevenzip("i386", destination=self.destination)
            download.assert_not_called()

    def test_runtime_does_not_use_path_or_unpatched_fallback(self):
        with mock.patch.object(sevenzip_secure.subprocess, "run", side_effect=FileNotFoundError) as execute:
            with self.assertRaises(sevenzip_secure.SevenZipError):
                sevenzip_secure.run(["7zz", "t", "/tmp/not-used.zip"], password_input=None)
            self.assertEqual(execute.call_args.args[0][0], str(sevenzip_secure.BINARY))
            self.assertEqual(execute.call_count, 1)
