from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from vaultwarden_oci import install


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ROOT = "/run/vaultwarden-oci"
RUNTIME_CONTRACT = {
    "RuntimeDirectory": "vaultwarden-oci",
    "RuntimeDirectoryMode": "0700",
    "RuntimeDirectoryPreserve": "yes",
}


def service_directives(unit_path: Path) -> dict[str, list[str]]:
    directives: dict[str, list[str]] = {}
    section = ""
    for raw_line in unit_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if section != "Service" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        directives.setdefault(key.strip(), []).append(value.strip())
    return directives


def units_requiring_runtime_root(systemd_dir: Path) -> list[Path]:
    required: list[Path] = []
    for unit_path in sorted(systemd_dir.glob("*.service")):
        directives = service_directives(unit_path)
        for value in directives.get("ReadWritePaths", []):
            paths = value.split()
            if any(path.lstrip("-+~") == RUNTIME_ROOT for path in paths):
                required.append(unit_path)
                break
    return required


class SystemdRuntimeContractTests(unittest.TestCase):
    def assert_runtime_directory_contract(self, unit_path: Path) -> None:
        directives = service_directives(unit_path)
        for key, expected in RUNTIME_CONTRACT.items():
            self.assertEqual(
                directives.get(key),
                [expected],
                f"{unit_path.name}: expected exactly one active {key}={expected}",
            )
        for key in ("User", "Group"):
            values = directives.get(key, [])
            self.assertTrue(
                all(value == "root" for value in values),
                f"{unit_path.name}: shared {RUNTIME_ROOT} owner must remain root; {key}={values}",
            )

    def test_lifecycle_docker_client_state_stays_in_managed_runtime_root(self) -> None:
        unit = (ROOT / "systemd/vaultwarden-oci.service").read_text(encoding="utf-8")

        self.assertIn(
            "Environment=DOCKER_CONFIG=/run/vaultwarden-oci/docker-client\n",
            unit,
        )
        self.assertIn("ProtectHome=yes\n", unit)
        self.assertIn("ProtectSystem=strict\n", unit)
        self.assertIn(
            "ReadWritePaths=/var/lib/vaultwarden-oci /run/vaultwarden-oci /var/log/vaultwarden-oci\n",
            unit,
        )
        self.assertNotIn("ReadWritePaths=/root", unit)

    def test_diagnostic_units_limit_crowdsec_database_write_boundary(self) -> None:
        expected = (
            "ReadWritePaths=/var/lib/vaultwarden-oci /run/vaultwarden-oci "
            "/var/lib/crowdsec/data\n"
        )
        for name in (
            "vaultwarden-oci-health.service",
            "vaultwarden-oci-maintenance.service",
        ):
            with self.subTest(unit=name):
                unit = (ROOT / "systemd" / name).read_text(encoding="utf-8")
                self.assertIn("ProtectSystem=strict\n", unit)
                self.assertIn(expected, unit)
                self.assertNotIn("ReadWritePaths=/etc/crowdsec", unit)
                self.assertNotIn("ReadWritePaths=/var/lib/crowdsec\n", unit)

    def test_every_service_with_runtime_readwrite_path_has_boot_safe_owner(self) -> None:
        applicable = units_requiring_runtime_root(ROOT / "systemd")
        self.assertTrue(applicable, "expected at least one service using the shared runtime root")
        for unit_path in applicable:
            with self.subTest(unit=unit_path.name):
                self.assert_runtime_directory_contract(unit_path)

    def test_installed_units_do_not_depend_on_installer_runtime_copy_surviving(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install.install_layout(ROOT, root=root, systemd_reload=False)
            runtime_root = root / "run/vaultwarden-oci"
            self.assertTrue(runtime_root.is_dir())
            shutil.rmtree(runtime_root)
            self.assertFalse(runtime_root.exists())

            installed_systemd = root / "etc/systemd/system"
            applicable = units_requiring_runtime_root(installed_systemd)
            self.assertTrue(applicable)
            for unit_path in applicable:
                with self.subTest(unit=unit_path.name):
                    self.assert_runtime_directory_contract(unit_path)


    def test_storage_lifecycle_and_state_jobs_order_before_mount_shutdown(self) -> None:
        from vaultwarden_oci import storage
        lifecycle = (ROOT / "systemd/vaultwarden-oci.service").read_text()
        self.assertIn("BindsTo=" + storage.MOUNT_UNIT + "\n", lifecycle)
        self.assertIn("After=" + storage.MOUNT_UNIT + "\n", lifecycle)
        self.assertIn("RequiresMountsFor=/var/lib/vaultwarden-oci\n", lifecycle)
        self.assertIn("After=network-online.target docker.service\n", lifecycle)
        self.assertIn("WantedBy=multi-user.target", lifecycle)
        for name in ("backup", "health", "maintenance", "dns", "update-check", "notify@"):
            unit = (ROOT / "systemd" / f"vaultwarden-oci-{name}.service").read_text()
            self.assertIn("After=" + storage.MOUNT_UNIT + "\n", unit)
            self.assertNotIn("RequiresMountsFor=", unit)  # let read-only guard report missing disk

    def test_health_timer_starts_dns_independently_from_local_status(self) -> None:
        health_path = ROOT / "systemd/vaultwarden-oci-health.service"
        health = service_directives(health_path)
        self.assertEqual(
            health.get("ExecStart"),
            ["/opt/vaultwarden-oci/current/vwctl scheduled health"],
        )
        health_unit = health_path.read_text(encoding="utf-8")
        self.assertIn("Wants=vaultwarden-oci-dns.service\n", health_unit)

        dns_path = ROOT / "systemd/vaultwarden-oci-dns.service"
        dns = service_directives(dns_path)
        self.assertEqual(
            dns.get("ExecStart"),
            ["/opt/vaultwarden-oci/current/vwctl dns update --timer"],
        )
        dns_unit = dns_path.read_text(encoding="utf-8")
        self.assertIn("OnFailure=vaultwarden-oci-notify@%n.service\n", dns_unit)
        self.assertIn("After=network-online.target vaultwarden-oci.service vaultwarden-oci-health.service\n", dns_unit)
        # Ordering is not a requirement or a coupled result.
        for line in dns_unit.splitlines():
            if line.startswith(("Wants=", "Requires=", "Requisite=", "BindsTo=", "PartOf=")):
                self.assertNotIn("vaultwarden-oci-health.service", line)
        self.assertIn(
            "ReadWritePaths=/var/lib/vaultwarden-oci /run/vaultwarden-oci\n",
            dns_unit,
        )
        self.assertNotIn("/var/lib/crowdsec/data", dns_unit)

    def test_maintenance_refreshes_edge_daily_before_doctor(self) -> None:
        unit_path = ROOT / "systemd/vaultwarden-oci-maintenance.service"
        directives = service_directives(unit_path)
        self.assertEqual(
            directives.get("ExecStart"),
            ["/opt/vaultwarden-oci/current/vwctl scheduled maintenance"],
        )
        unit = unit_path.read_text(encoding="utf-8")
        self.assertIn("Wants=network-online.target\n", unit)
        self.assertIn("After=vaultwarden-oci.service network-online.target\n", unit)

        timer = (ROOT / "systemd/vaultwarden-oci-maintenance.timer").read_text(encoding="utf-8")
        self.assertIn("OnCalendar=*-*-* 04:10:00\n", timer)
        self.assertIn("Persistent=true\n", timer)
        self.assertNotIn("OnCalendar=Sun ", timer)



if __name__ == "__main__":
    unittest.main()
