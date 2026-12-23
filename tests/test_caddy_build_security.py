"""Actual custom-build metadata admission, using synthetic build-info text."""
import io
import unittest
from contextlib import redirect_stdout

from acceptance_caddy_config import check_build_security


class CaddyBuildSecurityTests(unittest.TestCase):
    def test_floor_pass(self):
        with redirect_stdout(io.StringIO()):
            check_build_security("go\tgo1.27.5\ndep\tgolang.org/x/net\tv0.64.0\ndep\tgithub.com/klauspost/compress\tv1.20.2\n")

    def test_missing_vulnerable_and_unverified_replacement_hold(self):
        base = "go\tgo1.27.5\ndep\tgolang.org/x/net\tv0.64.0\ndep\tgithub.com/klauspost/compress\tv1.20.2\n"
        for data in (
            base.replace("go1.27.5", "go1.27.3"),
            base.replace("v0.64.0", "v0.60.0"),
            base.replace("v1.20.2", "v1.20.1"),
            base.replace("dep\tgolang.org/x/net\tv0.64.0\n", ""),
            base.replace("v0.64.0\n", "v0.64.0\n=>\t../unverified\t(devel)\n"),
        ):
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "HOLD"):
                check_build_security(data)
