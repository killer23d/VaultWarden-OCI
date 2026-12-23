from __future__ import annotations

import contextlib
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import automation, cli, install, recovery, update, update_appliance, update_versions


def digest(char: str) -> str:
    return "sha256:" + char * 64


def frozen() -> update_versions.FrozenVersions:
    return update_versions.FrozenVersions(
        "pinned",
        "amd64",
        "2.0.0",
        "1.40.0",
        "2.12.0",
        "v0.3.0",
        update_versions.ImagePin("vaultwarden", "vaultwarden/server", "1.40.0", digest("a")),
        update_versions.ImagePin("caddy_builder", "caddy", "2.12.0-builder-alpine", digest("b")),
        update_versions.ImagePin("caddy_runtime", "caddy", "2.12.0-alpine", digest("c")),
        caddy_cloudflare_ip="d" * 40,
        caddy_combine_ip_ranges="v0.0.2",
        caddy_ratelimit="v0.2.0",
    )


def command(argv, **_kwargs) -> cli.CommandResult:
    return cli.CommandResult(tuple(argv), "success", 0, "", "")


class GuardPublicationOrderingTests(unittest.TestCase):
    def test_guard_precedes_systemd_migration_and_candidate_pointer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            source = temp / "source"
            exact = temp / "exact"
            old = temp / "old"
            candidate = temp / "candidate"
            for path in (source, exact, old, candidate):
                path.mkdir()
            root = temp / "host"
            prepared = update_appliance.PreparedPlan(
                update.UpdatePlan(
                    source,
                    root,
                    Path("releases/1.0.0"),
                    "1.0.0",
                    "2.0.0",
                    frozen(),
                ),
                None,
                False,
            )
            artifact = temp / "pre.vwrec"
            artifact.write_bytes(b"guard-publication-regression")
            verified = recovery.VerifiedRecovery(
                artifact,
                hashlib.sha256(artifact.read_bytes()).hexdigest(),
                artifact.stat().st_size,
                "2026-08-24T00:00:00Z",
            )
            events: list[str] = []

            @contextlib.contextmanager
            def exact_source(*_args, **_kwargs):
                yield exact

            real_engage = update_appliance.update_guard.engage

            def engage(**kwargs):
                real_engage(**kwargs)
                events.append("guard")

            def record(_frozen, path: Path) -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}\n", encoding="utf-8")

            with (
                mock.patch.object(install, "_frozen_source", exact_source),
                mock.patch.object(update, "_validate_source"),
                mock.patch.object(
                    update_appliance,
                    "_preflight",
                    return_value=mock.Mock(offline_recovery_recipient='age1cvuerfkzy4h737zszd4038zm4arn3gaenvw7lhypjx68v0paw50qv5z4y8'),
                ),
                mock.patch.object(
                    update,
                    "_current",
                    return_value=(Path("releases/1.0.0"), "1.0.0", old),
                ),
                mock.patch.object(update, "_gate_current"),
                mock.patch.object(install, "ensure_lock_path", return_value=temp / "lock"),
                mock.patch.object(install, "stage_release", return_value=candidate),
                mock.patch.object(update, "_verify_coherent"),
                mock.patch.object(
                    update_appliance.update_guard,
                    "engage",
                    side_effect=engage,
                ),
                mock.patch.object(
                    update_appliance.update_unit_migration,
                    "install_units",
                    side_effect=lambda *_args: events.append("units") or {},
                ),
                mock.patch.object(
                    update_appliance,
                    "_switch_current",
                    side_effect=lambda *_args: events.append("switch"),
                ),
                mock.patch.object(update, "_daemon_reload"),
                mock.patch.object(update, "_gate_activated"),
                mock.patch.object(update_appliance, "_start_update_timer"),
                mock.patch.object(update_appliance, "record_frozen", side_effect=record),
            ):
                update_appliance.apply_prepared(
                    prepared,
                    runner=command,
                    activator=lambda *_args: events.append("activate"),
                    recovery_creator=lambda *_args, **_kwargs: verified,
                )

            self.assertLess(events.index("guard"), events.index("units"))
            self.assertLess(events.index("units"), events.index("switch"))
            self.assertLess(events.index("switch"), events.index("activate"))

    def test_guard_or_configuration_drift_refuses_apply_before_staging_or_replacement(self) -> None:
        for when in ("entry", "during-recovery", "config-during-recovery"):
            with self.subTest(when=when), tempfile.TemporaryDirectory() as directory:
                temp = Path(directory)
                layout = install.Layout(temp / "host")
                previous = layout.path(install.RELEASES_DIR) / "1.0.0"
                previous.mkdir(parents=True)
                current = layout.path(install.CURRENT_LINK)
                current.symlink_to("releases/1.0.0")
                source = temp / "source"
                source.mkdir()
                config, encrypted = temp / "config.toml", temp / "secrets.sops.yaml"
                config.write_text("reviewed configuration\n")
                encrypted.write_text("encrypted fixture\n")
                prepared = update_appliance.PreparedPlan(
                    update.UpdatePlan(source, layout.root, Path("releases/1.0.0"), "1.0.0", "2.0.0", frozen()),
                    None, False,
                )
                artifact = temp / "pre.vwrec"
                artifact.write_bytes(b"verified pre-update recovery")
                verified = recovery.VerifiedRecovery(
                    artifact, hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    artifact.stat().st_size, "2026-12-09T00:00:00Z",
                )
                guard = layout.path(update_appliance.update_guard.RECOVERY_REQUIRED_STATE)
                recorded = None

                def publish_foreign_guard():
                    nonlocal recorded
                    update_appliance.update_guard.engage(
                        candidate_release="3.0.0", previous_release="1.0.0",
                        recovery_artifact=str(artifact), recovery_sha256=verified.sha256,
                        path=guard,
                    )
                    recorded = guard.read_bytes()

                def create_recovery(*_args, **_kwargs):
                    if when == "config-during-recovery":
                        config.write_text("configuration changed during recovery\n")
                    else:
                        publish_foreign_guard()
                    return verified

                @contextlib.contextmanager
                def exact_source(*_args, **_kwargs):
                    yield source

                if when == "entry":
                    publish_foreign_guard()
                with (
                    mock.patch.object(install, "_frozen_source", exact_source),
                    mock.patch.object(update, "_validate_source"),
                    mock.patch.object(update_appliance, "_preflight", return_value=mock.Mock(offline_recovery_recipient='age1cvuerfkzy4h737zszd4038zm4arn3gaenvw7lhypjx68v0paw50qv5z4y8')),
                    mock.patch.object(update, "_gate_current"),
                    mock.patch.object(install, "stage_release") as stage,
                    mock.patch.object(update_appliance, "_engage_transaction_guard") as engage,
                    mock.patch.object(update_appliance, "_switch_current") as switch,
                    mock.patch.object(install, "CONFIG_PATH", config),
                    mock.patch.object(install, "SECRETS_PATH", encrypted),
                ):
                    expected = automation.configuration_identity()
                    error = "changed since update review" if when == "config-during-recovery" else "refusing to replace"
                    with self.assertRaisesRegex(update_versions.UpdateError, error):
                        update_appliance.apply_prepared(
                            prepared, runner=command, activator=lambda *_args: self.fail("must not activate"),
                            recovery_creator=create_recovery, expected_configuration=expected,
                        )
                stage.assert_not_called()
                engage.assert_not_called()
                switch.assert_not_called()
                self.assertEqual(guard.read_bytes() if guard.exists() else None, recorded)
                self.assertEqual(current.readlink(), Path("releases/1.0.0"))


if __name__ == "__main__":
    unittest.main()
