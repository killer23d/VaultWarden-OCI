# PSM-04K — Native storage admission correction

**Publication HOLD; corrected-candidate native qualification NOT RUN.**

## K1 evidence and root cause

The candidate `883084ad6204336a33413133eee2bbde01e6b38e`,
tree `8706e72751af1e801f27329006dcd8d9285ba2aa`, source SHA-256
`9e5dacb1fdd4692da920a90c520233d89c2e4c9bf73f44ad6f12c7fa94a13aba`
and instrument manifest SHA-256
`c29d85856ef533fc15deb43dd13fbf3c12d0889f3b9fbba10acb121168454458`
were independently reconciled with the remote branch, Git tree inventory,
and [CI 52458386903](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52458386903)
(12/12 successful, 1,248 regression tests). Before editing, every one of
296 exact blobs was retrieved and hashed and the reconstructed tree matched.
The local commit is synthetic rehearsal history, not a remote identity.

The operator's K1R2 diagnostic receipt manifest
`ceab4f41c6c773ca2e79c62a9bb909ba388d23f395fa5e1b8fafca5065eff128`
reports the exact original guard exit 2 at storage.py:422. All selection
predicates except mountpoint shape passed; the observed representation was
`mountpoints: []`, writable boolean false, disk, one row, no children.
The persistent alias resolved to the authorized 50 GiB local blank disk.
Both PID 1 and caller mount tables parsed successfully with zero selected
device mount rows, separate boot/root/EFI lineage, no holders/slaves or
partition children, positive matching kernel disk sequence and blank
signature evidence. The local transport did not require iSCSI tools.
No storage mutation or P-A observation/closure occurred.

The earlier K1 launcher used the wrong parent for the begin directory.
K1R2 verified the unchanged original begin, manifest
`1caec06a246e6f13a617f7b8b5018aedfbd1c8aa08b87c46d086ead16a7ea8b7`,
under the actual nested `evidence/H-P-A-begin` directory. The historical
approval SHA-256 remains
`5a649cc7ca072c6117edd7f3a5c85cba921bd437acf833fec0076fa3a027a769`.
Preserve the operator's original and diagnostic manifests and bytes.

## K2–K4 corrective implementation and bounds

Accept exactly `[]` and `[null]` as candidate unmounted representations,
only with corroborating host and caller mount tables by kernel block number.
An absent or null field, malformed JSON/duplicate key, incorrect path,
non-boolean RO, unsupported type, children, mixed/duplicate or foreign
mount targets, missing mount evidence, or contradictory selected-device
mount fails closed. Runtime/require-mount paths still refuse either empty
shape. The existing mounted ext4/XFS topology, legitimate nsfs handles,
UUID/marker, sequence, boot lineage, transport and persistent iSCSI gates
remain required. Empty mountpoint evidence alone does not prove blank media;
signature and consequential provisioning checks are unchanged. No new OCI
runtime behavior or service changes.

The native guard now emits a fixed operation and storage preflight predicate
on HOLD. The coordinator relays only the closed rejection protocol, never
remote messages, argv or stderr. Unknown responses remain HOLD; success
witness checks and existing staged ledger validation are unchanged.

Positive and negative regression fixtures include the observed empty-list
shape, legacy single-null form, local and iSCSI, existing XFS/ext4, hidden
host/caller mounts, malformed or unavailable mountinfo, duplicate JSON,
read-only and invalid device shapes, and secret-safe guard rejections.
The existing hosted real mount namespace fixture additionally verifies
a mounted loop is refused as unmounted and the real unmounted kernel view
corroborates lsblk. It is a disposable loop topology test, not real block
admission or native ARM64 acceptance.

## Qualification and continuity

Local final implementation: 1,257 unit/bounded integration tests passed
(Python 3.12.16); Python and embedded payload compilation, Bash syntax,
instrument checksums, documentation/path audit and synthetic source-release
rehearsal passed. ShellCheck and Docker are unavailable locally; hosted
real-systemd, architecture, crypto, security and historical transition jobs
remain independently required. The exact descendant must pass all required
GitHub Actions jobs; local rehearsal is not Ubuntu 26.04 native qualification. Do not change pins,
publication/security policy or the previous candidate's evidence. Record
actual final remote commit/tree, source and native instrument hashes and
run IDs in the separate qualification receipt to avoid an unqualified
documentation-only descendant.

No third VM is required. K remains VM3; VM4 can be considered for reuse
provided the corrected read-only guard, exact new source identity, existing
blank-state and independently verified provider attachment identities all
pass. Do not reuse the old approval or begin receipt. Prepare a separate
fresh candidate-bound approval and ledger after explicit authorization;
the sequence P → RI → I → RP → FINAL is unchanged. Formatting and
installation remain separate authorized native cases. PSM-05 and
publication remain HOLD.
