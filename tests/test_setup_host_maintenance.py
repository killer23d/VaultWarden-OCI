"""Installer maintenance advisory is bounded, read-only and truthful."""
import io
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest import mock

from vaultwarden_oci import setup


class HostMaintenanceAdvisoryTests(unittest.TestCase):
    def render(self, result, *, reboot=False):
        output = io.StringIO()
        with mock.patch.object(setup.Path, "exists", return_value=reboot), \
                mock.patch.object(setup.subprocess, "run", side_effect=[result]) as run, \
                redirect_stdout(output):
            setup._warn_host_maintenance(setup.UI(color=False))
        argv = run.call_args.args[0]
        self.assertEqual(argv, ["apt-get", "-s", "--with-new-pkgs", "--no-remove", "-o", "Debug::NoLocking=1", "upgrade"])
        self.assertEqual(run.call_args.kwargs["timeout"], 15)
        self.assertEqual(run.call_args.kwargs["env"]["LC_ALL"], "C")
        return output.getvalue()

    def test_pending_and_held_updates_and_reboot_are_reported(self):
        output = self.render(subprocess.CompletedProcess([], 0,
            "2 upgraded, 0 newly installed, 0 to remove and 3 not upgraded.\nInst one [1] (2 Ubuntu)\nInst two [1] (2 Ubuntu)\n", ""), reboot=True)
        self.assertIn("2 upgrades", output)
        self.assertIn("3 not upgraded", output)
        self.assertIn("reboot is required", output)
        self.assertIn("sudo apt-get --with-new-pkgs --no-remove upgrade", output)

    def test_no_upgrades_does_not_claim_security_clearance(self):
        output = self.render(subprocess.CompletedProcess([], 0,
            "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n", ""))
        self.assertIn("not proof that Ubuntu is fully patched", output)
        self.assertIn("existing apt indexes only", output)

    def test_unavailable_preview_does_not_claim_no_upgrades(self):
        for result in (subprocess.CompletedProcess([], 1, "", "failed"),
                       subprocess.CompletedProcess([], 0, "unrecognized", ""),
                       subprocess.TimeoutExpired("apt-get", 15), OSError("missing apt")):
            with self.subTest(result=result):
                output = self.render(result)
                self.assertIn("preview unavailable", output)
                self.assertNotIn("no dependency-allowing upgrades", output)


if __name__ == "__main__":
    unittest.main()
