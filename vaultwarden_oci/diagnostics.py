"""Unified read-only operator diagnostics over existing appliance evidence."""
from __future__ import annotations

import json
import io
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

from . import cli, dns_publication, durability, operations, recovery, runtime, troubleshooting

SUBSYSTEMS = (
    "website",
    "application",
    "storage",
    "backup",
    "email",
    "automation",
    "update",
)
STATUSES = ("PASS", "WARN", "FAIL", "SKIP", "UNKNOWN")
COMPLETE_EXTERNAL = ("website", "backup")
_PROBE_TIMEOUT_SECONDS = 10


class DiagnosticsError(RuntimeError):
    """Raised when a diagnostic report cannot be published safely."""


@dataclass(frozen=True)
class DiagnosticResult:
    result_id: str
    subsystem: str
    status: str
    title: str
    observed: str
    impact: str
    next_step: str
    guide: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return asdict(self)


def _object(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _mapping(value: object) -> dict[str, dict[str, object]]:
    if not isinstance(value, list):
        return {}
    return {
        str(row["id"]): row
        for row in value
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    }


def _status(value: object) -> str:
    return value if isinstance(value, str) and value in STATUSES else "UNKNOWN"


def _doctor(payload: dict[str, object]) -> dict[str, dict[str, object]]:
    return _mapping(_object(payload.get("doctor")).get("checks"))


def _issue_subsystem(result_id: str) -> str:
    if result_id.startswith(("doctor.edge.", "doctor.crowdsec.", "dns.")):
        return "website"
    if result_id.startswith(("runtime.", "doctor.runtime.", "doctor.secrets.", "setup.", "storage.")):
        if result_id.startswith("storage."):
            return "storage"
        return "application"
    if result_id.startswith("backup.") or "recovery." in result_id:
        return "backup"
    if result_id.startswith(("notification.", "doctor.notification.")):
        return "email"
    if result_id.startswith(("automation.", "crowdsec.boot")):
        return "automation"
    if result_id.startswith(("update.", "host.reboot")):
        return "update"
    if result_id.startswith("doctor.host."):
        return "storage"
    return "application"


def _issue_result(
    issue: troubleshooting.Issue,
    payload: dict[str, object],
) -> DiagnosticResult:
    status = "FAIL" if issue.severity == "CRITICAL" else "WARN"
    observed = issue.evidence[0]
    impact = issue.impact
    if issue.id in {"backup.policy", "evidence.unavailable"}:
        status = "UNKNOWN"
    if issue.id == "update.review":
        update = _object(payload.get("update"))
        if update.get("check_state") not in {"current", "stale", "failed"}:
            status = "UNKNOWN"
    if issue.id == "update.guard":
        guard = _object(_object(payload.get("operational")).get("update_guard"))
        if guard.get("state") == "unknown":
            status = "UNKNOWN"
            observed = "The presence or absence of an update recovery guard could not be established."
            impact = "Ordinary operation must remain unverified until the guard state can be read safely."
    return DiagnosticResult(
        result_id=issue.id,
        subsystem=_issue_subsystem(issue.id),
        status=status,
        title=issue.title,
        observed=observed,
        impact=impact,
        next_step=issue.next_action,
        guide=troubleshooting.allowed_guide(issue, payload),
    )


def _guard_result_guide(
    result: DiagnosticResult,
    payload: dict[str, object],
) -> DiagnosticResult:
    if result.guide is None:
        return result
    operational = _object(payload.get("operational"))
    guard = _object(operational.get("update_guard"))
    if result.result_id == "update.guard" and guard.get("state") == "unknown":
        return DiagnosticResult(
            result.result_id,
            result.subsystem,
            result.status,
            result.title,
            result.observed,
            result.impact,
            result.next_step,
            None,
        )
    issue = troubleshooting.Issue(
        result.result_id,
        "WARNING" if result.status != "FAIL" else "CRITICAL",
        result.title,
        (),
        result.impact,
        result.next_step,
        "",
        result.guide,
    )
    allowed = troubleshooting.allowed_guide(issue, payload)
    return DiagnosticResult(
        result.result_id,
        result.subsystem,
        result.status,
        result.title,
        result.observed,
        result.impact,
        result.next_step,
        allowed,
    )


def _simple(
    result_id: str,
    subsystem: str,
    status: str,
    title: str,
    observed: str,
    impact: str,
    next_step: str,
    guide: str | None = None,
) -> DiagnosticResult:
    return DiagnosticResult(result_id, subsystem, status, title, observed, impact, next_step, guide)


def _runtime_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    runtime_data = _object(payload.get("runtime"))
    state = runtime_data.get("overall")
    if state == "running":
        status, observed = "PASS", "Vaultwarden and Caddy runtime state is running."
    elif state == "stopped":
        status, observed = "WARN", "Application containers are stopped; administrator intent is not established."
    elif state in {"degraded", "unavailable"}:
        status, observed = "FAIL", "The application runtime is degraded or unavailable."
    else:
        status, observed = "UNKNOWN", "The application runtime state is unavailable or could not be interpreted."
    results = [
        _simple(
            "runtime.overall",
            "application",
            status,
            "Application runtime",
            observed,
            "Users cannot be assumed to have application access until runtime health is established.",
            "Inspect sudo vwctl doctor and the application journals before changing runtime state.",
        )
    ]
    doctor = _doctor(payload)
    for check_id, title in (
        ("runtime.docker", "Docker Engine capability"),
        ("runtime.compose", "Docker Compose capability"),
        ("runtime.paths", "Runtime paths and permissions"),
        ("secrets.custody", "Qualified Age/SOPS and hybrid custody"),
        ("secrets.decrypt", "Operational secret decryption"),
    ):
        check_status = _status(_object(doctor.get(check_id)).get("status"))
        observed_by_check = {
            "secrets.custody": {
                "PASS": "Reviewed Age/SOPS executable paths, the operational key, and exactly two native hybrid recipients are verified.",
                "WARN": "Age/SOPS or hybrid-custody evidence needs administrator review.",
                "FAIL": "Reviewed Age/SOPS tooling or the exact hybrid custody boundary failed validation.",
                "SKIP": "Valid runtime configuration is required before custody can be checked.",
                "UNKNOWN": "Required Age/SOPS or hybrid-custody evidence is unavailable or malformed.",
            },
            "secrets.decrypt": {
                "PASS": "The installed operational identity can decrypt the current SOPS document.",
                "WARN": "Operational SOPS decryption needs administrator review.",
                "FAIL": "Operational SOPS decryption failed.",
                "SKIP": "Hybrid custody must validate before operational decryption.",
                "UNKNOWN": "Operational SOPS decryption evidence is unavailable or malformed.",
            },
        }
        results.append(
            _simple(
                check_id,
                "application",
                check_status,
                title,
                observed_by_check.get(check_id, {
                    "PASS": "The required local capability or runtime boundary is available.",
                    "WARN": "The local capability or runtime boundary needs attention.",
                    "FAIL": "A required local capability or runtime boundary failed.",
                    "SKIP": "This observation is not applicable at the current setup stage.",
                    "UNKNOWN": "Required evidence was unavailable or malformed.",
                })[check_status],
                "Runtime operation depends on this local capability.",
                "Review sudo vwctl doctor and the relevant service journal.",
            )
        )
    return results


def _platform_and_storage_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    storage = _object(payload.get("storage"))
    state = storage.get("state")
    transport = storage.get("transport")
    valid_transport = isinstance(transport, str) and transport in {"local", "iscsi"}
    transport_detail = {
        "local": " Linux reports a non-iSCSI block device.",
        "iscsi": " The device is backed by a logged-in Linux iSCSI session; this is current evidence, not a reboot test.",
    }.get(transport, "") if isinstance(transport, str) else ""
    if state == "ok" and valid_transport:
        status, observed = "PASS", "The dedicated state filesystem is mounted and verified." + transport_detail
    elif state == "warning" and valid_transport:
        percent = storage.get("used_percent")
        detail = f" It is {percent}% full." if type(percent) in {int, float} else ""
        status, observed = "WARN", "The dedicated state filesystem is verified but has a capacity warning." + detail + transport_detail
    elif state == "failure":
        status, observed = "FAIL", "The expected dedicated state filesystem is not verified."
    else:
        status, observed = "UNKNOWN", "Dedicated storage evidence is unavailable or malformed."
    results = [
        _simple(
            "storage.dedicated",
            "storage",
            status,
            "Required data mount",
            observed,
            "Application state and recovery receipts are unsafe to consume without verified storage.",
            "Check the expected volume, Ubuntu session (if iSCSI), and UUID mount. Follow the storage guidance; do not initialize replacement state or bypass mount guards.",
        )
    ]
    if (state == "ok" or state == "warning") and valid_transport:
        attachment_status = "PASS"
        attachment_observed = (
            "The verified data mount is a directly attached Linux block device."
            if transport == "local"
            else "The verified data mount has one logged-in Linux iSCSI session."
        )
    elif state == "failure":
        attachment_status = "FAIL"
        attachment_observed = "The expected storage attachment and its mount lineage are not verified."
    else:
        attachment_status = "UNKNOWN"
        attachment_observed = "The current storage attachment type is unavailable or unsupported."
    results.append(
        _simple(
            "storage.attachment",
            "storage",
            attachment_status,
            "Storage attachment readiness",
            attachment_observed,
            "A supported current attachment is required before persistent application state is trusted.",
            "Review the authorized OCI paravirtualized or Ubuntu iSCSI attachment; diagnostics do not reconnect it.",
        )
    )
    doctor = _doctor(payload)
    for check_id, title in (
        ("host.os", "Supported operating system"),
        ("host.architecture", "Supported architecture"),
    ):
        check_status = _status(_object(doctor.get(check_id)).get("status"))
        results.append(
            _simple(
                check_id,
                "storage",
                check_status,
                title,
                "The installed support policy recognizes the observed platform."
                if check_status == "PASS" else "Platform qualification is not established."
                if check_status == "UNKNOWN" else "The current platform does not satisfy the project's mandatory support policy.",
                "An unqualified platform is not established as supported even when individual checks work.",
                "Confirm the supported Ubuntu release and amd64/arm64 architecture documented by the project.",
            )
        )
    return results


def _website_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    doctor = _doctor(payload)
    runtime_data = _object(payload.get("runtime"))
    services = runtime_data.get("services")
    caddy = next(
        (row for row in services if isinstance(row, dict) and row.get("service") == "caddy"),
        None,
    ) if isinstance(services, list) else None
    caddy_state = _object(caddy)
    if caddy_state.get("state") == "running" and caddy_state.get("health") in {"healthy", "-"}:
        caddy_status, observed = "PASS", "Caddy is running with its available health state established."
    elif caddy_state:
        caddy_status, observed = "FAIL", "Caddy is stopped, unhealthy or unavailable."
    else:
        caddy_status, observed = "UNKNOWN", "Caddy container evidence is unavailable or malformed."
    results = [
        _simple(
            "website.caddy",
            "website",
            caddy_status,
            "Reverse proxy runtime",
            observed,
            "The website cannot be assumed reachable while Caddy health is not established.",
            "Review Caddy health and logs with the existing diagnostic and security guides.",
        )
    ]
    for check_id, title in (
        ("edge.caddy.health", "Caddy and local HTTPS policy"),
        ("edge.cloudflare.iptables", "Cloudflare origin firewall"),
        ("edge.admin.protection", "Administration endpoint protection"),
        ("crowdsec.engine", "CrowdSec engine"),
        ("crowdsec.cloudflare", "CrowdSec Cloudflare remediation"),
    ):
        status = _status(_object(doctor.get(check_id)).get("status"))
        results.append(
            _simple(
                check_id,
                "website",
                status,
                title,
                "The existing protection check reports a usable state."
                if status == "PASS" else "This protection is intentionally not applicable at the current stage."
                if status == "SKIP" else "The existing protection check did not establish success.",
                "Website access and origin protection depend on these existing project controls.",
                "Review sudo vwctl doctor and the security guide; do not bypass origin protection.",
                "security",
            )
        )
    return results


def _backup_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    operational = _object(payload.get("operational"))
    backup = _object(operational.get("backup"))
    policy = backup.get("policy")
    results: list[DiagnosticResult] = []
    local = _object(backup.get("local"))
    local_state = local.get("state")
    local_status = (
        "PASS" if local_state == "current" else "FAIL" if local_state == "failed"
        else "WARN" if local_state in {"stale", "never_verified"} else "UNKNOWN"
    )
    results.append(
        _simple(
            "backup.local",
            "backup",
            local_status,
            "Local recovery protection",
            "A current verified local recovery receipt is available."
            if local_status == "PASS" else "Current local recovery evidence is not established.",
            "A sufficiently recent verified recovery point is required for supported recovery confidence.",
            "Review sudo vwctl guide backup and the backup journal; do not perform a restore from diagnostics.",
            "backup",
        )
    )
    if policy == "local_only":
        results.append(_simple(
            "backup.offsite", "backup", "SKIP", "Offsite recovery",
            "Saved policy intentionally uses verified local backups only.",
            "Offsite recovery is not promised by local-only policy.",
            "No action is required unless offsite custody is desired; use the existing offsite guide then.",
            "offsite",
        ))
    else:
        offsite = _object(backup.get("offsite"))
        state = offsite.get("state")
        status = (
            "PASS" if state == "current" else "FAIL" if state == "failed"
            else "WARN" if state in {"stale", "never_verified"} else "UNKNOWN"
        )
        results.append(_simple(
            "backup.offsite", "backup", status, "Offsite recovery",
            "Matching offsite receipt and local destination policy are established."
            if status == "PASS" else "Current matching offsite recovery evidence is not established.",
            "Receipt history does not prove present remote presence or offline decryption.",
            "Review sudo vwctl guide offsite and supported read-only recovery verification.",
            "offsite",
        ))
    guard = _object(operational.get("update_guard"))
    guard_state = guard.get("state")
    guard_status = (
        "PASS" if guard_state == "absent"
        else "UNKNOWN" if guard_state in {None, "", "unknown"}
        else "FAIL"
    )
    results.append(_simple(
        "backup.recovery_guard",
        "backup",
        guard_status,
        "Recovery transaction guard",
        "No interrupted ordinary restore or update-recovery guard is recorded."
        if guard_status == "PASS"
        else "The presence or absence of a recovery guard could not be established."
        if guard_status == "UNKNOWN"
        else "An interrupted recovery state or guard is active.",
        "Recovery guards inhibit unsafe ordinary operation.",
        "Follow the exact existing recovery or update-recovery workflow; never delete a guard manually.",
        "update-recovery",
    ))
    return results


def _email_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    mail = _object(_object(payload.get("operational")).get("notification"))
    route = mail.get("operational_route")
    if route == "not_configured":
        status = "SKIP"
        observed = "Optional operational notifications are intentionally not configured."
    elif route == "configured":
        history = _object(mail.get("delivery_history"))
        matched = mail.get("history_provider_match") == "matches_configured_provider"
        status = "PASS" if history.get("state") == "success" and matched else "WARN"
        observed = (
            "The operational route is configured; matching delivery success is established."
            if status == "PASS"
            else "The operational route is configured, but matching current delivery confidence is not established."
        )
    elif route == "attention":
        status, observed = "WARN", "The operational notification route needs configuration or evidence review."
    else:
        status, observed = "UNKNOWN", "Operational notification evidence is unavailable or malformed."
    return [
        _simple(
            "email.operational",
            "email",
            status,
            "Operational notifications",
            observed,
            "Optional alert failures can delay operator awareness; application SMTP is a separate required path.",
            "Review sudo vwctl guide notifications. Diagnostics never sends a test message.",
            "notifications",
        ),
        _simple(
            "email.application_smtp",
            "email",
            "PASS" if mail.get("application_smtp") == "configured" else "UNKNOWN",
            "Application SMTP configuration",
            "Application SMTP prerequisites are configured."
            if mail.get("application_smtp") == "configured"
            else "Application SMTP configuration is not established by this observation.",
            "Vaultwarden account email depends on the direct authenticated SMTP path.",
            "Review configuration and the notification guide without exposing credentials.",
            "notifications",
        ),
    ]


def _automation_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    auto = _object(_object(payload.get("operational")).get("automation"))
    execution = auto.get("execution")
    activation = auto.get("activation")
    persistence = auto.get("boot_persistence")
    if execution == "failed":
        status, observed = "FAIL", "Required scheduled work has a recorded failure."
    elif persistence in {"disabled", "runtime_only"}:
        status, observed = "WARN", "Automation is not persistently enabled; intentional suspension is not a failure."
    elif execution == "success_recorded" and activation == "PASS" and persistence == "persistent":
        status, observed = "PASS", "Required automation is active, persistent and has current successful execution evidence."
    else:
        status, observed = "UNKNOWN", "Required scheduling, persistence or successful execution is not established."
    return [
        _simple(
            "automation.overall",
            "automation",
            status,
            "Scheduled operations",
            observed,
            "Health, DNS, backup, maintenance and update checks rely on scheduled automation.",
            "Review sudo vwctl automation status and the existing automation guide; diagnostics do not change timers.",
            "automation",
        )
    ]


def _update_results(payload: dict[str, object]) -> list[DiagnosticResult]:
    update = _object(payload.get("update"))
    guard = _object(_object(payload.get("operational")).get("update_guard"))
    guard_state = guard.get("state")
    guard_status = (
        "PASS" if guard_state == "absent"
        else "UNKNOWN" if guard_state in {None, "", "unknown"}
        else "FAIL"
    )
    installed = update.get("installed")
    identity_status = "PASS" if isinstance(installed, str) and installed not in {"", "unknown"} else "UNKNOWN"
    if update.get("check_state") == "current" and update.get("available") is False:
        check_status = "PASS"
        observed = "The last supported update check is current and recorded no available candidate."
    elif update.get("available") is True:
        check_status = "WARN"
        observed = "A supported application update is recorded as available."
    elif update.get("check_state") == "unknown":
        check_status = "UNKNOWN"
        observed = "The persisted update check is missing, invalid or unavailable."
    elif update.get("check_state") in {"failed", "stale"}:
        check_status = "WARN"
        observed = "The update check is stale, failed or unavailable."
    else:
        check_status = "UNKNOWN"
        observed = "Update evidence is unavailable or malformed."
    return [
        _simple(
            "update.release",
            "update",
            identity_status,
            "Installed release identity",
            "Installed release metadata is readable."
            if identity_status == "PASS" else "Installed release identity is unavailable.",
            "Release consistency cannot be established without immutable installed metadata.",
            "Inspect sudo vwctl versions and preserve the installed immutable release.",
        ),
        _simple(
            "update.check",
            "update",
            check_status,
            "Supported update status",
            observed,
            "Diagnostics reports persisted update evidence only; it never initiates an update.",
            "Review sudo vwctl guide update when an explicit supported update decision is needed.",
            "update",
        ),
        _simple(
            "update.guard",
            "update",
            guard_status,
            "Update and recovery guard",
            "No active update recovery guard is recorded."
            if guard_status == "PASS"
            else "The presence or absence of an update recovery guard could not be established."
            if guard_status == "UNKNOWN"
            else "Update or restore recovery remains inhibited.",
            "Ordinary start, apply and retention may be unsafe while a guard is active.",
            "Use the exact update-recovery workflow; do not remove the guard to bypass recovery.",
            "update-recovery",
        ),
    ]


def _image_identity_results() -> list[DiagnosticResult]:
    try:
        from . import update_versions

        frozen = update_versions.resolve_pinned_file(cli.DEFAULT_VERSIONS_PATH)
    except (update_versions.UpdateError, cli.VersionsError, OSError, ValueError):
        return [
            _simple(
                "application.image_manifest",
                "application",
                "UNKNOWN",
                "Expected container identity",
                "Installed immutable image metadata could not be resolved.",
                "Expected running container identity has not been established.",
                "Inspect the installed versions manifest; do not weaken its exact-pin validation.",
            )
        ]
    expected = {
        "vaultwarden": frozen.vaultwarden_image.reference,
        "caddy": frozen.caddy_image,
    }
    results = []
    for service, identity in expected.items():
        container = runtime.NAMES[service]
        try:
            completed = subprocess.run(
                ["docker", "container", "inspect", "--format", "{{.Config.Image}}", container],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
                timeout=_PROBE_TIMEOUT_SECONDS,
            )
        except (OSError, UnicodeError, subprocess.TimeoutExpired):
            status, observed = "UNKNOWN", "Running container identity could not be inspected."
        else:
            actual = completed.stdout.strip()
            if completed.returncode != 0:
                status, observed = "UNKNOWN", "The expected container is absent or could not be inspected."
            elif actual == identity:
                status, observed = "PASS", "The running container configuration matches installed release image identity."
            else:
                status, observed = "FAIL", "The running container configuration does not match the immutable release identity."
        results.append(_simple(
            f"application.image.{service}",
            "application",
            status,
            f"{service.capitalize()} release image identity",
            observed,
            "An unexpected image identity means the running stack may not match the installed release.",
            "Inspect sudo vwctl versions and guided update state before changing any container image.",
        ))
    return results


def _quick_results(
    payload: dict[str, object],
    subsystem: str | None,
) -> list[DiagnosticResult]:
    collectors = {
        "website": (lambda: _website_results(payload),),
        "application": (lambda: _runtime_results(payload), _image_identity_results),
        "storage": (lambda: _platform_and_storage_results(payload),),
        "backup": (lambda: _backup_results(payload),),
        "email": (lambda: _email_results(payload),),
        "automation": (lambda: _automation_results(payload),),
        "update": (lambda: _update_results(payload),),
    }
    selected = collectors.values() if subsystem is None else (collectors[subsystem],)
    return [
        result
        for group in selected
        for collector in group
        for result in collector()
    ]


def _bounded_runner(timeout: float = _PROBE_TIMEOUT_SECONDS) -> tuple[Callable[[Sequence[str]], cli.CommandResult], dict[str, bool]]:
    state = {"timed_out": False}

    def run(argv: Sequence[str]) -> cli.CommandResult:
        args = tuple(argv)
        try:
            completed = subprocess.run(
                list(args), stdin=subprocess.DEVNULL, capture_output=True,
                text=True, check=False, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            state["timed_out"] = True
            return cli.CommandResult(args, "timeout", None, "", "")
        except (OSError, UnicodeError) as exc:
            return cli.CommandResult(args, "unavailable", None, "", str(exc))
        return cli.CommandResult(
            args, "success" if completed.returncode == 0 else "nonzero",
            completed.returncode, completed.stdout, completed.stderr,
        )

    return run, state


def _dns_probe() -> DiagnosticResult:
    try:
        state = dns_publication.status()
    except dns_publication.DNSTransientError:
        return _simple(
            "website.dns", "website", "UNKNOWN", "Cloudflare DNS state",
            "The supported DNS observation timed out or encountered a transient provider error.",
            "Current public DNS state is not established from this appliance.",
            "Retry Complete diagnostics later; use the security guide if the problem persists.", "security",
        )
    except (dns_publication.DNSError, runtime.RuntimeConfigError, OSError, ValueError):
        return _simple(
            "website.dns", "website", "FAIL", "Cloudflare DNS state",
            "The configured Cloudflare DNS state could not be validated.",
            "The public A record and proxied publication state are not established.",
            "Review sudo vwctl dns status and the security guide; diagnostics does not synchronize DNS.", "security",
        )
    return _simple(
        "website.dns", "website", "PASS" if state.in_sync else "WARN", "Cloudflare DNS state",
        "The existing proxied A record matches this appliance's observed public IPv4."
        if state.in_sync else "The configured DNS record or proxy state differs from the appliance's observation.",
        "This is an appliance-origin observation, not independent public-ingress verification.",
        "Review the existing security guide before any separate DNS synchronization operation.", "security",
    )


def _https_probe() -> DiagnosticResult:
    try:
        config = runtime.load_config()
    except (runtime.RuntimeConfigError, OSError):
        return _simple(
            "website.https", "website", "UNKNOWN", "Public HTTPS from appliance",
            "The configured site could not be established safely.",
            "Public HTTPS from this appliance has not been verified.",
            "Resolve local configuration readiness before testing public HTTPS.",
        )
    host = config.domain
    result, state = _bounded_runner()
    completed = result([
        "curl", "-q", "--noproxy", "*", "--proto", "=https",
        "--connect-timeout", "3", "--max-time", "9",
        "--silent", "--show-error", "--output", "/dev/null",
        "--write-out", "%{http_code}", f"https://{host}/",
    ])
    if state["timed_out"] or completed.returncode == 28:
        status = "UNKNOWN"
        observed = "The configured HTTPS request timed out."
    elif completed.kind == "unavailable" or completed.returncode is None:
        status = "UNKNOWN"
        observed = "The HTTPS client was unavailable or the configured observation could not run."
    elif completed.kind == "success":
        try:
            code = int(completed.stdout.strip())
        except ValueError:
            status, observed = "UNKNOWN", "The HTTPS response could not be interpreted."
        else:
            if 200 <= code < 400:
                status, observed = "PASS", "The configured website returned an acceptable HTTPS response to this appliance."
            else:
                status, observed = "FAIL", f"The configured website returned unexpected HTTPS status {code}."
    else:
        status = "FAIL"
        observed = "The configured website could not complete HTTPS and TLS verification from this appliance."
    return _simple(
        "website.https", "website", status, "Public HTTPS from appliance",
        observed,
        "This probe establishes only this appliance's view; public ingress remains independently unverified.",
        "Review Caddy, DNS and Cloudflare evidence before changing configuration or edge policy.", "security",
    )


def _offsite_probe() -> DiagnosticResult:
    try:
        config = runtime.load_config()
    except (runtime.RuntimeConfigError, OSError):
        return _simple(
            "backup.offsite_connectivity", "backup", "UNKNOWN", "Offsite destination connectivity",
            "The saved offsite policy could not be read safely.",
            "Current provider reachability is not established.",
            "Review configuration readiness; no provider request was made by this result.",
        )
    remote = config.offsite_remote
    if remote is None:
        return _simple(
            "backup.offsite_connectivity", "backup", "SKIP", "Offsite destination connectivity",
            "Saved policy is local-only; no provider was contacted.",
            "Offsite recovery is not promised by local-only policy.",
            "No action is required unless offsite protection is desired.", "offsite",
        )
    runner, state = _bounded_runner()
    try:
        ok, _ = recovery.rclone_destination_diagnostics(remote, runner=runner)
    except (recovery.RecoveryError, OSError, ValueError):
        ok = False
    status = "PASS" if ok else "UNKNOWN" if state["timed_out"] else "FAIL"
    return _simple(
        "backup.offsite_connectivity", "backup", status, "Offsite destination connectivity",
        "The saved rclone destination is reachable from this appliance."
        if ok else "The offsite provider observation timed out."
        if state["timed_out"] else "The saved offsite destination is not accessible from this appliance.",
        "Provider reachability does not prove a matching current object or offline decryption.",
        "Review the existing offsite guide and sanitized recovery evidence; diagnostics does not upload or download.",
        "offsite",
    )


def collect(
    mode: str = "quick",
    subsystem: str | None = None,
    *,
    status_observer: Callable[[], dict[str, object]] = operations.status_payload,
) -> dict[str, object]:
    if mode not in {"quick", "complete"}:
        raise DiagnosticsError("diagnostic mode must be quick or complete")
    if subsystem is not None and subsystem not in SUBSYSTEMS:
        raise DiagnosticsError("unknown diagnostic subsystem")
    collected_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        payload = status_observer()
        if not isinstance(payload, dict):
            raise TypeError("status did not return an object")
    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
        payload = {
            "presentation_error": "local status observation failed",
            "doctor": {"overall": "UNKNOWN", "checks": []},
        }
        evidence_error = type(exc).__name__
    else:
        evidence_error = None

    results = list(_quick_results(payload, subsystem))
    results.extend(
        _issue_result(issue, payload)
        for issue in troubleshooting.classify(payload)
        if subsystem is None or _issue_subsystem(issue.id) == subsystem
    )
    if evidence_error:
        results.append(_simple(
            "diagnostics.local_evidence",
            subsystem or "application",
            "UNKNOWN",
            "Local diagnostic evidence",
            f"The local structured observation failed safely ({evidence_error}).",
            "Overall appliance state has not been established.",
            "Export a sanitized support bundle and inspect the exact failed command before retrying.",
        ))

    if mode == "complete" and (subsystem is None or subsystem in COMPLETE_EXTERNAL):
        probes = (
            (_dns_probe, "website"),
            (_https_probe, "website"),
            (_offsite_probe, "backup"),
        )
        for probe, probe_subsystem in probes:
            if subsystem is not None and probe_subsystem != subsystem:
                continue
            try:
                observed = probe()
                if not isinstance(observed, DiagnosticResult) or observed.status not in STATUSES:
                    raise TypeError("external observation returned an unsupported result")
                results.append(observed)
            except Exception as exc:  # Individual external observations must not abort the session.
                results.append(_simple(
                    f"{probe_subsystem}.external_unavailable",
                    probe_subsystem,
                    "UNKNOWN",
                    "External observation",
                    f"The bounded observation failed safely ({type(exc).__name__}).",
                    "External evidence remains unavailable; local independent observations continue.",
                    "Review supported provider evidence or export a sanitized support bundle.",
                ))

    if subsystem is not None:
        results = [result for result in results if result.subsystem == subsystem]
    precedence = {"PASS": 0, "SKIP": 1, "WARN": 2, "UNKNOWN": 3, "FAIL": 4}
    deduplicated: dict[str, DiagnosticResult] = {}
    for result in results:
        previous = deduplicated.get(result.result_id)
        if previous is None or precedence[result.status] >= precedence[previous.status]:
            deduplicated[result.result_id] = result
    results = [
        _guard_result_guide(result, payload)
        for result in deduplicated.values()
    ]
    results.sort(key=lambda row: (
        {"FAIL": 0, "WARN": 1, "UNKNOWN": 2, "SKIP": 3, "PASS": 4}[row.status],
        row.subsystem, row.result_id,
    ))
    counts = {status: sum(row.status == status for row in results) for status in STATUSES}
    statuses = {status for status, amount in counts.items() if amount}
    overall = (
        "FAIL" if "FAIL" in statuses
        else "UNKNOWN" if "UNKNOWN" in statuses
        else "WARN" if "WARN" in statuses
        else "PASS"
    )
    try:
        release = cli.load_versions().version
    except cli.VersionsError:
        release = "unknown"
    return {
        "schema_version": 1,
        "mode": mode,
        "subsystem": subsystem or "all",
        "timestamp": collected_at,
        "installed_release": release,
        "overall": overall,
        "counts": counts,
        "limitations": [
            "Read-only operator diagnostics; no corrective workflow or appliance state change was performed.",
            "Quick diagnostics uses local evidence only.",
            "Subsystem selection limits additional collectors and external probes; the authoritative shared local status snapshot remains necessary for storage, release, recovery, update-guard and policy safety.",
            "Recovery crypto and custody checks use the installed operational identity and public recipient metadata; they do not require or establish possession of the offline private key.",
            "A backup receipt is historical evidence, not proof that a current archive can be decrypted or restored; use a separately supplied matching offline identity for verified recovery testing.",
            "External observations describe this appliance's perspective and are not independent public-ingress or off-host-custody proof.",
            "Simulated future-version compatibility is not real-world qualification of untested upstream software.",
        ],
        "results": [row.as_dict() for row in results],
    }


def _report_timestamp(payload: dict[str, object]) -> str:
    value = payload.get("timestamp")
    if not isinstance(value, str) or not value:
        return "unavailable"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "unavailable"
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return "unavailable"
    return value


def print_report(payload: dict[str, object]) -> None:
    print("VaultWarden-OCI Diagnostics")
    print("Observe · Understand · Resolve")
    print()
    print(f"Mode: {payload.get('mode')}  Scope: {payload.get('subsystem')}")
    print(f"Collected at: {_report_timestamp(payload)}")
    print(f"Installed release: {payload.get('installed_release', 'unknown')}")
    print(f"Overall: {payload.get('overall', 'UNKNOWN')}")
    counts = _object(payload.get("counts"))
    print("Results: " + ", ".join(f"{status}={counts.get(status, 0)}" for status in STATUSES))
    print()
    rows = payload.get("results")
    grouped = isinstance(rows, list)
    for subsystem in SUBSYSTEMS:
        selected = [
            row for row in rows
            if isinstance(row, dict) and row.get("subsystem") == subsystem
        ] if grouped else []
        if not selected:
            continue
        print(subsystem.replace("_", " ").title())
        for row in selected:
            print(f"  [{row.get('status', 'UNKNOWN')}] {row.get('title', 'Observation')}")
            print(f"    Observed: {row.get('observed', 'Evidence unavailable.')}")
            if row.get("status") != "PASS":
                print(f"    Impact: {row.get('impact', 'Impact unavailable.')}")
                print(f"    Next step: {row.get('next_step', 'Review supported diagnostics.')}")
            if row.get("guide"):
                print(f"    Guide: sudo vwctl guide {row['guide']}")
    print()
    print("Evidence limitations:")
    for limitation in payload.get("limitations", []):
        print("  - " + str(limitation))


def export_report(payload: dict[str, object], output: Path) -> Path:
    """Create one protected, redacted report without replacing an existing path."""
    final = output if output.is_absolute() else Path.cwd() / output
    if final.parent.is_symlink() or not final.parent.is_dir():
        raise DiagnosticsError(
            f"diagnostic report output parent must be an existing directory: {final.parent}"
        )
    if final.exists() or final.is_symlink():
        raise DiagnosticsError(f"diagnostic report output already exists: {final}")
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        print_report(payload)
    content = operations.redact(buffer.getvalue()).encode("utf-8")
    descriptor, name = tempfile.mkstemp(prefix=f".{final.name}.", suffix=".tmp", dir=final.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        with temporary.open("wb") as handle:
            handle.write(content)
            handle.flush()
            os.fchmod(handle.fileno(), 0o600)
            os.fsync(handle.fileno())
        try:
            os.link(temporary, final, follow_symlinks=False)
        except FileExistsError as exc:
            raise DiagnosticsError(f"diagnostic report output already exists: {final}") from exc
        except OSError as exc:
            raise DiagnosticsError(f"cannot publish diagnostic report {final}: {exc}") from exc
        durability.fsync_file_and_parent(final)
    finally:
        temporary.unlink(missing_ok=True)
    return final


def exit_code(payload: dict[str, object]) -> int:
    if payload.get("overall") == "FAIL":
        return 1
    if payload.get("overall") == "UNKNOWN":
        return 2
    return 0


def command(
    *,
    mode: str | None,
    subsystem: str | None,
    machine: bool,
    output: Path | None = None,
    support_bundle: bool = False,
) -> int:
    if support_bundle and machine:
        print("FAIL: --support-bundle does not provide JSON output; use vwctl support-bundle.", file=sys.stderr)
        return 2
    if support_bundle and (mode is not None or subsystem is not None):
        print(
            "FAIL: --support-bundle must be used by itself; "
            "mode and subsystem diagnostics are separate commands.",
            file=sys.stderr,
        )
        return 2
    if support_bundle:
        try:
            operations.support_bundle()
            return 0
        except (operations.OperationsError, OSError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
    selected_mode = mode or "quick"
    if (
        mode is None
        and subsystem is None
        and output is None
        and sys.stdin.isatty()
        and sys.stdout.isatty()
        and not machine
    ):
        return interactive()
    payload = collect(selected_mode, subsystem)
    if output is not None:
        try:
            final = export_report(payload, output)
        except (DiagnosticsError, OSError) as exc:
            print(f"FAIL: diagnostic report could not be exported: {exc}", file=sys.stderr)
            return 1
        if not machine:
            print(f"PASS: sanitized diagnostic report created: {final}")
    if machine:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print_report(payload)
    return exit_code(payload)


def interactive() -> int:
    from . import dashboard

    title = "VaultWarden-OCI Diagnostics\nObserve · Understand · Resolve"
    options = (
        ("1", "Quick diagnostics"),
        ("2", "Complete diagnostics"),
        ("3", "Subsystem diagnostics"),
        ("s", "Sanitized support reporting"),
    )
    try:
        while True:
            choice = dashboard._menu_selection(
                title,
                options,
                return_label="Return",
            )
            if choice is None:
                return 0
            if choice == "3":
                subsystem = dashboard._menu_selection(
                    "Subsystem diagnostics",
                    tuple(
                        (str(index), label)
                        for index, label in enumerate(
                            (
                                "Website and connectivity",
                                "Application and containers",
                                "Storage and host resources",
                                "Backup and recovery",
                                "Email and notifications",
                                "Scheduled operations",
                                "Update and release status",
                            ),
                            1,
                        )
                    ),
                )
                if subsystem is None:
                    continue
                return command(
                    mode="quick",
                    subsystem=SUBSYSTEMS[int(subsystem) - 1],
                    machine=False,
                )
            if choice == "s":
                print("INFO: creates a protected, sanitized local support archive; review it before sharing.")
                return command(
                    mode=None,
                    subsystem=None,
                    machine=False,
                    support_bundle=True,
                )
            return command(
                mode="quick" if choice == "1" else "complete",
                subsystem=None,
                machine=False,
            )
    except (EOFError, KeyboardInterrupt):
        print("\nCANCELLED: no diagnostic operation requested.")
        return 0
