# Documentation verification — first stable release
Baseline: `30c501e654fa6341f960955c359de40bf556c459`; tree `a43946e0597cb3166be5033e23067e6f9b509180`.
Verified via local Git and remote branch metadata on 2026-12-26. Push CI [run 51992473572](https://github.com/killer23d/VaultWarden-OCI/actions/runs/51992473572) completed successfully, 10 jobs successful. No new native qualification is implied.

## Prewrite inventory and method
[BASELINE-INVENTORY.json](BASELINE-INVENTORY.json) extracts all tracked blobs, Python top-level definitions with line spans, five actual argparse parser trees (including separate recovery and update dispatch), configuration template, curated Vaultwarden settings catalog, secret categories, managed Paths, systemd definitions and exact pinned versions. The parsed grammar is evidence of syntax, not evidence that an operation succeeds. Runtime dispatch and owner checks determine behavior. In particular, the generic CLI's restore parser is not the final human interface; the entrypoint routes through recovery_ux. Hidden options are implementation-only. The source snapshot is immutable.
 
| Area | Actual owner and verification method | Operational boundary |
| --- | --- | --- |
| Setup | setup._parser, setup_frontend, setup.install, storage.verify, install.CONFIG_TEMPLATE; inspect source, template and setup tests | interactive site/disk prompts, explicit adoption/format, separate operational and offline Age custody; no headless generated identity; no root-only storage |
| First start | setup_guide.main, _custody, _pre_activation; test_setup_guide | EDIT, VALIDATE, RECEIVED, SECURITY, START-WORKER, MANUAL/API, FAIL-OPEN/SET-FAIL-OPEN, ORIGIN, START, PUBLISH, BACKUP, ENABLE; context-dependent, not all always shown. Configuration and identity rechecked before writes; existing active site receives read-only review |
| Dashboard / guide | cli._parser, dashboard.guide, dashboard._guided_operation, operator_entrypoint | menu, 15 guide topics; commands delegate to same owners; no new diagnose command |
| Configuration | runtime.parse_config, operator_settings.VAULTWARDEN_SETTINGS, notification provider catalog, install.CONFIG_TEMPLATE | strict allowlist, required site/secrets/vaultwarden/smtp, optional backup/caddy/notifications; validate and edit, restart runtime changes |
| Credentials | secrets.REQUIRED/OPTIONAL/TRANSIENT_ONLY/DERIVED, validate_recipient, validate_cloudflare_token, edit_encrypted; setup_guide.main | double-quoted YAML editor, separate canonical DNS and remediation credentials; generated admin pair; feature-specific optional notification secret; no private keys in examples |
| Lifecycle and health | cli.main, runtime.lifecycle/status/logs, operations, handover.command | read-only evidence and redaction limits, root access for installed operations, no guarantee from local PASS |
| Locations | runtime.Paths and managed_file_locations, install constants, recovery.BACKUP_DIR, secrets.SecretPaths | configured paths not proof of existence/health; immutable installed release; protected operational key, transient generated files, offline identity has no persistent server path |
| DNS/edge | dns_publication.update/status, edge.refresh_origin_policy, cloudflare_route_mode, security_guide | existing proxied A only; no AAAA; explicit publication; Cloudflare-only host filter and CrowdSec Worker Route; optional experimental API Fail Open uses undocumented field |
| Automation | automation.enable/suspend, operations, systemd units | guarded target enable/suspend, separate recurring DNS consent; health monotonic 5 min, backup calendar 03:15 + random 15m, maintenance calendar 04:10 + random 30m; only calendar schedules Persistent; update check monotonic 20m boot/24h + random 2h. Target can pull in timer despite individual disabled status. No auto apply/reboot |
| Backup | backup_guide.backup_now/configure/protection, recovery, offsite, retention_guide | one local encrypted .vwrec; optional saved remote readback; retention default zero, only after success; offsite config does not prove backup; independent key verification distinct |
| Restore | recovery_ux.guided_verify/guided_restore/main, recovery, restore_transaction | explicit RESTORE, headless explicit confirm, stopped by default, matching key, journal guard and explicit RECONCILE; no OS or rclone recovery |
| Host maintenance | host_maintenance_guide.main/reboot_main, update_appliance.host_upgrade_check/apply | separately REFRESH and HOST-UPGRADE; recovery snapshot, apt flags with-new-pkgs/no-remove; deliberate reboot; no general LTS in-place claim or apt rollback |
| Update | update_cli._update_parser, update_appliance, update_candidate, update_guard, release_artifact, release-predecessors.json | first stable fresh install only; immutable verified source; candidate and health guards, explicit recovery if required; no arbitrary upstream pin changes |
| Platform and packaging | cli.SUPPORTED_UBUNTU_RELEASES/_ARCH, install.RELEASE_FILES/RELEASE_DIRS, versions.toml, release_artifact, .github/scripts/build-source-release.py | supported OS and architecture distinct from native qualification; repository source archive includes docs; installed runtime intentionally contains only release owners, not manuals |
| Limitations | RELEASE-NOTES.md, development/reports/RELEASE-REFINEMENT.md, development/acceptance/J2B3C-NATIVE-QUALIFICATION.md | existing scoped evidence, incomplete provider/custody/notification/byte-equality coverage retained; no publication approval |

## Upstream research
Reviewed 2026-12-26; external web research, not console execution:
- [Oracle Cloud Shell networking](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/cloudshellintro_topic-Cloud_Shell_Networking.htm): PNA region/subnet selection, private network definition and available addresses.
- [Oracle VCN wizard](https://docs.oracle.com/en-us/iaas/Content/developer/functions/func-setup-cs/01-summary.htm) and [security lists](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/securitylists.htm): wizard and default rules; review all security allows.
- [Oracle Linux SSH](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/connect-to-linux-instance.htm): SSH keys and connection.
- [Cloudflare token templates](https://developers.cloudflare.com/fundamentals/api/reference/template/): permissions and scopes; does not by itself prove CrowdSec requirements.
- [rclone Box](https://rclone.org/box/) and [rclone authorize](https://rclone.org/commands/rclone_authorize/): browser and headless authorization.

Remaining provider permission, precise OCI console and external link validation must be reconciled separately; no live tenant was inspected.
