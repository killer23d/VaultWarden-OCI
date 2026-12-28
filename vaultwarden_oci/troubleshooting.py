"""Small, read-only explanations of existing operational evidence.

This module does not diagnose by matching prose, probe a host or own repairs.
Its messages are also safe to include in an alert: no raw diagnostic messages,
credentials, hostnames, recovery object names or remote destinations are copied.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Issue:
    id: str
    severity: str
    title: str
    evidence: tuple[str, ...]
    impact: str
    next_action: str
    prerequisites: str
    guide: str | None = None


def _object(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _receipt_state(value: object) -> str:
    return str(value) if value in ("current", "stale", "never_verified", "failed", "local_only") else "unknown"


def backup_issues(evidence: dict[str, object]) -> tuple[Issue, ...]:
    """Interpret the existing 36-hour receipt classification without probing.

    Unknown evidence stays an exception. Local-only policy is not an offsite
    failure. A fresh receipt never erases an independently failed scheduled job.
    The narrow scheduled observer may omit scheduled_job entirely.
    """
    issues = []
    policy = evidence.get("policy")
    if policy not in {"local_only", "offsite_enabled"}:
        issues.append(Issue(
            "backup.policy", "WARNING", "Backup policy is not established",
            ("Saved backup policy could not be classified.",),
            "The required recovery protection cannot be determined.",
            "Run sudo vwctl doctor, then review sudo vwctl guide backup.",
            "Verify dedicated storage and configuration before changing backup policy.", "backup",
        ))
    for kind in ("local", "offsite"):
        if kind == "offsite" and policy != "offsite_enabled":
            continue
        row = _object(evidence.get(kind))
        state = _receipt_state(row.get("state"))
        if state == "current":
            continue
        # An enabled destination cannot be healthy merely because a malformed
        # observation says local_only.
        if state == "local_only":
            state = "unknown"
        receipt = _object(row.get("historical_receipt")) if kind == "offsite" else row
        facts = [f"The {kind} backup receipt is {state.replace('_', ' ')}."]
        age = receipt.get("age_seconds")
        if type(age) is int and age >= 0:
            facts.append(f"Recorded verification age: {age // 3600} hours.")
        facts.append("Freshness threshold: 36 hours; a receipt is historical evidence.")
        if kind == "offsite":
            facts.append("Only receipts matching the saved destination count; current remote presence and decryption are unverified.")
        issues.append(Issue(
            f"backup.{kind}", "CRITICAL" if state == "failed" else "WARNING",
            f"{kind.capitalize()} backup protection needs attention", tuple(facts),
            "A sufficiently recent verified recovery point is not established for this protection scope.",
            "Review sudo vwctl guide offsite and the backup journal before retrying."
            if kind == "offsite" else "Review sudo vwctl guide backup and the backup journal before creating a recovery point.",
            "Verified dedicated storage, absent update guard and the intended saved backup policy are required.",
            "offsite" if kind == "offsite" else "backup",
        ))
    if evidence.get("scheduled_job") == "failed":
        issues.append(Issue(
            "backup.scheduled", "CRITICAL", "Scheduled backup reported failure",
            ("The latest established scheduled backup outcome is failure.",
             "An older successful receipt does not clear a later job failure."),
            "The scheduled backup attempt did not establish successful completion.",
            "Inspect the backup journal, then review sudo vwctl guide backup before a retry.",
            "Resolve the reported failure and verify storage and the saved policy; do not create repeated backups just to clear history.",
            "backup",
        ))
    return tuple(issues)


# Exact existing doctor identifiers only. Unknown checks retain a diagnostic
# fallback instead of inheriting a mutation route from a familiar prefix.
_CHECKS: dict[str, tuple[str, str, str | None]] = {
    "host.os": ("Host operating system", "Confirm this host uses a supported Ubuntu LTS release.", None),
    "host.architecture": ("Host architecture", "Confirm this host uses a supported architecture.", None),
    "config.toml": ("Operator configuration", "Review configuration validation and sudo vwctl guide setup.", "setup"),
    "versions.toml": ("Immutable version manifest", "Inspect sudo vwctl versions and Doctor; do not edit installed immutable files.", None),
    "runtime.docker": ("Docker Engine", "Inspect Doctor and the Docker service journal before changing runtime state.", None),
    "runtime.compose": ("Compose support", "Inspect Doctor and supported host dependencies.", None),
    "runtime.paths": ("Runtime paths and ownership", "Inspect Doctor and storage ownership before starting services.", None),
    "storage.dedicated": ("Dedicated storage", "Inspect sudo vwctl doctor; restore the expected dedicated mount before normal operations.", None),
    "secrets.custody": ("Secret and recovery identity custody", "Review sudo vwctl guide setup and the reported custody prerequisites.", "setup"),
    "secrets.decrypt": ("Encrypted secret configuration", "Review sudo vwctl guide setup; keep plaintext credentials out of logs and commands.", "setup"),
    "edge.caddy.trusted_proxy": ("Caddy client-IP trust", "Review sudo vwctl guide security and the rendered-policy diagnostics.", "security"),
    "edge.admin.protection": ("Administration endpoint protection", "Review sudo vwctl guide security before exposing the administration endpoint.", "security"),
    "edge.caddy.health": ("Caddy and local HTTPS readiness", "Inspect Caddy logs and sudo vwctl readiness; local readiness does not prove public ingress.", None),
    "edge.cloudflare.cidrs": ("Cloudflare origin ranges", "Review sudo vwctl guide security; preserve fail-closed origin protection.", "security"),
    "edge.cloudflare.iptables": ("Cloudflare-only origin firewall", "Review sudo vwctl guide security; do not bypass the origin firewall to restore access.", "security"),
    "crowdsec.engine": ("CrowdSec engine", "Review sudo vwctl guide security and the CrowdSec journal.", "security"),
    "crowdsec.hub": ("CrowdSec detection coverage", "Review sudo vwctl guide security and the required detection collections.", "security"),
    "crowdsec.firewall": ("CrowdSec host firewall", "Review sudo vwctl guide security; retain INPUT-only firewall ownership.", "security"),
    "crowdsec.cloudflare": ("Cloudflare Worker protection", "Review sudo vwctl guide security and the current Worker invocation; confirm Fail Open separately.", "security"),
    "recovery.local": ("Local recovery evidence", "Review sudo vwctl guide backup and actual recovery receipts.", "backup"),
    "recovery.offsite": ("Offsite recovery evidence", "Review sudo vwctl guide offsite and the saved destination.", "offsite"),
    "recovery.rclone": ("Offsite transport configuration", "Review sudo vwctl guide offsite; local configuration does not establish remote connectivity.", "offsite"),
    "notification.catalog": ("Notification provider catalog", "Inspect Doctor; the immutable provider catalog must remain valid.", None),
    "notification.provider": ("Operational notification provider", "Review sudo vwctl guide notifications before changing or testing the configured route.", "notifications"),
    "notification.api_secret": ("Operational notification credentials", "Review sudo vwctl guide notifications; never paste credentials into diagnostic output.", "notifications"),
    "notification.smtp_fallback": ("Notification SMTP fallback", "Review sudo vwctl guide notifications and eligible fallback prerequisites.", "notifications"),
    "notification.last_delivery": ("Historical notification delivery", "Review sudo vwctl guide notifications and delivery diagnostics; a test needs explicit consent.", "notifications"),
}


def negative_doctor_evidence(payload: dict[str, object]) -> dict[str, object]:
    """Keep only safe negative facts when the surrounding status is incomplete."""
    doctor = _object(payload.get("doctor"))
    rows = doctor.get("checks")
    checks = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in {"FAIL", "WARN"}:
            continue
        check_id = row.get("id")
        known = isinstance(check_id, str) and check_id in _CHECKS
        checks.append({"id": check_id if known else "unclassified", "status": row["status"]})
    overall = doctor.get("overall")
    return {"overall": overall if overall in ("FAIL", "WARN") else "UNKNOWN", "checks": checks}


def _doctor_issues(payload: dict[str, object], *, backup: dict[str, object] | None = None) -> tuple[Issue, ...]:
    """Retain validated negative checks even when the overall snapshot is incomplete."""
    issues: list[Issue] = []
    doctor = negative_doctor_evidence(payload)
    checks = doctor["checks"]
    unknown_severity = None
    failed_check_seen = False
    if isinstance(checks, list):
        for row in checks:
            if not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in {"FAIL", "WARN"}:
                continue
            failed_check_seen = failed_check_seen or row["status"] == "FAIL"
            check_id = row.get("id")
            if not isinstance(check_id, str) or check_id not in _CHECKS:
                if unknown_severity != "CRITICAL":
                    unknown_severity = "CRITICAL" if row["status"] == "FAIL" else "WARNING"
                continue
            # The policy-aware receipt read model distinguishes deliberate
            # local-only configuration and age; these old WARN rows do not.
            if backup is not None and row["status"] == "WARN" and check_id in {"recovery.local", "recovery.offsite"}:
                continue
            if backup is not None and check_id == "recovery.rclone" and row["status"] == "WARN" and backup.get("policy") == "local_only":
                continue
            title, action, route = _CHECKS[check_id]
            issues.append(Issue(
                "doctor." + check_id, "CRITICAL" if row["status"] == "FAIL" else "WARNING", title,
                (f"Doctor check {check_id} {row['status']}.",),
                "The reported appliance prerequisite or protection needs attention.", action,
                "Review the current Doctor result and relevant journal before authorizing a change.", route,
            ))
    if doctor["overall"] == "FAIL" and not failed_check_seen:
        unknown_severity = "CRITICAL"
    if unknown_severity:
        issues.append(Issue(
            "diagnostic.unclassified", unknown_severity, "Additional diagnostics need review",
            ("Doctor reported an exception without a supported targeted workflow.",),
            "Readiness cannot be established from the available targeted explanations.",
            "Run sudo vwctl doctor and inspect the relevant journal; use a sanitized support bundle if escalation is needed.",
            "Review the exact diagnostic before choosing an operation.",
        ))
    return tuple(sorted(issues, key=lambda issue: (issue.severity != "CRITICAL", issue.id)))


def classify(payload: dict[str, object]) -> tuple[Issue, ...]:
    """Explain all observed exceptions without changing legacy status/exit policy."""
    if payload.get("presentation_error") or not isinstance(payload.get("operational"), dict):
        unavailable = Issue(
            "evidence.unavailable", "WARNING", "Operational evidence is unavailable",
            ("A usable local status observation was not obtained.",),
            "Current appliance readiness is not established.",
            "Run sudo vwctl doctor and sudo vwctl status --json; inspect relevant journals if either is unavailable.",
            "Obtain a current observation before choosing a corrective operation.",
        )
        return (*_doctor_issues(payload), unavailable)
    operational = _object(payload.get("operational"))
    storage = _object(payload.get("storage"))
    state = storage.get("state")
    storage_ok = isinstance(state, str) and state in {"ok", "warning"}
    guard = _object(operational.get("update_guard"))
    issues: list[Issue] = []
    if not storage_ok:
        issues.append(Issue(
            "storage.unverified", "CRITICAL", "Dedicated storage is not verified",
            ("The expected dedicated persistent filesystem is not established.",),
            "Persistent receipts are untrusted and ordinary operations remain blocked.",
            "Run sudo vwctl doctor and inspect the expected mount; do not initialize replacement state on the root filesystem.",
            "Restore and verify the original dedicated storage before any ordinary operation.",
        ))
    elif str(guard.get("detail", "")).startswith("ordinary restore transaction"):
        issues.append(Issue(
            "update.guard", "CRITICAL", "Interrupted ordinary restore requires reconciliation",
            ("A restore transaction is recorded or its absence could not be verified.",),
            "Runtime activation and backup retention remain inhibited.",
            "Keep services stopped. Run sudo vwctl recovery reconcile --confirm RECONCILE.",
            "If reconciliation fails, preserve the journal and all staged/rollback objects; do not manually clear the journal.",
        ))
    elif guard.get("state") != "absent":
        issues.append(Issue(
            "update.guard", "CRITICAL", "Update recovery requires review",
            ("The update guard is active or its absence could not be established.",),
            "Ordinary start and update apply remain blocked until the recorded recovery state is resolved.",
            "Review sudo vwctl guide update-recovery. If the launcher is quarantined, follow the recorded candidate recovery command.",
            "Use the exact recorded recovery point and matching offline identity; never delete the guard to bypass recovery.",
            "update-recovery",
        ))
    if operational.get("state") == "SETUP INCOMPLETE":
        issues.append(Issue(
            "setup.incomplete", "WARNING", "Initial setup is incomplete",
            ("The operational owner reports unestablished setup prerequisites.",),
            "Normal appliance operation is not ready.",
            "Review sudo vwctl guide setup and the current local readiness checks.",
            "Keep the intended configuration, encrypted secrets and separate recovery identity custody authoritative.", "setup",
        ))
    runtime = _object(payload.get("runtime"))
    if runtime.get("overall") != "running":
        stopped = runtime.get("overall") == "stopped"
        issues.append(Issue(
            "runtime.stopped" if stopped else "runtime.unhealthy", "WARNING" if stopped else "CRITICAL",
            "Application services are stopped" if stopped else "Application availability is not established",
            ("Runtime reports stopped services; administrator intent is unknown." if stopped
             else "Runtime reports unhealthy or unavailable service state.",),
            "Users may be unable to access the vault.",
            "Inspect sudo vwctl doctor and application logs; confirm administrator intent before starting or restarting.",
            "Verified storage, absent update guard and valid foundations are required before runtime changes.",
        ))
    issues.extend(_doctor_issues(payload, backup=_object(operational.get("backup"))))
    if storage_ok:
        backup = _object(operational.get("backup"))
        issues.extend(backup_issues(backup))
        # Full status already owns this local rclone observation. The narrow
        # scheduled freshness helper deliberately does not collect it.
        if backup.get("policy") == "offsite_enabled" and backup.get("destination_state") != "configured_locally":
            issues.append(Issue(
                "backup.destination", "WARNING", "Offsite destination configuration needs attention",
                ("Current local rclone configuration is not established for the saved destination.",
                 "A historical matching receipt does not establish current destination configuration or connectivity."),
                "Subsequent scheduled offsite publication may be unable to reach the saved destination.",
                "Review sudo vwctl guide offsite and the root-owned rclone configuration before retrying publication.",
                "Verify the exact saved destination and intended credentials; external verification requires a separate operation.", "offsite",
            ))
    auto = _object(operational.get("automation"))
    if auto.get("activation") != "PASS" or auto.get("boot_persistence") != "persistent" or auto.get("execution") != "success_recorded":
        issues.append(Issue(
            "automation.readiness", "CRITICAL" if auto.get("execution") == "failed" else "WARNING",
            "Scheduled operation readiness needs attention",
            ("Activation, persistent boot scheduling or successful service execution is not established.",
             "An enabled timer alone does not prove successful execution or timer dispatch."),
            "Unattended protection may not complete as expected.",
            "Review sudo vwctl guide automation and the current service journals.",
            "Confirm the intended enabled or suspended state; do not implicitly resume scheduling after recovery.", "automation",
        ))
    jobs = _object(operational.get("jobs"))
    if _object(jobs.get("vaultwarden-oci-dns.service")).get("state") in {"failed", "blocked", "deferred"}:
        state = _object(jobs["vaultwarden-oci-dns.service"])["state"]
        issues.append(Issue(
            "dns.execution", "WARNING" if state == "deferred" else "CRITICAL", "DNS synchronization needs review",
            (f"DNS service outcome: {state}; provider completion is not established by deferral.",),
            "The existing public A record may not reflect the intended address.",
            "Review sudo vwctl guide security and the DNS journal; publication needs its own explicit consent.",
            "Keep the pre-existing proxied A record and supported DNS owner; do not bypass origin protection.", "security",
        ))
    boot = _object(_object(operational.get("crowdsec")).get("boot_reconciliation"))
    if boot.get("state") in {"failed", "blocked"}:
        issues.append(Issue(
            "crowdsec.boot", "CRITICAL", "Optional Worker boot reconciliation failed",
            ("The recorded one-shot boot reconciliation did not establish success.",),
            "Current Worker remediation requires separate invocation and Fail Open verification.",
            "Review sudo vwctl guide security and the Worker boot journal; do not blindly restart an unattested Worker.",
            "Verify dependencies and the current invocation through the existing security owner.", "security",
        ))
    mail = _object(operational.get("notification"))
    if mail.get("operational_route") == "attention" or (mail.get("operational_route") == "configured" and (
        _object(mail.get("delivery_history")).get("state") != "success"
        or mail.get("history_provider_match") != "matches_configured_provider"
    )):
        issues.append(Issue(
            "notification.delivery", "WARNING", "Operational alert delivery is not established",
            ("Current route configuration and matching historical delivery evidence need review.",),
            "Operational exceptions may not reach the administrator; mailbox delivery remains independently unverified.",
            "Review sudo vwctl guide notifications; send a test only with explicit consent.",
            "Keep application SMTP separate from optional HTTPS operational alerts and preserve eligible fallback policy.", "notifications",
        ))
    update = _object(payload.get("update"))
    if update.get("check_state") != "current" or update.get("check_stale") is True or update.get("available") is True:
        issues.append(Issue(
            "update.review", "WARNING", "Application update information needs review",
            ("An update is recorded as available or the check is stale, failed or unavailable.",),
            "The latest supported application update decision is not settled.",
            "Review sudo vwctl guide update; checking and applying remain distinct operations.",
            "Use the supported immutable update owner; an available update never authorizes unattended apply.", "update",
        ))
    if payload.get("reboot_required") is True:
        issues.append(Issue(
            "host.reboot", "WARNING", "Host reboot is pending",
            ("The host reports a reboot-required marker.",),
            "Some installed host changes may not take effect until a reviewed reboot.",
            "Review sudo vwctl guide reboot and arrange a separate maintenance window.",
            "Verify recovery, runtime readiness and planned impact before explicit reboot consent.", "reboot",
        ))
    if storage.get("state") == "warning":
        issues.append(Issue(
            "storage.capacity", "WARNING", "Dedicated storage capacity needs attention",
            ("The existing storage read model reports a capacity warning.",),
            "Insufficient capacity can prevent application writes and recovery creation.",
            "Review sudo vwctl guide retention and current disk usage; deletion remains a separate deliberate action.",
            "Preserve known-good recovery points and review exact retention consequences before saving a policy.", "retention",
        ))
    if not issues and operational.get("state") != "OPERATIONAL":
        issues.append(Issue(
            "evidence.unclassified", "WARNING", "Readiness requires further review",
            ("The operational owner has not classified this observation as operational.",),
            "A complete supported next action cannot be inferred from this evidence.",
            "Run sudo vwctl doctor and sudo vwctl readiness; inspect journals before choosing a corrective operation.",
            "Obtain current, complete evidence; do not infer a repair from descriptive text.",
        ))
    priority = {"storage.unverified": 0, "update.guard": 1, "runtime.unhealthy": 2}
    return tuple(sorted(issues, key=lambda issue: (
        {"CRITICAL": 0, "WARNING": 1, "INFO": 2}[issue.severity], priority.get(issue.id, 10), issue.id,
    )))


def allowed_guide(issue: Issue, payload: dict[str, object]) -> str | None:
    """Storage/guard restrictions override an otherwise useful workflow link."""
    if payload.get("presentation_error") or not isinstance(payload.get("operational"), dict):
        return None
    state = _object(payload.get("storage")).get("state")
    if not isinstance(state, str) or state not in {"ok", "warning"}:
        return None
    guard = _object(_object(payload.get("operational")).get("update_guard"))
    if guard.get("state") != "absent":
        return "update-recovery" if issue.id == "update.guard" and not str(guard.get("detail", "")).startswith("ordinary restore transaction") else None
    return issue.guide
