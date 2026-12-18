"""Sanitized administrator handover; presentation only, no mutation owner."""
from __future__ import annotations

import ipaddress
import platform
import re
from pathlib import Path

from . import cli, install, operations, runtime, update
from .update_versions import UpdateError

UNKNOWN = "not_established"
ROOT = Path(__file__).resolve().parents[1]


def _label(value: object, allowed: str) -> str:
    return value if isinstance(value, str) and value in allowed.split("|") else UNKNOWN


def _pin(value: object) -> str:
    if isinstance(value, str) and re.fullmatch(
        r"(?:v?[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.]+)?|[0-9a-f]{40})", value
    ):
        return value
    return UNKNOWN


def _url(config: runtime.RuntimeConfig | None) -> str:
    if config is None:
        return UNKNOWN
    try:
        domain = runtime._hostname(config.domain, "site.domain", fqdn=True)
        try:
            ipaddress.ip_address(domain)
        except ValueError:
            return "https://" + domain
    except (ValueError, TypeError, AttributeError):
        pass
    return UNKNOWN


def _days(value: object) -> str:
    if type(value) is not int or value < 0:
        return UNKNOWN
    return "disabled (0 days)" if value == 0 else f"{value} days"


def _age(value: object) -> str:
    if type(value) is not int or value < 0:
        return UNKNOWN
    return f"{value // 3600}h {(value % 3600) // 60}m"


def _next_trigger(payload: dict[str, object]) -> str:
    rows = payload.get("timers")
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and row.get("unit") == "vaultwarden-oci-backup.timer":
            value = row.get("next")
            if isinstance(value, str) and re.fullmatch(
                r"[A-Z][a-z]{2} [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} UTC", value
            ):
                return value
    return UNKNOWN


def _platform() -> str:
    try:
        release, codename = cli.validate_supported_ubuntu_release(cli.read_os_release())
        arch = cli.normalize_architecture(platform.machine())
        return f"Ubuntu {release} LTS ({codename}), {arch}"
    except (OSError, ValueError):
        return "unsupported or not established"


def _selected() -> tuple[str, Path]:
    _, version, directory = update._current(install.Layout(Path("/")))
    if directory.resolve(strict=True) != ROOT:
        raise UpdateError("handover requires the selected installed release")
    return version, directory


def _backup_lines(payload: dict[str, object], config: runtime.RuntimeConfig | None) -> list[str]:
    obj = operations._object
    backup = obj(obj(payload.get("operational")).get("backup"))
    local = obj(backup.get("local"))
    offsite = obj(backup.get("offsite"))
    remote_history = obj(offsite.get("historical_receipt"))
    states = "current|stale|failed|never_verified|missing|unknown|local_only"
    return [
        "Backup (standard timer: daily 03:15 server-local, up to 15 min random delay):",
        f"  Next systemd trigger (UTC; observation, not completion): {_next_trigger(payload)}",
        "  Use vwctl timers for schedule state; local overrides can change the standard cadence.",
        f"  Saved publication policy: {_label(backup.get('policy'), 'local_only|offsite_enabled|unknown')}",
        f"  Local receipt: {_label(local.get('state'), states)}; age: {_age(local.get('age_seconds'))}",
        f"  Saved-destination receipt: {_label(offsite.get('state'), states)}",
        f"  Historical offsite receipt: {_label(remote_history.get('state'), states)}; age: {_age(remote_history.get('age_seconds'))}",
        f"  Destination setup: {_label(backup.get('destination_state'), 'configured_locally|not_configured|not_established')}",
        f"  Local retention: {_days(config.local_retention_days if config else None)}",
        f"  Remote retention: {_days(config.remote_retention_days if config else None)}",
        "  Receipts use a 36-hour freshness threshold. Current remote presence, fresh offline",
        "  decryption and a successful restore are separate evidence, not established here.",
    ]


