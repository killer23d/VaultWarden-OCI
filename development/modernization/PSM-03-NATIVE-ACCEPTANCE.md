# PSM-03 — Subsequent native storage qualification

**NOT RUN.** These cases are a plan, not host or release acceptance. Use only
separately authorized disposable OCI Ubuntu 26.04 ARM64 instances and
dedicated test volumes. Do not contact production or earlier protected hosts.
Bind the acceptance to the exact remote candidate commit, release artifact
hash, approved instance, boot volume and data volume IDs. Use the existing
[host acceptance](../acceptance/HOST-ACCEPTANCE.md) and recovery contracts.
AMD64 CI is supplementary; real AMD64 host acceptance is not established.

## Evidence and scope

Use two independent disposable installations, one paravirtualized (the
recommended default), one standard single-path Linux iSCSI. For each, record
OS/kernel, architecture, Ubuntu package and systemd versions, installed
source identity, disk/partition lineage, data UUID/type, host identity and
volume-marker equality, mount read/write state, sanitized service graph and
boot identity. Record only approved sanitized observations; do not collect
CHAP values, node records, credentials, provider identifiers in public
evidence, or private recovery identities. Keep private custody off-host as
required.

| Case | Test and expected result |
| --- | --- |
| N1: first install (both) | Identify the authorized separate blank device and preferably a persistent alias. Explicitly confirm format once. Verify the ext4 UUID, matching host identity and volume marker; confirm no root/boot lineage intersection; verify fstab and Docker guard. Confirm no blanket open-iscsi installation on the local path. |
| N2: iSCSI prerequisites | Install only Ubuntu open-iscsi if needed, establish the authorized single-path session and per-node automatic login. Missing or manual startup, inactive/disabled service, or unavailable session evidence must fail before any format or application installation. Check that both relevant Ubuntu services are enabled and active as applicable. |
| N3: existing filesystem (both) | On a fresh isolated host/volume with known existing ext4/xfs test content, verify refusal without adoption consent and preservation with consent. Run identical authorized setup again; verify unchanged UUID, marker, host identity and one fstab line. Do not format an existing filesystem. |
| N4: cold boot (both) | Verify current boot ID and expected UUID after controlled reboot. Inspect generated mount unit dependencies, UUID device timeout, Docker and lifecycle orders; on iSCSI prove the selected session returned automatically without operator login. Confirm privately connected SSH, healthy app, correct populated test data and no root fallback. |
| N5: missing or late volume (both) | After a clean stop and confirmed backup, detach only the approved disposable data volume and boot. Prove private SSH/console remains available, the mount is absent, Docker/app cannot start against root, diagnostics fail truthfully, and no application state appears under the unmounted canonical directory. Reattach the exact volume; for iSCSI re-establish authorized connectivity if required. If the boot wait expired, start the existing mount unit after validating UUID; verify correct data then resume app through existing lifecycle. Exercise a delayed device within and beyond the configured bounded wait. |
| N6: wrong or ambiguous device (both) | While stopped, use disposable fixtures with a different UUID, missing marker, and a clone with duplicate visible UUID. Prove setup and runtime gates refuse the condition (including format acknowledgement with a recorded host identity), no formatting or destructive backup/prune/update occurs, and no root fallback. Restore only the original approved volume. |
| N7: rename/reconnect | For iSCSI, use the supported stopped disconnect/reconnect procedure (never logout a mounted volume). For either path, where the OS assigns a different kernel name, prove the stable UUID still matches and no new formatting or identity rewrite occurs. For a connection loss on a disposable host, distinguish a still-mounted I/O outage from a vanished mount; verify current health is not PASS when session evidence is unavailable. Restore service without formatting. Do not promise online migration. |
| N8: shutdown (both) | Use the installed lifecycle and Docker systemd unit dependencies. Inspect journal ordering: application stops before Docker, Docker before the UUID mount unmounts; iSCSI mount unmounts before native logout and network teardown. Verify a clean next boot. Do not restart the initiator beneath mounted filesystems. |
| N9: recovery/automation (both) | Create populated fixture, verify local and independent offsite encrypted recovery, restore with matching offline identity on a separate approved test host; use isolated remote destinations. Exercise scheduled backup/health and retention policy under the common lock. Induce missing/wrong storage before an operation and at supported reconciliation boundaries; prove no deletion, promotion or successful receipt, and no bypass of update or restore transaction guards. |
| N10: diagnostics and ownership | Compare exact-source Doctor/status and Quick focused storage report for good, missing, wrong, read-only, ambiguous, and unavailable session evidence. Confirm read-only diagnostics do not mount, reconnect, format, edit identities or leak CHAP. Record the actual installed dependency and systemd package behavior. |

## Qualification disposition

All cases remain NOT RUN. A long kernel I/O outage can block filesystem
access until Ubuntu/storage recovers; a mount dependency and a current session
observation are not proof of an instantaneous outage response, zero downtime,
or successful future boot. Qualification must demonstrate real systemd
generator, open-iscsi login/logout and native mount semantics on the approved
Ubuntu image. Preserve the earlier PSM-02R crypto qualification and its
separate integrated PSM-04 gate. Public release stays HOLD.
