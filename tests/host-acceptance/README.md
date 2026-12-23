# Reusable host acceptance tools

**Current software-release tooling only.** These are not installed
appliance commands, and they are not a replacement for the supported
`setup.sh`, `vwctl`, or the complete
[Host acceptance](../../development/acceptance/HOST-ACCEPTANCE.md) checklist.

**rc.13 disposable-host P2/P3 audit:** The guarded G9A/G9C and
G11B-G11G one-shot scripts were tied to a single disposable VM,
immutable installed source and exact private-data/remote object pins.
Their operator-reported outcomes and immutable source-commit links are
archived **in one place** under
[Host acceptance, P3 provenance](../../development/acceptance/HOST-ACCEPTANCE.md#p3-one-shot-audit-provenance-historical-not-active-replay-tools).
The eight executed source scripts are intentionally **not retained as
active runnable tests** after this PR. G9B/G11F perform destructive
restores; never reuse an archived command on a live appliance or against
historical Box objects. Preserve acceptance evidence, not duplicated
infrastructure automation. Permanent, reusable regression coverage
remains in `tests/test_*.py`, targeted integration tests and CI.

| Tool | Appropriate target | Effect |
| --- | --- | --- |
| `production-new-host-preflight.py` | New blank-data Ubuntu 26.04 ARM64 candidate, exact reviewed source commit | Read-only version/source/host/boot-disk/blank-volume inventory and private evidence; no format or installation consent |
| `production-readiness-inventory.py` | Explicitly selected already-installed appliance host | Read-only installed version, storage/custody, doctor/timers/status and private evidence; do not use for a blank VM |
| `dashboard-console.py` | Explicitly selected installed appliance with its exact reviewed source | Verify immutable release and units, then bounded exit/default-no terminal paths; no operation approval |
| `guided-recovery-preflight.py` | Explicitly selected installed ARM64 appliance with a clean exact installed-source checkout | Reuse the checksum-verified immutable verifier, inspect current protected baseline and print a sanitized read-only receipt; `--observe-saved-policy` inventories an existing policy without approving/changing it; no candidate adoption, remote access, identity extraction, scheduling change or restore |

The recovery preflight's default retains its original local-only, zero-retention
baseline assertion. `--observe-saved-policy` instead records the actual validated
non-secret destination and retention with `observed_not_approved` and
`remote_access=not_tested`. It also retains bounded current-boot, source,
freshness, invocation and dispatch labels from installed status; historical
success and local Worker confirmation are never promoted to fresh provider
readback. The same exact host, installed source/version, file/unit counts,
domain, dedicated storage, guard and protected-file checks still apply.

The instrument and installed-source checkout have different roles. A newer
reviewed instrument may inspect an older installed release: verify the
instrument's SHA-256 and its checksum-pinned `dashboard-console.py` companion,
then pass the older release's exact clean checkout through `--source` and its
commit through `--expected-sha`. Do not pass the instrument's candidate commit
as the installed expectation before adoption. Record the command exit code and
receipt checksum separately; PASS here is a bounded baseline inventory, not
update/recovery acceptance or permission to mutate the host.

### Group compatible observations

Use `guided-recovery-preflight.py --observe-saved-policy --console-smoke` to
combine the exact installed baseline with the six existing console exit/default-No
checks. All existing explicit host, source, version, Ubuntu, storage UUID, domain
and file/unit count arguments remain required. The option does not start a guided
operation; it reuses the existing bounded PTY checks and discards terminal text.
Without `--console-smoke`, the baseline does not open the console.

The receipt's `console_smoke` result is separate from its overall verdict.
`inventory_comparison` declares schema and scope, counts shared entries, and
lists added, missing and changed paths without publishing their values or
digests. Matching shared keys does not prove full preservation: six matching
entries compared with 13 entries is expanded scope and `full_match=false`.
Full unchanged source/custody, storage and absent-guard checks are still required
for the overall baseline PASS. A baseline PASS is not completed recovery,
current provider protection, off-host custody or a fully accepted release.

Prepare each one-shot from an exact repository commit and independently supplied
SHA-256 pins, including companion scripts. Verify with
`sha256sum --check --strict` before execution; malformed checksum input is HOLD,
not a reason to bypass verification. Require the selected host and passwordless
`sudo -n`, use isolated Python (`/usr/bin/python3 -B -I`), and keep JSON receipts
under a private `0700` directory with `0600` files. Print only an allowlisted
summary, exit status and receipt checksum for the administrator to paste back.
Never collect secrets, private identities, ZIP passphrases or raw vault content.

Group first-install/custody/security work on a separately authorized blank-data
host, and installed observation on the populated witness. The existing
`production-new-host-preflight.py --purpose fresh-install` is the blank-host
owner; do not run an installed baseline on an empty host or reinstall the
populated witness. Use `https_readiness.py` for bounded trusted loopback HTTPS
after an authorized first start. Public ingress and direct-origin denial still
need independent external observations.

If an observed scheduled job is active, preserve that initial receipt. Inspect
its existing invocation/start/timeout information and take a bounded later
read-only observation; do not poll until green, restart a service, clear a
failure or accelerate a timer without separate approval. Keep both receipts.
`running_or_active` does not establish normal progress, completion, current
source or natural dispatch. A failed, blocked, deferred, stale, unknown or
unresolved observation remains explicit; a later result does not rewrite it.

Reboot necessarily has pre-reboot and post-reconnect parts. Record the original
boot identity and protected baseline before separately authorized reboot, then
verify resulting state without manual startup. Every mutation session must name
its host, exact installed/candidate source and approved operations before a
checksum-pinned launcher is issued. Grouping reduces copy-and-paste work; it
does not combine distinct consent boundaries.

Permanent source-level and integration acceptance for the software
lives in `tests/test_*.py`, `tests/acceptance_*.py`,
`tests/acceptance_edge_packet.sh` and GitHub CI. The software
release checklist remains in
[Host acceptance](../../development/acceptance/HOST-ACCEPTANCE.md) and
[Development](../../development/DEVELOPMENT.md#software-release-readiness-versus-site-deployment).

**Historical archive:** all original numbered ARM64 one-shots, the
disposable restored-host scripts and P8M–P8V OCI/Cloudflare
investigations (and their script-specific tests) are recorded in
[Historical infrastructure acceptance](../../development/acceptance/HISTORICAL-INFRASTRUCTURE-ACCEPTANCE.md).
The exact original files remain retrievable via the pre-consolidation
commit linked there. **Do not replay them:** some mutate disks,
cloud provider policies, mail, backup remotes or reboot.

For rc.13, the historical recovered-data VM remains a protected
reference fixture. A **separate blank-data disposable Ubuntu 26.04
ARM64 VM** completed P0/P1 and subsequently the supported P2 install,
real local/Caddy/Admin and isolated local/offsite encrypted recovery
gates through P3-G11G; the populated Box restore returned precisely
the original saved item and eliminated the post-backup test item.
Source was pinned to `fd56313255c97992dc55c1475d94477597b88602`;
later docs-only commits do not retroactively establish live-host results
against a different release source. The operator additionally reported
Admin/Caddy/restore working, a scoped manual smoke rather than a full
browser/SMTP mailbox acceptance. External origin-denial packet testing,
reboot/timer/Worker re-arm, and applicable upgrade/initial-custody
variants are still separate gates or explicit NOT RUN limitations.
This acceptance is **not production release GO**.
