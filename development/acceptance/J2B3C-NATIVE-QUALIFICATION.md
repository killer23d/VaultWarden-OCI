# J2B3C targeted ARM64 native qualification

**Not execution authorization.** Require exact corrected commit/tree, both
architecture CI jobs and full regression success, exact image/archive/scan
identities and reviewed security disposition before starting. Retain all
earlier receipts; no contact with production or VM8. VM8 remains stopped.

Reuse the existing disposable VM9 without reformatting the volume, resetting
credentials, re-running first-run setup, changing provider state or using the
public same-version updater. If a guard fails, stop and preserve evidence.

1. In Cloud Shell validate prior J2B1, J2B2R3, J2B3A and VM9 activation
   manifests; prove VM8 stopped via OCI metadata. Establish the exact VM9
   instance OCID, SSH host-key binding, ARM64 OS, boot ID, dedicated mounted
   volume UUID and current immutable source against prior receipts. Do not
   substitute an ambiguous hostname or current branch head for an exact ID.
2. Collect sanitized current source, release inventory, image IDs and layers,
   package inventory, configuration/encrypted-secret checksums, storage,
   Worker/current-boot status, timers, local/remote archive metadata, Doctor,
   HTTPS, and recovery transaction guard. Do not export credentials or
   private identities. Preserve prior evidence and archive checksums.
3. Create and verify a fresh recovery artifact with the existing supported
   recovery owner. Independently decrypt and verify its exact manifest on
   Cloud Shell using the existing offline custody workflow; never transmit the
   offline private identity to VM9. Validate configuration and fixture scope.
   Retain independent verified copy and original pre-mutation evidence.
4. Fetch exact candidate and verify commit/tree; stage source and frozen
   architecture manifest before stopping anything; build candidate Caddy on
   VM9 using a unique frozen image tag. Verify actual package inventory,
   binary hash, required modules, linked floors, JOSE v3 absence, immutable
   base, and full-image identity against the qualified ARM64 CI evidence.
   If independent build produces a different image identity, preserve the
   discrepancy and require review; binary equality alone is insufficient.
5. Only after explicit development procedure review: coordinate with the
   existing mutation lock, stop automation and application using their
   supported owners, record enabled states, and preserve the old immutable
   release directory and image separately. Stage using the normal installer
   release layout under a collision-free development identity. Verify exact
   content, canonical launchers and units before selection. Never overwrite
   the existing same-version directory, bypass recovery guards, or change
   protected source. Preserve config/encrypted-secret/storage identity. Keep
   predecessor and verified recovery available if activation fails; do not
   auto-restore or silently roll back potentially mutated persistent data.
6. Start via the supported lifecycle; verify actual running container IDs and
   package versions, trusted local/public HTTPS, login/sync smoke scope,
   CrowdSec/Cloudflare status and Doctor. Re-enable the same persistent
   automation state only after readiness. Verify unchanged configuration and
   encrypted credentials.
7. Use candidate `sudo vwctl host-upgrade check --json` after recording
   package inventory, apt holds and boot ID; require a complete no-removal
   preview, compare the Oracle kernel/dependency plan and record remaining
   held/phased packages. Under separately approved maintenance scope run
   `sudo vwctl host-upgrade apply --yes --json`; verify recovery artifact,
   dpkg/apt success, package changes and reboot-required flag. If the package
   operation fails, hold; inspect apt/dpkg and preserve application recovery.
8. If reboot required, record pre-reboot boot ID, application, Worker,
   persistent timers, storage and available host console; reboot explicitly
   in the qualification procedure, not via package maintenance. Reconnect
   using the same SSH identity. Prove changed boot ID, expected running kernel,
   current-boot application recovery, Worker invocation-bound Fail Open
   evidence and automatic health and DNS natural timer dispatch. Do not
   manually start timers merely to claim natural convergence.
9. Record boot/current-source/job proof, package inventories, image and
   binary identities, doctor and recovery receipts. Recheck VM8 stopped,
   protected Git refs and historical evidence. Keep unresolved prior
   qualifications scoped. No merge, publication, production cutover or final
   security acceptance follows automatically.

A consolidated Cloud Shell launcher must be bound to the final candidate and
previous exact VM9 identity/evidence before any execution. Its SSH target,
storage/recovery custody, stage selection and controlled reboot procedure
must be validated against the existing private Cloud Shell receipts; do not
invent those values from a public repository or substitute VM8.
