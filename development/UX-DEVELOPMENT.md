# UX development and acceptance

This is the dedicated development record for the administrator UX work. It is
an audit and staged proposal, not a new product major version, release approval,
or permission to deploy. The administrator's master contract governs this work;
[project boundaries](PROJECT-BOUNDARY.md), [durable decisions](DECISIONS.md),
[development](DEVELOPMENT.md), [host acceptance](acceptance/HOST-ACCEPTANCE.md), and the
[test strategy](reports/TEST-STRATEGY.md) remain the implementation authorities.

## UX-00 stage receipt

| Field | Recorded evidence |
| --- | --- |
| Stage / scope | UX-00: baseline, architecture and complete operator-surface audit; documentation only. |
| Exact accepted base | `03c3437b2191b052534718d94e2ce96f129c62aa` |
| Accepted source tree | `dd1eb35b5eb0ce1f37fb9cc9d730cf8183519b01`; local Git and independent remote Git-data read agree. |
| Branch controls | Development integration `v3` and the [preserved baseline branch](https://github.com/killer23d/VaultWarden-OCI/tree/v2) both selected the accepted base at entry. Default branch is `main`. Only `ux/00-baseline-audit` may be written; its PR targets `v3`. |
| Development branch | `ux/00-baseline-audit`, created from the exact accepted base. |
| Implementation head | `89e661ae6e495c654768601b2993f3c354679799` (reviewed audit content). This receipt is a later documentation-only child; its final exact head is recorded independently in the PR and handover. |
| PR | [#443](https://github.com/killer23d/VaultWarden-OCI/pull/443), `ux/00-baseline-audit` into `v3`; administrator review and merge authorization pending. |
| Changed files | `docs/UX-DEVELOPMENT.md` only. No executable, unit, dependency pin, workflow or other production-file change. |
| Architectural decision | Retain existing owners; entrypoint integrity precedes truthful read models, menu revision and guided extensions. No new runtime layer. |
| Focused tests | 156 existing operator/recovery/handoff/systemd tests PASS; 40 public leaf help routes and 4 top-level/version routes PASS; parser inventory and 7 isolated audit assertions PASS. |
| Regression tests | All 588 existing unit/bounded integration tests PASS; compile, Bash syntax, existing CLI-help and documentation audit PASS; existing historical and current-predecessor isolated transaction checks PASS. Exact commands and limits below. |
| CI | Audited implementation head: [push 45451023299](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45451023299) and [PR 45451108239](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45451108239), each completed successfully with all nine jobs independently verified. The receipt commit must pass its own exact-head checks, recorded in the PR/handover. |
| Live acceptance | NOT RUN. No host identified or authorized for this stage. A documentation-only audit does not need a new live mutation/installed-entrypoint gate; no executable or presentation entrypoint changes. Existing host evidence is reviewed history only. |
| Limitations | Known source findings remain unfixed. Local runner is Debian 13 x86_64/Python 3.12.14 (dashboard shells use /usr/bin/python3 3.13.5), not native Ubuntu/OCI. Dependency/OS integrations run in existing CI; rc.16 live acceptance and the historical limits below remain separate. |
| Verdict | PASS for scoped UX-00 audit implementation and recorded baseline validation. Final receipt-head CI is mandatory before merge review; missing evidence means HOLD. No merge authorization has been given. |
| Next action | Verify the final receipt head and CI, then request administrator review and exact-head squash-merge authorization. Stop here; do not merge or begin UX-01. |

The final reviewed PR head and eventual accepted squash-merge SHA must be
independently supplied in the PR/handover. The next stage must verify that merge
and resulting tree before branching. A commit must never claim to contain its
own SHA. No tag, release, production change or subsequent stage is authorized.

## UX-01 stage receipt (historical candidate; HOLD at that checkpoint)

| Field | Recorded evidence |
| --- | --- |
| Scope | Authoritative operational evidence and local deployment-readiness assessment. No lifecycle or scheduling mutation; no dashboard menu redesign. |
| Accepted base | `6e89d2feac53a9cc7ac69af07b8b10471b0d117d` — [UX-00 acceptance and equivalent squash integration](https://github.com/killer23d/VaultWarden-OCI/pull/443#issuecomment-7139887051). |
| Base tree | `379debac850371238288963e1f1acf5bf6fb8d56` independently matches exact reviewed UX-00 head; single parent is original baseline. |
| Branch | `ux/01-status-readiness`, independently verified at the accepted base before edits. |
| Changed owners | Existing recovery, update status/guard, edge, operations, CLI and dashboard presentation; storage/config validation, notification and Worker evidence owners; operations manual, README and focused tests. |
| Decisions | Preserve status schema 1 and exit contracts; additive operational evidence, separate readiness schema 1. Project prerelease identity changes to `0.1.0-rc.17` solely to satisfy immutable release identity; all upstream component and image pins unchanged. No tag, publication, new installed module, mutation owner, dependency or service. No provider probe on periodic health. |
| Prior implementation head | `8ca122795aab4c1fabf24e288db4eeda158e58a1`; 12 new focused tests and all 600 tests passed in [Ubuntu 26.04 CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45455248409/job/138662818750), but [quality-unit](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45455248409/job/138662818230) failed the same-version immutable-release check. Prior result FAIL, not accepted. |
| Remediation implementation | `ee81c8d860847aacd1d96016dfe00a1e89dc973c`: distinct prerelease identity; require all foundations for OPERATIONAL, distinguish boot persistence and execution, verify exact local rclone remote without provider polling, withhold untrusted state on invalid storage, exercise negative readiness/guard/HTTPS cases. This subsequent receipt/test commit does not change installed release content. |
| Focused and regression tests | Local full checkout NOT RUN (GitHub DNS resolution unavailable). First remediation executed 607 tests: one failure in the existing host preflight's exact version grammar; other 606 passed. The existing isolated current-predecessor success and coherent rollback checks passed. Final exact-head validation is mandatory. |
| CI | First remediation [45456495348](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45456495348) passed the immutable identity/update transition but failed `test_current_release_manifest_needs_exact_reviewed_pin` because preflight accepts the established `-rc.N` suffix. Corrected candidate uses rc.17 without modifying the preflight or CI. Exact final-head CI conclusions must be recorded independently in PR. |
| Live acceptance | NOT RUN; disposable native OCI ARM64 host, exact installed source and permitted scope not authorized. Required installed-entrypoint and read-only readiness verification remain HOLD. |
| Limitations | Receipts describe historical verification, not current remote presence, off-host custody or a successful fresh restore. No independent mailbox/public network/provider proof. |
| PR / head | [#444](https://github.com/killer23d/VaultWarden-OCI/pull/444); exact receipt head recorded independently in the PR and handover, not self-referentially in this commit. |
| Verdict | HOLD pending mandatory validation. No merge or next stage authorized. |

### Independent UX-01 review follow-up

The prior exact reviewed candidate `86423a222ebe04e2003c27603b67821dfe87d4ab`
passed all 20 focused tests and all 608 regression tests in quality CI, including
the installed-entrypoint staging checks and current supported predecessor
success and coherent rollback instruments. Its
[push CI 45456776188](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45456776188)
and [PR CI 45456787463](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45456787463)
completed successfully; independently verified all nine job conclusions in
each, including native Ubuntu 26.04 ARM64 and security/Caddy/crypto integrations.

Independent source review found that captured non-TTY status still consumed
persistent history on an unverified mount, notification success could be
inherited across provider changes, incomplete update evidence could look fresh,
unknown doctor aggregate could pass readiness, and optional CrowdSec boot
failure was not reflected in the outcome. The follow-up changes the existing
owners and adds focused regressions. No new runtime dependency, unit or upstream
pin; candidate project identity remains the unaccepted rc.17. No earlier
installed copy may be overwritten or treated as the new source. Exact final
head, focused and complete regression tests, and both CI run references must
be independently recorded in PR #444. Local complete checkout still NOT RUN
(GitHub DNS unavailable). Native OCI ARM64 exact installed-candidate witness
NOT RUN and requires explicit host, source and scope. **HOLD** until final
mandatory evidence is verified. No merge or subsequent stage authorized.

The review also closes the UX-00 F3 bytecode finding where it directly affects
the changed status presentation. Both existing dashboard launchers invoke the
same Python module with bytecode writes suppressed. Expanded immutable-tree
tests invoke the installed dashboard help and the source wrapper without
inherited bytecode suppression. No menu, dispatch, release-selection or
lifecycle redesign belongs to this change. Final installed native ARM64
witness must check the actual dashboard invocation as well as CLI readiness.

### UX-01 accepted integration — November 24, 2026

**PASS — accepted and integrated.** This dated reconciliation supersedes the
historical candidate HOLD above for the exact accepted source and scoped host
evidence only. It does not erase earlier failures or extend the live scope.
The [administrator authorization and integration receipt](https://github.com/killer23d/VaultWarden-OCI/pull/444#issuecomment-7141935584)
is the independent record for the final accepted head and integration.

| Boundary | Verified evidence at UX-02 entry |
| --- | --- |
| Accepted base / reviewed head | `6e89d2feac53a9cc7ac69af07b8b10471b0d117d` / `e96f25bd0974fdf75b713fcaf9033be15cca63da`. |
| Accepted integration | `d5e0e81b2a8f418511e75e04daa4fd04aff164f5`; sole parent is the accepted base. Current `v3` independently matches it. |
| Exact merged tree | `a8e7e939aa32f2534fe11229a4f656f602ca7431` equals the reviewed head's tree. [PR #444](https://github.com/killer23d/VaultWarden-OCI/pull/444) is closed with a documented squash-equivalent integration; GitHub's native merged flag is false and is not the integration receipt. |
| Focused / regression | Accepted-head results: 25/25 focused and 614/614 complete tests PASS. |
| Reviewed-head CI | [Push 45459479800](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45459479800) and [PR 45459500096](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45459500096): each 9/9 jobs successful. |
| Integration CI | [45469003357](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45469003357): completed successfully at the exact accepted integration, all 9 jobs independently checked, including native Ubuntu 26.04 ARM64. |
| Live acceptance | PASS for the operator-reported scoped native OCI ARM64 VM9 witness: exact installed rc.17 source, canonical ARM64 frozen manifest, 56 installed release/unit files and launcher verified; local readiness, automation activation and required service execution reconciled; immutable and other scoped witnesses unchanged. No reinstall was needed for the final witness. |
| Preserved limits | Initial transient health failure and incomplete execution evidence remain historical; later genuine health-timer dispatch and separately authorized local backup service supplied the follow-up. No new external ingress, provider policy, remote restore, off-host custody, production release, or deployment claim. UX-05-F01 remains open. |
| Entry decision | PASS: UX-02 may branch from the accepted integration. The preserved baseline branch remains at `03c3437b2191b052534718d94e2ce96f129c62aa`; repository default remains `main`. |

### UX-05-F01 — overlapping health and maintenance: OPEN

The scoped UX-01 operator transcript recorded a health and maintenance dispatch
at **2026-11-24 19:06:09 UTC**. Vaultwarden and Caddy were running/healthy;
`edge.cloudflare.iptables` was the sole recorded failing edge check. Health
exited 1 at 19:06:17, maintenance succeeded at 19:06:18, and a later genuine
health-timer invocation passed. Preserve the original failure as evidence.

A health read during guarded origin-firewall refresh is a plausible explanation,
**not a proven cause**; UX-01's storage precheck may also affect timing. The
master-contract **UX-05 security, automation, and notifications** stage must
investigate bounded synchronization, ordering, or revalidation within the
existing owners. Cover overlap, interruption, failed refresh, and a persistent
real policy defect; never suppress a genuine FAIL to make the display green.
The provisional stage numbering in section 8 is historical planning and does
not move this follow-up to another stage. UX-02 does not change health or
maintenance scheduling or their failure semantics.

## UX-02 stage receipt (candidate; HOLD)

| Field | Recorded evidence |
| --- | --- |
| Scope | Objective-oriented terminal console, existing guided-operation discovery, truthful result presentation, and installed command/release-selection safety. No new operation owner. |
| Accepted base | `d5e0e81b2a8f418511e75e04daa4fd04aff164f5`; UX-01 exact tree and integration CI verified above before branching. |
| Development branch | `ux/02-dashboard-guided-interface`, targeting `v3` only. |
| Implementation head / PR | `86f92b2c748fb1d99f5586e3761ef498660bedcb`, tree `8a6923884613fb5d2cefc74af16a116a86601e18`; [draft PR #445](https://github.com/killer23d/VaultWarden-OCI/pull/445), exclusively into `v3`. This subsequent documentation-only receipt does not embed its own SHA; final exact head and CI are supplied independently in the PR/handover. |
| Changed files | Existing dashboard, CLI routing, shared output, recovery/update human UI, and project identity; existing operations/output/immutable/install tests; new console, entrypoint and host-instrument tests; the bounded `tests/host-acceptance/dashboard-console.py` instrument; README, Operations, and this record. No changes to systemd, shell launchers, setup, dependencies, or operation mutation logic. |
| Decisions | Reuse accepted UX-01 operational evidence and existing CLI owners; canonical installed launcher dispatch; safe console exit on selection change; owner messages establish outcomes, not exit 0 alone. `menu` and the existing-workflow `guide` are human interfaces. Project identity `0.1.0-rc.18` distinguishes changed immutable bytes; all upstream version/addon/image pins retained. |
| Focused tests | PASS 51/51: console 23, menu/guide entrypoints 8, installed dashboard 2, immutable bytecode 2, shared output 6, host-instrument safety 10. Includes real child processes, selected-link changes, default-No, malformed evidence, and a real process-group Ctrl-C with owner cleanup lasting beyond the subprocess grace period. |
| Regression tests | PASS 659/659 complete unit/bounded-integration tests; Python compile, Bash parse, existing documentation/naming audit, and 46 public help routes. Existing historical controller/security transition instruments, preserved-baseline rc.16 to candidate success/coherent rollback, and supplemental accepted UX-01 rc.17 to candidate success/coherent rollback all PASS in isolated temporary layouts. |
| CI | Implementation-head [push 45472193974](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45472193974) completed successfully; all nine jobs independently verified, including native Ubuntu 26.04 ARM64 and Caddy/security/crypto integrations. The matching [PR run 45472269779](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45472269779) and this later receipt commit require exact-head completion verification in the PR/handover; no uncompleted check is called PASS here. |
| Live acceptance | NOT RUN. Native OCI ARM64 exact installed-candidate presentation/entrypoint witness is mandatory. No UX-02 host/source/mutation scope has been established; UX-01's rc.17 witness does not validate changed rc.18 bytes. |
| Limitations | No new setup, update, security, or automation wizard; no systemd enablement or boot-rearm toggle; no fresh provider, email, remote recovery, or external-network evidence. Advanced prune is preview only and rollback exposes the existing exact-bound CLI guidance. UX-05-F01 remains open. |
| Verdict | Implementation and local validation PASS; overall stage HOLD pending exact-head CI and mandatory native installed acceptance. No merge authorization. |
| Next action | Verify exact-head CI, open/update the PR against `v3`, report the outstanding native gate, and stop. Do not merge or begin UX-03. |

### UX-02 command reconciliation against UX-00

All original dashboard command routes remain accessible; the grouping changes
their presentation without replacing their implementation. Public CLI arguments
remain available even when they are not separate menu fields. Hidden service and
candidate commands stay out of human menus.

| New objective | Retained and newly discoverable supported operations |
| --- | --- |
| Setup and readiness | `readiness`, `doctor`, and the existing Start/Stop/Restart/Status submenu; first-install guidance points to `setup.sh` and the install manual. |
| Backup and disaster recovery | Existing nine recovery choices: saved-policy backup, one-time alternate remote, inventory, local/remote verify, guided restore, saved offsite configure/status/disable; separate recovery-kit export/local-only submenu; additional explicit remote inventory. |
| Security and connectivity | Existing ten security choices, including manual Fail Open confirmation; controlled `crowdsec remediation-stop` and explicitly opted-in experimental `ensure-fail-open`. DNS preview and mutation remain distinct. |
| Automation and alerts | Existing `timers` and operational-route/direct-SMTP tests; systemd activation and optional Worker boot-rearm guidance is informational. |
| Updates and maintenance | Recommended stable `update check/apply`; separate `host-upgrade check/apply`. The host check refreshes apt indexes and is not described as read-only. |
| Configuration | Existing `config edit/validate` and `secrets edit/validate`; normal owner-provided validation/restart behavior retained. |
| Diagnose a problem | Existing doctor, both container logs, bounded journal, and sanitized support bundle; exact `versions` added. Journal choices include DNS and Worker boot reconciliation. |
| Advanced operations | Existing explicit `--use-latest` check/apply; `crowdsec setup` and opt-in `remediation-start --auto-fail-open`; existing rollback instructions/help, remote prune preview, and low-level install help. No arbitrary release selector, clear-guard action, hidden service command, or new deletion workflow. |
| Guided selector | `vwctl guide [restore\|offsite\|recovery-kit]` delegates only to existing `restore`, `recovery offsite configure`, and `recovery-kit export` owners, with their original custody and final-consent boundaries. |

### UX-02 validation and native witness

The focused command was:

```bash
PYTHONPATH=.:tests python3 -B -m unittest \
  test_dashboard_console test_menu_entrypoints test_dashboard_install \
  test_immutable_vwctl_bytecode test_operator_output test_dashboard_host_acceptance
```

The complete suite was `python3 -B -m unittest discover -s tests -p 'test_*.py'`.
Local execution used Debian 13 x86_64/Python 3.12.14; shell launchers used the
system `/usr/bin/python3`. Working-tree transition results are isolated software
evidence, not a real update, provider exercise, or native OCI witness. Existing
CI remains responsible for its Ubuntu, image, packet, Caddy, and crypto jobs.
The authoritative read model, CLI machine contracts and systemd units are unchanged.

The grouped [native console instrument](../tests/host-acceptance/dashboard-console.py)
is prepared but **NOT RUN on a real host**. Its SHA-256 is
`88114c4c411ff3ac916a477aaa10c7e50158dd6d3dca6a7655b2e4fa2f217ddd`.
After separate host/source/scope authorization and installation of the exact
candidate, invoke it from a fresh operator-owned checkout pinned to the reviewed
commit supplied in the PR/handover:

```bash
printf '%s  %s\n' \
  '88114c4c411ff3ac916a477aaa10c7e50158dd6d3dca6a7655b2e4fa2f217ddd' \
  'tests/host-acceptance/dashboard-console.py' | sha256sum --check --status
sudo -n /usr/bin/python3 -B -I tests/host-acceptance/dashboard-console.py \
  --expected-host 'APPROVED_DISPOSABLE_HOST' \
  --expected-sha 'REVIEWED_COMMIT_SHA' \
  --source '/absolute/path/to/clean/checkout'
```

It refuses the wrong host/architecture, unpinned or dirty source, unverified
cached bytecode, mismatched release/manifests/units/ownership/modes, or a
noncanonical selection/launcher. Only the exact source manifest or its canonical
ARM64 frozen representation is accepted. Six actual PTY cases close both menu
launchers, go Back from the guide selector, and decline all three guide intros
with the default No. Before/after immutable content and metadata must match.
Only sanitized results are printed; terminal output is not retained or published.
No installation, workflow consent, service activation, backup, restore, update,
DNS/Worker mutation, email, or synthetic appliance state is performed. The normal
console status read still runs its existing local diagnostics. A failed or
unperformed mandatory native witness remains HOLD.

### UX-02 independent acceptance-instrument review (HOLD)

The previous exact head `2e876e2bc96419fe87e8e79371c63efd2be37a9b` passed the original 51 focused
and 659 regression tests and all nine jobs in each of
[push CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45472607054) and
[PR CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45472620646).
Review found an acceptance-only defect: the instrument expected an absolute
`current` link and its isolated fixture reproduced that mistake; the real
installer and updater require `releases/<version>` relative to the install
root. The corrected witness uses the canonical relative target and rejects
absolute or wrong targets. It also refuses a menu smoke with an unknown
version, incomplete/malformed outcome, or escape sequences under NO_COLOR
and TERM=dumb. The prior instrument checksum `0f282ee7c8bd0dd2bee0ba9ea2d44350d2c3ae437475aa90c32ce41facdb6ba6` is superseded;
the updated command above pins the corrected instrument. No application,
manifest, unit, launcher or dependency bytes change. Final remediation-head
CI and focused/full results are recorded independently in PR #445. Native
OCI acceptance remains NOT RUN / HOLD until the exact installed source is
witnessed on an explicitly approved disposable host. UX-05-F01 remains open.

### UX-02 accepted integration — November 24, 2026

**PASS — accepted and integrated for the scoped dashboard/console gate.**
This dated reconciliation supersedes the historical candidate HOLD and
unperformed-validation statements above, not their original provenance.

- Accepted base `d5e0e81b2a8f418511e75e04daa4fd04aff164f5`; exact reviewed
  head `4b44ad0a389f54c8c5370b9bc884f5bb0356e3e6`, tree
  `de2877fded700a8a3c03189456b83c0af3933bb5`.
- [PR #445](https://github.com/killer23d/VaultWarden-OCI/pull/445) was closed
  after administrator-authorized squash-equivalent integration. GitHub
  reports closed / merged=false; this is not a native GitHub squash.
  The accepted `v3` commit
  [8cbe7bd00131990420f5bb82e4b4211376b7d761](https://github.com/killer23d/VaultWarden-OCI/commit/8cbe7bd00131990420f5bb82e4b4211376b7d761)
  independently has exactly the accepted base as sole parent and the exact
  reviewed tree. The preserved baseline branch remains
  `03c3437b2191b052534718d94e2ce96f129c62aa`; default `main` remains
  `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`.
- Reviewed-head [push CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45474258129)
  and [PR CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45474271729)
  PASS 18/18. Focused 54/54 tests are included within the complete 662/662
  regression suite, not a separate rerun.
  [Integration CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45475850475)
  PASS 9/9 independently verified at the accepted integration SHA,
  including native Ubuntu 26.04 ARM64 CI.
- Operator-reported VM9 native witness: rc.18 from reviewed head,
  canonical ARM64 frozen manifest, six console exit/default-No cases PASS,
  56 immutable files unchanged, 13 installed units, dedicated storage,
  absent recovery guard, local-only zero-retention backup and healthy
  Vaultwarden/Caddy; Doctor without FAIL. Original protected receipt:
  `~/vwoci-acceptance/ux02-update-20261124T195242Z-K9hqOw/console-receipt.json`,
  reported SHA-256 `c0cda23e774a17100c70575a31f45cb744aad876bf93a0e1740e5354f69cbea2`.
  No independent retrieval of protected host JSON or broader recovery,
  provider, custody, production or failed-update live acceptance is claimed.
- UX-05-F01 remains OPEN, deferred to UX-05. A healthy snapshot does not
  resolve the earlier concurrency finding.

## UX-03 entry and A0 preflight (in progress; HOLD for live activation)

- Stage branch `ux/03-guided-installation` created from the accepted UX-02
  integration SHA above. Target `v3` only. No UX-03 executable change,
  candidate release, focused or regression run, PR or merge at this checkpoint.
- Operator-reported A0 on existing disposable `vaultwarden-oci-9-vnic`,
  Ubuntu 26.04 ARM64, verified exact rc.18 reviewed source, six safe native
  console cases, 56 immutable files, 13 units and canonical ARM64 frozen
  manifest. Dedicated ext4 UUID `0d043614-606c-4098-9617-1b1467155b6f`;
  recovery guard absent; healthy containers; Doctor PASS; local-only backup
  and both retention values zero. Status exit 0, automation overall PASS.
  Evidence `~/vwoci-acceptance/ux03-a0-20261124T214834Z-ouG6DF/console-receipt.json`,
  operator-reported SHA-256 `8a792945b3fb6f35a26978c83d112d1ba030864289b8a25a34e15c3e0cb56aa5`.
- A0 stopped with exit 2 HOLD because `vaultwarden-oci.target` was loaded,
  active and enabled rather than the harness's assumed isolated state.
  Existing-appliance integrity and health PASS; isolation was not proven.
  This is a harness prerequisite mismatch, not proof of an appliance
  failure or a newly installed UX-03 candidate. No automatic isolation,
  timer disablement, service restart, DNS write, storage mutation or reset
  is authorized by the A0 receipt. Existing scheduled behavior may continue;
  the health service independently wants the DNS synchronization service.
- UX-03 source development may use the accepted base without changing VM9.
  Before activation testing, separately establish the permitted host/source
  and mutation scope. Fresh-install live coverage requires an expressly
  approved blank dedicated-data host or separately authorized disposable
  reset; preserve the existing VM9 state by default. All UX-03 candidate
  validation is NOT RUN. Overall stage HOLD; no UX-04 or merge authorization.

### UX-03 A0R baseline reconciliation and first source slice

The administrator returned A0R exit 0 from disposable VM9. The prior A0
console receipt checksum was reverified, dedicated storage and absent guard
reconfirmed, runtime running/healthy for both containers, Doctor PASS and
automation PASS, status exit 0. The target is loaded, active and enabled;
all four timers are loaded, active/waiting and individually disabled;
their last triggers were recorded. All five scheduled services (including
independent DNS synchronization) were inactive/dead after successful
execution (Result=success, ExecMainStatus=0). Active timers via the enabled
target are normal for this already activated appliance.

Operator-reported evidence:
`~/vwoci-acceptance/ux03-a0r-20261124T215035Z-KizmmS`.
Baseline inventory COMPLETE/PASS, no automation or DNS mutation by the
script. Isolation and first-run activation NOT RUN. Do not disable the
target merely to satisfy the original A0 harness assumption; active
schedules can still execute while source development proceeds.

First source slice: permit omitted site arguments in ordinary terminal
setup via the existing authoritative setup parser, retain explicit/auto/
non-TTY/dry-run behavior and owner validation, and stop before generated
custody if config, encrypted secrets or a previous transient workspace
exists. No private identity deletion, replacement, or new storage
consent. Preserve existing setup, install, storage and recovery owners.
Change the project prerelease identity to rc.19 for the changed immutable
files only; upstream versions, digests and units unchanged. Add focused
mocked regressions and update installation documentation.

This is an incremental implementation checkpoint, **not complete UX-03**.
The state-derived post-install continuation, security/SMTP/Worker consent,
first-start/DNS/backup/automation sequence, dashboard/readiness integration
and exact-candidate native fresh-install acceptance remain outstanding.
Focused and complete regression execution, CI and live candidate
acceptance are NOT RUN at the time of this source commit; verify the
exact head externally. No merge or UX-04 authorized.

### UX-03 compilation remediation

[Initial candidate CI 45495586823](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45495586823)
failed Python compilation in three jobs due to invalid context manager syntax
in the new focused test file. Corrected in
`2d112cd656422e81c6e3c73dd5ccb17ca15c8681`.
[Fix-head CI 45496313578](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45496313578)
ran all 673 unit tests successfully (11 new focused tests included);
8/9 jobs passed including native ARM64 CI. Quality-unit failed the existing
release-neutral documentation audit on this record's baseline-branch wording,
not the tests. Corrected wording without relaxing the audit. The post-install
guide and its dedicated acceptance remain outstanding. Overall HOLD.

### UX-03 installed continuation remediation

The implementation adds the installed `vwctl guide setup` route and dashboard
discovery, using current authoritative status, Doctor, readiness, existing
credential and recovery-kit owners, invocation-bound Worker policy, DNS
publication and systemd. No workflow state database, new service, upstream pin
refresh or release publication. Project candidate identity remains rc.19.
A retained exact protected offline identity is exported with the recovery-kit
owner and cleaned only following verified export and explicit custody consent;
otherwise ambiguous custody is HOLD. SMTP transport and administrator mailbox
acknowledgment remain distinct. Origin and Worker policy must pass before
supported first start. The specific pre-start partial-runtime diagnostic is
not relabelled; post-start Doctor and trusted loopback HTTPS must pass.
A separate pre-activation gate excludes only the subsequent automation checks,
not genuine local foundation failures. DNS publication is explicit and bound
to the observed record under the existing owner lock; scheduled DNS writes
require separate activation consent. Remote publication/pruning are outside
the first-run guide. Existing activated appliances receive read-only readiness.

The documentation-only correction
`aefe5c0d747446c0116f55f80fadafe18b07e91c` passed
[CI 45497014803](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45497014803)
9/9. The integrated guide checkpoint
`47d19bc5a3250d1ea24edeb787af9b0a59cc35be` exposed obsolete
guidance/CLI assertions in
[CI 45497280289](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45497280289);
684 tests ran with one failure and three errors. Reconciled those tests to
the new supported guide and stricter first-start/activation sequence; added
mocked owner sequencing, cancellation, TLS, backup, DNS-plan and manual
Worker invocation drift regressions at
`db234a409682c08927070352a573303be85c5b44`.
Exact final-head focused/full test and CI conclusions must be independently
verified. Native first-run and activation acceptance are NOT RUN; the
existing activated VM9 baseline cannot substitute for a blank-host install.
No reset, deployment, merge or subsequent stage authorized. **HOLD.**

### UX-03 contract re-review before live acceptance

The explicitly supplied stage contract is Guided First-Run Installation and Safe
Activation; the older dependency planning table below is historical, not the
authority for stage numbering or acceptance. Exact reviewed head
`0f51be6fb7b9923545b85ed9e0c59f3bcad29154` passed 689 unit tests including
27 focused tests. Both native ARM64 CI jobs passed; the final Caddy integration
jobs were still pending at the time of this observation. See draft
[PR #446](https://github.com/killer23d/VaultWarden-OCI/pull/446) for current
exact-head CI and live gate updates.

Before the first native candidate install, re-review found three input/custody
gaps: final hostname validation could be deferred until after storage work,
nonpositive interactive disk indexes could select a different candidate, and
SMTP acceptance skipped explicit custody acknowledgment in initial setup.
The setup owner now validates the final hostname before storage, rejects
explicit ports including zero and out-of-range disk indexes; initial recovery
handoff requires explicit SAVED acknowledgment even after SMTP accepts the
verified ZIP. Focused tests cover these boundaries. Existing explicit/headless
forms and dependency, storage and recovery owners remain in place. Candidate
release identity stays rc.19 (no native rc.19 installation accepted yet).
Exact new-head tests and all required native fresh-install evidence remain
pending. No host reset, DNS cutover, merge or later stage authorized.

### UX-03 native installation and activation checkpoint

**Disposition: HOLD, live positive path passed; final acceptance outstanding.**

Accepted development base: `8cbe7bd00131990420f5bb82e4b4211376b7d761`.
Branch: `ux/03-guided-installation`; [PR #446](https://github.com/killer23d/VaultWarden-OCI/pull/446).
Reviewed and installed executable source: `cdd155a6406ffe3ff150446e7b8d6668c63caa99`
(rc.19); reviewed tree `76ead0a2793450cce70e2857dae64f31d34ddf2e`.
Exact source [push CI 45498187643](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45498187643)
and [PR CI 45498202585](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45498202585)
both completed successfully (18/18 jobs, 692/692 regression tests
including 30/30 focused methods). Both ARM64 compatibility jobs passed.
Executable source changes are confined to the guided setup/frontend,
existing CLI and dashboard routing, DNS/Worker consent seams, related
tests and release identity. No new service, state database, upstream
component/image pin or unit-file change. This checkpoint changes the
development record only; separately verify its integration CI and
source-equivalent runtime delta before any final review.

Operator-returned native acceptance evidence (not direct assistant host
access):

- VM9 A0/A0R verified prior appliance health, storage, custody boundary and
  immutable baseline; A2A `~/vwoci-acceptance/ux03-a2a-20261124T221654Z-xyBstk`
  passed 30 native focused tests and 8/8 real source terminal/headless
  checks, including omitted-site cancellation, invalid hostname,
  existing-custody refusal, latest-version default-No, headless dry-run,
  real root-disk refusal and missing headless site/recipient refusal.
  Existing appliance authority and runtime were not modified by that
  script. VM9 was subsequently terminated by the operator.
- VM10 A3/A3R `~/vwoci-acceptance/ux03-a3-20261124T223958Z-sSVSEx`:
  fresh Ubuntu 26.04 native ARM64 disposable host, exact source,
  independently identified blank non-boot volume, omitted site inputs,
  separate explicit format consent, dedicated ext4 UUID
  `bcc0bc7b-cb47-44d6-b688-663661eaa0b7`, dependency and immutable
  installation, validated encrypted credentials, verified encrypted
  recovery kit, SMTP acceptance, explicit SAVED acknowledgment and
  transient identity cleanup reported PASS. Initial setup exited 0;
  the wrapper exited 2 because the planned deliberate retained-key
  interruption was not performed. Do not repeat setup or recreate an
  offline identity to manufacture an interruption.
- VM10 A3B `~/vwoci-acceptance/ux03-a3b-20261124T224944Z-JeFLAo`:
  independent installed integrity and six actual console smoke cases
  passed (57 immutable files, 13 units); original recipient, operational
  identity, configuration/SOPS and fstab witnessed; no retained private
  identity workspace. Operator matched independently saved encrypted ZIP
  SHA-256 `473362b8556cb8d97f7a7af9cdbcc40e225af86fd3d409abc3ecc0a42aba56f8`.
  Real installed guide CUSTODY refusal and subsequent resumption passed,
  with unchanged authority and DNS. Real SMTP/mailbox acknowledgment,
  CrowdSec host INPUT-only setup, explicit Worker start and API-assisted
  current-invocation Fail Open readback, origin filtering and supported
  first start succeeded. Genuine partial pre-start runtime-path FAIL and
  Caddy SKIPs remained visible. Guide correctly held on initially
  unestablished loopback TLS; independent follow-up found trusted TLS
  and all local foundations PASS with schedules isolated and DNS unchanged.
  The wrapper's subsequent question assumed a PUBLISH prompt had appeared;
  it had not. No live PUBLISH refusal PASS is claimed.
- The operator then resumed the actual installed guide: verified custody,
  SMTP and trusted HTTPS; explicitly consented PUBLISH, BACKUP and ENABLE.
  DNS owner verified A-record readback; first verified encrypted local
  backup `recovery-20261124T230700Z-aa940088.vwrec`, SHA-256
  `e035bbfdd72191eb936f1cd58a92cbc97580360a030e07b33da158b7f2ac96b9`.
  Active enabled systemd target and four active target-managed timers,
  local-only policy and zero retention. Guide exit 1 correctly reported
  local readiness HOLD on automation.execution UNKNOWN. No premature
  activation or replay of healthy Worker/start observed.
- A4 read-only verification at 23:10 and 23:12 UTC:
  `~/vwoci-acceptance/ux03-a4-verify-20261124T231028Z-aw90BH/summary.txt`
  and `~/vwoci-acceptance/ux03-a4-verify-20261124T231209Z-fsoBbE/summary.txt`.
  Both returned identical SHA-256
  `1a5a5a2060225c4bfccbf7d77d5704e45f6cbc62565170c530aea1f82f547cf0`.
  Installed exact tree/units, dedicated storage, original authority,
  kit/first backup ciphertext and in-sync DNS PASS; 27 required checks
  PASS, automation.execution UNKNOWN, exit 2. Health and independent DNS
  have successful completion records; backup, maintenance and update
  check had not yet run. Later timer inventory confirms normal schedules:
  update check 2026-11-24 23:27:28 UTC, backup 2026-11-25 03:26:50 UTC,
  maintenance 2026-11-25 04:38:33 UTC, health repeating. Pending first
  executions are not observed defects. No forced timer/service start,
  clock change or weakening of readiness is authorized.

Remaining limitations: genuine scheduled completion/readiness evidence
pending; live retained-key interrupted export and explicit PUBLISH
refusal variants NOT RUN (automated negative-path coverage and actual
early refusal/resume are distinct evidence). No undoing custody, creating
a fake DNS mismatch, or silently relabelling these results as live PASS.
Existing filesystem adoption covered in automated tests, not a destructive
native populated-volume exercise. Public ingress/provider network proof,
offsite and restore evidence are not established by local readiness.
Reconcile outstanding mandatory validation with administrator; if they
require the specific unrun native variants, use a separately approved
isolated disposable environment. No source remediation indicated by the
reported scheduling/readiness behavior; no code or unit changes to
accelerate timers. Re-run existing A4 witness after natural scheduled
completion. Final stage receipt and explicit squash authorization remain
required. Preserved baseline/default branch unchanged; do not begin the
next UX stage.

### UX-03 A4 accelerated execution receipt

Operator explicitly authorized the temporary native timer schedule test on
disposable VM10. Source remains the installed rc.19 executable candidate
`cdd155a6406ffe3ff150446e7b8d6668c63caa99`. The preceding documentation-only
checkpoint `18404b12bb784239cdfd17d5f5243ac1dc064d15` passed both exact-head
CI runs ([push 45508446415](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45508446415),
[PR 45508460178](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45508460178)),
18/18 jobs independently verified.

Operator-returned acceleration evidence:
`~/vwoci-acceptance/ux03-a4-fast-20261124T232055Z-egA4He`.
Checksum-pinned paste-only script SHA-256
`ae5d3303a1808cd86bf7f9555af982f6a0d9f0895518a77841d26a4d6653196e`.
Original health/DNS schedules kept active; missing update-check, backup
and maintenance timers triggered their unmodified services sequentially
using individually scoped transient /run systemd timer drop-ins. Genuine
service completion records, Result=success and ExecMainStatus=0:
health and independent DNS 23:18:22 UTC, update-check 23:21:27 UTC,
backup 23:22:15 UTC and maintenance 23:22:34 UTC, 2026-11-24.
All temporary overrides removed; original timer definitions and
enablement restored. Before/after unit-definition witness hashes match:
`e6be75550449b3fbb778def750f0a4e0b7a7f82327d2281a24068188bbde8fe5`.
Wall clock unchanged. This establishes real timer-triggered execution
under authorized temporary test schedules, not natural daily calendar
execution; post-restoration calendar LastTrigger values need not equal
the captured transient trigger timestamps.

Final independent A4 read-only verification:
`~/vwoci-acceptance/ux03-a4-verify-20261124T232236Z-6JWo2x/summary.txt`,
operator-reported SHA-256
`fcc8d3e04c18bfba3b779d870bd8db27dd23b76de9f4be310a2cb2b5834d7230`.
Exact release, units, storage, authority, original ZIP and first backup
ciphertext checksums, in-sync DNS, all 28 required readiness checks and
five service completion records PASS. A4_VERIFY_EXIT=0,
A4_FAST_EXIT=0, ORIGINAL_TIMER_CONFIG_RESTORED=YES,
SYSTEM_CLOCK_CHANGED=NO. No direct assistant access to host artifacts
claimed. Native machine readiness and positive-path installation,
continuation and activation acceptance PASS. No further runtime changes
or repeated timer execution indicated.

**Native acceptance PASS; administrator test-scope decision recorded.**
Actual live PUBLISH refusal and deliberately interrupted retained-key
export variants remain NOT RUN; prior native early guide refusal and
observed-state continuation, normal custody cleanup, unchanged DNS
before explicit publication and existing automated coverage are distinct
evidence. Existing filesystem adoption and explicit-recipient handling
have automated coverage. The administrator explicitly accepted the
remaining live negative-path test limitations in lieu of further
native variants, based on existing automated coverage and completed
native acceptance. Do not undo successful VM10 custody or DNS solely
to manufacture missing variants. This decision is not production
deployment approval. No further native testing required under the
accepted scope.

Final CI review of the administrator's authorized documentation head
`3499dd5f87f30bf8629692620062c9aad07e1efe`: both quality-unit jobs
([push 45509581258](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45509581258),
[PR 45509592003](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45509592003))
passed 692 unit tests but failed the release-neutral documentation audit
on the literal preserved baseline branch name in this record. The
administrator's authorization was conditional on successful CI at that
exact head, so no merge was performed. Corrected the wording here and
recorded the scope decision without changing executable sources,
tests, version manifest, unit files or CI audit rules. Stage HOLD
pending successful CI for the corrected documentation head and
explicit renewed exact-head squash authorization. Preserve the
baseline and default branches; do not begin UX-04.

### UX-03 accepted integration verified at UX-04 entry — November 25, 2026

The final administrator-authorized reviewed head is
`129f59e396c1fcedfc853c502844befb103b9570`. The independently verified accepted
integration is `2126c845cb44322e8ae3ac5197d5de6c4210f5ff`, with exactly one
parent, `8cbe7bd00131990420f5bb82e4b4211376b7d761`. Its tree
`d5d322fefeb9d3f154f959bea8588f3eb4b53b4b` matches the reviewed head exactly.
[PR #446](https://github.com/killer23d/VaultWarden-OCI/pull/446) is closed and
contains the final accepted integration receipt. Its native merged flag is
false because the authorized integration used the equivalent single-parent
commit method. This final acceptance supersedes the earlier conditional HOLD.

Reverified [reviewed-head push](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45509798552),
[reviewed-head PR](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45509805495)
and [integration CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45510179390):
all nine jobs successful in each final run. The push success is attempt two;
retain the earlier intermittent packet-test failure as historical evidence.
The preserved baseline remains `03c3437b2191b052534718d94e2ce96f129c62aa`;
`main` remains `16dc4c82a57234f8de8b54aa709a8ef32831f4e6` and the default.
Native VM10 evidence and the two explicitly accepted NOT RUN variants above
remain scoped to UX-03. They do not waive UX-04 acceptance. VM9 is terminated.

## UX-04 guided backup, retention and recovery — candidate; HOLD for native acceptance

| Field | Evidence and boundary |
| --- | --- |
| Accepted base | `2126c845cb44322e8ae3ac5197d5de6c4210f5ff`; repository entry gate PASS before branching. |
| Development branch | `ux/04-guided-recovery`, created from the exact accepted base; targets `v3` only. |
| Release identity | `0.1.0-rc.20` for changed immutable content. All upstream component/image pins, CI, units and notification catalog unchanged. No tag or release publication. |
| Implementation head / PR | `5553c243d5ff30780b2b17de46d891dbeb1bc4ab`, tree `477f8ef797e4d18a3530062997ff0fc1bb89e6b3`, exactly matches the locally tested implementation tree; [draft PR #447](https://github.com/killer23d/VaultWarden-OCI/pull/447) targets `v3`. This subsequent documentation-only receipt does not embed its own SHA; its final exact head and checks are recorded independently in the PR/handover. |
| Scope | Reconciled backup submenu, protection/assurance history, local-only/offsite configuration, optional first backup, shared verification picker, restore impact and isolation, post-restore review, retention preview and measured storage estimates. |
| Changed owners | `dashboard.py`, `cli.py` and `update_cli.py` route to existing owners; `backup_guide.py` and `retention_guide.py` present review/consent. `offsite.py` retains one pipeline; `recovery_ux.py` retains identity/picker and recovery dispatch; `runtime.py` atomically saves only two retention settings; `recovery.py` shares its pure age selector with the preview. Manuals and bounded tests updated. |
| Architecture | No new service, scheduler, provider authentication implementation, recovery format or cryptographic owner. Backup consent is bound to the reviewed config; publication and retention retain their existing locked policy checks. Existing explicit CLI forms and machine outputs remain supported. |
| Focused tests | PASS: 62 new behavioral tests covering backup consent/drift/history, retention preview/save/refusal, guided verification/isolation and the read-only preflight instrument. |
| Regression tests | PASS: all 754 unit/bounded tests on Debian x86_64/Python 3.12.14. Compile, Bash parsing and existing CLI-help/documentation audits recorded in final PR evidence. Two initial failures were obsolete submenu-choice expectations; updated those tests to exercise the relocated cancellation and delegated verification paths, then all passed. |
| Isolated transition / installation | PASS: the existing instruments exercised actual accepted rc.19 base `2126c845cb44322e8ae3ac5197d5de6c4210f5ff` to the candidate, both successful adoption and simulated forward failure with candidate-owned coherent rollback. Candidate immutable installation verified 59 files and 13 units, exact content/modes/selection and the frozen AMD64 manifest. External host effects are simulated; this is not a native update, provider or restore witness. |
| CI | Implementation head: [push 45722260885](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45722260885) and [PR 45722274305](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45722274305), both attempt 1, completed/success with all nine jobs independently verified. Both quality logs confirm 754 tests/OK; existing historical and preserved-baseline update checks, native ARM64 CI and real crypto/Caddy/packet/security integrations passed. This later receipt must pass its own exact-head CI, recorded independently before review. No previous-stage CI is transferred. |
| Live acceptance | NOT RUN. First command is a read-only baseline for VM10, existing rc.19 source `cdd155a6406ffe3ff150446e7b8d6668c63caa99`, Ubuntu 26.04 ARM64, ext4 UUID `bcc0bc7b-cb47-44d6-b688-663661eaa0b7`. No candidate adoption or live mutation is authorized by this baseline. |
| Limitations | Local tests are isolated fixtures, not native/provider/restore evidence. New real offsite publication/readback, wrong identity/passphrase refusals, guided restore cancellation and populated-data restore remain mandatory pending live scope approval. No independent off-host custody or production claim. UX-05-F01 remains open and deferred. |
| Verdict | Implementation and scoped local/CI validation PASS; overall stage HOLD for mandatory native acceptance. The later receipt head also requires its own exact-head CI. No merge authorization. |
| Next action | Return the checksum-pinned read-only VM10 preflight receipt, then approve a concrete candidate adoption and grouped isolated recovery rehearsal. Do not begin UX-05. |

### Retention and restore safety decisions

The retention guide displays current observations and exact eligible filenames;
`CHANGE` and `SAVE` are explicit. Zero remains indefinite. Saving rechecks config,
inventory and time-based eligibility under the existing mutation lock, then
updates only the authoritative TOML policy. The guide never deletes an archive.
Remote scope remains flat, and automatic deletion remains after a successful
backup/readback with the newly verified artifact protected. A dormant remote
policy can be cleared to zero while local-only; enabling a new positive remote
policy requires an actual saved destination and preview.

Guided restore now requires disabled/inactive target, timers and optional Worker
boot re-arm, with all scheduled jobs including DNS inactive. It observes this
before final RESTORE and immediately before calling the unchanged transaction
owner. It prints supported systemd isolation guidance and never performs that
isolation, resumes automation or publishes DNS. Explicit restore forms retain
their supported contracts and caller-owned isolation responsibility. Post-restore
review includes recovered config/domain, exact remote, both retention values,
status, doctor, timers and known populated vault contents.

### Planned native groups — no result inferred

1. Read-only installed baseline and existing ciphertext/custody metadata.
2. Separately approved exact rc.20 adoption, immutable verification and local
   guided backup; preserve the original recovery identity and kit.
3. One uniquely isolated offsite folder: cancel before ENABLE, select/save exact
   destination, guided backup and actual systemd backup-service execution,
   independent ciphertext readback and bounded recursive discovery. Zero retention.
4. Correct and incorrect identity/passphrase, guided verification, non-TTY
   compatibility, safe cancellation and retention preview/refusal; no historical
   or production archive deletion.
5. Approved disposable populated-data guided restore, active-automation refusal,
   separately authorized isolation, final RESTORE cancellation and application,
   restored-policy, identity-cleanup and automation-boundary reconciliation.

Copy/paste one-shots acquire exact source and verify script checksums themselves;
manual file transfer is not required. Pasted receipts must contain no credentials,
private identities, passphrases or vault contents. Missing required evidence is
HOLD. Preserve previously accepted historical evidence without repeating an
expensive fresh installation merely to reconcile documentation.

### UX-02 representative terminal transcripts

These are captured from the actual renderer using synthetic read-model fixtures,
with plain output. They demonstrate presentation, not live host acceptance,
current provider protection, or off-host custody. No synthetic state was written
to an appliance. The menu below follows each outcome.

#### Operational

```text
 VaultWarden-OCI 0.1.0-rc.18 — Operations Dashboard
------------------------------------------------------------
 Outcome: OPERATIONAL
 required observed operations are healthy; external evidence is separate

 Availability: Vaultwarden running / healthy | Caddy running / healthy
 Security: edge PASS | CrowdSec PASS | admin protected
 Recovery: local current receipt age=2m | offsite LOCAL-ONLY (offsite disabled)
 Automation: PASS | boot persistent | execution success recorded
 Alerts: not configured | delivery unknown | SMTP configured
 Update: no stable project release is published (check age 0m)
 Host: storage ok; 10% used | reboot not required
 INFO: observed local evidence; public ingress and off-host custody need separate verification.
------------------------------------------------------------
```

#### Attention

```text
 VaultWarden-OCI 0.1.0-rc.18 — Operations Dashboard
------------------------------------------------------------
 Outcome: ATTENTION
 required automation is not healthy; persistent boot automation is not established; update check needs attention
 ACTION: Review Automation and alerts; Updates and maintenance.

 Availability: Vaultwarden running / healthy | Caddy running / healthy
 Security: edge PASS | CrowdSec PASS | admin protected
 Recovery: local current receipt age=2m | offsite LOCAL-ONLY (offsite disabled)
 Automation: FAIL | boot disabled | execution not established
 Alerts: not configured | delivery unknown | SMTP configured
 Update: update check stale/missing/invalid (check age 2d 0h)
 Host: storage ok; 10% used | reboot not required
 INFO: observed local evidence; public ingress and off-host custody need separate verification.
------------------------------------------------------------
```

#### Recovery Required

```text
 VaultWarden-OCI 0.1.0-rc.18 — Operations Dashboard
------------------------------------------------------------
 Outcome: RECOVERY REQUIRED
 a failed update requires coherent application recovery
 FAIL: update recovery is required; ordinary start and update apply remain blocked.
 ACTION: Advanced operations -> Recorded update recovery instructions.

 Availability: Vaultwarden stopped / none | Caddy stopped / none
 Security: edge PASS | CrowdSec PASS | admin protected
 Recovery: local current receipt age=2m | offsite LOCAL-ONLY (offsite disabled)
 Automation: PASS | boot persistent | execution success recorded
 Alerts: not configured | delivery unknown | SMTP configured
 Update: no stable project release is published (check age 0m)
 Host: storage ok; 10% used | reboot not required
 INFO: observed local evidence; public ingress and off-host custody need separate verification.
------------------------------------------------------------
```

#### Setup Incomplete

```text
 VaultWarden-OCI 0.1.0-rc.18 — Operations Dashboard
------------------------------------------------------------
 Outcome: SETUP INCOMPLETE
 stopped stack with unestablished setup foundations; intent is unknown
 ACTION: Setup and readiness -> Local readiness; complete the reported prerequisites.

 Availability: Vaultwarden stopped / none | Caddy stopped / none
 Security: edge WARN | CrowdSec WARN | admin WARN
 Recovery: local never verified receipt age=unknown | offsite LOCAL-ONLY (offsite disabled)
 Automation: FAIL | boot disabled | execution not established
 Alerts: not configured | delivery unknown | SMTP not established
 Update: update check stale/missing/invalid (check age unknown)
 Host: storage ok; 10% used | reboot not required
 INFO: observed local evidence; public ingress and off-host custody need separate verification.
------------------------------------------------------------
```

#### Common objective menu

```text
 Administrator objectives
  [ 1/s ] Setup and readiness
  [ 2/b ] Backup and disaster recovery
  [ 3/x ] Security and connectivity
  [ 4/a ] Automation and alerts
  [ 5/u ] Updates and maintenance
  [ 6/c ] Configuration
  [ 7/d ] Diagnose a problem
  [ 8 ] Advanced operations

  [ g ] Guided operations   [ e/q ] Exit
 Shortcuts: k credential kit; n email tests. Submenus: b back. Ctrl-C/EOF closes the console.
```

## 1. Fixed snapshot and complete repository structure

All source line references in this record refer to
[the accepted snapshot](https://github.com/killer23d/VaultWarden-OCI/tree/03c3437b2191b052534718d94e2ce96f129c62aa),
not a moving branch. Relative source links are navigation aids; use that snapshot
when reproducing line references. The baseline contains **165 tracked files**.
UX-00 adds this one record. The complete tracked-path inventory is in the appendix.

| Location | Baseline count | Responsibility |
| --- | ---: | --- |
| Root files | 10 | `AGENTS.md`, `README.md`, `LICENSE`, `.gitattributes`, `.gitignore`, `setup.sh`, `dashboard.sh`, `vwctl`, `versions.toml`, `email-providers.toml`. |
| `.github/` | 3 | One permanent CI workflow, bounded external-command retry helper, PR checklist. |
| `docs/` | 13 | Product/decision/development boundaries; install/configuration/operations/recovery/security/troubleshooting/token manuals; OCI administration; current and historical acceptance. |
| `reports/` | 1 | Existing three-layer validation policy. |
| `vaultwarden_oci/` | 40 | 39 standard-library-first Python modules including package initializer, plus installed dashboard shell. |
| `systemd/` | 13 | One target, eight service definitions including the notification template, four timers. |
| `tests/` | 85 | 69 `test_*.py` modules, 12 isolated integration/acceptance scripts, and four host-acceptance files (README plus three instruments). |

### Authoritative implementation owners

| Concern | Existing files / ownership |
| --- | --- |
| Public entrypoint and parsing | `vwctl`, `cli.py`, `operator_entrypoint.py`, `update_cli.py`; the latter routes to the correct specialized parser before storage/guard checks. |
| Human presentation and read models | `dashboard.py`, `dashboard.sh`, `operations.py`, `operator_output.py`, `operator_cosmetics.py`; presentation does not own transactions. |
| Setup and immutable installation | `setup.py`, `setup_frontend.py`, `install.py`; thin root `setup.sh`; no copied acceptance harness. |
| Dedicated volume | `storage.py`; device selection, root-family refusal, mount/UUID/marker proof and boot guards. |
| Configuration, runtime and Admin policy | `runtime.py`, `runtime_health.py`, `operator_settings.py`, `admin.py`; config rendering, lifecycle, bounded health settle, existing Admin-policy reconciliation and credential derivation. |
| Secret custody | `secrets.py`; one SOPS document and distinct operational/offline Age identities. |
| Backup, offsite, restore and kit | `recovery.py`, `offsite.py`, `recovery_ux.py`, `sevenzip_secure.py`; existing crypto/artifact/remote/consent owners. |
| Network and security | `edge.py`, `dns_publication.py`, `cloudflare_route_mode.py`, `crowdsec_worker_policy.py`, `crowdsec_boot.py`, `crowdsec_stop.py`; separate origin, host INPUT, DNS and invocation-bound Worker authority. |
| Notifications | `notification.py`, immutable `email-providers.toml`; closed provider catalog and bounded eligible SMTP fallback. |
| Updates and rollback | `update.py`, `update_appliance.py`, `update_candidate.py`, `update_controller_handoff.py`, `update_guard.py`, `update_recovery.py`, `update_status.py`, `update_unit_migration.py`, `update_versions.py`, `predecessor_transition.py`; exact candidates, durable guard, bounded handoff and coherent recovery. |
| Shared durability / package | `durability.py`, `__init__.py`; existing atomic publication primitives, not a new transaction framework. |

Python filenames in this table are under `vaultwarden_oci/`. Installed content is
defined by [install.py](../vaultwarden_oci/install.py):108–109,240–291:
`vwctl`, both immutable TOML manifests, the package and canonical `systemd/`.
Root `setup.sh` and `dashboard.sh` are checkout entrypoints; the installed dashboard
is `current/vaultwarden_oci/dashboard.sh`. Canonical installed launcher is
`/usr/local/bin/vwctl`. The source layout produces 56 immutable release files.

### Production administrator surfaces

The supported surfaces are first-run `setup.sh`, day-2 terminal `dashboard.sh`,
installed `vwctl`, the documented systemd target/services/timers, and the existing
administrator manuals. Vaultwarden's Web Vault and `/admin` remain upstream
application interfaces behind the existing Caddy protection; they are not an
appliance web dashboard or an additional persistent configuration authority.
Root's `rclone config` is the documented offsite-provider prerequisite, not a
second appliance backup owner. Recovery-kit email and notification tests are
explicit outbound actions; the local sanitized support archive is a separate
diagnostic artifact. Provider dashboards remain external administrative surfaces.

## 2. Public command, argument, mode and owner inventory

`vwctl:8-34` disables bytecode before imports, dispatches the bounded controller handoff, invokes `operator_entrypoint.main`, then runs handoff post-command processing. `operator_entrypoint.py:354-382` streams Compose build/start execution only for start/restart, wraps cosmetic output, delegates to `update_cli`, handles core `KeyboardInterrupt` (130 on safe cleanup; 1 if cleanup fails), then applies legacy Admin reconciliation and optional restart guidance. `update_cli.py:668-713` owns extended-command routing, storage/guard gates and help before those gates.

Do not inventory only `cli._parser()`. Production restore/recovery/kit are routed to **`recovery_ux._parser`**; update and host-upgrade use `update_cli` parsers; `install` uses `install._build_parser`. Base `cli.py:416-427,651-687` contains lower-level restore/prune grammar/dispatch that is shadowed by the supported `vwctl` route. Its apparent required identity/no-confirm grammar is not the public installed restore contract.

Forty externally callable leaf-command paths are listed below (including the low-level `install` administrative interface). No global `--json` or global `--yes` exists. All parser levels support `-h`/`--help`; no arguments and top-level help print normal help plus appended recovery/update/host-maintenance sections. `vwctl --version` prints project version; `versions` prints project/components/architecture/exact selected image refs. Normal operation paths are intended to run through installed `sudo vwctl`.

`[]` denotes optional input; alternatives in parentheses are mutually exclusive. Every row also accepts its parser's help flag. Unless specified otherwise, success=0; handled operational/permission/validation failure=1; parser usage failure=2. Cancellation exceptions are documented separately rather than implied as success.

| Public command and full public arguments | Interaction, output and mutation boundary | Existing authoritative owner / baseline source |
| --- | --- | --- |
| `config validate --file PATH` | Read supplied TOML; human PASS/FAIL, deterministic non-TTY | `cli.validate_config`; `runtime.parse_config`; `cli.py:396-400,546-559` |
| `config edit` | Validated temp candidate via VISUAL then EDITOR then nano; no explicit TTY requirement for editor itself; invalid/editor-failed candidate not committed; interactive post-edit restart/legacy reconciliation only with input+output TTY | `runtime.edit_config`, `runtime.py:401-447`; `operator_entrypoint.py:230-351` |
| `versions` | Read source-selected exact manifest and architecture image refs; human label/value lines; no JSON option | `cli._versions`; `update_cli._versions_command`, `cli.py:485-497`, `update_cli.py:627-643` |
| `start` | Explicit lifecycle action, storage and recovery guard gates, runtime health/security, lock; output progress; may build/start; no options/prompt | `runtime.lifecycle`; `cli.py:578-592`; `update_cli.py:695-712`; `operator_entrypoint.py:354-382` |
| `stop` | Explicit lifecycle stop, no outer dedicated-storage gate (allows safety stop); no options/prompt | `runtime.lifecycle`; `cli.py:578-592`; `update_cli.py:14,695-713` |
| `restart` | Explicit lifecycle action with same start safety gates; no options/prompt | `runtime.lifecycle`; same refs as start |
| `status [--json]` | TTY human dashboard; captured text stable base CLI; JSON aggregate schema 1; different exit calculations documented below | `operations.status_payload/status_command`, `runtime.status`, `operator_cosmetics.status`; `cli.py:593-617`, `operations.py:271-319`, `operator_cosmetics.py:53-109` |
| `logs [vaultwarden\|caddy] [--tail N]` | Default both containers, default tail=200, allowed 1..10000; raw Docker logs never color wrapped; invalid tail=2, any container retrieval error=1 | `runtime.logs`; `cli.py:408-410,631-643`; `runtime.py:960-968` |
| `doctor [--json]` | Read diagnostics; schema 1 `{overall,checks:[{id,status,message}]}`; actual installed wrapper inserts storage.dedicated; any FAIL=1, WARN/SKIP can be 0 | `cli.doctor_checks/doctor_payload`; `update_cli._doctor_command`; `cli.py:25-52,301-388`, `update_cli.py:15-22,604-624` |
| `backup [--remote REMOTE:folder]` | Noninteractive; one encrypted local snapshot then configured or one-invocation remote publish/readback; saved retention applied after successful verified backup; one-time override does not persist destination or prune that alternate remote | `offsite.backup` -> `recovery.create_recovery/apply_retention`; `cli.py:644-650`; `offsite.py:114-164`; `recovery.py:516,1257` |
| `restore [--file PATH\|--from-remote REMOTE:object] [--identity PATH] [--start] [--confirm RESTORE]` | No source opens TTY local/recursive-remote picker. Explicit source plus omitted identity opens TTY shared identity chooser. Non-TTY requires source, identity, literal confirmation. `--identity` or `--confirm` without source refused. Verified-source/impact display precedes mutation; TTY final consent follows preflight, while headless consent is supplied through the explicit flag. Default leaves services stopped; --start requests restart/health gate. Cancel=0 with explicit cancelled text | `recovery_ux.guided_restore`, `_offline_identity_for_command`, `_restore_approved`, `restore_remote_once`; final mutation `recovery.restore_recovery`; `recovery_ux.py:630-804,1131-1146,1185-1239`; `recovery.py:1042` |
| `recovery list [--remote REMOTE:folder]` | Local inventory plus explicit or configured remote; recursive remote subfolders; human table; no identity needed; no JSON; inspect history labels, not current decryptability claim | `recovery_ux.list_local/list_remote_points/print_inventory`; `recovery_ux.py:143-240,1250-1259` |
| `recovery verify (--file PATH\|--from-remote REMOTE:object) [--identity PATH]` | Required source; identity chooser if TTY omission, explicit identity required non-TTY; non-destructive application inspection but writes verification metadata and remote temporary download; no JSON; chooser cancel=0 | `recovery_ux.verify_local/verify_remote`; `recovery_ux.py:262-317,1152-1160,1260-1280` |
| `recovery offsite configure [--remote REMOTE:folder]` | When --remote is omitted, TTY lists existing root rclone remotes and asks for the folder. TTY requires literal ENABLE even with an explicit remote. Explicit remote required headless and constitutes selection; probes/prepares destination before atomic saved config commit; no separate scheduler | `offsite.configure`, `runtime.set_backup_remote`; `offsite.py:53-98`; `runtime.py:350-398` |
| `recovery offsite status` | Configured destination/retention/root rclone readiness; local-only is informational success, configured unusable destination is failure | `offsite.status`; `offsite.py:21-40`; `recovery_ux.py:1241-1249` |
| `recovery offsite disable [--confirm]` | TTY literal DISABLE when --confirm is absent; headless --confirm required; only saved destination removed, archives retained; declined prompt=0 | `offsite.disable`; `offsite.py:101-111` |
| `recovery prune --remote REMOTE:folder --keep-last N [--confirm]` | Explicit separate remote deletion plan; without confirm prints keep/delete only; confirmed invokes deletion; N must be at least 1; no age argument (saved age retention is config-owned) | `recovery.prune_remote`; `recovery_ux.py:1168-1171,1281-1293`; `recovery.py:1303` |
| `recovery-kit export [--offline-identity PATH] [--no-email]` | Credential ZIP, not .vwrec. TTY passphrase always required; omitted identity needs input+output TTY chooser. Explicit identity does not permit headless passphrase. Independent passphrase confirmation, AES-256/full-member verification, optional SMTP consent after verification; no JSON. Cancel identity chooser=0 | `recovery_ux.export_recovery_kit` + existing SOPS/7zip/SMTP owners; `recovery_ux.py:887-914,1023-1124,1173-1181,1295-1317` |
| `edge refresh` | Explicit external CIDR fetch/local fail-closed origin-policy update; no options or guided consent | `edge.refresh_origin_policy`; `cli.py:429-431,688-700`; `edge.py:457` |
| `dns status` | Current external public IPv4 and Cloudflare existing A record/proxy status; 0 only in-sync, 1 drift/operational failure; no JSON | `dns_publication.status`; `cli.py:433-438,701-711` |
| `dns update [--dry-run]` | Explicit one-existing-proxied-A-record update/readback; dry-run reports PLAN when change is needed or PASS if already current, with 0; no general DNS ownership and no implicit confirmation prompt | `dns_publication.update`; `cli.py:433-438,701-756` |
| `crowdsec setup` | Explicit package/config/security setup; no options/prompt; reports next invocation/Fail Open step | `edge.setup_crowdsec`; `cli.py:440-442,760-764`; `edge.py:992` |
| `crowdsec remediation-start [--auto-fail-open]` | Explicit single Worker invocation; opt-in experimental API field only when flag supplied; without flag next step human/API Fail Open; boot-disabled policy unchanged | `edge.start_remediation`, `cloudflare_route_mode.ensure_fail_open`; `cli.py:443-447,765-779`; `edge.py:1289` |
| `crowdsec ensure-fail-open` | Explicit experimental mutation/readback for exact currently managed Route/current invocation; no restart | `cloudflare_route_mode.ensure_fail_open`; `cli.py:448-451,780-789` |
| `crowdsec remediation-stop` | Explicit Worker stop, independently verifies process absence and Route cleanup before normalizing only expected upstream SIGTERM failure | `crowdsec_stop.stop`; `cli.py:452-455,790-799` |
| `crowdsec confirm-fail-open` | Operator records reviewed human Fail Open confirmation for current invocation; no automatic current provider-state proof claimed | `edge.confirm_fail_open`; `cli.py:457,811-814`; `edge.py:1331` |
| `crowdsec status` | Human CrowdSec doctor subset; any crowdsec.* FAIL=1 | `edge.doctor_checks`; `cli.py:458,821-826` |
| `crowdsec decisions` | Raw cscli decision stdout/stderr; 0/1 from owner result; outer storage gate exempt | `edge.crowdsec_decisions`; `cli.py:459,827-833`; `update_cli.py:709-710` |
| `crowdsec unban IP` | Explicit removal for one validated IP; no additional confirm; outer storage gate exempt | `edge.crowdsec_unban`; `cli.py:460-461,834-840`; `edge.py:1107` |
| `secrets validate` | SOPS custody/decryption/required fields/admin pairing; no secret output; human 0/1 | `secrets.validate_encrypted`; `cli.py:465-468,560-575` |
| `secrets edit` | Existing validated encrypted SOPS editing owner, independent from config; optional TTY post-edit reconciliation/restart | `secrets.edit_encrypted`; `cli.py:560-575`; `operator_entrypoint.py:230-351` |
| `notification test [--smtp]` | Sends one test via configured closed HTTPS provider or explicit direct SMTP; transport-labeled human result; no TTY required, no JSON | `operator_cosmetics.notification_test` -> existing `notification` transport owner; `operator_entrypoint.py:116-119`; `operator_cosmetics.py:198-241`; base fallback `cli.py:500-531` |
| `timers [--json]` | Target and four timer/trigger/auxiliary health; overall PASS=0 else1; JSON schema1; TTY cosmetic rendering keeps same authority | `operations.automation_snapshot/timers_command`; `operator_cosmetics.timers`; `operations.py:95-207`; `operator_cosmetics.py:112-139` |
| `support-bundle [--output PATH]` | Root-owned sanitized bounded tar.gz; default protected /run support dir; refuses overwrite; omits journal when exact secret redaction cannot be established | `operations.support_bundle`; `cli.py:477-478,621-628`; `operations.py:384-450` |
| `update check [--use-latest] [--json]` | Candidate discovery/freeze/preparation, no activation; normal no-stable-release is success with no candidate; use-latest without stable project release fails; public check does not persist timer history | `update_appliance.candidate_source/prepare_plan`; `update_cli.py:48-68,414-480` |
| `update apply [--use-latest] [--yes] [--rollback-identity PATH] [--json]` | Exact plan, recovery then immutable activation/health; TTY yes/no or --yes; JSON applying available plan requires --yes. No candidate/already active succeeds without mutation. rollback identity explicitly authorizes coherent post-start rollback; failed apply remains nonzero even if rollback succeeds | `update_appliance.apply_prepared`; `update_cli.py:445-534,280-367`; `update_appliance.py:685` |
| `update rollback --recovery-artifact PATH --recovery-sha256 HEX --previous-release NAME --candidate-release NAME --identity PATH [--yes] [--json]` | All identity/evidence flags required; explicit consent/--yes, JSON requires --yes; exact artifact/previous/current candidate coherence; successful rollback=0, cancellation=2 | `update_appliance.reconstruct_failure/coherent_rollback`; `update_cli.py:69-83,370-411`; `update_appliance.py:880` |
| `host-upgrade check [--json]` | **Mutates apt indexes** (`apt-get update`) then simulates conservative upgrade; root+mutation lock; do not classify read-only because its verb is check | `update_appliance.host_upgrade_check`; `update_cli.py:87-95,537-557`; `update_appliance.py:1199-1211` |
| `host-upgrade apply [--yes] [--json]` | Separate root host-package mutation, verified application recovery first, conservative apt upgrade; never reboots and .vwrec cannot undo packages/kernel; TTY confirm or --yes; cancellation=2 | `update_appliance.host_upgrade_apply`; `update_cli.py:558-601`; `update_appliance.py:1214-1229` |
| `install --source PATH [--use-latest]` | Low-level immutable-layout administration, not normal blank-host UX; required source, storage/guard gate; no auto confirmation prompt; inspect and retain but do not promote hidden bypass flags | `install.main/install_layout`; `install.py:493-540`; `update_cli.py:691-700` |

### Service and development forms

- `notify --event EVENT`: hidden service entrypoint; event regex `^[A-Za-z0-9_.@:-]{1,160}$`; invalid=2, provider absent=0 SKIP before secret/delivery, delivery failed=1; `cli.py:55,480-481,841-869`, `operator_cosmetics.py:244-283`. `systemd/vaultwarden-oci-notify@.service` delegates here.
- `dns update --timer`: hidden timer path; controlled transient retries/debounce, transient below threshold=0 WARN, lock contention=0 SKIP, structural/threshold failure=1; `cli.py:438,712-756` and `dns_publication.py`. Independent DNS service pulled in by health service. Do not expose --timer as a human choice.
- `update check --timer [--json]`: hidden persisted-check/notification form; `record_check` only reached by --timer paths; `update_cli.py:61,430-437,471-479,519-529`; `update_appliance.py:1157-1192`.
- `crowdsec boot-reconcile`: hidden opt-in oneshot boot service; owner `crowdsec_boot.reconcile`; `cli.py:456,800-810`, `systemd/vaultwarden-oci-crowdsec-boot.service`. Existing boot unit disabled by default; no automatic permission inferred.
- `crowdsec prepare-remediation` / `consume-start-token`: hidden package-service preparation/token consumption; `cli.py:462-463,815-820`; owner `edge`.
- `__update-candidate {prepare,activate} --versions PATH --render-root PATH` and `__update-candidate stop`: private exact candidate subprocess interface, no normal help (`update_candidate.py:400-430`, `update_cli.py:670-673`).
- `update {check,apply} --source PATH`: hidden source fixture/development form, not arbitrary public release version picker (`update_cli.py:53`).
- `install --root PATH --skip-host-check --skip-systemd-reload`: hidden isolated testing/development controls (`install.py:497-499`), not production safety bypass directions.

### Setup grammar and custody modes

Canonical frontend `setup.sh` requires root before dispatch, resolves its own checkout, unsets `PYTHONPATH`, invokes `/usr/bin/python3 -B -E -m vaultwarden_oci.setup_frontend` (`setup.sh:1-14`). This entrypoint already suppresses bytecode. `setup_frontend` uses `setup._parser()` for custody and latest decisions rather than independently inspecting argv (`setup_frontend.py:67-108`).

Complete installation syntax:

`setup.sh install --domain DOMAIN --url HTTPS_URL --email EMAIL [--data-device DEVICE] [--data-mount /var/lib/vaultwarden-oci] [--offline-recipient age1...] [--accept-existing-filesystem] [--confirm-format] [--auto] [--use-latest] [--dry-run]`

- Domain, URL and email required. Mount has a parser option but any noncanonical mount is rejected; one storage authority remains (`setup.py:207-227,374-380`).
- Explicit data-device required with --auto or non-TTY; interactive non-auto may display storage inventory/select candidate. `q` returns handled SetupError/1. `--auto` never guesses a disk.
- Blank-device formatting and reuse of existing filesystem remain separate affirmative controls under `storage.provision`; flags above must not become implicit because a new guide selected the device.
- Terminal stdin plus no explicit offline recipient allows transient root-only offline identity generation (including --auto). Fully headless path cannot generate custody; existing public recipient required before storage mutation. Explicit recipient remains authoritative in split, equals and argparse-supported abbreviations. --dry-run never generates identity (`setup_frontend.py:83-90`; `setup.py:396-407`).
- --auto does not imply --use-latest. A successfully parsed --use-latest request always displays the latest warning; manual non-auto stdin-TTY has yes/no confirmation (decline/EOF=2). Auto/non-TTY explicit flag proceeds with warning (`setup_frontend.py:93-108,213-215`).
- Dry-run validates host/device/recipient then returns 0 and no filesystem/package/config/secret/systemd mutation; do not infer installed state (`setup.py:392-406`).
- Setup returns 1 on handled owner failure. Successful install without generated-custody flow returns 0 plus next actions. Generated-custody success requires external-credential completion, complete ZIP verification, SMTP handoff or explicit SAVED acknowledgement, then exact transient key cleanup; handoff failures retain/report a completed protected identity if still present; failed generation/recipient derivation instead cleans its incomplete workspace (`setup_frontend.py:208-291`).
- Frontend also retains `setup.sh recovery-kit export [--offline-identity PATH] [--no-email]`, delegated to same recovery_ux parser/owner (`setup_frontend.py:211-212`); this is not a second kit implementation.

### Machine output, exits and compatibility

1. **Human/captured/JSON status are different interfaces.** Captured/non-TTY `status` is base CLI and returns0 for runtime running/stopped unless notification state is failure or any result from `edge.doctor_checks` is FAIL; otherwise1 (`cli.py:593-617`). TTY `status` uses dashboard renderer and `_status_exit_code` checking runtime running/stopped, notification failure and the **edge-only** aggregate (`operator_entrypoint.py:107-115`; `operator_cosmetics.py:53-109`). JSON status returns1 for doctor overall FAIL or automation overall FAIL; it does not directly use runtime overall for exit (`operations.py:271-319`). Thus inactive automation can render FAIL yet human status return0; JSON1 accurately represents unavailable automation, not necessarily runtime failure. A CrowdSec-only FAIL can also yield TTY0 vs captured1/JSON1 because the cosmetic boundary omits `crowdsec.checks`. Audit-only characterization below confirms this. Do not silently normalize these exit codes during presentation work; preserve machine/systemd contracts and explicitly scope any later corrective contract change.
2. `doctor [--json]` aggregate fails only if a check FAILs; WARN and SKIP remain nonfailing. Installed routing registers 27 stable IDs (26 base IDs plus storage.dedicated). Preserve IDs/status vocabulary/schema1 and storage ordering. Source `cli.py:25-52,382-388`, `update_cli.py:15-22,604-624`.
3. JSON surfaces: status, doctor, timers, update check/apply/rollback, host-upgrade check/apply. No recovery/backup/DNS/notification/support/versions JSON flags exist. JSON disables color and cosmetic guidance; logs are never recolored (`operator_entrypoint.py:88-105,152-155`). `NO_COLOR` and non-TTY behavior remain respected by existing UI classes.
4. **Update apply JSON may emit multiple JSON objects**: plan stdout first, then applied result stdout, or error stderr. Do not promise one whole JSON document (`update_cli.py:466-516`). Rollback and host-upgrade emit result objects; guard/storage/operational errors emit schema1 error objects to stderr. Post-state failure returns1 even when coherent rollback succeeds, with explicit rollback_attempted/rollback_succeeded booleans (`update_cli.py:256-367`).
5. Cancellation baseline is inconsistent but deliberate behavior must be inventoried: restore, verify, kit chooser and offsite prompts return0 with cancelled text; update/rollback/host-upgrade denied prompt or required --yes absence=2; setup latest cancellation=2; setup storage cancellation=1. Parser errors also2; core KeyboardInterrupt caught by operator_entrypoint=130 (cleanup failed=1). These values cannot alone prove execution completed. See exact command owners above. Recovery crypto/metadata should not be recorded as verified upon cancelled restore.
6. Help routes execute before storage and recovery-required gates (`update_cli.py:674-693`) and must remain usable on broken hosts. Low-level install exists but top-level help's appended sections do not advertise it. Most unknown arguments hit argparse=2; doctor installed path hand-parses `--json` in `_doctor_command` rather than parsing all args, so do not overstate universally strict parser behavior.
7. Read-only sounding operations are not all mutation-free: host-upgrade check refreshes apt indexes; recovery verify records verification history; offsite configure may create remote directory; update timer check persists state and can send mail; support bundle writes an archive. New guide prerequisites/consent must accurately describe those boundaries.
8. Guard is checked for start/restart/restore/install/update apply/host-upgrade apply; no current aggregate status/doctor guard field exists. Do not duplicate guard loader or clear guard from the UI (`update_cli.py:128-171,445-455,558-561,695-696`).
9. `operations` already includes independent DNS service in health timer auxiliary diagnostics and counts its genuine failure (`operations.py:24-26,125-162`; `tests/test_operations.py:114`). A plan must not claim DNS service diagnostics are wholly absent. Separate readable DNS state and boot-rearm detail may still be missing from dashboard; boot service is not in the four timer list.
10. A normal public manual update check does not refresh persisted dashboard history because recording is --timer-only. Existing snapshot has check age/stale fields, but inspection/freshness presentation must not turn stale last-known data into current protection (`update_status.py:10,22-45`, `update_cli.py:430-437,471-479`).

### Stable installed doctor IDs

Source: `cli.py:25-52` plus installed wrapper insertion `update_cli.py:15-22`.

`host.os`, `host.architecture`, `config.toml`, `versions.toml`, `runtime.docker`, `runtime.compose`, `runtime.paths`, `storage.dedicated`, `secrets.custody`, `secrets.decrypt`, `notification.catalog`, `notification.provider`, `notification.api_secret`, `notification.smtp_fallback`, `notification.last_delivery`, `edge.caddy.trusted_proxy`, `edge.admin.protection`, `edge.caddy.health`, `edge.cloudflare.cidrs`, `edge.cloudflare.iptables`, `crowdsec.engine`, `crowdsec.hub`, `crowdsec.firewall`, `crowdsec.cloudflare`, `recovery.local`, `recovery.offsite`, `recovery.rclone`.

## 3. Existing dashboard compared with supported CLI

Entrypoints: repository `dashboard.sh` (lines 4–8), installed `vaultwarden_oci/dashboard.sh` (4–8), both execute `/usr/bin/python3 -P -m vaultwarden_oci.dashboard` using release-relative `PYTHONPATH`, with `PYTHONHOME` unset and user site disabled. `main()` supports only `-h`/`--help`; unknown args exit 2; non-root exit 1; q/e, EOF, Ctrl-C exit 0 (`dashboard.py:396–438`). There is no TTY-required check beyond root; non-TTY EOF is handled as normal exit. Dashboard has no independent mutation owner; subprocesses call `vwctl`. Main menu has nine categories and number/letter shortcuts (382–417).

| Current menu | Exact current actions | Source |
|---|---|---|
| Stack | `start`; `stop` after dashboard y/N; `restart`; `status` | `dashboard.py:260–266` |
| Diagnostics | `doctor`; `logs vaultwarden --tail 200`; `logs caddy --tail 200`; direct bounded `journalctl`; `support-bundle` | `dashboard.py:269–276`, `212–233` |
| Backup & Recovery | `backup`; one-time `backup --remote <typed REMOTE:path>`; `recovery list`; `recovery verify --file <typed path>`; `recovery verify --from-remote <typed object>`; guided `restore`; `recovery offsite configure`; `recovery offsite status`; `recovery offsite disable --confirm` after dashboard y/N | `dashboard.py:279–299` |
| Security | `doctor`; `crowdsec status`; `crowdsec decisions`; `crowdsec unban <typed IP>`; `dns status`; `dns update --dry-run`; `dns update` after y/N; `edge refresh`; `crowdsec remediation-start`; manual `crowdsec confirm-fail-open` after explanation and y/N | `dashboard.py:302–339` |
| Config & Secrets | `config edit`; `config validate --file /etc/vaultwarden-oci/config.toml`; `secrets edit`; `secrets validate` | `dashboard.py:342–348` |
| Recovery Kit | `recovery-kit export`; same with `--no-email` | `dashboard.py:351–357` |
| Email & Notifications | `notification test`; `notification test --smtp` | `dashboard.py:360–364` |
| Updates & Host | `update check`; `update apply`; both with explicit `--use-latest`; `host-upgrade check`; `host-upgrade apply` | `dashboard.py:367–375` |
| Automation | `timers` only, no mutation | `dashboard.py:378–379` |

All current menu command routes still exist. There is no source-grounded case for deleting an entry because its CLI command was removed. Manual Fail Open confirmation is still a supported fallback, not an obsolete action. No private systemd or updater subcommand should be promoted to a general menu merely for parity.

### Missing discoverability / presentation revision candidates

- `versions` has no dashboard action, although update header exposes only project version. Expose exact versions in diagnostics, not every component pin on the home view.
- `crowdsec setup`, supported controlled `crowdsec remediation-stop`, opt-in `crowdsec ensure-fail-open` and `remediation-start --auto-fail-open` are absent. Map to `edge.py`, `crowdsec_stop.py`, `cloudflare_route_mode.py`; distinguish API readback from manual attestation and explain the undocumented provider field. Preserve explicit consent.
- `update rollback` has no guided dashboard entry; any entry must use the existing recorded failed-update owner and exact artifact/previous/candidate binding, not generic rollback or clear-guard controls.
- `recovery prune --remote --keep-last [--confirm]` is absent. Keep destructive pruning in an advanced, explicit preview/confirmation workflow; do not make it routine housekeeping or duplicate retention logic.
- `recovery list --remote` is absent as an inventory shortcut (remote guided restore already exists). `restore --start` is not offered by the current dashboard, which calls plain `restore`; preserved default is stopped after restore, not an implicit restart. Explicit CLI file/identity/confirm options need not all become menu fields.
- Supported automation activation and opt-in Worker boot service are documented systemd operations, not dashboard actions; absence is a UX opportunity, not permission to create a scheduler or auto-enable services. Owner remains systemd. `crowdsec boot-reconcile` is an internal service command, not the toggle.
- Notification provider selection/configuration is available through existing config/secrets edits, not a special guided screen. Do not create a new provider catalog.
- Recovery verification requires typed local/remote paths in its menu actions despite an existing recovery picker. Reuse `recovery_ux` where needed rather than reproducing key/ZIP handling.
- Top-level "Rclone", security engine/hub/firewall/worker breakdown, "Stack", and raw systemd phrases expose implementation details to the junior administrator. Keep these available in drill-down; home view should prioritize availability, recovery freshness/policy, security blockers and next action.
- "Cloud mirror"/"saved offsite mirror" labels are unconditional even in local-only mode; "Disable scheduled offsite" also affects manual backups because one saved remote controls both. Clarify policy scope.
- `--use-latest` is a supported expert override, but equal prominence next to the recommended stable update path is unnecessary. Keep accessible with existing freeze/warning/confirmation semantics.
- "Doctor" and "Security doctor" execute the same complete diagnostic command. Label purpose/context rather than implying separate health algorithms.
- Support-bundle creation writes a local sanitized artifact; notification tests send real mail; host-upgrade check refreshes apt indexes. Guided explanations should state those effects rather than call all of them read-only.

## 4. Confirmed source findings

These are baseline findings, not fixes. Tests that characterize a defect do not
prove it has been corrected. No actual installed release switch, live guard
injection or provider operation was performed in this audit.

### F1 — Release-local command bypasses installed launcher: CONFIRMED

`dashboard.py:11–12,46–52` resolves one release root at import and always executes
that release's `vwctl`. The canonical launcher is `/usr/local/bin/vwctl`
(`install.py:33–45`); the bounded update-controller handoff may temporarily route
only update commands to an exact staged target (`update_controller_handoff.py:267–419`).
Calling the selected release directly bypasses that launcher. An isolated mock
confirmed the dashboard's dispatched path. The implemented historical handoff is
specifically bounded to dev.16 → dev.17; no active rc.16 handoff was observed.

Future change: correct installed-context dispatch in the existing entrypoint,
preserving source-checkout use and hostile PATH/PYTHONPATH defenses. Existing
handoff/source-checkout tests remain authoritative; no second update dispatcher.

### F2 — Dashboard retains old code after selection changes: CONFIRMED SOURCE RISK

The fixed path above and long-lived loops (`dashboard.py:244–257,418–431`) survive
an update or restore. `_status()` refreshes data through that same executable;
it does not reload imported presentation code. Source-local version loading
(`update_status.py:31–37`) can also show the old identity. There is no selection
comparison or re-exec. This is source-grounded risk, not a live switch result.
Later fixtures must cover selection change, handoff and failed update together;
changing only the subprocess path does not refresh the dashboard module.

### F3 — Dashboard can write immutable-release bytecode: CONFIRMED AND REPRODUCED

Both dashboard shells use `/usr/bin/python3 -P` without `-B` or bytecode
suppression (each shell:4–8). `vwctl:8–15` suppresses its own imports only.
Installed 0555/0444 modes (`install.py:253–262`) do not prevent root writes.
In an isolated writable copy of the installed file set, with inherited bytecode
suppression/cache-prefix removed, dashboard `--help` exited 0 and created two
files: `__init__.cpython-313.pyc` and `dashboard.cpython-313.pyc` under `__pycache__`.
The dashboard shell used native `/usr/bin/python3` 3.13.5; the test driver used
Python 3.12.14. No appliance tree was touched.

Expand existing `test_immutable_vwctl_bytecode.py` and `test_dashboard_install.py`
coverage in the authorized entrypoint stage. Current dashboard installation/help
coverage does not assert before/after tree integrity.

### F4 — Command return code becomes an invented outcome: CONFIRMED

`dashboard.py:199–209` prints successful completion for every exit 0 and failure
for every nonzero exit. Existing restore/key/verify/kit cancellation returns 0
(`recovery_ux.py:714–804,1196–1310`); offsite configure/disable can also decline
without error (`offsite.py:53–111`). Update/rollback cancellation instead returns
2 (`update_cli.py:382–387,492–497`). An isolated mock of a zero subprocess result reproduced the success footer;
the cited owner paths establish that cancellation can return that same code. Existing owner cancellation tests protect no-live-mutation,
not this dashboard footer.

Preserve those CLI codes and owner messages. The smallest initial correction
should stop asserting mutation completion from exit status alone. Any richer
outcome presentation must use existing owner context, not regex-parse prose or
introduce a workflow state engine.

### F5 — Historical offsite receipt looks like current protection: CONFIRMED GAP

`recovery.status_rows():1331–1347` labels a stored verification timestamp as
verified; `operations.py:237–245` adds age/staleness; `dashboard.py:107–114,162`
displays that receipt without saved-policy/destination matching. A recent record
can therefore remain green after offsite disable or destination change. The
isolated receipt-rendering probe confirmed this missing context.

Other owners already tell the truth: `recovery.doctor_checks():1358–1382` labels
disabled publishing/prior success as historical, and `offsite.status():21–40`
shows saved policy. Reuse those authorities. Distinguish local-only, configured
but unverified, latest successful publication, historical, stale and unknown;
retain history and avoid remote probes on every redraw. Receipt age is not
independent proof of current custody or disaster recoverability.

### F6 — Stale update history outranks the stale warning: CONFIRMED AND REPRODUCED

`update_status.py:10,22–45` marks persisted checks stale after 48 hours.
`dashboard.py:183–194` prioritizes error/available/availability-reason before that
flag. A 199900-second-old no-stable-release reason rendered without a stale label
in the isolated probe, even though its age was shown. Old candidate availability
has the same precedence problem.

Manual `update check` does not refresh this persisted timer history; recording
is restricted to `--timer` (`update_cli.py:430–437,471–479,519–529`). Label the
evidence source and freshness truthfully. Do not silently add persistence to a
public check merely to change presentation. Current setup guidance also claims
manual checking seeds the snapshot (`setup_frontend.py:204`), which disagrees with
this persistence boundary. Existing fresh-state tests do not cover stale-reason
precedence.

### F7 — Recovery-required guard is not surfaced in the read model: CONFIRMED

`update_guard.py:10,83–120` owns the protected guard; `update_cli.py:128–171`
supplies fail-closed refusal and exact recovery guidance. Start/restart/restore/
install/update apply/host-upgrade apply are gated. Current operations status,
doctor and dashboard do not expose this state (`operations.py:271–319`,
`cli.py:370–379`, `update_cli.py:604–624`, `dashboard.py:146–196`). Blocking exists;
the missing part is explaining it before an attempted mutation.

A future read-only view must reuse the guard loader and preserve permission/
corrupt-state errors as blocked or unknown. Never offer UI guard clearing or
arbitrary old-code selection. Keep guard, interruption and coherent-rollback
tests intact.

### F8 — DNS and CrowdSec boot diagnostics: PARTLY CONFIRMED

Dashboard and support-bundle journal allowlists omit both
`vaultwarden-oci-dns.service` and `vaultwarden-oci-crowdsec-boot.service`
(`dashboard.py:212–233`, `operations.py:356–375`). The home view lacks distinct
DNS and boot-rearm outcomes. However, DNS **already is** a health-timer auxiliary:
`operations.py:24–25,125–158` propagates its actual failure, and the Security menu
already offers DNS status/dry-run/update. Do not describe DNS diagnostics as
wholly absent or propose another scheduler.

The opt-in boot unit is a one-shot, not a fifth required timer. Its intentional
disabled state must not become a failure. Preserve boot-disabled package Worker,
`Restart=no`, no automatic retry and fresh invocation/Fail Open proof. Relevant
tests include DNS publication, operations automation and CrowdSec boot/stop.

### F9 — Status modes differ; one discrepancy needs separate review: CONFIRMED

| Mode | Existing exit calculation | Source |
| --- | --- | --- |
| Exact TTY `status` | 0 for running/stopped runtime, no notification failure and no FAIL in `edge.checks`; aggregate doctor/automation does not determine exit. | `operator_entrypoint.py:107–115`; `operator_cosmetics.py:53–76,104–109` |
| Captured/non-TTY `status` | 0 for running/stopped runtime unless notification or any `edge.doctor_checks()` result fails; that function also includes CrowdSec. | `cli.py:593–617` |
| `status --json` | 1 if aggregate doctor or automation is FAIL, otherwise 0; this is not a general Boolean of every displayed field. | `operations.py:316–319` |

Tests explicitly preserve the human versus aggregate doctor/automation difference
(`test_operator_cosmetics.py:33–48`, `test_operations.py:200–211`). Separately,
the TTY function omits `crowdsec.checks`: a mocked CrowdSec-only failure produced
TTY=0, captured=1, JSON=1. That is a **potential defect confirmed by audit**, not
an approved intentional exception or previously covered regression contract.
No status exit was changed here. The health service uses captured plain status
(`systemd/vaultwarden-oci-health.service:13`), so substituting aggregate JSON
would alter its failure boundary. Preserve visible genuine FAILs and explicitly
scope any later exit correction.

## 5. Existing guided workflows and reusable presentation

| Existing presentation/guided responsibility | Current owner / reusable entrypoint | Preservation and extension boundary |
|---|---|---|
| Dashboard home/status, menu, bounded command screens | `dashboard.py:16–34` Style; `_menu`, `_confirm`, `_command_screen`, `draw_header`, `draw_status` | Keep presentation only; improve truthfulness/routing and outcomes without moving mutation code here |
| Shared operator label coloring / NO_COLOR / no non-TTY ANSI | `operator_output.py:23–63` and `operator_entrypoint.py:88–104` | JSON and raw application logs remain unmodified; no-output parsing state machine |
| Human status and timers | `operator_cosmetics.py:53–139`, operations authoritative snapshot | Preserve known exit boundaries and target-owned activation; keep detailed failures available |
| First-run choices, setup latest warning, generated offline custody, config/secrets completion, off-host handoff | `setup.py:43–53`, `207–227`, `374–425`; `setup_frontend.py:67–123`, `134–205`, `208–278` | Same authoritative setup parser; generated key volatile/root-only; explicit recipient preserved; headless recipient required before mutation |
| Secure offline key chooser (hidden paste, path, local recovery kit, explicit encrypted kit path), cleanup | `recovery_ux.py:546–651` | Reuse exactly for guided recovery/verification/kit export; never argv/env secret passphrases or persistent offline key |
| Recovery inventory, local/remote validation, exact artifact final consent | `recovery_ux.py:143–240`, `262–349`, `654–804` | Verify before live mutation; cancellation no recording/live changes; explicit non-TTY `--identity` and `--confirm RESTORE` remain |
| Offsite setup/disable and policy notices | `offsite.py:21–111`; `recovery_ux.py:689–711` | Config saved remote owns every scheduled/manual backup; one-time override remains per invocation; retention remains existing owner |
| AES-256 recovery kit complete verification / optional SMTP | `recovery_ux.py:887–1124` and shared chooser | Separate from .vwrec; passphrase never argv/env/file/email; truthful local-kit versus email acceptance; no off-host custody proof invented |
| Validated config/secrets edit, legacy Admin reconciliation, restart offer | `runtime.py:411–448`, `secrets.py`; `operator_entrypoint.py:207–351` | One TOML plus encrypted SOPS; deferred/restart-failed outcomes distinct; secrets value redaction |
| Lifecycle progress and interrupt cleanup | `operator_entrypoint.py:18–85`, `354–382` with runtime lifecycle owner | Cleanup only if compose lifecycle actually started; exit 130 on safe interruption; no blanket stop from read-only interrupted UI |
| Stable/latest update explanation, explicit apply, failed-update recovery, separate Ubuntu packages | `update_cli.py:25–45`, `212–253`, `280–400`, `445–601`; underlying `update_appliance.py` / `update_recovery.py` | Reuse prepared transaction/rollback owners; pre-update recovery; exact pins; no blind downgrade; host changes outside application rollback |
| First-start/doctor/automation next actions | `operator_entrypoint.py:125–205` | Guidance does not enable automation itself or suppress genuine errors |
| Notification test/context | `operator_cosmetics.py:149–283`, `notification.py` | Closed catalog and bounded fallback; real delivery acceptance versus independently received mail distinguished |

Color-label helper duplication exists across `setup.UI`, `recovery_ux.UI`, and `update_cli.UI`, with `dashboard.Style` and `operator_output.ColorizingWriter` serving different formatting needs. A very small shared label/color helper is justified only when a later concrete change removes real duplication. This does not justify a workflow framework, general repair system, or new state owner.

## 6. Safety boundaries and command-owner mapping

The complete command table above identifies dispatch owners. These cross-cutting
boundaries determine what a future guide may orchestrate and what must remain in
the existing implementation.

| Boundary | Existing authoritative behavior / baseline source | Regression evidence |
| --- | --- | --- |
| Setup / config / custody | `setup_frontend.py:208–291` delegates installer and kit owners; `setup.py:390–411` refuses missing headless custody before provisioning. One config TOML/SOPS document; operational and offline identities remain distinct. | Setup-auto/storage/templates/SOPS tests; G1 scoped host evidence. |
| Dedicated storage | `storage.py:72–91,130–167,227–263` rejects boot family, verifies mount/UUID/marker/root separation and requires explicit format/adopt; no root fallback. | Storage/setup and both host-instrument test suites. |
| Immutable files / mutation lock | `install.py:108–109,204–291,387–424` owns installed file identity/modes and lock inode. `cli.py:240–257` owns nonblocking flock. UI must not add a competing lock or patch installed files. | Install, immutable-entrypoint, handoff/source-identity and lock tests. |
| systemd lifecycle / schedule | Thirteen canonical units; target activates four timers. Lifecycle has protected RuntimeDirectory, installed start/stop and bounded startup. Backup runs through the real unit sandbox with root rclone configuration access. | Systemd-runtime, operations and target tests; G5 service/timer evidence. |
| Independent DNS / local health | Health pulls in a separate DNS service; DNS `update --timer` has its own failure notification. `dns_publication.py:315–367,405–431` updates only one existing proxied A record, independently reads back, and debounces only transient errors. | DNS and automation tests; G5 no-change DNS/native health timer. |
| Origin / CrowdSec / Worker | `edge.py:880–1097,1393+` separates Docker origin filtering from nftables host INPUT. Worker policy/Route owners bind local decisions and Fail Open to the current invocation. `crowdsec_boot.py:23–74` adds only the explicit one-shot rearm; controlled stop proves process/Route cleanup. | Edge/firewall/Worker/route/boot tests plus package and packet integrations. |
| Recovery / publication | `recovery.py:673–715` refuses collisions, uses non-destructive publication and independently reads back ciphertext. `1042–1123` decrypts, verifies offline SOPS/manifest/SQLite/targets and stages before lock/stop/promotion. Publication never uses sync; configured positive age retention runs afterward, while explicit CLI pruning retains its own plan/confirmation. | Recovery, offsite, UX and real temporary crypto integrations; G3/G4 scoped host evidence. |
| Recovery kit / notification | `recovery_ux.py:887–1124` owns separate AES ZIP and passphrase/custody/email sequence. `notification.py:831–878` uses the closed provider catalog and eligible bounded SMTP fallback. Direct SMTP alone does not enable operational alerts. | Kit/prompt/SMTP-owner, notification/security/support-redaction tests and ZIP integration. |
| Update / guard / coherent rollback | `update_appliance.py:685–877` durably verifies recovery and guards before pointer/unit changes; possible mutation or interruption quarantines rather than blindly downgrading. `880–1048` recovers exact prior data/release, proves health then clears guard. `update_cli.py:668–708` protects public mutation routing. | Update guard, durability, failure, interruption, rollback/crash-safety suites and isolated predecessor transactions. |
| Host maintenance | `update_appliance.py:1199–1229` keeps explicit host package work separate. The narrow historical dependency transition is forward-only host state outside `.vwrec` rollback; no general upgrade/reboot is implied. | Host workflow and forward-only host rollback tests. |

## 7. Acceptance history and current dependency baseline

[HOST-ACCEPTANCE.md](acceptance/HOST-ACCEPTANCE.md):27–161 is the active rc.15 reconciliation.
This audit read those committed operator reports and evidence references; it did
not access VM9 or private receipts. Keep original wrapper HOLDs/FAILs intact and
recognize later reconciliation only for its stated scope.

| Gate | Accepted scope | Limits preserved |
| --- | --- | --- |
| G1 | Ubuntu 26.04 ARM64 blank dedicated-disk install, 56 exact installed files/modes/owners, distinct SOPS recipients, volatile offline-key cleanup, verified five-member AES ZIP and matching emailed ciphertext. | Initial heredoc false-success and hostname-expectation HOLD remain historical. G1 alone did not prove off-host decryption. Source: lines 43,52. |
| G2 | Healthy runtime/Caddy/Admin TLS and invocation-bound Worker/Fail Open; genuine Cloudflare HTTPS; direct public TCP22/80 denial; private non-Cloudflare HTTPS denial corroborated by Docker DROP delta +6; independent direct SMTP mailbox receipt. | Public probe's earlier counter gap remains; later private counters are correlated, not per-source attribution. OCI effective policy API inventory NOT RUN. Source: lines 44–47,54–64. |
| G3 | Isolated encrypted Box publication/readback, local encrypted-kit identity, actual remote restore of exact original user/cipher, newer cipher absent, SQLite/SOPS/runtime/security reconciliation. | Collision and interrupted-prompt receipts preserved. Nonzero status reflected intentionally inactive automation. Later manual item smoke scoped separately. Source: lines 81–99. |
| G4 | 294 native ARM64 focused tests, 56 immutable files, missing-identity/confirmation/wrong-key/corrupt-archive refusals, native cancellation and unchanged live safety evidence. | Actual live failed-update quarantine/coherent rollback NOT RUN; wrapper HOLDs preserved. Source: lines 101–128. |
| G5AB/CR | Unit/source/storage proof, lifecycle convergence without container recreation, actual backup/maintenance/update-check/health and independent DNS services, target-owned four-timer activation, fresh check state and safe scheduling isolation. | G5C wrapper HOLD preserved; service execution is distinct from natural interval firing. Source: lines 130–138. |
| G5D/F | Operator independently decrypted emailed kit; genuine health-timer dispatch and separate DNS; saved isolated Box remote through actual backup service with independent readback; Web Vault/original-item/newer-item absence and both Admin layers manually confirmed. | Off-host/browser evidence is operator-reported; full backup/maintenance/update-check intervals and broader clients/Admin mutations were not exercised. Source: lines 140–161. |

G5 independently compared integrated `fc7d00c43ad9601d6bc4feda9089cef8d8b95ef6`
with installed `162289365800ffe814517fbed920b5066cba4c33` across release content and
entrypoints: unchanged rc.15, Vaultwarden 1.37.4, Caddy 2.11.7. Earlier rc.11/12/13
then-current limitations remain historical records; they must not overwrite later
scoped rc.15 evidence or be silently relabelled current PASS.

### Pin refresh

Baseline `03c3437b2191b052534718d94e2ce96f129c62aa` integrated only the reviewed
manifest change from [PR #442](https://github.com/killer23d/VaultWarden-OCI/pull/442),
head `981c403a41ff1ab465e136d4fe1e54558b2eca67`. Its closing comment records the
authorized alternate squash; native GitHub `merged=false` does not mean its exact
tree was unintegrated. The temporary [registry discovery](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45324571754)
and [pin-refresh CI](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45324659297)
are historical references, not fresh live acceptance. This audit independently
read the PR, final manifest and baseline CI metadata.

| Preserved manifest field | Value at UX-00 base |
| --- | --- |
| Project | `0.1.0-rc.16` |
| Vaultwarden / Caddy | `1.37.5` / `2.11.9` |
| Addons | Cloudflare DNS `v0.2.4`; trusted-proxy commit `f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5`; combine ranges `v0.0.1`; rate limit `v0.1.0`. |
| Images | All six architecture-specific Vaultwarden/Caddy-builder/Caddy-runtime digests unchanged; exact values in [versions.toml](../versions.toml). |
| Manifest blob | `15117bc56ff4bc5603d5c94379b8c9e4f0bf0af3` |
| Manifest SHA-256 | `437f9f846f298457fabe55b891bdeb6f295a7e3207e5df04d3c067ee1d74537c` |

No further upstream lookup/refresh or pin change was performed. rc.16 needs its
own applicable native ARM64 changed-image/custom-Caddy/runtime/HTTPS/Admin/data/
recovery evidence before release acceptance. UX-00 cannot transfer rc.15 host
results to these new bytes.

### Explicit remaining coverage limits

- VM9 live failed-update quarantine/coherent rollback: **NOT RUN**. Separate VM8
  supported upgrade/reboot evidence and isolated failure tests do not replace it.
- OCI effective security-list/NSG API policy inventory: **NOT RUN**, a deployment
  administrator gate. Do not infer all provider/public protection from local policy.
- VM9 optional HTTPS notification and fallback: **NOT RUN**; direct SMTP receipt
  passed but does not by itself enable operational failure notifications.
- Natural backup/maintenance/update-check intervals: **not observed on VM9**;
  actual service execution and target activation passed; natural health firing passed.
- G5 host-package apply/reboot: **NOT RUN**; reboot-required remained true.
  VM9 boot rearm remained disabled; any production rearm needs explicit choice
  and fresh invocation/Fail Open verification.
- Broader Admin mutations, native clients and exhaustive item workflows:
  **NOT RUN**; G5F browser smoke has only its recorded scope.
- AMD64 live host: **NOT RUN**, and not required for this UX contract. Native OCI
  ARM64 remains the production live gate.
- rc.16 live acceptance, release publication and production deployment remain
  separate. VM9 was deliberately left local-only, zero-retention, with target/
  four timers disabled and app/lifecycle/Worker running; this is not a configured
  production site. No further unchanged-rc.15 acceptance replay is justified here.

## 8. Proposed UX architecture and stage dependencies

### Architecture

Keep the existing terminal dashboard and setup frontend as thin presentations of
the authoritative CLI and its owners. Use `operations` for bounded read-only
aggregation of existing state; existing owners supply policy and evidence. Use
systemd for lifecycle and scheduling. A dashboard redraw must not create a
backup, contact a remote merely to look healthy, refresh apt, apply an update,
send mail, alter a Route or clear a recovery guard.

The home view should answer: is the vault available; is a current recovery policy
configured and what was actually verified; is protection blocked; does an update
or host maintenance need attention; and what should the administrator do next?
Present failures, age, policy and evidence scope before optional technical detail.
Keep detailed doctor IDs, exact versions, service results and logs accessible.
Show successful completion, cancellation, blocked operation, failure and incomplete
verification separately. Initially remove unsupported completion assertions;
do not reinterpret exit codes or parse prose into a second workflow engine.

Every guide should explain purpose, prerequisites, impact, explicit consent,
owner-reported progress, verification and next action. Reuse the existing key
chooser, restore picker, validated editors, update plan and kit handoff. A small
shared color/choice helper is justified only by concrete duplication. There is
no need for a new daemon, database, workflow engine, repair engine or dependency.

### Proposed sequence (planning only)

**Historical provisional numbering:** the administrator's subsequent master
contract supersedes this table. The accepted UX-01 stage is the operational
read model; the current UX-02 stage is the console and guided-interface work;
UX-05 owns the security/automation/notification follow-up above. This retained
planning table is not authority to begin another stage or rename accepted work.

The labels below organize dependencies; they are not permission to execute any
later stage. Each stage must pass its mandatory evidence, receive explicit review
and exact-head squash-merge authorization, merge only into `v3`, and have the
resulting tree independently verified before the next branch is created.

| Stage | Bounded scope and authoritative owner | Acceptance required before advancing |
| --- | --- | --- |
| UX-00 | This inventory, architecture, baseline and CI audit. | Complete inventory; all existing checks on exact review head; pins/runtime/preserved branch unchanged; authorized merge and tree verification. |
| UX-01 | Installed dashboard launcher routing, selected-release/session refresh and bytecode safety; existing dashboard/entrypoint/install/handoff paths. | Synthetic selected-release/handoff fixtures; source and installed help; no changed immutable bytes after invocation including root-equivalent writes; interrupted/failed update routing preserved; explicitly scoped native OCI ARM64 installed-entrypoint acceptance. |
| UX-02 | Truthful status/evidence: saved offsite policy versus historical receipt, stale update history, recovery-required guard, DNS and optional boot-rearm detail; existing owners plus operations/dashboard. | Missing/malformed/stale/permission-denied states; no hidden genuine FAIL; no unauthorised remote/mutation on redraw; existing JSON fields, doctor IDs, CLI exits and systemd health contract preserved. Any additive schema change explicitly reviewed. |
| UX-03 | Outcome-first home/menu structure and honest command completion; dashboard and existing presentation helpers. | Complete command mapping; advanced commands discoverable; no deleted public CLI; cancellation/failure/blocked/incomplete displayed truthfully; TTY/NO_COLOR/EOF/Ctrl-C behavior; actual terminal readability check on approved immutable ARM64 install. |
| UX-04 | First-run/setup and configuration guidance; setup frontend, validated config/secrets editors and existing restart/reconciliation owners. | Terminal normal/auto/headless/explicit-recipient parser forms; blank-host Age bootstrap before custody/storage; no unsafe private-key retention; validation before config commit; restart deferred/failure distinct. New blank-host live custody only under separate scope. |
| UX-05 | Guided recovery, saved/one-time offsite policy, retention and kit custody; recovery_ux/offsite/recovery. | Wrong key/corruption/cancel before stop; exact remote object and readback; no historical-object modification; preview plus explicit prune consent; .vwrec/kit distinction; independent custody claim only with evidence. Actual disposable recovery if changed flows require it. |
| UX-06 | Guided application update, guarded recovery and separate host maintenance; update_cli/update_appliance/update_recovery. | Exact launcher/selected-source identity; pre-update verified recovery; truthful no-candidate and stale-check states; cancellation/interruption/quarantine/coherent rollback; no automatic apply or reboot. Real supported transition on a separately authorized disposable host when needed. |
| UX-07 | Guided protection, notification and automation readiness; edge/DNS/Worker/notification owners and systemd. | Explicit DNS/Route/unban/mail/schedule consent; current invocation and independent Fail Open readback; INPUT-only and origin ownership intact; optional boot rearm distinguished from required timers; manual service execution distinguished from native timer dispatch. |
| UX-08 | Administrator manuals and complete junior-admin journey acceptance; existing manuals and current host-acceptance instruments. | Full exact-head CI; command/help/menu parity; end-to-end approved native OCI ARM64 run with immutable proof and grouped checksum-pinned one-shots; mandatory unavailable evidence HOLD; no AMD64 live-host requirement. Separate release/deployment decisions remain separate. |

**Before the first runtime change:** choose a distinct project release identity
consistent with immutable-content validation. Keep upstream component/addon/image
pins fixed; a dependency refresh needs its own authorization. Review the CI
predecessor comparison against the latest accepted development-stage source
without replacing the intentionally fixed historical transition. Do not invent
arbitrary public update hops or reuse an immutable version for different bytes.

### Preserved contracts

- `vwctl` owns mutations; systemd owns lifecycle/scheduling. Preserve nonblocking
  mutation locks and exact error handling; no second frontend transaction lock.
- One `/etc/vaultwarden-oci/config.toml`, one encrypted SOPS document, one exact
  source version manifest; no parallel configuration or credential authority.
- Production application data remains on verified dedicated storage; preserve
  owner-specific gates and prohibit boot/root fallback. Config/secrets editing
  writes their protected /etc authority without the application-data outer gate.
- Operational Age identity stays separate from offline identity; offline private
  material is transient/protected only during supported flows. Preserve `.vwrec`
  and independent AES-256 recovery ZIP; verification precedes live promotion.
- Cloudflare-only origin filtering, trusted-proxy trust, CrowdSec host INPUT-only
  enforcement, bounded DNS ownership and invocation-bound Worker policy/Fail Open
  proof remain separate. Optional boot reconciliation never enables the package
  Worker unit or adds automatic retry.
- Immutable releases, update-controller handoff, durable recovery guards and
  coherent data-plus-code rollback remain authoritative. No generic repair or
  clear-guard shortcut; Ubuntu package state is outside application rollback.
- Preserve public arguments, supported parser forms, 27 doctor IDs, JSON schema
  and stream shape, non-TTY behavior, raw logs, exit semantics and NO_COLOR.
  A desired contract correction needs explicit later scope, not a cosmetic edit.
- Preserve explicit destructive/externally visible consent; safe defaults never
  grant mutation permission. No unattended application update, automatic package
  upgrade, automatic reboot, web dashboard or extra long-running service.
- Do not label local receipt history as current remote protection, an API instant
  as continuous provider proof, a local ZIP as independently held custody, or a
  source test as successful disaster recovery.

## 9. Validation matrix and baseline evidence

### Existing permanent CI

There is one workflow. Its `push` and `pull_request` events are unfiltered
([ci.yml](../.github/workflows/ci.yml):3–8), so every existing job already runs
for PRs targeting `v3`. **No trigger or CI change is required for UX-00.**
The workflow, retry behavior, permissions and existing baseline coverage remain
byte-identical. All nine jobs below are required by this stage's review even
where an architecture is best-effort coverage rather than the live production gate.

| Job | Runner | Existing checks and scope | Source |
| --- | --- | --- | --- |
| `quality-unit` | Ubuntu 24.04 x64 / Python 3.12 | compileall; shell parse; permanent historical compatibility/Worker/forward-host rollback/controller handoff; current predecessor update when distinct release; complete `test_*.py` discovery; CLI help; naming/complexity/documentation-links audit | ci.yml:11–199 |
| `admin-image-integration` | Ubuntu 24.04 x64 | pull exact Vaultwarden image and real admin credential boundary (`tests/acceptance_admin_hash.py`) | ci.yml:202–222 |
| `ubuntu-26-04-compatibility` | Ubuntu 26.04 x64 / native Python 3.14 | assert OS/arch; compileall + complete unit suite; Ubuntu package availability and Docker Resolute repository; systemd 259 unit verification; OS-sensitive lsblk/findmnt/wipefs/blkid/coreutils command forms | ci.yml:224–267 |
| `ubuntu-26-04-security-integration` | Ubuntu 26.04 x64 | real CrowdSec package containment; real Docker origin packet path | ci.yml:269–277 |
| `ubuntu-26-04-arm64-compatibility` | Ubuntu 26.04 ARM64 / native Python 3.14 | assert OS/arch; install, storage/setup, update workflow, immutable-bytecode tests; fail-closed origin startup tests; both reusable host source-instrument tests; Docker repository advertises ARM64 | ci.yml:279–308 |
| `caddy-config-integration` | Ubuntu 24.04 x64 | exact pinned builder/runtime image pulls; real custom Caddy build/config validation | ci.yml:310–334 |
| `crowdsec-package-integration` | Ubuntu 24.04 x64 | real package sequencing/containment | ci.yml:336–342 |
| `recovery-crypto-integration` | Ubuntu 24.04 x64 | Ubuntu Age/rclone/7zip plus checksum-pinned SOPS 3.13.3; real temporary Age/SOPS/rclone recovery and AES-256 ZIP integrations | ci.yml:344–360 |
| `edge-packet-integration` | Ubuntu 24.04 x64 | real Docker IPv4/IPv6 origin packet paths | ci.yml:362–368 |

The current predecessor selector in `ci.yml:60–90` is tied to the preserved branch,
not automatically to the PR's accepted development base. This is harmless for
UX-00's unchanged runtime, but must be reviewed in a later version-bearing stage.
The immutable-content list at line 72 omits root shell entrypoints because those
are not installed release files. They still need shell/CLI/source-entrypoint tests
when changed. The naming audit at lines 108–152 remains unchanged; provenance
links identify historical branches without adding product-generation labels to
normal product surfaces.

### Tests actually performed

Baseline tests ran on the exact accepted source before creating this documentation,
using Debian 13 x86_64 and Python 3.12.14. The complete suite and documentation
checks were also repeated after final receipt assembly; see the final handover. Temporary installed-layout and mocked-transaction
fixtures never touched an appliance. Negative tests intentionally print some FAIL
messages; aggregate unittest results, not those expected messages, determine PASS.

| Check | Result and reproducible command/scope |
| --- | --- |
| Complete existing suite | PASS: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py' -v`; **588 tests**, 4.013 seconds, `OK`, no skipped tests. |
| Focused operator surfaces | PASS: **156 tests**, 1.488 seconds, using `PYTHONPATH=.:tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v` with modules listed below. |
| Compile | PASS: existing `python3 -m compileall -q vaultwarden_oci tests`; `PYTHONPYCACHEPREFIX` directed compilation caches outside the checkout. |
| Bash parse | PASS: `bash -n setup.sh dashboard.sh vaultwarden_oci/dashboard.sh tests/acceptance_edge_packet.sh .github/scripts/retry-command.sh`. |
| Existing quality helpers | PASS: exact unchanged CLI-help and release-neutral path/content/complexity/documentation-link shell bodies extracted from `quality-unit`; Bash executed with `-e -o pipefail`. |
| Historical transaction integration | PASS: exact existing CI step using the immutable dev.16/dev.17 source pair, isolated temp roots and simulated host effects; Worker rearm/confirmation, forward-only host safety, failed update, coherent rollback/retry and controller handoff. |
| Current-predecessor transaction baseline | PASS: same CI step on the unmodified baseline exercised isolated rc.15 to rc.16 failed forward transition, candidate-owned coherent rollback, and successful transition. This is **simulated transaction evidence**, not VM9 live rollback or rc.16 native image acceptance. A documentation-only PR correctly skips a distinct current release transition because its version/bytes are unchanged. |
| Public parser/help | PASS: authoritative parser enumeration; **40/40** public leaf help paths and **4/4** no-arg/top-help/version/versions checks, exit 0 and no ANSI. |
| Audit-only reproductions | PASS: **7 assertions** across isolated probes: fixed dashboard dispatch, two dashboard bytecode writes, cancelled-zero success footer, stale update precedence, historical offsite summary, human/JSON exit difference, and CrowdSec-only TTY/captured/JSON difference. These characterize existing defects/contracts; they are not fixes. |
| Baseline remote CI | PASS: [v3 push 45448152610](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45448152610), exact base SHA, completed/success, all nine job conclusions independently inspected. [Preserved-baseline push 45345293271](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45345293271) also reports completed/success at that SHA. |
| UX-00 audit implementation CI | PASS: implementation `89e661ae6e495c654768601b2993f3c354679799`, [push 45451023299](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45451023299) and [PR 45451108239](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45451108239), each nine successful jobs. Quality log independently confirms 588 tests and the correct same-version transition skip. |
| Final receipt verification | Documentation/source review, complete 165-path inventory comparison, unchanged runtime/pin/workflow objects, and documentation-link/diff checks PASS. This evidence-only receipt commit still requires its own exact-head CI, to be supplied independently in PR #443 and the final handover before authorization. |

Focused modules:

```text
test_dashboard_install
test_operator_entrypoint
test_operator_cosmetics
test_operator_output
test_operations
test_operations_automation_target
test_operations_help_routing
test_operations_notification
test_operations_support_redaction
test_immutable_vwctl_bytecode
test_update_controller_handoff
test_recovery_ux
test_recovery_kit_prompt
test_offsite
test_systemd_runtime_contract
```

The isolated dashboard shell uses `/usr/bin/python3` (Python 3.13.5 here), so its
temporary bytecode filenames are `cpython-313`; the main unittest runner is Python
3.12.14. Environment suppression was removed only in that temporary-copy probe.
No new permanent test framework or test file was introduced.

### NOT RUN and applicability

- Local native Ubuntu 24.04/26.04 and ARM64 execution: **NOT RUN**; this checkout
  runner is Debian x86_64. Native OS/architecture automated checks come from CI.
- Local Docker/custom-Caddy/exact-Admin/packet/CrowdSec-package and real
  Age/SOPS/7zip integrations: **NOT RUN**; the required local Docker/crypto/package
  environment is absent. All corresponding exact PR-head CI jobs must pass.
- Any OCI host access, installed appliance integrity inspection, live provider
  operation, mail delivery, backup/restore, update/rollback, apt apply or reboot:
  **NOT RUN** in UX-00. None is necessary for this documentation-only change.
- rc.16 native OCI ARM64 dependency/runtime acceptance, stable publication and
  production deployment remain **NOT RUN / separately gated**. Historical rc.15
  evidence is not transferred to new image bytes. AMD64 live-host work is not
  required by this contract.
- The findings' behavior fixes, new guides and subsequent-stage live exercises
  are **NOT RUN** and not implemented. Any applicable mandatory validation still
  missing in a later stage yields HOLD, never an inferred PASS.

### Subsequent change-family regression matrix

| Change family | Focused and compatibility verification | Live boundary when applicable |
| --- | --- | --- |
| Installed dashboard entrypoint and launcher selection | installed release tree/modes/hash unchanged by launch; safe source-vs-installed routing; update handoff preserved; selection change followed by fresh presentation process; no root bytecode; CLI help/non-TTY/JSON unaffected | expressly identified disposable native ARM64 installed immutable source; prove entrypoint does not mutate release bytes; no actual update without separate scope |
| Truthful status/outcome model | fresh/stale/missing/malformed state; independent runtime/doctor/automation; guard; DNS and optional boot unit; stale offsite receipt vs current policy/destination; success/cancel/failure/blocked/incomplete | read-only ARM64 snapshot after candidate install if executable/presentation entrypoints change; no synthetic guard or failure on historical populated host |
| Guided lifecycle/configuration/setup | use existing parser/edit/restart/lock owners; TTY/NO_COLOR; safe defaults; EOF/Ctrl-C; permissions; validation before mutation; explicit recipient/headless custody preserved | approved blank host for setup; approved scoped restart/config change on disposable host; existing first-run acceptance not automatically transferred |
| Guided backup/offsite/retention/recovery | saved-vs-one-time destination; independent readback; no overwrite; explicit delete plan; wrong key/corruption/cancel before stop; exact restored data postcheck; identity cleanup | uniquely isolated remote with no historical writes; approved disposable vault fixture, actual readback and restore only if specifically authorized; do not assert off-host custody from a local ZIP |
| Guided security/notification/schedules | all defaults and opt-ins preserved; no implicit DNS/Route/unban/send/target enablement; current invocation proof; SMTP vs optional HTTPS provider; systemd remains scheduler | external changes require explicit host/source/scope and consent; native timer dispatch separated from manual service run; never enable package Worker unit |
| Guided update/rollback/maintenance | current source/pointer and launcher; guard; new release identity with unchanged upstream pins unless separately authorized; source prevalidation/recovery; cancellation and interruption; coherent rollback; host/app separation | real supported predecessor transition only on separately approved disposable target; unavailable failed-update live transition is HOLD for that gate, not manufactured evidence |
| Final end-to-end UX acceptance | full suite + all nine CI jobs on exact reviewed head; docs/help/menu parity; no false protection claims; supported noninteractive/systemd contracts | grouped checksum-pinned one-shots on explicitly identified native OCI ARM64 disposable host, installed source, permitted mutations; unavailable mandatory evidence HOLD; no AMD64 live request |

## 10. Review and stop gate

Review the exact PR diff and head, all nine CI jobs, this source mapping and the
bounded evidence statement. Verify that the only change is this documentation,
that the manifest/workflow/runtime trees equal the accepted base, that remote
`v3` and the preserved branch remain at their accepted SHA, and that the default
branch remains `main`. A successful audit is not approval to fix its findings.

After all applicable evidence passes, request administrator authorization to
squash-merge the **exact reviewed head** into `v3`. Repository settings currently
disable GitHub's native squash option; do not change settings or choose another
merge mode silently. If an alternate squash integration is needed, its exact
reviewed head, parent and resulting tree require explicit authorization at that
point. No merge action belongs to UX-00's current authorized work.

After a separately authorized merge, independently verify the resulting `v3`
tree, supply its accepted SHA at handover, and verify it again before a next-stage
branch. Never modify the preserved baseline/default branch, publish a release,
create a release tag, deploy, or automatically begin UX-01.

## Appendix: complete baseline tracked-path inventory

Generated from `git ls-tree -r --name-only` at the accepted SHA. This is the
165-file source inventory, not a list of installed production files. The sole
new stage record is `docs/UX-DEVELOPMENT.md`.

```text
.gitattributes
.github/pull_request_template.md
.github/scripts/retry-command.sh
.github/workflows/ci.yml
.gitignore
AGENTS.md
LICENSE
README.md
dashboard.sh
docs/CLOUDFLARE-TOKENS.md
docs/CONFIGURATION.md
docs/DECISIONS.md
docs/DEVELOPMENT.md
docs/HISTORICAL-INFRASTRUCTURE-ACCEPTANCE.md
docs/HOST-ACCEPTANCE.md
docs/INSTALL.md
docs/OCI-CLOUD-SHELL-AND-PRIVATE-SSH.md
docs/OPERATIONS.md
docs/PROJECT-BOUNDARY.md
docs/RECOVERY.md
docs/SECURITY.md
docs/TROUBLESHOOTING.md
email-providers.toml
reports/TEST-STRATEGY.md
setup.sh
systemd/vaultwarden-oci-backup.service
systemd/vaultwarden-oci-backup.timer
systemd/vaultwarden-oci-crowdsec-boot.service
systemd/vaultwarden-oci-dns.service
systemd/vaultwarden-oci-health.service
systemd/vaultwarden-oci-health.timer
systemd/vaultwarden-oci-maintenance.service
systemd/vaultwarden-oci-maintenance.timer
systemd/vaultwarden-oci-notify@.service
systemd/vaultwarden-oci-update-check.service
systemd/vaultwarden-oci-update-check.timer
systemd/vaultwarden-oci.service
systemd/vaultwarden-oci.target
tests/acceptance_admin_hash.py
tests/acceptance_caddy_config.py
tests/acceptance_crowdsec_firewall_package.py
tests/acceptance_edge_packet.sh
tests/acceptance_forward_only_host_rollback.py
tests/acceptance_predecessor_controller_handoff.py
tests/acceptance_predecessor_worker_health.py
tests/acceptance_previous_crowdsec_transition.py
tests/acceptance_previous_update.py
tests/acceptance_previous_update_success.py
tests/acceptance_recovery_crypto.py
tests/acceptance_recovery_kit.py
tests/host-acceptance/README.md
tests/host-acceptance/https_readiness.py
tests/host-acceptance/production-new-host-preflight.py
tests/host-acceptance/production-readiness-inventory.py
tests/test_admin_credentials.py
tests/test_backup_health_settle.py
tests/test_caddy_edge_admin.py
tests/test_cloudflare_api_policy.py
tests/test_cloudflare_route_mode.py
tests/test_crowdsec_boot_stop.py
tests/test_crowdsec_package_setup.py
tests/test_crowdsec_worker_policy.py
tests/test_dashboard_install.py
tests/test_dns_publication.py
tests/test_edge.py
tests/test_edge_blockers.py
tests/test_edge_origin_startup_contract.py
tests/test_edge_scope.py
tests/test_firewall_live_validation.py
tests/test_first_release_update_check.py
tests/test_first_run_crowdsec_guidance.py
tests/test_https_readiness.py
tests/test_immutable_vwctl_bytecode.py
tests/test_install.py
tests/test_notification.py
tests/test_notification_security.py
tests/test_offsite.py
tests/test_operations.py
tests/test_operations_automation_target.py
tests/test_operations_help_routing.py
tests/test_operations_notification.py
tests/test_operations_support_redaction.py
tests/test_operator_config_catalog.py
tests/test_operator_cosmetics.py
tests/test_operator_entrypoint.py
tests/test_operator_output.py
tests/test_predecessor_recovery_boundary.py
tests/test_predecessor_transition.py
tests/test_production_new_host_preflight.py
tests/test_production_readiness_inventory.py
tests/test_recovery.py
tests/test_recovery_kit_explicit_path.py
tests/test_recovery_kit_prompt.py
tests/test_recovery_smtp_owner.py
tests/test_recovery_ux.py
tests/test_release_surface.py
tests/test_runtime.py
tests/test_runtime_prestart_paths.py
tests/test_setup_auto_offline.py
tests/test_setup_first_run_templates.py
tests/test_setup_frontend_color.py
tests/test_setup_sops_atomic.py
tests/test_setup_storage.py
tests/test_systemd_runtime_contract.py
tests/test_update_appliance.py
tests/test_update_appliance_rollback.py
tests/test_update_caddy_identity.py
tests/test_update_candidate_validation.py
tests/test_update_component_downgrade.py
tests/test_update_controller_handoff.py
tests/test_update_controller_source_checkout.py
tests/test_update_durability.py
tests/test_update_failclosed.py
tests/test_update_guard_publication.py
tests/test_update_health_settle.py
tests/test_update_interrupt_safety.py
tests/test_update_latest_source_identity.py
tests/test_update_legacy_handoff_rekey.py
tests/test_update_rollback_crash_safety.py
tests/test_update_safety_regressions.py
tests/test_update_transition.py
tests/test_update_workflow.py
tests/test_vwctl.py
vaultwarden_oci/__init__.py
vaultwarden_oci/admin.py
vaultwarden_oci/cli.py
vaultwarden_oci/cloudflare_route_mode.py
vaultwarden_oci/crowdsec_boot.py
vaultwarden_oci/crowdsec_stop.py
vaultwarden_oci/crowdsec_worker_policy.py
vaultwarden_oci/dashboard.py
vaultwarden_oci/dashboard.sh
vaultwarden_oci/dns_publication.py
vaultwarden_oci/durability.py
vaultwarden_oci/edge.py
vaultwarden_oci/install.py
vaultwarden_oci/notification.py
vaultwarden_oci/offsite.py
vaultwarden_oci/operations.py
vaultwarden_oci/operator_cosmetics.py
vaultwarden_oci/operator_entrypoint.py
vaultwarden_oci/operator_output.py
vaultwarden_oci/operator_settings.py
vaultwarden_oci/predecessor_transition.py
vaultwarden_oci/recovery.py
vaultwarden_oci/recovery_ux.py
vaultwarden_oci/runtime.py
vaultwarden_oci/runtime_health.py
vaultwarden_oci/secrets.py
vaultwarden_oci/setup.py
vaultwarden_oci/setup_frontend.py
vaultwarden_oci/sevenzip_secure.py
vaultwarden_oci/storage.py
vaultwarden_oci/update.py
vaultwarden_oci/update_appliance.py
vaultwarden_oci/update_candidate.py
vaultwarden_oci/update_cli.py
vaultwarden_oci/update_controller_handoff.py
vaultwarden_oci/update_guard.py
vaultwarden_oci/update_recovery.py
vaultwarden_oci/update_status.py
vaultwarden_oci/update_unit_migration.py
vaultwarden_oci/update_versions.py
versions.toml
vwctl
```

## UX-04 accepted integration reconciliation — December 4, 2026 (America/Vancouver)

The earlier UX-04 candidate HOLD above is retained as historical evidence.
[PR #447](https://github.com/killer23d/VaultWarden-OCI/pull/447) subsequently
completed its separately authorized native ARM64 acceptance and received
explicit integration approval. The accepted single-parent integration is
`6ecbc7cb421d05cb4caee117e26a9fdf105a4550`, parent
`2126c845cb44322e8ae3ac5197d5de6c4210f5ff`, tree
`491f862d2ac085a0a96a8ab05d08d104f5ae290c`. That tree equals reviewed head
`50a3b18ce92c6e47318097ea112e7a2e9671b71d`. The PR was closed as the
squash-equivalent integration record; native GitHub squash remains disabled.

The accepted receipt records 754/754 regression tests, reviewed-head CI 18/18,
integration CI 9/9, scoped VM10 native A0–A7, actual populated remote restore,
independent restored-data checks and operator browser confirmation, final
readiness/persistent automation, and 59 immutable files / 13 units. Final native
receipt SHA-256 is
`51dcfcd60cb7c63e7599d9db12528805c9ddd7eab78a2de085d5f49369e93d18`.
These are prior accepted observations, not a new inspection of VM10. Fresh-host
DR, positive-retention live deletion, production cutover and AMD64 live
acceptance were not established. Historical backups, the restored vault,
dedicated storage, DNS and offline custody remain protected.

## UX-05 guided security, automation and notifications — implementation candidate

**Authorized scope:** implement on `ux/05-automation-security` from the exact
accepted integration above, prepare `0.1.0-rc.21`, validate and open a PR only
against `v3`. Stop before native host mutations. No merge, tag, release,
production deployment or next-stage work is authorized.

Entry verification found `v3` at the accepted SHA, the preserved baseline branch at
`03c3437b2191b052534718d94e2ce96f129c62aa`, `main` at
`16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, and repository default `main`.
The exact source tree and sole parent were independently verified in the local
Git object database. The handover, durable contract, implementation owners and
all five deferred findings were reviewed before implementation.

### Scope and owner decisions

- `vwctl guide security` provides a local overview and deliberate Worker
  start/verification, supported stopped-host CrowdSec setup, and optional future
  boot re-arm. Existing edge, CrowdSec policy, Route and boot owners perform
  mutations. Failed/unattested Workers are blocked without reset/restart.
- `vwctl guide automation` delegates activation and suspension to one narrow
  `automation.py` owner over existing systemd units. First-run setup delegates
  to the same owner. Activation reviews current foundations without demanding
  prior automation success. Suspension includes the independent update timer,
  optional future boot re-arm and queued/running jobs, without terminating work
  or implicitly resuming after restore.
- A volatile control lock serializes explicit activation/suspension. The
  existing global mutation lock retains transaction ownership and immediate
  interactive refusal. No global lock is held while waiting for lifecycle
  services or jobs that need it.
- Existing health, maintenance and backup services use a small internal
  `scheduling.py` wrapper for bounded lock acquisition, post-wait validation and
  one owner execution. There are still 13 units and four timers; no scheduler,
  background service, retry queue or workflow database was added.
- `operations.py` reconciles bounded journal records and systemd properties.
  Existing backup/update receipts remain independent evidence. JSON additions
  expose invocation, freshness, boot scope, source relevance and dispatch limits;
  legacy status/timer exits and doctor identifiers remain intact.
- `vwctl guide notifications` uses existing validated config/SOPS editors,
  immutable provider catalog and delivery owners. Preview and send are bound to
  the reviewed configuration. Actual transport acceptance and operator mailbox
  acknowledgement remain separate. Provider classification/fallback is unchanged.
- The project identity advances to rc.21 because immutable content changes.
  All component, addon, image, CI-action and provider-catalog pins are preserved.

### Deferred-finding reconciliation

| Finding | Investigation and chosen remediation | Software evidence | Remaining native boundary |
| --- | --- | --- | --- |
| F01 health/maintenance overlap | The earlier firewall-refresh race is plausible, not proven. Scheduled health now observes under the same lock as maintenance refresh+Doctor and manual origin refresh. Guarded intermediate policy is excluded; persistent policy failure remains a failure. | Real lock contention and synchronized refresh tests include success, failed/interrupted refresh and persistent defect; existing OnFailure remains. | Actual simultaneous service dispatch, interrupted/failed refresh and genuine alert behavior on separately authorized disposable ARM64. |
| F02 backup lock contention | The historical refusal is confirmed; the exact holder is unknown. Scheduled backup waits at most 600s, then rereads saved config and rechecks storage/guard/source before one invocation of the unchanged backup pipeline. Expired wait fails visibly; no silent skip or duplicate backup. | Real process/flock tests, policy/source drift, timeout/interruption, single execution and failed-upload behavior; original retention exclusion tests preserved. | Actual scheduled contention and offsite readback in a new isolated prefix, without historical-object deletion. |
| F03 execution evidence | Inactive oneshot properties can disappear. Bounded trusted journal records retain completed invocation evidence; PID1 runtime completion plus successful start-job result avoids treating condition skip/stop as work. New failure/deferred/incomplete evidence outranks old success. | Unloaded/reset properties, previous boot, clock correction, missing/rotated/malformed evidence, current invocation without journal, stale history, exact source/dispatch limits, DNS exit-zero deferral. | Observe a real successful backup then unload/isolate without another backup; retain current-policy artifact receipt; prove newer failure priority and natural dispatch separately. |
| F04 intentional quiescence | Prior update observations do not prove one common cause. Scheduled health waits at most 180s for mutation completion, then requires genuinely running/healthy services. Existing backup/update settling remains authoritative. | Intentional quiescence, lingering paused/unhealthy/stopped runtime, exhausted wait and existing update/backup health regressions. | Actual supported update/backup overlap and separately authorized unrecovered-outage negative on disposable infrastructure. |
| F05 reboot re-arm | Prior unexpected reboot had both Worker and optional boot unit disabled; it does not prove enabled reconciliation failed. Guided explicit opt-in verifies dependencies, storage, current local-only invocation and exact Route GET evidence before enabling the existing future-boot unit. | Wrong/missing storage, inactive dependencies, failed/unattested Worker, ambiguous/wrong-script/unsupported Route, invocation drift, manual/API distinction; final Route proof cannot bind to a changed invocation. | Approved normal and unexpected reboot, each with new invocation attestation, independent exact Route Fail Open, runtime/origin and actual scheduled-job evidence. |

### Validation record

The PR/external handover binds the final head and its CI; a commit never embeds
its own future SHA. The first full local run found two retention-lock regressions caused by
unrestricted same-process reentrancy. Those failures are retained as review
evidence; the correction limits nested ownership to an explicitly opted-in
scheduled outer lock and leaves the original retention tests unchanged.

| Validation | Actual result and limits |
| --- | --- |
| Focused behavioral suites | PASS 327/327 across scheduling, execution evidence, automation controls, security/notification guidance, Worker/Route policy, provider classification, readiness, setup, retention, systemd, health settling, DNS and console/CLI routing. |
| Complete regression | PASS 868/868 using `python3 -m unittest discover -s tests -p 'test_*.py' -v` on Python 3.12.16. Existing 754-test baseline remains included. |
| Static and public surfaces | PASS compilation, shell parsing, public help/noninteractive dispatch, `git diff --check`, existing CI release-neutral/manual-link audit, exact upstream/provider/workflow preservation. |
| Exact supported predecessor | PASS all six isolated rc.20-to-rc.21 success/failure/rollback/install-verification phases using accepted base `6ecbc7cb421d05cb4caee117e26a9fdf105a4550`. Candidate copies verify 62 immutable files, 13 units, read-only modes and canonical frozen AMD64 manifest. The success fixture selects rc.21; candidate-owned coherent rollback restores rc.20 selection/data/units and clears the exact guard. Host/runtime/provider effects are simulated. |
| Validated runtime source binding | SHA-256 of the sorted release-path/hash manifest: `ea6d1363c26f30093c8ba1d50171410e214aced635b71469232af4b851c53b02`. All release bytes still matched after the final predecessor cycle. |
| Exact-head CI | All nine existing jobs are retained unchanged. Push/PR run IDs and actual final-head conclusions are recorded in the PR and external handover after publication; local results do not substitute for CI. |
| Native acceptance | NOT RUN. No host adoption, reboot, live negative injection, provider mutation or notification delivery was performed. The grouped scope below needs separate authorization. |

New focused test files have bounded ownership: scheduling coordination protects
real flock/process and timing boundaries; execution evidence protects truthful
journal reconciliation; automation controls protect consent, lifecycle/draining
and conflicting controls; security and notification guides protect user consent
and existing owner dispatch. Existing provider, recovery, update, installed
entrypoint and CLI suites remain part of complete regression validation.

### Grouped native acceptance plan — NOT RUN, host authorization pending

Every group binds the exact candidate head, installed source, host identity and
permitted changes. Instruments will be grouped checksum-pinned paste-only
one-shots using passwordless sudo. They retain genuine verified sudo identity,
parse actual systemd timestamp formats, bind exact recovery/source objects,
redact secrets and issue independent checkpoint receipts. A later HOLD must not
erase a completed backup, reboot or provider observation. No clock manipulation
or permanent timer override is permitted. Manual service execution, temporary
accelerated schedules, natural timer dispatch and simulated tests are distinct.

| Group | Concrete scope and evidence | Consent/preservation boundary |
| --- | --- | --- |
| A0 installed baseline | Read-only exact current source/manifest, 13 units, storage UUID, guard, runtime, backup/retention policy, ciphertext inventory, custody absence, Worker/boot state and journals. | Identify host first. VM10 is prior accepted reference state, not presumed unchanged. No provider write or mail send. |
| A1 supported adoption | Exact rc.20-to-candidate update through supported owner; pre-update recovery, immutable files/units/frozen pins, guarded source handoff and post-update readiness. | Separate candidate-update approval; preserve restored vault, original recovery kit, keys and historical artifacts. |
| A2 guided security | Local overview; cancellation/default-no/EOF; current-invocation manual/API verification and safe inactive re-arm; refusal for failed/unattested/drifted state. | Route mutation and Worker lifecycle require exact host/domain/script/Route scope; no unrelated DNS or firewall changes. |
| A3 automation lifecycle | Review saved policy; explicit enable/resume; active timers versus execution; suspension drains jobs, disarms future boot, preserves current runtime/Worker; guided restore refuses active/uncertain automation. | No actual populated restore repetition. Do not kill a running backup, reset failures or implicitly resume scheduling. |
| A4 real jobs and contention | Natural health/DNS; actual backup/maintenance overlap and bounded waits; one required backup with isolated remote readback; timeout/failed upload remain failed without pruning. | New isolated offsite prefix and zero retention; keep all historical objects. Long timer intervals cannot be relabelled as naturally observed. |
| A5 evidence and failure | Unloaded successful oneshot retains bounded historical evidence without duplicate backup; newer failure wins; deferred DNS never completes provider work; boot/source/freshness limits remain visible. | Failure injection only on separately approved disposable state; exact evidence receipts retained. |
| A6 notifications | Config/cancel boundaries, current recipient/route, one approved operational test and/or direct SMTP; actual transport classification and separately reported mailbox receipt. | Each real send explicitly authorized; no automatic provider enablement, resend, credential output or arbitrary endpoint. |
| A7 normal reboot | Deliberately enabled existing boot reconcile; reboot once; prove correct mount, healthy app/Caddy, engine/Hub/INPUT-only bouncer, origin filter, new invocation/local-only proof and exact Fail Open readback. | Separate reboot/provider approval and DNS/origin isolation review. Upstream Worker remains disabled/Restart=no. |
| A8 unexpected reboot and negatives | Approved unexpected reboot plus scoped missing/ambiguous/wrong/unsupported Route, dependency/storage, failed/unattested/drift paths and actual failure alert behavior. | Separate disposable ARM64 infrastructure where disruptive; do not corrupt VM10 or its recovered data to manufacture evidence. |
| A9 final reconciliation | Actual post-boot scheduled completion, independent DNS outcome, read-only runtime/security/readiness, immutable file/unit audit, source/policy/storage/custody and historical artifact preservation. | State each PASS/FAIL/HOLD/NOT RUN; no new AMD64 live host, production cutover or stage integration implied. |

**Stage stop:** software implementation can be reviewed in the PR, but native
ARM64 acceptance is mandatory and remains NOT RUN. Overall UX-05 acceptance is
HOLD until the separately identified/authorized native groups pass and the exact
reviewed head receives explicit integration approval. No merge, release or
next-stage work follows automatically.

### 2026-12-07 native acceptance HOLD and corrective candidate

The installed rc.21 candidate at `34042a07dd3d981911d25ce766353eff12e1e0fa`
passed A0/A1 on VM10 (62 immutable files, 13 units, 12 installed no-change
checks). The A0/A1 group receipt SHA-256 is
`e51a55c0a800ea44b3e98c79be7f228b1ca3c5de0dd155cf8da2eec7e7fa376e`.
A2–A4 proved current exact Route Fail Open readback, suspension/activation,
configuration-drift refusal, restore isolation, actual backup lock wait,
overlapping health/maintenance service execution and independent Box
ciphertext readback. The A2–A4 group receipt SHA-256 is
`da6d8d1da2616330e1eb97428dbc7d06f3cbfa5875b3fa4098e649597c632877`;
the isolated backup readback receipt SHA-256 is
`f5db84754699cf41bbb737fa24910dcaa9075cb077b5d6053525106cb138fc36`.
These are operator-returned receipt digests, not a new independent read of the
raw host files. Preserve the successful backup and prior receipts.

**New native blocker:** the 21:35, 21:40 and 21:45 UTC natural health timer
invocations completed while the independent DNS unit reported lock deferral.
The subsequent diagnostic also showed the 21:50 cycle deferred. The native
journal established the exact lock-contention message; the DNS GET-only
observation still matched the configured proxied A record, and runtime was
healthy. The health owner now takes the same lock that the DNS owner tried to
acquire immediately, and the units had no relative ordering. Do not treat
exit-zero DNS deferral as success or suppress it by manually starting DNS.

The corrective candidate advances only the project identity to rc.22. DNS is
ordered after health when both jobs are queued, with no success dependency or
extra scheduler. The existing DNS timer path has a finite 60-second lock wait,
retains the existing 90-second execution budget and reuses the scheduled
post-acquisition storage/guard/source/config gate. Interactive DNS retains
immediate refusal; contention beyond the wait remains visibly deferred, and
provider transient debounce and hard-failure behavior remain unchanged.
Regression coverage exercises concurrent health/DNS, including a failed health
result, exhausted wait, immediate interactive refusal and post-wait drift.
The existing nine CI jobs and upstream/action/provider pins remain; the
quality job also exercises the exact accepted base and the already installed
rc.21 predecessor through the existing isolated update/rollback harness.

**Corrective validation and native adoption are pending.** Previous rc.21
results are historical scope-specific evidence, not a PASS for the corrected
head. A fresh exact-head CI result and separate rc.21-to-corrective-candidate
adoption approval are required. Recheck immutable bytes, current health/DNS
natural dispatch and suspension/resumption; preserve the earlier independent
backup evidence rather than repeating it unnecessarily. No merge, publication,
reboot or later-stage work is authorized by this correction record.

## UX-05 accepted integration reconciliation — December 9, 2026 (America/Vancouver)

**Verdict: ACCEPTED — OPTION_B_SCOPE_LIMITED.** The candidate and corrective
HOLD checkpoints above remain historical evidence. The administrator accepted
the completed scoped native ARM64 work and authorized exact-head
squash-equivalent integration of [PR #448](https://github.com/killer23d/VaultWarden-OCI/pull/448).
The resulting accepted integration is
`cf446b5138f0b5e7a606f296b67360f713b92e69`, with sole parent
`6ecbc7cb421d05cb4caee117e26a9fdf105a4550` and tree
`a6c90ce13b28fef5240a5f3747311a9a58d5eb0b`. Its tree is identical to reviewed
head `43352bca705965e166dc4f4541880a3d8d9187d7`; the installed identity is
`0.1.0-rc.22`. The PR is closed as the integration record. The original
`ux/05-automation-security` branch and rc.21 ancestry remain preserved.

The accepted evidence comprises 871/871 regression tests, candidate push and
PR CI 18/18, and exact integration CI 9/9 (27/27 total jobs):
[candidate push](https://github.com/killer23d/VaultWarden-OCI/actions/runs/47929532861),
[candidate PR](https://github.com/killer23d/VaultWarden-OCI/actions/runs/47929541932),
and [integration](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48147685988).
The isolated rc.20-to-rc.22 and rc.21-to-rc.22 update/rollback harnesses passed;
these simulated host/runtime effects and do not constitute native transitions.
[Final native acceptance](https://github.com/killer23d/VaultWarden-OCI/pull/448#issuecomment-7499317324)
and [final integration verification](https://github.com/killer23d/VaultWarden-OCI/pull/448#issuecomment-7529387888)
record the full acceptance boundary. The operator-returned final native summary
SHA-256 is
`527098b4265ec13c22e96d7d567d56aa03ba05b8e5c5bcd5828c3b33dc858f61`.

All five deferred findings were addressed within that accepted scope:

- F01: bounded health/maintenance coordination passed actual overlapping
  execution. The precise cause of the older firewall-health failure remains
  unproven; the result does not retroactively establish it.
- F02: actual scheduled backup contention, encrypted offsite publication and
  independent ciphertext readback passed. Bounded timeout and failed-publication
  behavior retain automated evidence.
- F03: invocation-bound journal reconciliation, DNS deferral, historical backup
  preservation, suspension, previous-boot evidence and final genuine journal
  replay passed. Historical success is not current-source execution,
  current-policy verification or proof of natural timer dispatch.
- F04: supported update/backup coordination passed. Unrecovered downtime or
  degraded runtime remains a real failure.
- F05: explicit Worker stop/re-arm, boot enable/disable, normal reboot, new
  invocation attestation and independent exact Route Fail Open proof passed,
  with natural post-reboot health/DNS completion. The package Worker remains
  disabled with `Restart=no`.

The rc.21 DNS scheduling regression was corrected and natively validated in
rc.22: queued DNS follows health without depending on health success, waits at
most 60 seconds for the existing lock, rechecks storage/guard/source/config,
and retains its original 90-second execution allowance. Interactive acquisition
still refuses immediately. Native adoption, bounded deferral, short-contention
recovery, two natural health/DNS cycles, normal reboot and final reconciliation
passed. Exit-zero deferral remains incomplete provider work. The first final
acceptance instrument held on a checksum transcription error; only that verifier
was corrected, and the preserved-evidence retry passed. It was not an appliance
defect.

### Accepted native limits retained as NOT RUN

The administrator accepted these seven rc.22 native coverage limitations under
Option B; none is an outstanding UX-05 implementation defect or a native PASS:

1. Unexpected power loss with boot reconciliation enabled.
2. Live missing/wrong dedicated storage or recovery guard.
3. Live failed/unattested Worker or dependency failure.
4. Live ambiguous/missing/foreign/unsupported Cloudflare Route.
5. Live hard health or refresh failure and actual failure-alert dispatch.
6. Native rc.22 backup lock expiry or failed upload.
7. Live optional operational HTTPS notification delivery/failure.

Relevant automated negative tests passed; historical native evidence remains
separately scoped. Normal reboot, direct authenticated SMTP and independent
mailbox receipt passed. Optional operational HTTPS notifications remained
unconfigured. Do not repeat destructive negative tests merely to remove these
accepted limits. A later changed behavior still needs its own relevant evidence
and separate live authorization.

The last accepted VM10 observation was Ubuntu 26.04 ARM64, exact rc.22, 62
immutable files, 13 managed units, four timers, healthy Caddy/Vaultwarden,
dedicated storage, doctor/automation/readiness PASS, persistent automation,
verified optional Worker boot reconciliation, 27 local recovery archives and one
original kit. Historical isolated Box ciphertext was independently verified;
local and remote retention remained zero. These are historical operator-returned
observations, not a new private-host inspection or a claim that VM10 is unchanged.

## UX-06 guided updates, host maintenance and coherent recovery — candidate

**Authorized scope:** after a one-pass review of the entry plan, implement on
`ux/06-maintenance-update-recovery` from exact accepted integration
`cf446b5138f0b5e7a606f296b67360f713b92e69`, prepare `0.1.0-rc.23`, run focused
and complete regression plus exact-head CI, and open a PR against `v3` only.
Native host mutation, mail/provider changes, destructive negative tests and
reboot require separate scope. Merge, tag/release, deployment and later-stage
work remain unauthorized. The earlier provisional roadmap is historical; this
is the administrator-authorized title and scope.

Entry verification confirmed the accepted tree and sole parent above, preserved
baseline `03c3437b2191b052534718d94e2ce96f129c62aa`, unchanged `main` at
`16dc4c82a57234f8de8b54aa709a8ef32831f4e6`, default `main`, and completed
integration CI. The review corrected a transcription error in the proposed
Cloudflare module hash; the manifest pin remains
`f53b62aa13cb7ad79c8b47aacc3f2f03989b67e5`. No upstream component, addon,
provider, image or workflow-action pin refresh is authorized.

### Bounded findings and implementation decisions

| Finding | Required behavior and existing owner |
| --- | --- |
| UX06-F01: update workflow lacks a complete guided path | Expose prerequisites, fresh discovery, exact plan, consent, owner progress and final outcome through `update_cli` and the dashboard. Reuse the one prepared transaction; do not separately resolve again after consent. Manual checks never invent scheduled execution evidence. |
| UX06-F02: recovery-required guidance is buried | Offer a clear guarded recovery path bound to the recorded candidate, predecessor, archive and hash. Revalidate before preparation and under the existing mutation lock; a stale/conflicting guard cannot be overwritten. Preserve the direct installed-candidate entrypoint when `current` is quarantined and keep ordinary dashboard source checks strict. |
| UX06-F03: update recovery lacks the secure identity chooser | Reuse `recovery_ux.acquire_offline_identity` and the existing coherent rollback owner. Wrong identity, cancellation and validation failures precede live promotion. Keep offline private material transient; explicit rollback CLI remains supported. |
| UX06-F04: host maintenance and reboot need guided verification | Keep apt-index refresh and package apply explicit and separate from application updates. Recheck guard/storage/source at mutation boundaries. Provide pre/post reboot guidance using existing status/readiness and current-boot evidence; never reboot or silently re-arm the Worker. `.vwrec` never claims apt/kernel rollback. |
| UX06-F05: current-predecessor CI resolves the historical baseline | Bind the current transition to accepted rc.22, using the existing install/success/failure/coherent-rollback harness. Preserve exact historical dev.16-to-dev.17 and rc.20/rc.21-to-rc.22 transitions separately. |
| UX06-F06: in-tree UX-05 record ends at corrective HOLD | Append the accepted Option B reconciliation above without erasing prior HOLD/PASS evidence or promoting any of its seven native limits. |

The dev.16-to-dev.17 controller/prerequisite handoff remains a deliberately
historical transition. There is no newly invented rc.22 controller handoff,
package prerequisite or intermediate public release hop. Release bytes change
under rc.23; immutable rc.22 content is not patched.

### Grouped native plan — NOT RUN, separate authorization required

Reuse the existing immutable-console verifier and applicable preflight helpers,
with exact candidate/script checksums and independently retained receipts. The
older guided-recovery preflight assumes local-only zero-retention policy; check
that applicability against the freshly observed saved policy before reusing it.
Prepare short paste-safe launchers after the reviewed candidate is frozen.
The exact host, installed source, dedicated storage and preserved artifacts must
be bound before any operation. VM10 is a possible baseline only after a fresh
read-only inventory; disruptive recovery tests need separately approved
disposable data. No source tests, manual service starts or historical receipts
can be promoted to native timer or current-source evidence.

| Group | Evidence sought | Approval and preservation boundary |
| --- | --- | --- |
| A0 baseline | Exact installed rc.22 source/launcher/manifest/units, dedicated storage, guard state, runtime/security, automation, saved policy and artifact inventories. | Read-only; no remote write, mail, backup or custody extraction. |
| A1 supported adoption | Exact rc.22-to-rc.23 owner transaction, required verified pre-update recovery, immutable activation and health. | Separate update/brief-outage authorization; preserve original kit, vault and historical archives/remotes. |
| A2 guided checks and consent | Current/no-candidate/stale evidence, default-no/EOF/cancel, exact plan and selected-source drift refusal. | Discovery has explicit network scope; cancellation is never reported as applied. |
| A3 compatibility applicability | Confirm no new prerequisite/controller transition applies to rc.22-to-rc.23. | Historical handoff is covered by its exact software fixture; native A3 is NOT APPLICABLE unless a real supported requirement is identified. |
| A4 guarded recovery | Bound guard, secure identity refusal/cancel, quarantine entrypoint, unsuccessful recovery retaining protection and successful coherent data/code/unit rollback. | Separate disposable failure/restore authorization; do not fabricate a guard or repoint `current` to bypass the supported owner. |
| A5 host maintenance | Explicit apt-index refresh and package consent, drift/guard refusal, accurate package and reboot-required outcome. | Package changes are forward-only host state; no implicit reboot or `.vwrec` OS rollback claim. |
| A6 reboot review | Pre-reboot readiness, separately approved normal reboot, new boot identity and current-invocation/runtime/security/automation evidence. | No automatic reboot or Worker re-arm; preserve natural dispatch versus manual completion distinctions. |
| A7 final reconciliation | Exact files/units/pins, protected data/custody/artifacts, runtime/doctor/security/readiness and truthful current-source execution scope. | Record each PASS/FAIL/HOLD/NOT RUN independently; no new AMD64 live requirement or deployment approval. |

### Software validation record

| Validation | Actual result and limits |
| --- | --- |
| Exact accepted current predecessor | PASS: installed rc.22 with its own installer, injected isolated post-start failure, restored rc.22 data/code/units through installed rc.23 coherent rollback, and separately completed successful rc.22-to-rc.23 forward update with candidate preparation before recovery and health gates. Host/runtime/provider effects are simulated; this is not native ARM64 adoption. |
| Historical compatibility transitions | PASS: existing exact dev.16-to-dev.17 Worker, forward-only host dependency, rollback/retry and controller-handoff harness; fixed rc.20/rc.21-to-accepted-rc.22 correction harness. No new rc.22 handoff was invented. |
| Release-byte binding | The final current-predecessor cycle bound 63 release files before/after; sorted relative-path/SHA-256/mode JSON hash `c16c5609f647512040fe24addb865bdcc1cffa9f1d768fc7f7bd362f32b849c4`, unchanged. There remain 13 managed units and four timers. |
| Native instrument safety | PASS 13/13 preflight tests. The existing verifier accepts actual saved policy only with explicit observation mode, retains its original default assertion, withholds malformed/private diagnostics, and preserves freshness/boot/source/dispatch limits. No native command was executed. |
| Static and preserved boundaries | PASS workflow shell syntax, existing release-neutral/content/link audit, exact upstream manifest preservation, same nine jobs/action pins and unchanged non-quality jobs, and `git diff --check`. |
| Complete regression and public surfaces | PASS 920/920 on Python 3.12.16 (16.847 seconds), compilation, shell parsing, public help and whitespace checks. Earlier 910-test checkpoint remains valid for its earlier source only. |
| Exact-head CI | Immutable-head push/PR CI receipts belong in the PR after the reviewed candidate is published. Local regression and historical workflow replay do not substitute for final-head CI. |
| Native UX-06 acceptance | NOT RUN. Current-source host adoption, recovery failure/rollback, package operations and reboot need separately approved host scope. No mail or provider mutation was performed. |

Overall UX-06 acceptance remains HOLD until the separately approved native scope
and integration review are complete. The final PR receipt identifies the actual
tested head and completed software validation; no merge or publication follows
automatically.

### UX-06 native rc.23 witness and canonical manifest correction — HOLD

Operator-pasted VM10 native Ubuntu 26.04 ARM64 results (2026-12-10 UTC),
exact rc.23 head `053dbe1aa8a7556c842717672525fe4949356337`:

| Group | Result |
| --- | --- |
| A0 baseline | PASS: rc.22, 62 files, 13 units, four healthy timers, doctor PASS, dedicated ext4, no guard. Baseline SHA-256 `72f1984374ec6a2b2f95b397be87057727573fdadf8b94f543fa6feca94d78f0`. |
| A1 adoption | PASS: installed rc.22 owner exited 0 for the exact rc.23 plan; 63 files, 13 units, healthy runtime, doctor and automation PASS, guard absent. One verified owner-created local .vwrec; existing 30 encrypted archives and one kit preserved, saved isolated offsite policy and zero retention unchanged. Post receipt SHA-256 `46ce5e289a102bad73b6f0ff7d8b8a70441d9681827413f69d65e416f1603036`. |
| Batch 1 | HOLD after successful adoption, because same-source check returned nonzero and the wrapper attempted to decode empty stdout. Summary SHA-256 `12f114eb56aa50f6f1678f8851a1af4eb3e61f84b85329adaafd56f519cd350a`. Do not reinterpret as failed activation or repeat rc.23 adoption. |
| A2 | FAIL: native repeat and original same-version immutable-content refusal, with only versions.toml differing and installed bytes exactly matching the canonical ARM64 frozen source manifest. Diagnosis SHA-256 `85f955e142bb6c3ca0d90ca1109be3a6bf79a8a27f7033c0f792d7d119ecac50`. PASS default-no, non-TTY refusal, stable catalog read-only/no published stable release, guided no-candidate, scheduled history unchanged. A stable release at the same installed version was not available for a native public-catalog test. |
| A3 | NOT APPLICABLE: direct rc.22-to-rc.23 has no required compatibility handoff. |
| A4 | PASS no-guard refusal; active-guard, wrong identity, quarantine and coherent rollback native exercises NOT RUN. No synthetic guard created. |
| A5/A6 | PASS local maintenance review, refresh cancellation, pre-reboot review and unchanged-boot refusal; package apply and actual reboot NOT RUN. |
| Batch 2 | HOLD; immutable bytes, units, protected files, all 31 archives, kit, and scheduled update history preserved. Summary SHA-256 `7e2efb6a111d42ba852d7ce8fd42f93afb884732580b0de512f425df964a3903`. Independent access to the private native receipt files, fresh offsite/provider readback and full current-source job evidence NOT RUN. |

**Corrective finding:** the same-release planner compared a source manifest
with both supported architecture digests directly to the updater's legitimate
canonical single-architecture manifest. The correction permits the exact
existing canonical serialization for the selected architecture, retaining
the exact source-manifest case and strict comparison of every other
release-owned path/byte. It does not ignore the manifest, accept arbitrary
semantic equivalence, permit a changed selected-architecture digest, or
assert that a frozen host contains other architectures' digest evidence.
The source still requires both architectures' validated pins. No installed
rc.23 content is patched. Corrective identity is `0.1.0-rc.24`; component
and action pins remain unchanged. Focused tests cover exact source, both
canonical architectures, stable and explicit source no-candidate paths, and
code/path/digest/architecture/noncanonical-manifest refusals. Exact accepted
rc.22-to-correction and actual rc.23-to-correction isolated CI transitions
remain required. Local full checkout unavailable (GitHub DNS resolution);
exact-head CI is required and its result is not yet claimed.

Native rc.24 adoption, repeated A2 on the selected corrective release and
remaining acceptance tests require separately reviewed live scope. A0/A1
receipts remain rc.23 evidence, not proof that rc.24 is installed or accepted.
Overall UX-06 HOLD. No integration or publication authorized.

## UX-06 accepted integration reconciliation — December 10, 2026 (America/Vancouver)

This later receipt records the administrator's completed Option B acceptance
and exact-tree integration. The original rc.23 FAIL and intermediate HOLDs above
remain evidence for their original observations; they are not rewritten as PASS.

| Identity / validation | Accepted evidence |
| --- | --- |
| Candidate / PR | `0754d474d6ab5596f25fdf0b2d5cd3830a914e50`, [PR #449](https://github.com/killer23d/VaultWarden-OCI/pull/449), closed following authorized squash-equivalent integration. |
| Integration / sole parent | `16961409bbc284799b3eecdd94a8a99faa520c06` / `cf446b5138f0b5e7a606f296b67360f713b92e69`. |
| Exact candidate and integration tree | `dd08034d5855c47542e2b17a9918b1582c4010ac`; accepted project `0.1.0-rc.24`. |
| Regression / candidate CI | 923/923 tests; candidate push [48605596158](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48605596158) and PR [48605616670](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48605616670), 18/18 jobs PASS. |
| Integration CI | [48652233484](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48652233484), 9/9 jobs PASS; 27/27 total. Rechecked at UX-07 entry against the exact accepted head. |
| Final native evidence | [Final accelerated-timer witness](https://github.com/killer23d/VaultWarden-OCI/pull/449#issuecomment-7601055258); summary SHA-256 `92d341dfad48671e38348e1c27088b7937a9bb3a980619f35ee4626e09397bf6`, nested final verifier `9949adf80fb22fb047363041bc9e4f66d29372235660db59ecf10ef29c9f3f36`, both exit 0. |
| Final acceptance / integration authority | [Administrator-authorized integration receipt](https://github.com/killer23d/VaultWarden-OCI/pull/449#issuecomment-7601190847), **ACCEPTED — OPTION_B_SCOPE_LIMITED**. |

Native disposable Ubuntu 26.04 ARM64 VM10 successfully adopted the narrow
rc.24 canonical-manifest correction. The same-source check then correctly
reported `already_active=true` and `available=false`. All other immutable bytes
and paths remained strictly verified. Exact source-manifest bytes and the exact
selected-architecture canonical serialization are the only accepted forms;
arbitrary semantic equivalence and ignored digest changes remain forbidden.

Separately approved Ubuntu maintenance changed 13 exact package versions,
verified the pre-maintenance application recovery point and left a clean dpkg
audit without automatically rebooting. The first readiness HOLD concerned
execution evidence, not a failed package upgrade. Natural health/DNS completion
resolved it. The separately approved normal reboot established a different boot
identity, successful opt-in Worker reconciliation and local invocation-bound
Fail Open evidence. The guide truthfully retained HOLD while three daily jobs
still had previous-boot history.

The administrator then authorized temporary runtime-only timer acceleration
for update-check, backup and maintenance. All three jobs completed; the original
schedules were restored and verified. There was no clock change or direct
service start. This establishes accelerated timer execution and restoration,
not the original daily cadence. Final local readiness, doctor and automation
passed with five current-boot completed required jobs, 63 immutable files,
13 units, four timers, healthy runtime, verified dedicated storage and no
recovery guard. All 33 preceding archives and the original encrypted kit were
preserved; one scheduled backup produced archive 34. The saved isolated offsite
policy and zero retention were preserved. These are operator-returned historical
observations, not direct access to private receipts or a fresh VM10 inspection.

The administrator explicitly accepted six native/evidence limits, retained as
**NOT RUN or unestablished**, not native PASS or automatically open defects:

1. Legitimate active-guard recovery, wrong offline identity, cancellation,
   quarantine entrypoint and actual coherent rollback.
2. Induced native update/maintenance source, configuration and guard drift,
   and partial package failure.
3. Public stable same-version discovery, because no stable release was published.
4. Original daily post-reboot cadence; accelerated completion and schedule
   restoration were accepted instead.
5. DNS and update-check source binding and timer-dispatch attribution.
6. Independent current provider/remote ciphertext readback and fresh offline
   decryption.

The UX-05 audit also remains valid: exact candidate
`43352bca705965e166dc4f4541880a3d8d9187d7`, integration
`cf446b5138f0b5e7a606f296b67360f713b92e69`, tree
`a6c90ce13b28fef5240a5f3747311a9a58d5eb0b`, sole parent
`6ecbc7cb421d05cb4caee117e26a9fdf105a4550`, 871/871 regression tests
and 27/27 CI jobs. Preserve its seven accepted native limits recorded above,
the original rc.21 DNS regression, and the validated rc.22 correction:
independent DNS ordering after health, timer-only bounded 60-second lock wait,
fresh acquired-lock preflight and the existing 90-second execution allowance.
No new UX-05 implementation defect was established by this audit.

The preserved baseline branch remains `03c3437b2191b052534718d94e2ce96f129c62aa` and default
`main` remains `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`.
The original UX-06 branch and ancestry are retained for corrective-transition
reproducibility. This acceptance did not authorize a release or production
deployment.

## UX-07 exception-driven troubleshooting and actionable alerts — candidate

The administrator explicitly authorized this stage after the entry-readiness
review and a repeat audit. This scope supersedes the provisional historical
UX-07 roadmap row; it does not repeat the already accepted UX-05 workflow.
Branch `ux/07-exception-troubleshooting` starts at exact accepted integration
`16961409bbc284799b3eecdd94a8a99faa520c06`. Changed immutable content
uses project identity `0.1.0-rc.25`. Upstream components, images, addons,
provider catalog and CI action pins remain unchanged.

### Repeat audit and bounded findings

| Finding | Scope / implementation decision |
| --- | --- |
| UX07-F01 — heuristic next-action routing | Replace broad check-prefix and reason-text keyword routing with a bounded structured issue mapping. Unknown evidence receives diagnostic guidance, not guessed repair. |
| UX07-F02 — missing troubleshooting guide | Add `vwctl guide troubleshoot`: read-only observation, evidence and impact, prerequisites, default cancellation, current-source/current-issue revalidation and explicit transition to the existing owner. |
| UX07-F03 — insufficient failure-alert context | Explain affected scope, evidence limitations, operational impact and safe supported next actions without embedding raw journal text or credentials. Keep existing transport ownership. |
| UX07-F04 — no autonomous backup freshness alert | Reuse the scheduled health path for bounded local receipt observation with the existing 36-hour threshold. Request the existing notification template only after releasing the mutation lock; delivery never changes the health result. No cloud poll, backup, new timer or daemon. |
| UX07-F05 — repeated continuing exceptions | Add narrowly scoped 24-hour reminder/suppression state with new/escalated exception handling, positive recovery and recurrence, and truthful failed-delivery accounting. It is not a mail queue or a replacement for transport retry policy. |
| UX07-F06 — simultaneous issues truncated | Present all detected issues in deterministic priority order and preserve each issue's evidence and next action. Storage and recovery restrictions govern all follow-up choices. |
| UX07-F07 — notification storage safety concern | Repeat audit found the installed exact `notify --event` path already checks dedicated storage in `operator_cosmetics.notify_failure`; alternate parsed forms are storage-gated by `update_cli`. This was not a confirmed rc.24 defect. Preserve that safety and cover the added persistent suppression state and revalidation in regression tests. |

The current-predecessor CI pin advances to accepted rc.24. Exact historical
dev.16-to-dev.17, rc.20/rc.21-to-rc.22 and rc.22/rc.23-to-rc.24
transitions remain fixed, using the historical target's own harnesses. A later
version must neither skip the canonical-manifest correction nor silently
broaden old public predecessor support to the new release.

### Native acceptance boundary and grouped plan — NOT RUN

No UX-07 native host mutation, actual notification delivery, provider mutation,
merge, release/tag publication or UX-08 implementation is authorized by the
software implementation scope. Existing Option B limits stay accepted for
their historical releases; they do not become new candidate PASS evidence.

| Group | Separately authorized evidence to obtain | Boundary |
| --- | --- | --- |
| A0/A1 baseline and adoption | Re-read the actual disposable ARM64 host, exact rc.24 files/units/storage/guard/runtime, saved policy and protected artifacts; then review the exact rc.25 owner plan and adopt if approved. | Do not infer current VM10 state from historical receipts; no manual immutable patching or repeated backups solely to make evidence green. |
| A2/A3 installed guide | Actual installed/NO_COLOR presentation, simultaneous observed issues, read-only opening/cancellation, guarded follow-up and unchanged files/config/policy. | No synthetic guard, broken mount or damaged runtime on populated VM10. |
| A4/A5 automatic alerts | On separately approved isolated test state, demonstrate genuine freshness/failure detection, duplicate suppression, continuing reminder, recovery and recurrence, delivery failure and mailbox evidence. | Do not age real recovery receipts, change the clock, move/delete archives or send mail without specific approval. Software fixtures do not establish native delivery. |
| A6 final reconciliation | Exact candidate source/unit/pin preservation, current runtime/doctor/readiness, protected archives/kit/offsite policy and truthful current-source/timer evidence. | Preserve accepted source/dispatch and external-readback limitations; no forced AMD64 native gate or production claim. |

### Software validation and review record

The repeat audit and independent review corrected several candidate-level
issues before publication: an unknown Doctor WARN must remain advisory; an
old successful journal entry must not cancel a new failure event; network
delivery must not retain the shared suppression lock and discard a different
concurrent alert; fresh offsite history must not hide missing current local
destination configuration; and an incomplete aggregate status must retain
sanitized known negative Doctor evidence. The latter was exposed by complete
regression and fixed without weakening the existing security-display test.

| Validation | Actual result and evidence boundary |
| --- | --- |
| Focused alert boundaries | PASS 111/111 tests across new alert cases and existing scheduling, operational evidence, notify routes and transport tests. Real temporary files and flock cover simultaneous distinct alerts, duplicate reservation, recovery during delivery, severity escalation and safe outcome merging; transports are test doubles. |
| Focused troubleshooting / presentation | PASS 19/19 new troubleshooting tests, 35/35 operations tests and 23/23 existing dashboard tests. Known failures remain visible with incomplete data; raw messages and unknown identifier text are withheld; navigation stays diagnostic-only when evidence is incomplete. |
| Complete regression | PASS 965/965 on Python 3.12.16, 17.853 seconds. This is software validation, not live ARM64 acceptance. |
| Static contracts | PASS Python compilation, shell parsing, authoritative help, release-neutral path/content/complexity and local documentation-link audit, YAML parsing of nine jobs and syntax parsing of all 30 workflow run blocks, and whitespace checks. |
| Current and historical transitions | Isolated current rc.24-to-rc.25 forward success and candidate-owned coherent rollback; exact dev.16-to-dev.17, rc.20/rc.21-to-rc.22 and rc.22/rc.23-to-rc.24 historical harnesses retained and locally exercised. Host/runtime/provider effects are simulated; final exact-head CI repeats these gates. |
| Release surface | 65 immutable source files, 13 managed units and four timers. All units and provider catalog bytes unchanged. Parsed manifest comparison permits only the project rc.24-to-rc.25 identity change; upstream component/image/addon pins and workflow action pin unchanged. |
| Exact-head compatibility/security CI | The draft stage PR records its immutable candidate SHA, push and PR workflow runs, job conclusions and final software-validation receipt. Local results do not substitute for that exact-head CI evidence. |
| Native / external scope | NOT RUN: rc.25 native installation/adoption, actual mailbox delivery/failure, natural 24-hour continuing-reminder cadence, live disruptive storage/guard/source/configuration negatives and live recovery/provider operations. No merge, release/tag, deployment or subsequent stage is authorized. |

Service-failure suppression is explicitly unit/configuration scoped; it does
not infer a new root cause inside a continuously failing unit. Backup local and
offsite exceptions retain separate identities and severity. The 24-hour window
is measured from the last attempt, including incomplete/failed attempts, with
an eligible observation/event required for a reminder. Provider retry/fallback
policy is unchanged. The original notification unit's 90-second timeout remains
the process ceiling; no tighter aggregate transport-time guarantee is claimed.

The software candidate is prepared for review and separately authorized native
acceptance. Prior Option B decisions remain historical acceptance of their
specified releases and evidence limits; UX-07 is not accepted or integrated by
these software results alone.

## UX-07 completed acceptance reconciliation — 2026-12-10

This append supersedes the preceding candidate-stage NOT RUN checkpoint only for the demonstrated scope. Administrator explicitly accepted Option B and all seven limitations and authorized exact-head squash-equivalent integration of [PR #450](https://github.com/killer23d/VaultWarden-OCI/pull/450). The [final acceptance and integration receipt](https://github.com/killer23d/VaultWarden-OCI/pull/450#issuecomment-7604159381) and [native evidence](https://github.com/killer23d/VaultWarden-OCI/pull/450#issuecomment-7604064294) are authoritative. Candidate `84637df391f55a44d87a548bac6e60b831b0fff8`, tree `96ff8f6ecc96063349555cd701418ad34a59b382`, accepted integration `76af92e2b45479afed1bcb406191a2cbee16bde1`, sole parent `16961409bbc284799b3eecdd94a8a99faa520c06`. GitHub native squash is disabled; exact-tree single-parent equivalent verified, native merged flag need not be true. Candidate push 48657945843 and PR 48658051305, integration [48673363396](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48673363396): 27/27 jobs; integration quality-unit 965/965 tests. Preserved baseline `03c3437b2191b052534718d94e2ce96f129c62aa`, default main `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`.

Operator-returned native Ubuntu 26.04 ARM64 VM10 evidence: exact rc.24 -> rc.25 owner-mediated update and same-source canonical no-candidate regression PASS; installed console, troubleshoot default exit/NO_COLOR, simultaneous automation/update issues, detail and cancellation PASS; 42/42 isolated ARM64 cases PASS; disabled notification SKIP without delivery or suppression change; natural current-source health timer PASS. Final OPERATIONAL, zero issues, doctor/readiness/automation PASS, 65 immutable files, 13 units, four timers, 35 archives (34 originals plus one owner pre-update snapshot), original encrypted kit, saved policy/zero retention, protected state and boot unchanged. Final group SHA-256 `34f95c527b19a7fe3dd5d2b3a531287d9d0941a97aa575dd1c44c5444f3f889a`. A single manual systemd update-check dispatch refreshed history; it was not timer dispatch and re-anchored the next trigger without changing timer definitions. Private host evidence was not independently accessed.

Accepted limitations remain NOT RUN/unestablished, not native PASS:

1. Actual operational delivery, failure/fallback and independent mailbox receipt.
2. Native induced stale-backup/service-failure episodes, live suppression/recovery/recurrence.
3. Natural 24-hour continuing reminder.
4. Native disruptive storage/guard/source/config drift and affirmative corrective owner navigation.
5. Current-source scheduled backup/maintenance; fresh predecessor history only.
6. DNS/update-check source and timer-dispatch attribution.
7. Independent provider and remote ciphertext readback.

Earlier stage limitations and original historical acceptance records remain unchanged. No release, deployment or new live mutation authorized by this reconciliation.

## UX-08 documentation, readiness and handover — candidate

Authorized base `76af92e2b45479afed1bcb406191a2cbee16bde1`, branch `ux/08-documentation-handover`, candidate identity `0.1.0-rc.26`; first executable checkpoint `4e6dc1707d223e102d292ae547809eb636742cef`. Upstream pins and systemd units are not changed. F01 manual discovery vs scheduled update history; F02 narrow CrowdSec interactive status failure; F03 guided guarded automation; F04 reviewed immutable source and guide-first manuals; F05 append UX-07 acceptance; F06 allowlisted local administrator handover. Existing mutation/scheduling owners and exact noninteractive forms are retained.

Checkpoint push CI [48830349273](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48830349273): 7/9 jobs successful, quality-unit and Ubuntu compatibility each ran 972 tests with one error in the existing first-run action ordering fixture, which still expected the intentionally superseded guidance. The new handover fixtures passed on that checkpoint; the ordering fixture is updated to require the guarded automation and manual-discovery guidance in sequence. New head focused, regression, documentation parity and exact-head CI must be verified separately. No local checkout/test execution claimed. Current predecessor rc.25; fixed historical corrective transitions preserved.

Native acceptance remains NOT RUN; A0/A2 exact populated ARM64 baseline and owner-mediated rc.26 adoption only after separate authorization; A3 fresh install/custody/activation on a separately approved blank-data ARM64 host; A4 installed handover, guide cancellation and day-2 observation; A5 separate isolated recovery/provider scope; A6 final source, protected state, schedules and readiness reconciliation. No production, release/tag, integration, destructive VM tests or UX-09 authorized. Stage remains HOLD until evidence is reconciled; exact candidate SHA and PR/CI receipt recorded externally rather than self-referentially.

## UX-08 completed acceptance reconciliation — 2026-12-11

**ACCEPTED — OPTION_B_SCOPE_LIMITED.** This append supersedes the preceding
candidate checkpoint for the demonstrated scope; it preserves every original
HOLD and accepted limitation. The administrator accepted all seven limitations
and authorized exact-head squash-equivalent integration of
[PR #451](https://github.com/killer23d/VaultWarden-OCI/pull/451).
The [final receipt](https://github.com/killer23d/VaultWarden-OCI/pull/451#issuecomment-7636552817)
and [supplementary audit](https://github.com/killer23d/VaultWarden-OCI/pull/451#issuecomment-7636801614)
remain the external acceptance records.

| Identity or validation | Accepted evidence |
| --- | --- |
| Accepted base / sole integration parent | `76af92e2b45479afed1bcb406191a2cbee16bde1` |
| Development branch / reviewed head | `ux/08-documentation-handover` / `1f9d353439487ce243f4fd60af0f7ab2354ff87d` |
| Accepted integration / identical tree | `79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7` / `aee46d2efb0c09079d2674dacca05ca04a4e9bba` |
| Integration mechanism | Native squash disabled; non-forced exact-tree single-parent equivalent independently verified. The closed PR's native merged flag is not the integration authority. |
| Final regression / focused behavior | 976/976; documentation/help parity, handover sanitization, current rc.25-to-rc.26 forward/coherent rollback and fixed historical corrective transitions passed. These are the recorded CI results, not a claim of a new local run. |
| Final CI | [Candidate push](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48836158318), [candidate PR](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48836248657), [integration](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48886251618): 27/27 jobs PASS. |
| Preserved branches | Baseline `03c3437b2191b052534718d94e2ce96f129c62aa`; default `main` at `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`. |

Operator-returned Ubuntu 26.04 ARM64 VM10 evidence established native installed
owner rc.25-to-rc.26 adoption, canonical ARM64 manifest, 66 immutable files,
13 managed units and four timers. Six installed console/cancellation cases,
direct and menu sanitized handover, same-source discovery and actual manual
discovery passed. Manual discovery preserved scheduled history. A separately
authorized manual systemd update-check dispatch refreshed persisted history;
it did not establish natural timer dispatch. Natural current-source/current-boot
health timer execution and independent fresh DNS completion were observed.
Final operational state was OPERATIONAL with exit 0, doctor/readiness/automation
PASS and no targeted troubleshooting exception. The 37 archives (36 originals
plus the owner's pre-update snapshot), original encrypted kit, saved offsite
policy, zero retention, protected bytes, boot, enablement and timer definitions
were preserved; no recovery guard remained. Private host evidence was not
independently accessed.

A6 summary SHA-256:
`29ec9d651619b90d2c94d19409026099aeeed5e89de906bf1d0c052b52b927ff`.
A6R reconciliation SHA-256:
`d42654b2ff2e43fdaca3ddb9cc2b304d38a1476ea0dccc763007abf70669d1c1`, exit 0.
The A0 HOLD compared six inventory keys with 13; matching shared values,
schedules and boot were unchanged. The malformed A6 checksum input was
strictly reconciled. The original A6 ATTENTION/1 truthfully observed health
`running_or_active` and execution `not_established`; a bracketed fresh
OPERATIONAL/0 observation subsequently passed. These were reconciled
acceptance-instrument findings, not a product correction or a successful first
attempt. An active job never proves successful completion.

The seven explicitly accepted native limits remain NOT RUN/unestablished:

1. Fresh rc.26 blank-data ARM64 installation.
2. Complete first-run custody, SMTP and guarded activation.
3. Deliberately induced unhealthy CrowdSec interactive status failure.
4. Additional adverse handover storage, guard and configuration-drift cases.
5. Fresh disposable populated-data restore on rc.26.
6. Natural rc.26 backup/maintenance and DNS/update-check source/dispatch
   attribution. Separately observed rc.25 work does not establish rc.26 work.
7. Independent current provider, external ingress and remote ciphertext
   verification.

All earlier accepted limitations and original receipts remain in force for
their historical scopes. Stage acceptance did not authorize release publication
or production deployment and does not waive mandatory final release evidence.

## UX-09 integrated acceptance and release readiness — implementation

The administrator authorized implementation on `ux/09-integrated-acceptance`
from exact accepted integration `79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7`.
The authoritative integrated native ARM64 contract and six supplementary findings
govern this stage. The older handover's proposed branch name is superseded.
Scope is final source/architecture/packaging review, semantic documentation
corrections, acceptance-instrument consolidation and exact-candidate evidence
reconciliation. Live host mutation, integration, stable version selection,
publication, tags and production deployment remain separately authorized gates.

### Accepted entry chain

The entry review independently checked all candidate push, PR and integration
jobs: 27 selected runs, 243/243 jobs. Exact candidate-tree equality and the
uninterrupted single-parent chain were rechecked locally before implementation.
All stages are accepted within their recorded scopes, including the explicit
later Option B limitations. A historical scope limit is not missing acceptance
of that stage, and is not an automatic waiver of this final release gate.

| Stage / PR | Exact accepted integration | Integration CI | Accepted regression and native scope |
| --- | --- | --- | --- |
| UX-00 / #443 | `6e89d2feac53a9cc7ac69af07b8b10471b0d117d` | [45453795403](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45453795403) | 588; documentation-only baseline, native not required. |
| UX-01 / #444 | `d5e0e81b2a8f418511e75e04daa4fd04aff164f5` | [45469003357](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45469003357) | 614; VM9 rc.17 installed status, readiness, health and scoped automation. |
| UX-02 / #445 | `8cbe7bd00131990420f5bb82e4b4211376b7d761` | [45475850475](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45475850475) | 662; VM9 rc.18 installed console/cancellation and immutable verification. |
| UX-03 / #446 | `2126c845cb44322e8ae3ac5197d5de6c4210f5ff` | [45510179390](https://github.com/killer23d/VaultWarden-OCI/actions/runs/45510179390) | 692; VM10 rc.19 clean install/custody/SMTP/security/activation; two accepted native negatives remain limited. |
| UX-04 / #447 | `6ecbc7cb421d05cb4caee117e26a9fdf105a4550` | [47444788402](https://github.com/killer23d/VaultWarden-OCI/actions/runs/47444788402) | 754; VM10 rc.20 local/remote verification, failure/cancel/retention preview and actual populated remote restore. |
| UX-05 / #448 | `cf446b5138f0b5e7a606f296b67360f713b92e69` | [48147685988](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48147685988) | 871; rc.21 DNS regression and validated rc.22 correction, native scheduling/security/reboot; seven limits retained. |
| UX-06 / #449 | `16961409bbc284799b3eecdd94a8a99faa520c06` | [48652233484](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48652233484) | 923; rc.23 canonical-manifest defect and validated rc.24 correction, maintenance/reboot/accelerated timers restored; six limits retained. |
| UX-07 / #450 | `76af92e2b45479afed1bcb406191a2cbee16bde1` | [48673363396](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48673363396) | 965; VM10 rc.25 adoption/troubleshooting, 42 isolated native tests, disabled-alert safety and natural health; seven limits retained. |
| UX-08 / #451 | `79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7` | [48886251618](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48886251618) | 976; VM10 rc.26 adoption/console/handover/history/natural health/final OPERATIONAL; seven limits reconciled above. |

These totals describe their historical tested heads. They are not nine new
suite runs. All original HOLDs and retries remain historical evidence. The
preserved baseline is still `03c3437b2191b052534718d94e2ce96f129c62aa`;
default `main` is still `16dc4c82a57234f8de8b54aa709a8ef32831f4e6`.

### Integrated audit and bounded decisions

| Finding / area | Decision and reviewed boundaries |
| --- | --- |
| F01 acceptance ledger | Append completed UX-08 reconciliation above; preserve original candidate HOLD, A0/A6 findings and all accepted limits. |
| F02 active jobs | Retain current runtime behavior. Existing evidence cannot safely classify an active job as normally progressing or overdue from completion freshness alone. Explain pending completion and bounded later observation in operations/tooling guidance; keep JSON states, readiness, nonzero exits, invocation/source/boot/dispatch gaps and genuine failure precedence unchanged. |
| F03 guarded activation | Corrected first, before preparing new activation procedures. Normal guide and advanced `automation enable --yes` are alternatives in separate copyable blocks. Manual service execution, saved retention/remote policy, DNS, edge changes, apt and reboot retain distinct consent and evidence. |
| F04 grouped instruments | Extend the existing read-only recovery preflight with optional `--console-smoke`, reusing the pinned console verifier/PTY cases. Explicit inventory scope compares shared/added/missing/changed entries; only full equality establishes preservation. Recheck source/storage/guard after observation. No poller, workflow framework or new mutation owner. |
| F05 release matrix | Record exact-candidate gates below. Preserve VM10 and prepare separate blank-data ARM64 scope. Earlier stage acceptance does not turn missing final evidence into PASS. |
| F06 semantic journey | Review command owners/arguments, menu/guide routes, operation order and cancellation. Correct generated offline-key custody wording: both local export and SMTP acceptance still require `SAVED`; SMTP acceptance is not mailbox or off-host proof. Align Worker guidance with current attestation, boot-disable owner, and failed/unattested diagnosis. Separate diagnostic reads from edge/backup mutations. |
| Execution / configuration | Dashboard, CLI, setup, handover and guides continue to delegate mutations. One TOML, one encrypted SOPS document and immutable provider metadata; no new dependency, service, timer, database or authority. |
| Storage / recovery | Dedicated-storage gates, separate operational/offline identities, `.vwrec` and encrypted ZIP boundaries, staging before restore, destination-specific readback, explicit retention and interruption/lock behavior retained. |
| Lifecycle / updates | Systemd remains owner; independent DNS result and bounded lock waits retained. Immutable selection/controller handoff, canonical manifest validation, quarantine/guard revalidation and coherent rollback remain narrow. No apt rollback claim or automatic reboot. |
| Security / notifications | Cloudflare-only origin filtering and CrowdSec INPUT-only ownership remain separate. Invocation-bound Worker policy/Fail Open, explicit boot opt-in and closed notification retry/fallback semantics retained. No credential wizard or periodic success mail. |

The integrated comparison covers 98 changed paths from the original baseline,
through exactly nine accepted integrations. No accidental temporary production
artifact, unapproved owner or narrowly justified runtime cleanup was found.
Historical corrective-transition fixtures remain test-only. Manuals and tests
are not copied into the installed immutable release.

### Candidate identity and packaging

Retain **`0.1.0-rc.26`**: this stage changes only manuals and acceptance tests.
No version-bearing file is modified. All installed release paths and executable
modes are byte-identical to accepted integration
`79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7` and its reviewed candidate
`1f9d353439487ce243f4fd60af0f7ab2354ff87d`. The whole repository commit changes;
the installed release identity does not. No same-version reinstall or fabricated
rc.26-to-rc.26 update is required or authorized.

Installer-owned packaging was exercised in temporary immutable trees for both
canonical architecture manifests: **66 files, 13 unit fragments, four timers**.
Git source archives contain the required new modules, manuals and entrypoints;
the installer copies the complete production package and unit directory.
The sorted `(relative path, installed mode, content SHA-256)` inventory,
serialized as compact JSON, has digest:

- ARM64: `c3ba1facc79833543057206d0422f027fabfee7decb17ad6ad069f2aecef2780`.
- AMD64: `467f2633d704d4becaf60be2b1ee5c36caac20aae871b90b73971dda47a4dba7`.

This is local packaging evidence, not a fresh native host inspection. The exact
candidate repository SHA is frozen in the PR and the subsequent validation
receipt; never embed a commit's own SHA inside that commit. The current CI
predecessor remains accepted rc.25 so unchanged rc.26 still exercises that real
distinct transition. Fixed dev.16-to-dev.17, rc.20/rc.21-to-rc.22 and
rc.22/rc.23-to-rc.24 target-owned harnesses remain unchanged. Any later installed
content correction requires separate rc.27 authorization and applicable
revalidation before its acceptance can be claimed.

### Grouped native sessions — prepared scope, NOT RUN

The principal gate is Ubuntu 26.04 OCI ARM64. AMD64 live-host work is not
required; existing best-effort automated coverage remains. The operator returns
sanitized pasted output; private evidence stays on the named disposable host.
Launchers must pin the repository/source and script checksums, verify host and
passwordless sudo, and fail closed. No secret values, keys, passphrases or raw
vault data are collected. A blank-host identity, attached blank disk, test-only
domain/credentials and isolated remote destination must be identified before
its mutation scripts can be finalized and approved.

| Session | Contract groups | Grouped purpose and consent boundary |
| --- | --- | --- |
| 1 — read-only inventories | A/G preflight; VM10 D/F/G witness | On VM10, combine exact installed source/storage/protected baseline with six console cancellation cases and local status/handover. On the new blank-data host, use the existing fresh-install preflight. No install, service change, provider write, mail, backup, restore or reboot. These inventories establish scope, not mutation consent. |
| 2 — first run and activation | A, B, initial G | On the separately approved blank host: guided install/dedicated storage/credentials and encrypted kit; independent custody acknowledgment; security owners, invocation-bound Worker Fail Open, trusted local HTTPS; separately approved DNS publication and guarded scheduling. Keep distinct consent prompts even when one session contains several operations. |
| 3 — protection and operations | C, D, recovery portion of G | Test-only local/isolated offsite backup, independent ciphertext readback, guided verification/selection/cancellation and disposable populated restore; optional operational notification configuration/delivery/mailbox, relevant failure evidence, actual services and four timers. Preserve original VM10 data and historical remote objects. Manual/accelerated/natural execution remain different evidence. |
| 4 — maintenance and reboot | E, applicable D/G | Group supported pre-reboot review with any separately approved host-package work. Reboot requires its own explicit authorization; after reconnecting, verify storage/lifecycle/Worker boot choice, automation and diagnostics without manual startup. Keep pre/post receipts and boot identities. |
| 5 — update boundaries and final review | F and complete G | Reconcile accepted native rc.25-to-rc.26 adoption against unchanged installed bytes; run applicable installed discovery/handover/cancellation and final protected-state review. Retain automated handoff/quarantine/coherent recovery evidence separately. Do not create an unsupported predecessor or replace VM10 to manufacture live failure coverage. |

Independent public/other-source ingress checks may accompany session 2 but must
retain their external vantage and correlate Docker-filter observations without
claiming that a timeout alone locates the denying layer. Natural timer windows
can overlap other safe observations; never force a timer or repeat a backup
solely to improve the display. Reboot's pre/reconnect split and off-host custody
or mailbox acknowledgments cannot truthfully be eliminated by grouping.

### Exact-candidate release evidence matrix

The following is the implementation checkpoint, not final release acceptance.
Historical evidence is reused only for explicitly unchanged installed behavior;
all new native sessions are NOT RUN. PASS denotes the stated scope, not a
blanket claim about the group.

| Required evidence | Classification at implementation checkpoint | Evidence / remaining work |
| --- | --- | --- |
| Entry stages and source identity | PASS | Exact accepted chain/trees, previous CI and preserved branches checked. |
| Integrated source, architecture and pins | PASS | Accepted 98-path diff and owners reviewed; no installed correction; exact upstream manifest/provider/Actions pins unchanged. |
| Packaging / immutable integrity | PASS locally; native refresh NOT RUN | Both architecture comparison trees match; earlier exact rc.26 native inventory remains scoped; session 1 must establish current host state. |
| Complete current software validation | HOLD pending exact-head CI receipt | Local focused/full/static/transition results are recorded separately below; prior CI is not new-head CI. |
| UX09-A fresh guided installation | NOT RUN / HOLD | Earlier rc.19 clean installation is historical; fresh rc.26 blank-data install, custody and safe continuation remain required. |
| UX09-B security and activation | NOT RUN / HOLD | Local source/security coverage retained; current independent external ingress, Worker provider readback, trusted HTTPS and authorized DNS/activation needed. |
| UX09-C backup and recovery | NOT RUN / HOLD | Earlier populated restore does not establish fresh rc.26 disposable recovery; isolated remote readback, offline verification and restored-data outcome needed. |
| UX09-D automation and notifications | HOLD | Historical rc.26 persistent scheduling, natural health and separate DNS completion PASS remain scoped. Current-source completion/dispatch distinctions and actual configured operational delivery/failure/mailbox remain NOT RUN/unestablished gaps. |
| UX09-E reboot and maintenance | NOT RUN / HOLD | Earlier package/reboot evidence is historical. Current exact-byte lifecycle, storage/Worker boot and post-reboot diagnostics need the approved new-host session. |
| UX09-F update and coherent recovery | PASS isolated; native forward PASS with applicability; live failure NOT RUN | Exact rc.25-to-rc.26 adoption is previously accepted and installed bytes are unchanged. Fixed/current isolated forward/rollback/handoff coverage is retained. A new same-version transition is SKIP, inapplicable; unavailable supported live failure coverage remains a limitation, not a fabricated PASS. |
| UX09-G complete administrator UX | HOLD | Historical rc.26 console/handover/cancellation PASS retained; combined instrument prepared. Full novice first-run/recovery/maintenance journey and current installed output remain NOT RUN. |
| Deployment-specific responsibility | NOT RUN / separate approval | Actual site network policy/private SSH, domain/provider account permissions, ciphertext/key/passphrase custody, real recipient/provider validation and retention choice remain the deployment administrator's responsibility. |
| Release recommendation | HOLD | Mandatory native and exact-head evidence remains incomplete at this checkpoint. No stable selection, release/tag publication, integration or production approval implied. |

Use PASS, FAIL, HOLD, SKIP or NOT RUN for each individual observed check in the
final receipts. Rows with mixed historical/current coverage must be resolved
per check before a final GO/HOLD/NO-GO decision.
An approved later live session cannot retroactively erase an earlier HOLD.

Proposed release-note scope is integrated administrator guidance, truthful
operational outcomes, guided setup/recovery/security/maintenance, explicit
automation and sanitized handover. These are proposed notes for review, not
published release notes or a new product major version. All inherited Option B
limitations, including actual alert fallback/suppression/reminders, unexpected
power loss, disruptive drift/guard negatives, wrong-key/coherent rollback
variants and positive-retention deletion, remain explicit unless applicable
new evidence closes them.

### Local implementation validation — 2026-12-11

| Check actually performed | Result and scope |
| --- | --- |
| Focused runtime/evidence/alerts/console compatibility | PASS 263 tests across 16 existing suites, Python 3.12.16; active/failure precedence, source/boot/dispatch, cancellation, non-TTY, real isolated locks and immutable-bytecode behavior. |
| Focused setup/recovery/security/update safety | PASS 241 tests across 15 existing suites, Python 3.12.16; real temporary files/locks and simulated external operations, no native claim. |
| Documentation and owner/consent parity | PASS 87 tests across six suites, including 4 documentation tests; final narrow reboot wording clarification rechecked with 4/4 documentation tests. Ten additional public help entrypoints passed. |
| Grouped read-only preflight and console helper | PASS 33 tests, including expanded/reduced/changed inventory scope, default no-console behavior, optional console isolation, output withholding and final source/storage/guard checks. |
| Complete repository regression | PASS **984/984**, Python 3.12.16, 14.622 seconds reported by unittest (15.224 seconds wall clock), exit 0. Focused counts overlap this full suite and must not be added together. |
| Static and supported command checks | PASS compilation, shell parsing, all 30 workflow shell blocks/nine jobs, existing authoritative CLI help step, existing release-neutral path/content/complexity/local-link audit and whitespace checks. |
| Current and historical transitions | PASS all three unchanged quality-unit workflow steps: exact dev.16-to-dev.17 and current rc.25-to-rc.26, rc.20/rc.21-to-rc.22, rc.22/rc.23-to-rc.24. 37 phase PASS markers, not additional unit tests. Real temporary immutable layouts; application/runtime/provider effects simulated. Fixture cleanup independently checked. |
| Historical evidence / pins | PASS previous HOST-ACCEPTANCE transcript prefix unchanged; prior UX-DEVELOPMENT content unchanged; no installed files, systemd fragments, provider catalog, upstream pins or workflow pins changed. |
| Local environment limits | Docker/image/package/packet/crypto integrations NOT RUN locally; required existing CI jobs must establish those environments. Native Ubuntu 26.04/Python 3.14/ARM64 not available locally. Root `setup.sh install --help` NOT RUN because sudo is unavailable; expected unprivileged refusal observed. No native host/provider/mailbox/reboot/restore exercised. |

**Checkpoint verdict: HOLD.** The implementation is prepared for exact-head
push/PR CI and separately authorized native acceptance. CI run references,
implementation SHA and PR reference belong in the subsequent non-self-referential
receipt and external PR handover. No new stable version or native mutation is
implied by these local tests.

### Exact implementation-head CI receipt — 2026-12-11

Implementation head `b12777a22d4a19e95526074c13a8b71556a101dc`, tree
`ab3cb2d02b3c7c88be83bc5411c575073521153a`, is the single-parent child of
accepted base `79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7`.
[Draft PR #452](https://github.com/killer23d/VaultWarden-OCI/pull/452)
targets `v3` exclusively from `ux/09-integrated-acceptance`.

- [Push CI 48890980608](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48890980608):
  **9/9 jobs PASS**, exact head and branch independently checked, attempt 1.
- [PR CI 48891046131](https://github.com/killer23d/VaultWarden-OCI/actions/runs/48891046131):
  **9/9 jobs PASS**, exact head and branch independently checked, attempt 1.
- Both runs' individual job conclusions were checked. Quality-unit,
  Ubuntu 26.04 compatibility and native ARM64 compatibility, Caddy build/config,
  admin exact-image, CrowdSec package, Resolute security, recovery crypto/ZIP and
  Docker packet integrations all succeeded. PR quality-unit job `150357372846`
  independently reports **984/984 tests, 19.079 seconds**. These automated
  integrations are not native disposable-host acceptance.

Changed files are the five current manuals (`HOST-ACCEPTANCE`, `INSTALL`,
`OPERATIONS`, `RECOVERY`, `TROUBLESHOOTING`), this development ledger,
`tests/host-acceptance/README.md`, `guided-recovery-preflight.py`,
`tests/test_administrator_documentation.py` and
`tests/test_guided_recovery_preflight.py`. The complete integrated diff review
included all 44 changed test/instrument paths as well as the production owners,
documentation and packaging/CI paths. No installed immutable content changes.

This later receipt commit changes only the ledger. Its own exact head, tree and
push/PR CI are supplied in the PR/handover after independent verification,
avoiding self-reference. Before any native session, use that frozen instrument
commit and checksums while retaining the exact historical installed source as a
separate expectation. Prepared copy-and-paste launchers combine VM10 baseline,
console and handover, and separately inspect a named blank-data ARM64 host.
Their current scope is read-only; mutation-session details remain blocked until
host, disk, test credentials/domain, destination and permitted operations are
identified and approved.

**Software implementation validation: PASS at the stated head. Stage/release
verdict: HOLD for mandatory integrated native evidence.** No live mutation,
integration, stable-version selection, release publication, tag or production
deployment has been performed. Next action is to review PR #452 and the grouped
read-only host inventories, then authorize only the concrete disposable-host
mutation session whose prerequisites and boundaries have been verified.

## UX-09 formal acceptance and integration reconciliation — 2026-12-17

Append-only record. UX-09 was accepted under administrator-authorized Option B
at exact candidate `855f8d32c0823f75da897820675cfd3f2bb10142`, tree
`c3c2d1e430cc4e71671fa295cac5efa2b3f17163`, rc.27. PR #452 was closed
after verified squash-equivalent integration at
`f03897d0ab73281acb8a254917533bf89b7bc096`, sole parent
`79bba51d19a82c9fd1de5aa1a04e6287dd1c91b7`. Integration CI 50232206536
passed all nine jobs; full regression 987 tests. The
[formal acceptance](https://github.com/killer23d/VaultWarden-OCI/pull/452#issuecomment-7831224384)
and [integration/audit reconciliation](https://github.com/killer23d/VaultWarden-OCI/pull/452#issuecomment-7831302158)
remain authoritative for the full scope, HOLD/retry records and earlier
limitations. The rc.26 recovery-staging defect was corrected in rc.27; fresh
native ARM64 stopped installation, offline verification, restoration of the
populated fixture and subsequent approved operational activation were reported
PASS. Historical isolated backup retrieved independently; new isolated
publication and readback verified. The previous credential-custody incident
and operator-attested revocation/reauthentication and subsequent read-only
reconciliation remain recorded without sensitive details. All 28 required
readiness checks PASS; five required services successful current boot; final
ATTENTION solely optional notification delivery warning.

Preserve all seven final P4F limitations without upgrading their evidence:
1. Optional alert/mailbox delivery not established.
2. Update-check dispatch and source attribution not established.
3. DNS dispatch and source attribution not established.
4. Health/backup/maintenance dispatch only best-effort systemd-reported.
5. Worker boot successful completion but source attribution not established.
6. Local Worker Fail Open history distinct from independent provider Route readback.
7. Actual stable discovery not exercised; no stable project release existed.

All prior accepted UX-09 and earlier Option B limitations remain as recorded,
including actual mailbox/failure paths, natural execution versus dispatch,
effective loaded-unit scope and unsupported stable predecessor/provenance.
P4F receipt bytes remain operator-held. Native operational acceptance is not
stable-release safety acceptance. R-01 and R-02 remain stable blockers until
corrective candidate and applicable native acceptance; R-03 previously
deferred; S-01/S-02 remain stable-specific gates and S-03 conditional.

## Recovery safety correction — implementation checkpoint

Authorized from the exact integrated rc.27 tree, proposed rc.28. The baseline
temporary fixture replay reproduced R-01 (backup exit 0, active guard digest
unchanged, aged bound archive deleted), R-02 (interruption escaped the promotion
handler with restored config/original data), and R-03 (malformed receipt
marker remained after successful new backup). See the original audit receipts
and the candidate's focused recovery safety regression suite. External effects
in local fixtures are simulated; actual temporary files, lock, rename,
process SIGKILL and fsync calls are exercised. No native host fault injection
was performed.

R-01 binds deletion to the validated guarded local archive and protects its
name in both age and explicit remote keep-last policies; verifies the current
backup before automatic retention; refuses ambiguous recovery state. The update
owner revalidates snapshot bytes under its mutation lock before binding.
R-02 separates ordinary restore from release rollback; durable journal and
explicit reconciliation preserve original state until the commit decision,
block admission while unresolved, and fail closed on identity ambiguity.
No new archive format, dependency, systemd unit, upstream pin, or provider
interface. R-03 deferred: receipt-history convergence is not required for
R-01/R-02 and preserving corrupt historical state needs its own bounded policy.
No stable publication, native corrective acceptance or integration authorized.
The exact candidate commit/tree and CI receipts are external to the tree.

## RS-02 corrective checkpoint

The immutable rc.28 candidate `aaca8d305f68b892748cb5445151c955134bba60`
(tree `9538aaf8375aceaf4da9f38b57ae35d7406bac2e`) remains historical
evidence. Operator-reported native ARM64 isolated regression passed 1,000
methods including all 13 recovery safety methods. This was not a stopped
installation or destructive acceptance.

Independent source review identified RS02-A0-F01: the dedicated state mount
could disappear after the CLI preflight but before the recovery owner read
an absent guard, permitting destructive remote pruning. The exact rc.28
reproduction used a simulated remote; no provider mutation occurred.
The rc.29 corrective candidate establishes storage identity before guard
interpretation under the existing mutation lock, rechecks after enumeration
and before each deletion, and blocks further deletion on loss or drift.
Already-issued provider requests are not atomic with local mount checks.
No upstream pin, archive schema, CLI grammar, provider ownership, or
historical acceptance change. R-03 remains deferred; S-01/S-02 and
conditional S-03 remain for release preparation. Native rc.29 isolated
regression and all destructive and integration gates remain separate.


## RS-02 Phase H security correction (rc.32 development checkpoint)

RS02-H-SEC-I05 is a confirmed release blocker. Immutable rc.31
`9af5e3202ddfdf5a02f98a62da7f66cb7d7025d6` (tree
`fa80a3c2662bc1e12ee78e4a305c44833ec8a12e`) passed 1,026 native
ARM64 tests and the accepted A–G recovery boundaries. VM4 preparation,
runtime activation, CrowdSec setup and Worker invocation were observed;
manual Fail Open confirmation was required after the experimental API path
failed. Both formal security rechecks failed: trusted TLS, root and API
passed, but bare and slash admin URLs returned upstream HTTP 200 while
Doctor incorrectly reported PASS. The adapted catch-all proxy preceded
the standalone disabled-admin response. This is ineffective edge
enforcement, not evidence of successful unauthorized admin login.
The same rendering defect existed before RS-02 (preserved predecessor branch, earlier UX integration,
v3 and rc.30); preserve earlier acceptance as scoped historical evidence.

The correction groups disabled-admin denial with the other exclusive
Caddy handles and validates the supported live route graph in Doctor.
The existing explicit trusted HTTPS readiness contract is retained.
No upstream pins, recovery/retention/update/mutation-lock owners,
provider ownership or systemd schedules change. Exact-head behavioural
CI and native stopped adoption/reconciliation are separate gates;
no new destructive recovery replay, stable release or integration is authorized.


## RS-02 accepted integration and RS-03 development entry

RS-02 accepted under Option B, scope-limited, by the administrator. The
[final acceptance closure](https://github.com/killer23d/VaultWarden-OCI/pull/453#issuecomment-7918951009)
and [integration receipt](https://github.com/killer23d/VaultWarden-OCI/pull/453#issuecomment-7919557468)
retain all historical failures, qualifications and accepted limitations; no
new native evidence or stable-release authorization is implied. Accepted
rc.32 source `4113440dac4567d1aed0828d8968f4ddc7413edf` was integrated
as `2df889a05a4d7814639030b6d8642821527c63f6`, exact tree
`362709fedb3fad9fdb44682848c310d8b851ea54`, sole parent
`f03897d0ab73281acb8a254917533bf89b7bc096`. The candidate and integration
CI runs passed 27/27 jobs; fresh clean unprivileged local regression
passed 1,029/1,029. The original acceptance branch and its history persist.

The dedicated `release/rs03-stable-readiness` branch is based on that
integration. This rc.33 **development checkpoint is not a frozen release
candidate**. S-03 catalog discovery now enumerates the complete bounded
catalog, selects the highest semantic stable version, rejects ambiguous
stable aliases, malformed eligibility flags and inconsistent tag/archive
URLs, and reports incomplete enumeration as failure. No automatic fallback
to an older release. Notification test lock permissions are explicitly
0600; production permissions and lock checks are unchanged. Exact
baseline reproductions: catalog 8 methods with 12 failing assertions;
notification 12 methods with 1 error at umask 022. Local correction tests:
catalog 10/10, notification 12/12, complete clean regression 1,039/1,039.
Independent experimental patches were reviewed, not treated as accepted
production changes. All evidence is local development unless explicitly
identified as historical accepted native or remote CI evidence.

S-01/S-02, R-03 serialized recovery receipt convergence, secrets metadata,
monotonic timer presentation, exact final candidate acceptance, supported
transition and artifact verification remain open. Stable release NO-GO;
no publication, production, native mutation or integration of this branch.
The five work packages and original 24 historical deferrals remain tracked
in the PR #453 reconciliation; retain the highest-value scheduled offsite
failure/recovery/mailbox operational exercise and all previous limitations.

### Additional rc.33 corrective checkpoint (not acceptance)

- Recovery receipt writers now reload state under the common mutation lock;
  malformed bytes are preserved in private digest-named evidence files before
  replacement, unknown schemas are refused, and manual verification rejects
  changed ciphertext. Doctor, inventory and bounded health checks no longer
  infer successful verification from a timestamp alone.
- Structured SOPS metadata uses the native Ubuntu `python3-yaml` package;
  the installer verifies it. Edited secrets retain the original recipient set.
  Synthetic pinned SOPS 3.13.3 tests verified quoted recipients, both identities,
  semantic values and rotation. No production credentials were used.
- NEXT reporting observes actual systemd D-Bus calendar/monotonic deadlines;
  missing evidence is unknown, not a guessed schedule. Units are unchanged.
- Native validation, supported predecessor/dependency transition, authenticated
  public release artifact contract and operational offsite/notification
  acceptance remain open. Neither this checkpoint nor the preceding checkpoint
  is the final candidate or approval for integration/release.
