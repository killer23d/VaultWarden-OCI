# PSM independent review

## Verdict: HOLD

Three release-blocking defects, one material defect and one minor documentation
gap are open. Exact-head CI has not executed. No production code, test or
workflow was changed by this review. No PR was merged, nothing was published
and no OCI or provider host was contacted.

## Reviewed source

| Item | Value |
|---|---|
| Branch | `release/0.1.0-psm` |
| Reviewed HEAD | `f295c587f28c6df990b861f4ae090dd9dba52bdf` |
| Last implementation commit | `82c9b3f16f2f59dcfa1ccc5a09c0ecff9110bd10` (HEAD adds only PSM-STATUS text) |
| Diagnostics integration baseline | `0861dd5df604ea949493930818851b7c635ba1f8` |
| Development branch base | `330553e52b81d3895ad87e0397902750f80a345f` |

Ancestry from the development base through the diagnostics baseline to HEAD was
verified on a full (unshallowed) clone. Line numbers below refer to the reviewed
HEAD. The review covered the delta from the diagnostics baseline.

## Release-blocking findings

### RB-1: Setup cannot be rerun after a partial failure

**Location:** `vaultwarden_oci/setup.py` lines 590-601 (new preflight in
`main`); `vaultwarden_oci/install.py` lines 400-401.

**Explanation:** Release installation creates empty, root-owned, mode 0600
`secrets.sops.yaml` and `age-key.txt` placeholders. Identities are generated
later. The new preflight treats any existing path as real material, and
`_secure_file` rejects an empty file. A failure after release installation but
before secrets publication therefore blocks every rerun. This includes a
failure after key generation but before secrets creation, which leaves the
encrypted-secrets placeholder empty. The error text still tells the
administrator that rerunning is safe.

**Evidence:** A harness created both placeholders and ran `setup.main` with host
operations mocked.

- Diagnostics baseline: preflight passes and the storage stage is reached.
- Reviewed HEAD: `FAIL required secret file must be uid 0, mode 0600, and
  non-empty: .../age-key.txt`; the storage stage is not reached.

**Correction:** In the preflight, treat an empty regular placeholder with the
expected owner and mode as absent. Keep refusing symlinks, wrong owner or mode,
and non-empty encrypted secrets without a non-empty operational key.

**Regression test:** Drive `main` with each placeholder combination:

- both empty: proceeds;
- valid key with empty secrets: proceeds;
- empty or missing key with non-empty secrets: refuses before storage mutation;
- symlink or wrong mode: refuses.

### RB-2: The TLS qualification test cannot pass

**Location:** `tests/acceptance_caddy_config.py`, `qualify_tls_handshake`:
line 91 (Go client) and line 123 (Caddy start).

**Explanation:** Two independent defects exist.

1. The embedded Go client assigns `err` without declaring it.
2. The fixture is named `tls-Caddyfile` and is started without
   `--adapter caddyfile`. Caddy parses it as JSON and exits. The detached start
   hides that failure.

The `caddy-config-integration` job runs this file on both architectures. The
failure also precedes `check_build_security` (line 407), so the linked-module
security floor assertions no longer execute. The hybrid TLS evidence described
by PSM-04 has never been produced.

**Evidence:**

- Pinned builder (`caddy:2.11.9-builder-alpine`): `undefined: err`.
- With only the declaration added: `connection refused`. The container log
  shows `config is not valid JSON`.
- With both fixes in a temporary copy, on amd64:

```text
MODE=hybrid VERSION=TLS 1.3 CURVE=X25519MLKEM768 CIPHER=TLS_AES_128_GCM_SHA256
MODE=classical VERSION=TLS 1.3 CURVE=X25519 CIPHER=TLS_AES_128_GCM_SHA256
MODE=tls12 VERSION=TLS 1.2 CURVE=X25519 CIPHER=TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256
```

This is diagnostic evidence from a modified copy, not qualification of HEAD.

**Correction:** Add `var err error` and `--adapter caddyfile`. Print the fixture
container log when the probe fails.

**Regression test:** The complete acceptance file, including the security floor
checks, passes on amd64 and arm64 at the corrected SHA.

### RB-3: The mandatory release-neutral audit fails at HEAD

**Location:** `development/modernization/PSM-STATUS.md` lines 334 and 481; audit
step in `.github/workflows/ci.yml` (quality-unit).

**Explanation:** Both lines name a protected branch with a forbidden
product-generation label.

**Evidence:** Running the audit script extracted from the workflow on a clean
HEAD clone exits 1 and lists both lines. CI run `52184696570` (`adfe08c4`)
already failed for this reason. PSM-STATUS does not record that failure.

**Correction:** Reword both lines without the label, and record the failed run.
Do not weaken or exempt the audit.

**Regression test:** The existing audit step exits 0 at the corrected SHA.

## Material non-blocking findings

Correct this before release; it breaks the primary day-2 interface.

### M-1: Dashboard menus erase action results

**Location:** `vaultwarden_oci/dashboard.py` line 475 (`_clear` inside
`_menu_selection`) and the loop in `_menu` starting at line 498.

