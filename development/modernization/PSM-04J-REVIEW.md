# PSM-04J — Native mount namespace correction

**Publication HOLD; corrected native acceptance NOT RUN.** This review
supersedes the engineering disposition in PSM-04I, not its historical
evidence. The exact descendant containing this record requires all hosted
jobs to pass before the scoped VM2 comparison, and a separate fresh native
acceptance chain before release qualification.

## J1 — Investigation checkpoint

Verified starting commit `75769a5ba0b6529b3fafde9b69650762c4087718`,
tree `911827903bf3f637c918d679f505c5d7471a9678`, and
[CI 52454878351](https://github.com/killer23d/VaultWarden-OCI/actions/runs/52454878351):
12 of 12 jobs successful. These qualify only the starting candidate.

The original F01 error reproduced on VM2 under actual installed
update-check hardening (exit 1). The PSM-04I comparison also exited 1:
`mount namespace evidence is malformed or ambiguous`. The operator verified
all checksums in original comparison evidence manifest
`156f0dc6ee98e778c37977d0d956e0dfd390205d645f66342f769dd8e8b44822`.
The compared I module digest was
`48875415a66dca44d0e20eb7d5587b29458031097c4a8990eb7cf51529cb8258`.

The exact supplied host and sandbox ext4 rows have valid relationships:

```text
274 49 8:16 / /var/lib/vaultwarden-oci rw,relatime shared:326 - ext4 /dev/sdb rw,stripe=256
670 635 8:16 / /var/lib/vaultwarden-oci ro,nosuid,relatime shared:514 master:326 - ext4 /dev/sdb rw,stripe=256
660 670 8:16 /state /var/lib/vaultwarden-oci/state rw,nosuid,relatime shared:515 master:326 - ext4 /dev/sdb rw,stripe=256
```

Both state directory observations had device 8:16 and inode 1703937;
primary root inode 2; unchanged UUID
`f35ba206-998a-4afc-9f03-9bea127ebce6`. Parsed independently, these
three rows do not reproduce the I error. The actual failure originated
in `storage.py:_parse_mountinfo()` calling `_mount_path()` for every
filesystem root, including unrelated nsfs roots. nsfs mounts can have
kernel namespace-handle roots (for example `net:[4026533140]`) rather
than absolute paths. The operator's subsequent predicate probe verified
the I module and reported precisely two rejected nsfs rows among 38 PID 1
records and two among 40 caller records, all `invalid mountinfo path`,
with namespace-handle root and absolute mount target. No other records
were rejected. This confirms a production parser defect, not an alias
relationship or acceptance instrument failure.

The I real-systemd CI fixture tested the ext4 loop topology and attacks
but did not create/require a real nsfs namespace bind in the mount table.
It therefore did not establish coverage of this production Linux mount
table shape. Optional shared/master fields, per-mount ro versus
superblock rw, parent IDs and observed paths were not the root cause.
The common parser may fail any storage-verifying caller, not just
update-check. The I eight-unit/caller audit remains applicable; no
additional native failure or success is inferred.

## J2 — Implementation checkpoint

Keep all records, including nsfs. Recognize a strictly shaped kernel
namespace-handle root only for nsfs; every mount target and every ordinary
filesystem root remains canonical absolute. Parse the kernel's ASCII
record delimiters rather than treating unrelated Unicode whitespace as
field separators. Reject malformed/ambiguous fields, IDs, access modes,
device numbers and paths; distinguish the namespace, row and safe
predicate in error diagnostics without echoing mount sources or paths.
Topology checks remain unchanged in intent: host exclusive full writable
mount; matching device/type/root; exact authorized state alias, parent,
namespace and inode equivalence; writable alias and filesystem; no
additional host or sandbox descendant mounts. In particular, an nsfs
mounted inside the dedicated filesystem is still rejected, not ignored.
No production unit, UUID, marker, iSCSI, boot exclusion, recovery or
mutation contract is relaxed, and no OCI runtime exception is added.

## J3 — Qualification checkpoint

Mandatory fixtures use the operator's ext4 records verbatim and synthetic
nsfs records with the observed handle form (not purported native rows).
Regression covers legitimate and hostile nsfs locations, incorrect device,
root, parent, inode and access mode, malformed fields and safe diagnostic
labels. Hosted real-systemd test now creates an actual foreign namespace
bind outside the selected target, proves it is represented as nsfs with a
handle root in both tables, verifies the exact hardened writable-state
view and rejects foreign nsfs under state in addition to the existing
same-filesystem host-bind rejection. Both Ubuntu 26.04 architecture
jobs require that real integration; no mock replaces it. The loop fixture
tests topology, not production block admission. Local development has no
systemd mount privilege; hosted and native results must be independently
recorded against the exact candidate, not inferred from fixture tests.

Local regression: 1,248 tests passed (including 20 storage namespace
and 4 native comparison tests); all Bash syntax, embedded Python compilation,
documentation audit and instrument checksum verification passed. This local
run uses Debian/Python 3.12, not a supported production installation.
The exact hosted qualification receipt must supply the final CI and artifact
pins without creating a new unqualified documentation-only descendant.

## J4 — Evidence and continuity checkpoint

Keep the original P-A closure and open P-B, all P-B manifests enumerated
in the I review, the I failure manifest above, original approval, chain
and VM3 independent encrypted custody unchanged. The new comparison is
read-only diagnostic evidence; it cannot qualify corrected installation,
actual scheduled service, fresh storage adoption or recovery. Do not
overwrite/patch the installed original release or update it via an
unsupported predecessor. Follow the I fresh-chain decision: preserve both
VMs pending separate operator disposition, retain historical evidence,
and use a new admitted P and new candidate-bound approval, source,
instrument, evidence base and event list after authorized abandonment of
the blocked original. Keep K's independent encrypted historical custody
separate. Re-run every required case, including natural update-check and
both storage transports; no relabeling or weakening retirement gates.

## J5 — Native handover checkpoint

After exact hosted qualification, the separately pinned
`native/PSM-04J-VM2-Probe.sh` is the sole next comparison on the current
VM2. Its companion `native-storage-probe.py` checks the installed original,
I source and corrected J source inside one actual transient systemd
sandbox matching the installed unit. The operator uses the candidate,
tree, hosted artifact and instrument digests obtained independently from
the qualification receipt. The script verifies prior evidence and original
admission, host/platform, immutable installed bytes, UUID and unchanged
storage identity/marker. It seals new sanitized diagnostics even on HOLD.
Expected exits: original 1, I 1, J 0. No actual installed service restart,
production mutation or native execution by engineering. Return the receipt,
then decide the next stage; do not proceed automatically to installation,
timer execution, retirement, PSM-05 or publication.
