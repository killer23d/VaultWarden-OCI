# 04 — Updates and Ubuntu maintenance

Use this weekly for Ubuntu packages, when a supported appliance update appears, or when Ubuntu requests a reboot. These are distinct decisions. No automatic update installation or reboot is implied.

## Before you begin

Use an exclusive interactive administrator session on the Ubuntu server. Ensure dedicated storage, healthy runtime, current recovery protection, independent offline custody and a maintenance window. Updates can interrupt service.

## 1. Weekly Ubuntu packages

```bash
sudo vwctl guide host-maintenance
```

1. Review the local readiness. Enter 1 to review available packages.
2. Type REFRESH to refresh signed Ubuntu indexes and simulate the proposed package changes.
3. Review the actual preview, including held or phased packages. If appropriate, type HOST-UPGRADE to create a verified application recovery point and apply the upgrades.
4. Review the package outcome and reboot requirement.

The guide uses matching `apt-get --with-new-pkgs --no-remove upgrade` semantics. New dependencies are permitted; removals are refused. See the Ubuntu apt-get reference for [24.04](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html) and [26.04](https://manpages.ubuntu.com/manpages/resolute/man8/apt-get.8.html). Apply refreshes indexes and repeats the guarded simulation. A preview is not a frozen package transaction. Application recovery does not roll back Ubuntu packages or kernels. Ubuntu Pro is not a prerequisite and ESM coverage is not implied.

If only lock contention is reported and no package installation began, wait for the owning operation to finish, review health and rerun the guide. Do not delete a lock or kill its owner. If an upgrade was interrupted or partially applied, stop and diagnose Ubuntu packages; do not blindly replay it.

## 2. Reboot when required

```bash
sudo vwctl guide reboot
```

Choose **1) Before reboot**. Review the pre-reboot information, including boot identity, active schedule and protection, and optional Worker boot reconciliation. Record the displayed current boot identity in a private note; the after-reboot check needs it. The guide does not reboot the system for you. If it reports HOLD, resolve the stated reason first; if automatic Worker boot reconciliation is disabled, arrange supported manual re-arm and verification or deliberately enable that optional feature through the security guide. When authorized and ready:

```bash
sudo reboot
```

Reconnect through private SSH and rerun the reboot guide. Choose **2) After reboot**, then enter the previously recorded boot identity. Verify changed boot identity, current runtime and Worker/Fail Open evidence, timers and actual completed jobs from this boot. Missing current-boot evidence is HOLD; let normal schedules run rather than manufacturing receipts. If the optional Worker boot feature was disabled, review the [security guide](../reference/SECURITY.md) and re-arm manually when appropriate. Do not bypass safeguards.

## 3. Apply a supported VaultWarden-OCI release

The periodic update-check job discovers candidates, not installs them. The first stable release is fresh-install-only; the predecessor list is intentionally empty. Never update an earlier development installation directly to it.

```bash
sudo vwctl guide update
```

Review the candidate and eligibility, exact source and pre-update plan. Continue only when the guide offers a supported transition and you intend to approve it. It stages verified source/build material before downtime, creates a verified pre-update recovery point and activates the immutable candidate with health gates. A passing check does not establish candidate compatibility by itself. Follow the final on-screen consent and result; never substitute an arbitrary image tag or source branch.

If a guard remains or the update fails, use:

```bash
sudo vwctl guide update-recovery
```

Preserve the exact recorded candidate, predecessor, recovery artifact and its digest. Recovery may need the matching offline Age identity; follow the guided safe chooser. Do not delete guards, guess a release directory, repoint the selector, reinstall or use ordinary restore to bypass an update guard.

## 4. Major Ubuntu versions

Ubuntu 24.04 and 26.04 are supported fresh-host targets, not a promise of an in-place LTS upgrade path. Use a fresh compatible replacement with independently verified application recovery material when a supported transition is not documented. See [disaster recovery](06-DISASTER-RECOVERY.md).

## Completion checklist

- [ ] Package or application operation outcome reviewed; no unresolved partial transaction.
- [ ] Reboot handled separately, if necessary.
- [ ] Application runtime, security and recovery evidence reviewed; actual current-boot jobs confirmed when applicable.

If blocked, [troubleshoot](07-TROUBLESHOOTING.md) or collect a sanitized handover. Return to [routine operations](03-OPERATIONS.md).
