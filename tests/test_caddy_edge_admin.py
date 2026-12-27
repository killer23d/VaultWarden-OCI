from __future__ import annotations

from hybrid_recipients import OFFLINE as FIXTURE_OFFLINE

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vaultwarden_oci import edge, runtime, secrets

OFFLINE = FIXTURE_OFFLINE


def versions_text() -> str:
    return '''schema_version = 1
[vaultwarden_oci]
version = "0.1.0-dev.9"
[components]
vaultwarden = "1.37.1"
caddy = "2.11.4"
caddy_dns_cloudflare = "v0.2.4"
caddy_cloudflare_ip = "f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5"
caddy_combine_ip_ranges = "v0.0.1"
caddy_ratelimit = "v0.1.0"
[image_digests.vaultwarden]
amd64 = "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
arm64 = "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
[image_digests.caddy_builder]
amd64 = "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
arm64 = "sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
[image_digests.caddy_runtime]
amd64 = "sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
arm64 = "sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
'''


class CaddyEdgeAdminContractTests(unittest.TestCase):
    def _render(self, admin_enabled: bool):
        root = Path(self.directory.name)
        versions = root / "versions.toml"
        versions.write_text(versions_text(), encoding="utf-8")
        paths = runtime.Paths(
            config=root / "config.toml", data=root / "data", caddy_data=root / "caddy/data",
            caddy_config=root / "caddy/config", caddy_log=root / "caddy/log", run=root / "run",
            transient=root / "run/transient", lock=root / "run/lock", secret_root=root / "run/secrets",
        )
        paths.transient.mkdir(parents=True, exist_ok=True)
        cfg = runtime.RuntimeConfig(
            domain="vault.example.net", acme_email="admin@example.net", offline_recovery_recipient=OFFLINE,
            signups_allowed=False, smtp_host="smtp.example.net", smtp_port=587, smtp_security="starttls",
            smtp_from_email="vaultwarden@example.net", smtp_from_name="Vaultwarden", smtp_timeout_seconds=15,
        )
        runtime.render(cfg, versions, paths, admin_enabled=admin_enabled)
        return paths

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.directory.cleanup()

    def test_build_has_exact_required_addons_and_proxy_module_not_static_cidrs(self):
        paths = self._render(True)
        dockerfile = paths.dockerfile.read_text(encoding="utf-8")
        caddyfile = paths.caddyfile.read_text(encoding="utf-8")
        for pin in (
            "github.com/caddy-dns/cloudflare@v0.2.4",
            "github.com/WeidiDeng/caddy-cloudflare-ip@f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5",
            "github.com/fvbommel/caddy-combine-ip-ranges@v0.0.1",
            "github.com/mholt/caddy-ratelimit@v0.1.0",
        ):
            self.assertIn(pin, dockerfile)
        self.assertIn("trusted_proxies cloudflare {", caddyfile)
        self.assertIn("timeout 15s", caddyfile)
        self.assertIn("client_ip_headers CF-Connecting-IP", caddyfile)
        self.assertNotIn("trusted_proxies static", caddyfile)
        self.assertNotIn("173.245.48.0/20", caddyfile)

    def test_admin_and_auth_rate_limits_use_real_client_ip_and_outer_gate(self):
        caddyfile = self._render(True).caddyfile.read_text(encoding="utf-8")
        self.assertGreaterEqual(caddyfile.count("key {client_ip}"), 2)
        self.assertIn("@admin path /admin*", caddyfile)
        self.assertIn("basic_auth", caddyfile)
        self.assertIn("admin {env.ADMIN_BASIC_AUTH_HASH}", caddyfile)
        self.assertIn("/identity/connect/token*", caddyfile)
        self.assertIn("/api/accounts/prelogin*", caddyfile)
        self.assertIn("/api/accounts/register*", caddyfile)
        self.assertNotIn("ADMIN_ALLOW_CIDR", caddyfile)

    def test_doctor_render_checks_reject_partial_trust_or_admin_drift(self):
        caddyfile = self._render(True).caddyfile.read_text(encoding="utf-8")
        self.assertTrue(edge._caddy_trust_configured(caddyfile))
        self.assertFalse(edge._caddy_trust_configured(caddyfile.replace("trusted_proxies_strict\n", "", 1)))
        self.assertFalse(edge._caddy_trust_configured(caddyfile.replace("timeout 15s", "timeout 0s", 1)))
        self.assertTrue(edge._caddy_admin_protected(caddyfile))
        self.assertFalse(edge._caddy_admin_protected(caddyfile.replace("zone admin {", "zone drifted {", 1)))
        self.assertFalse(
            edge._caddy_admin_protected(
                caddyfile.replace("admin {env.ADMIN_BASIC_AUTH_HASH}", "admin missing-hash-source", 1)
            )
        )
        disabled = self._render(False).caddyfile.read_text(encoding="utf-8")
        self.assertTrue(edge._caddy_admin_disabled(disabled))
        self.assertFalse(edge._caddy_admin_protected(disabled))

    def test_admin_disabled_is_closed_at_caddy(self):
        caddyfile = self._render(False).caddyfile.read_text(encoding="utf-8")
        self.assertIn("handle @admin {\n  respond 404\n }", caddyfile)
        self.assertNotIn("respond @admin 404", caddyfile)
        self.assertNotIn("ADMIN_BASIC_AUTH_HASH", caddyfile)

    @staticmethod
    def effective_graph(disabled=True):
        def route(*handlers, **kwargs):
            return {"handle": list(handlers), **kwargs}

        def branch(matcher, *handlers):
            return route({"handler": "subroute", "routes": [route(h) for h in handlers]},
                         group="group0", **({"match": [{"path": matcher}]} if matcher else {}))

        proxy = {"handler": "reverse_proxy", "upstreams": [{"dial": "vaultwarden:8080"}]}
        def rate(zone, events):
            return {"handler": "rate_limit", "rate_limits": {zone: {
                "key": "{http.vars.client_ip}", "max_events": events, "window": 60000000000}}}
        admin = [{"handler": "static_response", "status_code": 404}] if disabled else [
            rate("admin", 60), {"handler": "request_body", "max_size": 2000000},
            {"handler": "authentication", "providers": {"http_basic": {"accounts": [
                {"username": "admin", "password": "synthetic-hash"}]}}}, proxy]
        branches = [route({"handler": "headers"}, {"handler": "encode"}),
                    branch(["/admin*"], *admin),
                    branch(["/identity/connect/token*", "/api/accounts/prelogin*", "/api/accounts/register*"],
                           rate("auth", 10), {"handler": "request_body", "max_size": 512000}, proxy),
                    branch(None, proxy)]
        return {"srv0": {"routes": [route({"handler": "subroute", "routes": branches},
                                          match=[{"host": ["vault.example.net"]}], terminal=True)]}}

    def test_effective_graph_rejects_catchall_precedence_and_conditional_denial(self):
        graph = self.effective_graph()
        self.assertTrue(edge._effective_admin_policy(graph, disabled=True))
        routes = graph["srv0"]["routes"][0]["handle"][0]["routes"]
        routes[1], routes[3] = routes[3], routes[1]
        self.assertFalse(edge._effective_admin_policy(graph, disabled=True))
        routes[1], routes[3] = routes[3], routes[1]
        routes[1]["handle"][0]["routes"][0]["match"] = [{"path": ["/admin/login"]}]
        self.assertFalse(edge._effective_admin_policy(graph, disabled=True))

    def test_effective_graph_rejects_enabled_auth_order_and_body_drift(self):
        graph = self.effective_graph(False)
        self.assertTrue(edge._effective_admin_policy(graph, disabled=False))
        routes = graph["srv0"]["routes"][0]["handle"][0]["routes"][1]["handle"][0]["routes"]
        routes[2], routes[3] = routes[3], routes[2]
        self.assertFalse(edge._effective_admin_policy(graph, disabled=False))
        routes[2], routes[3] = routes[3], routes[2]
        routes[1]["handle"][0]["max_size"] = 0
        self.assertFalse(edge._effective_admin_policy(graph, disabled=False))

    def test_doctor_does_not_accept_static_markers_without_live_policy(self):
        paths = self._render(False)
        graph = self.effective_graph()
        broken = copy.deepcopy(graph)
        routes = broken["srv0"]["routes"][0]["handle"][0]["routes"]
        routes[1], routes[3] = routes[3], routes[1]
        from vaultwarden_oci.cli import CommandResult
        for response, expected in ((graph, "PASS"), (broken, "FAIL"), (None, "FAIL")):
            def runner(argv):
                if argv[:3] == ["docker", "container", "inspect"]:
                    return CommandResult(tuple(argv), "success", 0, '{"Status":"running","Health":{"Status":"healthy"}}', "")
                if argv[:2] == ["docker", "exec"]:
                    return CommandResult(tuple(argv), "success", 0, json.dumps(response), "")
                return CommandResult(tuple(argv), "nonzero", 1, "", "")
            with (mock.patch.object(edge, "CADDYFILE", paths.caddyfile),
                  mock.patch.object(edge, "ADMIN_TOKEN_FILE", paths.run / "absent-token"),
                  mock.patch.object(edge, "ADMIN_HASH_FILE", paths.run / "absent-hash")):
                checks = edge.doctor_checks(runner=runner, state_verified=False)
            self.assertEqual(next(row.status for row in checks if row.check_id == "edge.admin.protection"), expected)

    def test_admin_source_secret_pairing_and_hash_boundary(self):
        with self.assertRaises(secrets.SecretsError):
            secrets.admin_enabled({"vaultwarden_admin_token": "token"})
        self.assertTrue(secrets.admin_enabled({
            "vaultwarden_admin_token": "token", "admin_basic_auth_password": "source-secret"
        }))
        completed = mock.Mock(returncode=0, stdout="$2a$14$hash\n", stderr="")
        with mock.patch("vaultwarden_oci.secrets.subprocess.run", return_value=completed) as run:
            value = secrets.derive_admin_basic_auth_hash("source-secret", "caddy:2.11.4@sha256:" + "a" * 64)
        self.assertEqual(value, "$2a$14$hash")
        argv = run.call_args.args[0]
        self.assertNotIn("source-secret", argv)
        self.assertNotIn("--plaintext", argv)
        self.assertEqual(run.call_args.kwargs["input"], "source-secret\n")

    def test_origin_firewall_implementation_remains_separate(self):
        self.assertTrue(callable(edge.refresh_origin_policy))
        self.assertEqual(edge.CHAIN, "VWOCI-CF-HTTPS")
        self.assertEqual(edge.GUARD_COMMENT, "vaultwarden-oci:cloudflare-guard")
        self.assertFalse(hasattr(edge, "caddy_trusted_proxy_block"))


if __name__ == "__main__":
    unittest.main()
