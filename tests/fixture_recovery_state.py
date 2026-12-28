"""Scoped bindings for tests that already simulate an appliance's host state.

Use the real journal probe against the fixture path; do not assume the guard
is clear or intercept probes that explicitly supply another fixture path.
"""
from contextlib import contextmanager
from unittest import mock

from vaultwarden_oci import restore_transaction


def journal_probe(journal):
    real = restore_transaction.pending
    return mock.patch.object(
        restore_transaction, "pending", side_effect=lambda path=journal: real(path),
    )


@contextmanager
def new_custody_paths(root):
    """Use an actual empty first-run filesystem, not the installed host."""
    from vaultwarden_oci import setup, setup_frontend

    with (
        mock.patch.object(setup, "CONFIG", root / "etc/config.toml"),
        mock.patch.object(setup, "ENCRYPTED", root / "etc/secrets.sops.yaml"),
        mock.patch.object(setup, "AGE_KEY", root / "etc/age-key.txt"),
        mock.patch.object(setup, "CREDENTIALS_ESTABLISHED", root / "etc/credentials-established"),
        mock.patch.object(setup, "SETUP_LOCK_PATH", root / "locks/mutation.lock"),
        mock.patch.object(setup_frontend, "SENSITIVE_RUN", root / "run"),
    ):
        yield