**Explanation:** `_menu` previously cleared once. It now clears again after
every handler returns. Output from handlers that do not pause disappears
immediately on color terminals. Affected output includes Diagnostics
"Guided troubleshooting", cancelled confirmations and input rejection warnings.

**Evidence:** A harness selected `g` then `b` with color enabled. At the
baseline no clear sequence followed the troubleshooting result. At HEAD one
did.

**Correction:** Clear once per menu entry, not on every `_menu` iteration.

**Regression test:** With color enabled, assert no clear sequence follows a
non-pausing handler's output before the menu is redrawn.

## Minor findings

### m-1: No procedure for creating a hybrid offline identity

**Location:** `docs/runbooks/02-INSTALLATION.md` (near line 80),
`docs/runbooks/06-DISASTER-RECOVERY.md` lines 49-52,
`docs/reference/COMMANDS.md` line 130, and `_kit_readme` in
`vaultwarden_oci/recovery_ux.py`.

**Explanation:** Headless setup requires an existing hybrid recipient. The
documents name Age 1.4.0 for deriving it, but do not say how to obtain, verify
or generate it on a workstation. The kit README does not say that using the
identity needs a hybrid-capable Age. An older distribution package may not be
usable.

**Correction:** Document official download, verification, generation and public
recipient derivation. State the tool requirement in the kit README.

**Regression test:** Assert the kit README states the minimum tool requirement.
Exercise the documented generate and derive commands with the pinned binary.

## Areas reviewed without a finding

This is source review plus the amd64 evidence listed below. It is not universal
security clearance.

- **Encryption:** New artifacts require one hybrid stanza. SOPS requires exactly
  two hybrid recipients and refuses other key services. SOPS runs with stripped
  `SOPS_*`/`AGE_*` variables and temporary home and config paths. Runtime load
  validates custody before decrypting. No classical fallback was found.
- **Custody and redaction:** Crypto subprocess errors are suppressed, the
  redaction pattern covers hybrid identities, and failed downloads remove
  partial files.
- **Recovery:** Restore validates the artifact and SOPS pair before rekey. The
  restore transaction is unchanged. The real recovery and rekey test passed.
- **Storage:** Root and boot lineage are excluded. iSCSI state, persistence,
  filesystem UUID, device match and volume marker are checked. Mount bindings
  and the Docker guard prevent root-filesystem fallback. The runbook covers
  manual recovery after reconnect. Native behavior remains unqualified.
- **Diagnostics:** Quick mode still consumes only the local status observation.
  The Complete probe set is unchanged. An explicit mode or subsystem combined
  with a support bundle is refused.
- **TLS configuration:** The generated TLS 1.2/1.3 policy has a unit assertion.
  Documentation states the client fallback and Cloudflare limitations.

## Verification performed

Ubuntu 26.04 amd64 container, Python 3.14.4, clean HEAD clone:

| Check | Result |
|---|---|
| `python3 -m compileall -q vaultwarden_oci tests` | PASS |
| `python3 -B -m unittest discover -s tests -q` (`PYTHONPATH=.:tests`) | PASS (exit 0) |
| `acceptance_age_recipient_crypto.py` (Age 1.4.0, SOPS 3.13.3) | PASS |
| `acceptance_recovery_crypto.py` | PASS |
| `acceptance_recovery_kit.py` | PASS |
| `acceptance_secret_editor.py` | PASS |
| `acceptance_caddy_config.py`, amd64 Docker host | FAIL (RB-2) |
| Release-neutral audit | FAIL (RB-3) |

Not run by this review: arm64; historical update-transition and release-artifact
rehearsal steps; the edge packet, CrowdSec and admin-image jobs; SOPS and Age
provenance re-verification; OCI, iSCSI, Cloudflare, OpenSSH and Vaultwarden
client compatibility checks. The environment declined a local replay of the
remaining quality steps.

## Remaining gates

1. Correct RB-1, RB-2 and RB-3, with the regression tests. Correct M-1.
2. Execute exact-head CI on both architectures. The PSM-04 push runs ended
   `action_required` without jobs, so they are not evidence. The last successful
   run found, `52184332247` (`99a283e9`), predates PSM-04.
3. Complete the external cases in `PSM-04-NATIVE-ACCEPTANCE.md`: Cloudflare
   origin negotiation and OpenSSH session evidence.
4. Complete native ARM64 acceptance, including iSCSI reboot and missing or wrong
   volume, per `PSM-03-NATIVE-ACCEPTANCE.md`.
5. Demonstrate independent off-host decryption and a populated-host restore.
6. Keep release reconciliation, publication and production deployment as
   separate authorizations.

## Corrective handoff

Work on `release/0.1.0-psm` only.

1. Fix RB-3 first so quality-unit can report other results.
2. Fix RB-2 (two edits plus failure logging). Run the full Caddy acceptance file.
3. Fix RB-1 in the preflight only, with the placeholder matrix test.
4. Fix M-1 and add the output persistence test. Address m-1.
5. Run local discovery, the release-neutral audit and the Docker acceptance
   files before pushing. Unit discovery alone does not cover RB-2 or RB-3.
6. Ask the maintainer to approve the pending workflow runs. Record executed
   job results for the exact SHA; do not record `action_required` as PASS.
7. Request a delta re-review of the corrective commits only.
