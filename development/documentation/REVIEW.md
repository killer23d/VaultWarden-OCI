# Runbook documentation refinement — review record

Date: 2026-12-26. Baseline and exact implementation are recorded in
[the verification record](VERIFICATION.md) and [prewrite inventory](BASELINE-INVENTORY.json).
Previous native acceptance, limitations and separate publication gate remain unchanged.
No appliance runtime, dependency pin, protected host, cloud resource or credential
was changed. No new release was tagged or published.

## Architecture and size

Seven task runbooks, five reference documents and a concise README; the eight
old manual paths remain compatibility navigation with their existing headings.
The technical security and configuration reference content is retained with
verified corrections, core schema bounds, catalog ranges and an explicit
maintainer-only legacy credential boundary. Historical acceptance is unchanged.
The new documentation files are in [runbooks](../../docs/runbooks/) and
[reference](../../docs/reference/). Documentation tests now cover relocated
manuals, exact parser routes/options for fenced examples, config catalog rows,
and internal file/anchor resolution. Release-surface assertions require all
new runbooks and references; safety assertions for activation remain in place
and are checked across all manuals.

Original administrator surface (README, release notes and eight manuals):
35,993 whitespace-delimited words. Revised administrator surface including
compatibility pages: approximately 17,250 words. Routine operations dropped
from 9,729 words to about 525; OCI setup from 2,774 to about 1,400. Reading
time is approximate (200 words/minute), not procedure execution duration.

## Review passes and observed corrections

1. **Technical correctness, scoped.** Reinspected actual parsers, dispatch,
   setup guide, security guide, host maintenance guide, backup/restore owners,
   config parsing/catalog, systemd definitions, custody and release packaging.
   Reconciled Cloudflare DNS and distinct Worker token, platform and release
   admission, current-boot vs historical observations, default retention,
   interactive confirmations, guided restore, and plain Ubuntu maintenance.
   Corrected Cloudflare token creation navigation from current upstream docs;
   exact tagged Caddy module permissions checked through the repository connector.
   Added separate origin refresh and trusted local HTTPS probe to recovery
   sequence after identifying that security guide alone does not refresh the
   origin filter. Added explicit first-use SSH fingerprint review.
2. **Junior administrator journey, scoped.** Re-read fresh OCI setup through
   interactive install, first-start, normal operation, weekly maintenance,
   manual/offsite backup, and same/replacement-host recovery. Separated
   provider-owned actions from server commands and added completion
   checklists; restored safety prerequisites before cutover, retention and
   automation. Commands are labeled by execution location and destructive
   confirmations are identified. This is a source/document walkthrough,
   not execution on OCI or an actual junior-admin usability study.
3. **Consistency, scoped.** Checked maintained documents and historical
   navigation against baseline owners and final file tree; the previous
   long manuals are navigation, not duplicate instruction sources. An
   obsolete development README anchor was corrected. Existing dashboard's
   repository recovery-document reference resolves through compatibility
   navigation. Preserved original release notes' qualification limits.
   Explicitly excluded internal scheduling commands and an unsupported
   new diagnose CLI from the administrator command reference.

## Validation record

- Exact baseline push CI 10/10 passed (run 51992473572); repository release
  listing empty at prewrite check. No stable artifact is represented as
  already published.
- Prewrite baseline indexed 233 tracked files, 75 parser routes (including
  nested and internal routes, not 75 public commands), 152 visible parser
  argument records, 29 Vaultwarden catalog settings, template settings,
  secret categories, runtime paths, 13 systemd units and exact version pins.
- [Examples inventory](EXAMPLES.json): fenced shell examples checked with
  bash -n and actual applicable argparse parser; TOML and YAML snippets
  syntax-parsed. Inline references extracted for review (some are partial
  command routes and are not standalone commands). Full valid template
  parsed with a public fixture recipient. No destructive or provider
  mutating operation was run for documentation validation.
- Full local repository discovery suite passed 1,100 tests, including seven
  documentation tests and the extended release-surface test. Subsequent
  text-only refinements were rechecked with those documentation tests and
  the release-neutral CI audit. Python compilation, Bash source parsing,
  advertised CLI help and local CI static documentation audit passed.
- Exact-head source package rehearsal and hosted CI are reported against
  the actual final tree in the pull request, not asserted to have run here.
- External official documentation read for OCI, Cloudflare, CrowdSec,
  Caddy module, Ubuntu apt, rclone/Box, Vaultwarden. No live tenancy/provider
  state was inspected; UI variations and real provider scopes remain on-site
  review requirements. The tagged Caddy web page was inaccessible through
  web search but the exact file was retrieved via GitHub connector.
  Also reviewed [Box's authentication overview](https://developer.box.com/guides/authentication/index).

## Disposition

This is a documentation-only candidate for review. The three passes were
distinct source/document reviews by the same agent, not three independent
human reviewers, and did not exhaustively reproduce every runtime branch or
every provider interaction. Scope is intentionally reported as scoped, not
universal defect-free qualification. All reproducible issues from the
performed checks were corrected. No separate runtime defect was demonstrated.
Final integration remains HOLD until exact-head CI, package inclusion and
remaining independent technical and junior-administrator review are accepted.
No residual publication or deployment risk is accepted by this document.

## Focused final integration review — 2026-12-26

The operator authorized the focused documentation review and squash integration
into v3, and explicitly directed that public release remain on HOLD. The review
rechecked the setup/frontend and setup guide, host maintenance/reboot guide,
recovery flows, command and systemd owners, release authentication contract and
baseline invariants. It corrected three practical gaps: SSH key creation before
instance provisioning, the exact conditional first-start consent/Fail Open steps
and OCI HTTPS cutover order, and recording/entering the prior boot identity for
reboot verification. The README and installation guide now refer to actual
published immutable releases rather than hard-coding a temporary publication
state.

No provider or native operation is rerun, no residual risk is waived, and no tag,
public release or deployment is authorized. The earlier EXAMPLES.json is retained as the original rewrite inventory;
its source line positions precede this focused correction. The current fenced
examples are revalidated by the documentation tests. Documentation checks and
exact-head CI for this final correction are recorded in PR #456.
