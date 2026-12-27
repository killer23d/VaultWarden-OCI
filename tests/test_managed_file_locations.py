"""Read-only managed path display: authoritative paths, no content disclosure."""
from __future__ import annotations

from hybrid_recipients import OFFLINE as FIXTURE_OFFLINE

import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

from vaultwarden_oci import cli, dashboard, operator_settings, recovery, runtime, secrets, setup, update, update_versions


class ManagedLocationsTests(unittest.TestCase):
    def test_reports_configured_paths_without_reading_secrets_or_mutating_anything(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_file = root / "config.toml"
            config_file.write_text(setup._config_text(
                "vault.example.net", "admin@example.net",
                FIXTURE_OFFLINE,
            ).replace('remote = ""', 'remote = "offsite:Vault/Backups"'))
            paths = runtime.Paths(config=config_file, data=root / "data",
                                  caddy_data=root / "caddy/data", caddy_log=root / "logs/caddy",
                                  vaultwarden_log=root / "logs/vaultwarden")
            before = config_file.read_bytes()
            output = io.StringIO()
            with (mock.patch.object(runtime.os, "geteuid", return_value=0),
                  mock.patch.object(operator_settings, "legacy_admin_active", return_value=False),
                  mock.patch.object(update, "_current", return_value=(Path("releases/0.1.0"), "0.1.0", root / "releases/0.1.0")),
                  mock.patch.object(secrets, "decrypt", side_effect=AssertionError("must not decrypt")),
                  mock.patch.object(runtime, "run_command", side_effect=AssertionError("must not call provider or Docker")),
                  redirect_stdout(output)):
                self.assertEqual(runtime.managed_file_locations(paths), 0)
            rendered = output.getvalue()
            for expected in (
                str(paths.data / recovery.DB_NAME), "/data/db.sqlite3",
                str(paths.data / "attachments"), "/data/attachments",
                str(paths.vaultwarden_log_file), str(paths.caddy_log_path / "access.log"),
                str(recovery.BACKUP_DIR), str(config_file), str(secrets.ENCRYPTED),
                str(secrets.AGE_KEY), "offsite:Vault/Backups", str(root / "releases/0.1.0"),
                "administrator off-host custody required", "existence and health not verified",
            ):
                self.assertIn(expected, rendered)
            self.assertNotIn(FIXTURE_OFFLINE[:24], rendered)
            self.assertEqual(config_file.read_bytes(), before)
            self.assertEqual(set(root.iterdir()), {config_file})

    def test_invalid_config_and_release_are_unknown_and_parser_exception_is_not_printed(self):
        output = io.StringIO()
        with (mock.patch.object(runtime.os, "geteuid", return_value=0),
              mock.patch.object(runtime, "load_config", side_effect=runtime.RuntimeConfigError("sensitive-fixture")),
              mock.patch.object(update, "_current", side_effect=update_versions.UpdateError("sensitive-fixture")),
              redirect_stdout(output)):
            self.assertEqual(runtime.managed_file_locations(), 0)
        self.assertNotIn("sensitive-fixture", output.getvalue())
        self.assertIn("Effective database and attachments: not established", output.getvalue())
        self.assertIn("Offsite backup: not established", output.getvalue())

    def test_unprivileged_and_menu_routes(self):
        with mock.patch.object(runtime.os, "geteuid", return_value=1000), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["config", "locations"]), 1)
        for menu, choice in ((dashboard.config_menu, "5"), (dashboard.recovery_menu, "12")):
            def select(_title, options, handler):
                self.assertIn((choice, "View managed file locations"), options)
                handler(choice)
            with mock.patch.object(dashboard, "_menu", side_effect=select), mock.patch.object(dashboard, "_command_screen") as screen:
                menu()
                screen.assert_called_once_with("Managed file locations", ["config", "locations"])

    def test_unreconciled_legacy_paths_not_presented_as_effective(self):
        config = runtime.RuntimeConfig("vault.example.net", "admin@example.net", "unused", False,
                                       "smtp.example.net", 587, "starttls", "admin@example.net",
                                       "Vault", 15,
                                       vaultwarden_environment=(("CONFIG_FILE", operator_settings.LEGACY_CONTAINER_CONFIG_FILE),))
        output = io.StringIO()
        with (mock.patch.object(runtime.os, "geteuid", return_value=0),
              mock.patch.object(runtime, "load_config", return_value=config),
              mock.patch.object(update, "_current", side_effect=update_versions.UpdateError("missing")),
              redirect_stdout(output)):
            self.assertEqual(runtime.managed_file_locations(), 0)
        self.assertIn("unreconciled legacy Admin file", output.getvalue())
        self.assertNotIn("/data/db.sqlite3", output.getvalue())
        self.assertIn("not configured (local only)", output.getvalue())
