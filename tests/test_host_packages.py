"""Dependency-allowing Ubuntu maintenance is still no-removal and fail-closed."""
import unittest

from vaultwarden_oci import host_packages as h


class HostPackageTests(unittest.TestCase):
    def test_simulation_and_execution_use_identical_upgrade_policy(self):
        sim, real = h.upgrade_command(simulate=True), h.upgrade_command(simulate=False)
        self.assertEqual(sim[:1] + sim[2:], real[:1] + real[2:])
        self.assertEqual(sim, ["apt-get", "-s", "--with-new-pkgs", "--no-remove", "upgrade"])
        self.assertEqual(real, ["apt-get", "-y", "--with-new-pkgs", "--no-remove", "upgrade"])
        with self.assertRaises(ValueError):
            h.upgrade_command(simulate=False, cached=True)

    def test_kernel_dependencies_and_held_or_phased_updates(self):
        raw = (
            "The following upgrades have been deferred due to phasing:\n  ubuntu-drivers-common\n"
            "The following packages have been kept back:\n  held-package\n"
            "1 upgraded, 2 newly installed, 0 to remove and 2 not upgraded.\n"
            "Inst linux-image-7.0.0-1021-oracle (7.0.0-1021 Ubuntu)\n"
            "Inst linux-modules-7.0.0-1021-oracle (7.0.0-1021 Ubuntu)\n"
            "Inst linux-image-oracle [7.0.0-1015] (7.0.0-1021 Ubuntu)\n"
        )
        p = h.parse_preview(raw)
        self.assertEqual((p.upgraded, p.added, p.held, p.available), (1, 2, 2, 3))

    def test_held_without_install_is_not_security_clearance(self):
        p = h.parse_preview("0 upgraded, 0 newly installed, 0 to remove and 4 not upgraded.\n")
        self.assertEqual((p.available, p.held), (0, 4))

    def test_removals_malformed_and_contradictory_previews_are_refused(self):
        zero = "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n"
        for raw in (
            "", "apt failed", zero + zero, zero + "Remv required-package\n",
            zero + "Purg required-package\n", zero.replace("0 to remove", "1 to remove"),
            zero + "Inst unexpected (1 Ubuntu)\n",
            "1 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n",
            "2 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n"
            "Inst repeated (1 Ubuntu)\nInst repeated (1 Ubuntu)\n",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                h.parse_preview(raw)
