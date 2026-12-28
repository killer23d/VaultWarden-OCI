from __future__ import annotations

from hybrid_recipients import OFFLINE as FIXTURE_OFFLINE

import base64
import http.client
import http.server
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vaultwarden_oci import edge, runtime, update_candidate, update_versions

OFFLINE = FIXTURE_OFFLINE


def run(argv: list[str]) -> None:
    completed = subprocess.run(argv, check=False, text=True, capture_output=True)
    if completed.returncode:
        raise SystemExit(
            f"command failed ({completed.returncode}): {' '.join(argv)}\n"
            + completed.stdout + completed.stderr
        )


def output(argv: list[str]) -> str:
    completed = subprocess.run(argv, check=False, text=True, capture_output=True)
    if completed.returncode:
        raise SystemExit(
            f"command failed ({completed.returncode}): {' '.join(argv)}\n"
            + completed.stdout + completed.stderr
        )
    return completed.stdout


def qualify_tls_handshake(image: str, root: Path) -> None:
    def free_port() -> int:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    port = free_port()
    caddyfile = root / "tls-Caddyfile"
    caddyfile.write_text(
        f"""{{
 admin off
 persist_config off
}}
https://localhost:{port} {{
 tls internal {{
  protocols tls1.2 tls1.3
 }}
 respond "transport qualified"
}}
""",
        encoding="utf-8",
    )
    client = root / "tls-client.go"
    client.write_text(
        """package main
import (
 "crypto/tls"
 "fmt"
 "io"
 "net"
 "os"
 "time"
)
func main() {
 mode, address := os.Args[1], os.Args[2]
 cfg := &tls.Config{InsecureSkipVerify: true, ServerName: "localhost"}
 switch mode {
 case "hybrid", "classical":
  cfg.MinVersion, cfg.MaxVersion = tls.VersionTLS13, tls.VersionTLS13
 case "tls12":
  cfg.MinVersion, cfg.MaxVersion = tls.VersionTLS12, tls.VersionTLS12
 default:
  panic("unsupported probe mode")
 }
 var raw net.Conn
 var err error
 deadline := time.Now().Add(10*time.Second)
 for {
  raw, err = net.DialTimeout("tcp", address, time.Second)
  if err == nil { break }
  if time.Now().After(deadline) { panic(err) }
  time.Sleep(100*time.Millisecond)
 }
 defer raw.Close()
 conn := tls.Client(raw, cfg)
 if err = conn.Handshake(); err != nil { panic(err) }
 defer conn.Close()
 state := conn.ConnectionState()
 io.WriteString(conn, "GET / HTTP/1.1\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n")
 buffer := make([]byte, 128)
 _, _ = conn.Read(buffer)
 fmt.Printf("MODE=%s VERSION=%s CURVE=%s CIPHER=%s\\n", mode,
  tls.VersionName(state.Version), state.CurveID.String(), tls.CipherSuiteName(state.CipherSuite))
}
""",
        encoding="utf-8",
    )
    caddyfile.chmod(0o444)
    client.chmod(0o444)
    name = f"vwoci-caddy-tls-{os.getpid()}"
    network = f"vwoci-caddy-tls-net-{os.getpid()}"
    try:
        run(["docker", "network", "create", network])
        run([
            "docker", "run", "-d", "--name", name, "--network", network,
            "-v", f"{caddyfile}:/etc/caddy/tls-Caddyfile:ro",
            "--entrypoint", "caddy", image,
            "run", "--config", "/etc/caddy/tls-Caddyfile", "--adapter", "caddyfile",
        ])
        builder = update_versions.resolve_pinned(ROOT).caddy_builder_image.reference
        address = f"{name}:{port}"
        evidence = {}
        for mode, debug in (
            ("hybrid", ""),
            ("classical", "tlsmlkem=0"),
            ("tls12", ""),
        ):
            evidence[mode] = output([
                "docker", "run", "--rm", "--network", network,
                "-e", "GOTOOLCHAIN=local",
                *(("-e", "GODEBUG=" + debug) if debug else ()),
                "-v", f"{client}:/fixture/client.go:ro",
                "--entrypoint", "go", builder,
                "run", "/fixture/client.go", mode, address,
            ]).strip()
            print("CADDY_TLS_NEGOTIATION " + evidence[mode])
        assert "VERSION=TLS 1.3" in evidence["hybrid"]
        assert "CURVE=X25519MLKEM768" in evidence["hybrid"]
        assert "VERSION=TLS 1.3" in evidence["classical"]
        assert "CURVE=X25519MLKEM768" not in evidence["classical"]
        assert "VERSION=TLS 1.2" in evidence["tls12"]
        print("PASS: exact custom Caddy negotiated X25519MLKEM768 and retained classical TLS 1.3/TLS 1.2 compatibility")
    except (AssertionError, SystemExit) as exc:
        logs = subprocess.run(
            ["docker", "logs", "--tail", "200", name],
            check=False, text=True, capture_output=True,
        )
        raise SystemExit(
            f"TLS qualification failed: {exc}\n--- Caddy container logs ---\n{logs.stdout}{logs.stderr}"
        ) from exc
    finally:
        subprocess.run(
            ["docker", "rm", "-f", name],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["docker", "network", "rm", network],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def wait_for_port(host: str, port: int) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise SystemExit(f"Caddy rate-limit smoke listener did not become ready on {host}:{port}")


# Release-specific security floors, not alternate production version pins.
# Verify the ACTUAL custom binary rather than inferring from base-image tags.
def check_build_security(info: str, *, expected_replacements: dict[str, str] | None = None) -> None:
    versions: dict[str, str] = {}
    current = None
    for line in info.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "go":
            versions["Go"] = parts[1].removeprefix("go")
        elif len(parts) >= 3 and parts[0] == "dep":
            current = parts[1]
            versions[current] = parts[2].removeprefix("v")
        elif parts and parts[0] == "=>" and current is not None:
            # An explicit replacement, not the original dependency, is linked.
            versions[current] = (
                parts[2].removeprefix("v")
                if len(parts) >= 3 and parts[1] == current else "unverified replacement"
            )
        else:
            current = None
    floors = {
        "Go": (1, 27, 5), "golang.org/x/net": (0, 64, 0),
        "github.com/klauspost/compress": (1, 20, 2),
        "github.com/go-chi/chi/v5": (5, 5, 0),
        "github.com/smallstep/certificates": (0, 31, 0),
        "github.com/go-jose/go-jose/v4": (4, 1, 9),
        "go.step.sm/crypto": (0, 95, 0),
        "go.opentelemetry.io/otel": (1, 47, 0),
        "go.opentelemetry.io/otel/log": (1, 47, 0),
        "go.opentelemetry.io/otel/metric": (1, 47, 0),
        "go.opentelemetry.io/otel/sdk": (1, 47, 0),
        "go.opentelemetry.io/otel/sdk/log": (1, 47, 0),
        "go.opentelemetry.io/otel/sdk/metric": (1, 47, 0),
        "go.opentelemetry.io/otel/trace": (1, 47, 0),
    }
    # Neither affected line has a verified fixed release. A same-module
    # replacement of Smallstep must eliminate vulnerable imports, not merely
    # add a fixed v4 beside a still-linked v3.
    forbidden = ("github.com/go-jose/go-jose", "github.com/go-jose/go-jose/v3")
    unresolved = [name for name in forbidden if name in versions]
    for name in forbidden:
        print(f"BUILD_SECURITY_FORBIDDEN {name}={'PRESENT' if name in versions else 'ABSENT'}")
    for name, minimum in floors.items():
        value = versions.get(name, "missing")
        print(f"BUILD_SECURITY_COMPONENT {name}={value}")
        if (not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value)
                or tuple(map(int, value.split("."))) < minimum):
            unresolved.append(name)
    for name, expected in (expected_replacements or {}).items():
        if versions.get(name) != expected.removeprefix("v"):
            unresolved.append(f"{name} (expected exact pin {expected})")
    if unresolved:
        raise SystemExit("HOLD: custom Caddy build security floors or exact pins not verified: " + ", ".join(unresolved))
    print("PASS: custom Caddy build meets the reviewed Go and dependency security floors")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="vwoci-caddy-validate-") as directory:
        root = Path(directory)
        paths = runtime.Paths(
            config=root / "config.toml",
            data=root / "data",
            caddy_data=root / "caddy/data",
            caddy_config=root / "caddy/config",
            caddy_log=root / "caddy/log",
            run=root / "run",
            transient=root / "run/transient",
            lock=root / "run/lock",
            secret_root=root / "run/secrets",
        )
        paths.transient.mkdir(parents=True)
        config = runtime.RuntimeConfig(
            domain="vault.example.net",
            acme_email="admin@example.net",
            offline_recovery_recipient=OFFLINE,
            signups_allowed=False,
            smtp_host="smtp.example.net",
            smtp_port=587,
            smtp_security="starttls",
            smtp_from_email="vaultwarden@example.net",
            smtp_from_name="Vaultwarden",
            smtp_timeout_seconds=15,
        )
        runtime.render(config, ROOT / "versions.toml", paths, admin_enabled=True)
        image = "vwoci-caddy-config-validation:local"
        run(["docker", "build", "-f", str(paths.dockerfile), "-t", image, str(root)])
        env_args = [
            "-e", "ACME_EMAIL=admin@example.net",
            "-e", "VAULTWARDEN_DOMAIN=vault.example.net",
            "-e", "CLOUDFLARE_DNS_TOKEN=" + update_candidate.CADDY_VALIDATION_API_TOKEN,
            "-e", "ADMIN_BASIC_AUTH_HASH=" + update_candidate.CADDY_VALIDATION_BASIC_AUTH_HASH,
        ]
        run([
            "docker", "run", "--rm", *env_args,
            "-v", f"{paths.caddyfile}:/etc/caddy/Caddyfile:ro",
            "--entrypoint", "caddy", image,
            "validate", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile",
        ])
        modules = output(
            ["docker", "run", "--rm", "--entrypoint", "caddy", image, "list-modules"]
        )
        for module in (
            "dns.providers.cloudflare",
            "http.ip_sources.cloudflare",
            "http.ip_sources.combine",
            "http.handlers.rate_limit",
        ):
            if module not in modules:
                raise SystemExit(f"required Caddy module missing: {module}")

        # Adapt the full production render first. Then run exactly those HTTP
        # route graphs, changing only transport/logging/provider infrastructure
        # for an isolated loopback test against a deterministic upstream.
        # Never contact a real Cloudflare zone or issue an ACME certificate.
        class Upstream(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"fixture upstream")

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                if len(self.rfile.read(size)) == size:
                    self.do_GET()

            def log_message(self, *_args):
                pass

        def free_port():
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                return sock.getsockname()[1]

        password = "fixture-only-caddy-password"
        generated = output(["docker", "run", "--rm", "--entrypoint", "caddy", image,
                            "hash-password", "--plaintext", password]).strip()
        env_args[-1] = "ADMIN_BASIC_AUTH_HASH=" + generated
        upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 8080), Upstream)
        thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        thread.start()

        def adapt():
            return json.loads(output([
                "docker", "run", "--rm", *env_args,
                "-v", f"{paths.caddyfile}:/etc/caddy/Caddyfile:ro",
                "--entrypoint", "caddy", image, "adapt", "--config", "/etc/caddy/Caddyfile",
                "--adapter", "caddyfile",
            ]))

        def serve(document, disabled, *, historical=False):
            servers = document["apps"]["http"]["servers"]
            assert edge._effective_admin_policy(servers, disabled=disabled) is not historical, (
                "effective full production adaptation did not establish expected admin policy")
            # Preserve all routes, matchers, groups, handlers and upstreams.
            port, admin_port = free_port(), free_port()
            document["admin"] = {"listen": f"127.0.0.1:{admin_port}", "config": {"persist": False}}
            document.pop("logging", None)
            document["apps"].pop("tls", None)
            for server in servers.values():
                server["listen"] = [f"127.0.0.1:{port}"]
                server["automatic_https"] = {"disable": True}
                for key in ("tls_connection_policies", "trusted_proxies", "logs"):
                    server.pop(key, None)
            fixture = root / "loopback.json"
            fixture.write_text(json.dumps(document), encoding="utf-8")
            name = f"vwoci-caddy-admin-{os.getpid()}"
            def request(path, *, authenticated=False, body=None):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                headers = {"Host": "vault.example.net"}
                if authenticated:
                    headers["Authorization"] = "Basic " + base64.b64encode(
                        ("admin:" + password).encode()).decode()
                try:
                    connection.request("GET" if body is None else "POST", path, body=body, headers=headers)
                    response = connection.getresponse()
                    response.read()
                    return response.status
                finally:
                    connection.close()
            try:
                run(["docker", "run", "-d", "--name", name, "--network", "host",
                     "--add-host", "vaultwarden:127.0.0.1", *env_args,
                     "-v", f"{fixture}:/etc/caddy/fixture.json:ro", "--entrypoint", "caddy", image,
                     "run", "--config", "/etc/caddy/fixture.json"])
                wait_for_port("127.0.0.1", port)
                live = json.loads(output(["docker", "exec", name, "curl", "--fail", "--silent",
                                          f"http://127.0.0.1:{admin_port}/config/apps/http/servers/"]))
                assert edge._effective_admin_policy(live, disabled=disabled) is not historical
                assert request("/") == 200 and request("/api/config") == 200
                if historical:
                    assert request("/admin") == 200 and request("/admin/") == 200
                    print("PASS: historical standalone respond demonstrably bypassed; live graph rejects it")
                    return
                for path in ("/admin", "/admin/", "/admin/login", "/admin/users", "/administrator",
                             "/ADMIN", "/%61dmin/", "/admin?probe=1"):
                    actual = request(path)
                    assert actual == (404 if disabled else 401), (path, actual)
                assert request("/api/admin") == 200 and request("/not-admin") == 200
                if not disabled:
                    assert request("/admin/", authenticated=True) == 200
                    assert request("/admin/users", authenticated=True, body=b"x" * 32) == 200
                # All three configured authentication paths share a budget;
                # ordinary requests must not consume it.
                endpoints = ("/identity/connect/token", "/api/accounts/prelogin", "/api/accounts/register")
                actual = [request(endpoints[i % 3]) for i in range(11)]
                assert actual == [200] * 10 + [429], actual
                assert request("/") == 200
                print(f"PASS: {'disabled' if disabled else 'enabled'} admin HTTP enforcement, matcher coverage, normal proxy and shared auth rate limit")
            finally:
                subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)

        try:
            for disabled in (True, False):
                runtime.render(config, ROOT / "versions.toml", paths, admin_enabled=not disabled)
                run(["docker", "run", "--rm", *env_args,
                     "-v", f"{paths.caddyfile}:/etc/caddy/Caddyfile:ro",
                     "--entrypoint", "caddy", image, "validate", "--config",
                     "/etc/caddy/Caddyfile", "--adapter", "caddyfile"])
                serve(adapt(), disabled)
            runtime.render(config, ROOT / "versions.toml", paths, admin_enabled=False)
            original = paths.caddyfile.read_text()
            fixed = " handle @admin {\n  respond 404\n }"
            assert fixed in original
            paths.caddyfile.chmod(0o600)
            paths.caddyfile.write_text(original.replace(fixed, " respond @admin 404"))
            serve(adapt(), True, historical=True)
        finally:
            upstream.shutdown()
            upstream.server_close()
            thread.join(timeout=5)

        qualify_tls_handshake(image, root)
        print("PASS: exact custom Caddy build, full adapted routes and real HTTP behaviour")
        check_build_security(output(
            ["docker", "run", "--rm", "--entrypoint", "caddy", image, "build-info"]
        ), expected_replacements=dict(update_versions.resolve_pinned(ROOT).caddy_module_replacements))


if __name__ == "__main__":
    main()