def _automation_lines(payload: dict[str, object]) -> list[str]:
    obj = operations._object
    op = obj(payload.get("operational"))
    automation = obj(op.get("automation"))
    jobs = obj(op.get("jobs"))
    crowdsec = obj(op.get("crowdsec"))
    boot = obj(crowdsec.get("boot_reconciliation"))
    worker = obj(crowdsec.get("worker"))
    mail = obj(op.get("notification"))
    history = obj(mail.get("delivery_history"))
    states = "success_recorded|failed|blocked|deferred|incomplete|running_or_active|not_recorded|not_established|unknown"
    rows = [
        f"Automation activation: {_label(automation.get('activation'), 'PASS|FAIL|UNKNOWN')}",
        f"  Boot persistence: {_label(automation.get('boot_persistence'), 'persistent|runtime_only|disabled|unknown')}",
        f"  Recorded execution: {_label(automation.get('execution'), states)}",
    ]
    for unit in operations._REQUIRED_JOBS:
        job = obj(jobs.get(unit))
        rows.append(
            f"  {unit.removeprefix('vaultwarden-oci-').removesuffix('.service')}: "
            f"{_label(job.get('state'), states)}; "
            f"freshness={_label(job.get('freshness'), 'current|stale|unknown')}; "
            f"boot={_label(job.get('boot_scope'), 'current_boot|previous_boot|not_established')}; "
            f"source={_label(job.get('source_relevance'), 'current_release|different_release|not_established')}; "
            f"dispatch={_label(job.get('dispatch'), 'timer_reported|not_established|manual_or_external')}"
        )
    rows.extend([
        "  Persistent scheduling includes recurring DNS synchronization of the existing proxied A record.",
        f"Application SMTP configuration: {_label(mail.get('application_smtp'), 'configured|not_established')}",
        f"Optional operational alerts: {_label(mail.get('operational_route'), 'configured|not_configured|attention|unknown')}",
        f"  Historical delivery: {_label(history.get('state'), 'success|warning|never|unknown')}; "
        f"provider match: {_label(mail.get('history_provider_match'), 'matches_configured_provider|different_provider|not_established')}",
        "  No current delivery or independent mailbox receipt established by this report.",
        f"Optional CrowdSec Worker boot policy: {_label(boot.get('enabled'), 'enabled|enabled-runtime|disabled|masked|masked-runtime|static|unknown')}",
        f"  Boot service history: {_label(boot.get('state'), states)}; "
        f"boot={_label(boot.get('boot_scope'), 'current_boot|previous_boot|not_established')}; "
        f"source={_label(boot.get('source_relevance'), 'current_release|different_release|not_established')}",
        f"  Local Fail Open evidence: {_label(worker.get('fail_open_confirmation'), 'recorded_for_observed_invocation|not_established')}",
        "  This does not establish a current provider Route readback.",
    ])
    return rows


def render(payload: dict[str, object], config: runtime.RuntimeConfig | None,
           versions: cli.VersionsManifest, supported_platform: str) -> tuple[str, int]:
    """Allowlist observed values, not raw messages, paths, IDs or configuration."""
    obj = operations._object
    op = obj(payload.get("operational"))
    state = _label(op.get("state"), "OPERATIONAL|ATTENTION|CRITICAL|RECOVERY REQUIRED|SETUP INCOMPLETE|MAINTENANCE / STOPPED")
    doctor = _label(obj(payload.get("doctor")).get("overall"), "PASS|WARN|FAIL|SKIP")
    storage_state = _label(obj(payload.get("storage")).get("state"), "ok|warning|failure")
    runtime_state = _label(obj(payload.get("runtime")).get("overall"), "running|stopped|degraded|unknown")
    guard = _label(obj(op.get("update_guard")).get("state"), "absent|active|unknown")
    ordinary_restore = str(obj(op.get("update_guard")).get("detail", "")).startswith("ordinary restore transaction")
    update_observation = obj(payload.get("update"))
    update_state = _label(update_observation.get("check_state"), "current|stale|failed|unknown")
    available = update_observation.get("available")
    candidate = "available" if available is True else "not reported available" if available is False else UNKNOWN
    url = _url(config)
    pins = [_pin(value) for value in (
        versions.version, versions.vaultwarden, versions.caddy, versions.caddy_dns_cloudflare,
        versions.caddy_cloudflare_ip, versions.caddy_combine_ip_ranges, versions.caddy_ratelimit,
    )]
    rows = [
        "VaultWarden-OCI administrator handover (read-only local observation)",
        "Selected installed manifest (pins, not independent running image attestation):",
        f"  Appliance: {pins[0]}; Vaultwarden: {pins[1]}; Caddy: {pins[2]}",
        f"  Caddy addons: DNS Cloudflare {pins[3]}; trusted proxy {pins[4]}; "
        f"combine ranges {pins[5]}; rate limit {pins[6]}",
        f"Platform: {supported_platform}",
        "Supported platforms: Ubuntu 24.04/26.04 LTS, amd64/arm64 (native acceptance scope varies).",
        f"Vault URL: {url}",
        f"Operational status: {state}; Doctor: {doctor}; runtime: {runtime_state}",
        f"Dedicated storage: {storage_state}; update recovery guard: {guard}" + (" (ordinary restore unresolved; sudo vwctl recovery reconcile --confirm RECONCILE)" if ordinary_restore else ""),
        f"Scheduled update-check history: {update_state}; candidate: {candidate} (manual discovery does not refresh it).",
        f"Host reboot-required marker: {'present' if payload.get('reboot_required') is True else 'absent' if payload.get('reboot_required') is False else UNKNOWN}",
        *_backup_lines(payload, config),
        *_automation_lines(payload),
        "Outstanding recommended protection / administrator responsibilities:",
        "  Review offsite policy and independently verify current remote ciphertext.",
        "  Keep the encrypted recovery kit and offline Age private identity off-host;",
        "  keep its passphrase separately, and retain separate root rclone credentials.",
        "  Establish actual disposable restore evidence and independent mailbox receipt.",
        "  Review optional alert configuration and Worker boot opt-in; neither is automatic consent.",
        "  Verify deployment-specific private-only SSH, public HTTPS and non-Cloudflare origin denial.",
        "  Provider network policy, off-host custody, restore drill and deployment approval: not established.",
        "Administrator commands:",
        "  sudo vwctl menu                 # normal administrator entry",
        "  sudo vwctl guide                # guided maintenance, recovery and security",
        "  sudo vwctl guide troubleshoot   # investigate exceptions",
        "  sudo vwctl guide backup         # backup policy and operations",
        "  sudo vwctl readiness            # separate local foundation assessment",
        "  sudo vwctl guide update         # review application updates (not unattended)",
        "  sudo vwctl guide host-maintenance  # separate Ubuntu maintenance; reboot is explicit",
        "Observations are sequential, not an atomic snapshot or a production deployment approval.",
    ]
    complete = (
        state == "OPERATIONAL" and doctor in {"PASS", "WARN"} and storage_state in {"ok", "warning"}
        and runtime_state == "running" and guard == "absent" and UNKNOWN not in pins
        and url != UNKNOWN and supported_platform != "unsupported or not established"
    )
    return "\n".join(rows), 0 if complete else 1


def command() -> int:
    try:
        selected, directory = _selected()
        versions = cli.load_versions(directory / "versions.toml", require_components=True)
        if selected != versions.version:
            raise UpdateError("installed selection and manifest differ")
        before = operations._config_snapshot()
        payload = operations.status_payload()
        after = operations._config_snapshot()
        if _selected() != (selected, directory) or before != after:
            print("HOLD: selected release or configuration changed during observation; reopen handover.")
            return 1
        report, code = render(payload, after, versions, _platform())
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, UpdateError):
        # Raw exceptions can contain configuration or provider data.
        print("HOLD: installed handover evidence unavailable; use the current installed vwctl and inspect Doctor.")
        return 1
    print(report)
    return code
