# PSM workstream plan

## Authorization and scope

PSM-01 is the bounded first stage of the pre-release Post-Quantum and Storage
Modernization workstream for VaultWarden-OCI 0.1.0. The operator authorizes
development and CI qualification, including commits and pushes to one
authoritative candidate branch. Native OCI acceptance, protected-host
mutation, merge to `v3`, tagging, public release and production deployment
remain excluded until separately authorized.

The appliance remains fresh-install only. `release-predecessors.json` stays
empty. The workstream must preserve diagnostics, recovery, rollback,
credential custody, origin protection, CrowdSec, and systemd ownership
boundaries. It must not add project cryptographic primitives or fork
Vaultwarden.

## Verified baseline

The remote baseline was checked on 2026-12-27:

- `v3`: `330553e52b81d3895ad87e0397902750f80a345f`
- PR #458 head: `8a81c2c9f9b62a68ee7452eceaaa6bb3b55819c3`
- PR #459 head: `0861dd5df604ea949493930818851b7c635ba1f8`
- integration branch `release/0.1.0-dxi`:
  `0861dd5df604ea949493930818851b7c635ba1f8`
- one authoritative modernization candidate:
  `release/0.1.0-psm`, created from the verified PR #459 head
- no published, draft or prerelease GitHub release
- `versions.toml` remains at 0.1.0
- public predecessor manifest remains intentionally empty

## Stages

1. **PSM-01 — contract and feasibility:** enforce Ubuntu 26.04-only host
   admission, retain amd64/arm64 build paths, audit active CI and documentation,
   and prove Age 1.4 hybrid ML-KEM-768 + X25519 interoperability with the
   supported SOPS pin. Record bounded iSCSI and TLS requirements.
2. **PSM-02 — cryptographic integration:** update project-managed Age identity
   creation, SOPS recipient metadata, new recovery archives and focused tests
   only after PSM-01 interoperability evidence supports implementation.
   Keep SOPS 3.13.3, install an exactly verified upstream Age 1.4 binary on
   both architectures, reject legacy `AGE-SECRET-KEY-` and `age1...`
   project-managed identity material at mutation boundaries, and preserve the
   distinct operational/offline custody model.
3. **PSM-03 — storage modernization:** implement bounded iSCSI and
   paravirtualized block-device behavior through existing storage owners.
4. **PSM-04 — integrated qualification:** explicitly qualify the exact Caddy
   transport policy and isolated hybrid handshake, unify diagnostics with the
   dashboard presentation while retaining `vwctl diagnose` as authority,
   ground administrator/OCI documentation in the implemented Ubuntu 26.04
   custody/storage/transport boundaries, and run affected local/CI/source
   verification. Prepare, but do not execute, real Cloudflare and SSH/native
   acceptance without separate authorization.
5. **PSM-05 — release reconciliation:** independently review publication
   risks, then await authorization for integration, tag and release.

Later-stage implementation is outside PSM-01.

## PSM-01 acceptance gates

- Unsupported operating systems fail in the shared authoritative admission
  path before dependency installation or storage mutation.
- Ubuntu 26.04 Resolute is the only accepted production OS.
- Both `amd64` and `arm64` remain represented in code and CI.
- Active documentation and CI describe the new support contract; historical
  evidence remains unchanged.
- Official Age 1.4 and SOPS 3.13.3 binaries have recorded upstream provenance
  and architecture-specific checksums, with disposable encryption, decryption,
  editing and recipient rotation proofs.
- Any unavailable interoperability proof is recorded as HOLD; no weaker
  encryption mechanism is selected to avoid a blocked proof.
- `PSM-STATUS.md` records exact commits, commands, results, CI references,
  limitations and the next actionable step.
- Publication remains HOLD.

## Storage and TLS boundaries

PSM-01 requires the following bounded design:

- The installer remains cloud-provider neutral. A paravirtualized block device
  is the recommended OCI default because it has no guest-side target connection
  authority. Standard Linux iSCSI is supported only after the administrator
  or platform has attached a block device and established the initiator,
  target, network and CHAP custody. Setup must not become an iSCSI client
  manager or store target credentials.
- The storage owner continues to admit a real local `/dev` block device,
  reject boot/root lineage, prove ext4/xfs identity and mount by stable
  filesystem UUID. PSM-03 may add transport-aware systemd mount ordering for
  iSCSI (`_netdev` and the existing bounded mount/device guard), but must not
  add a provider abstraction, multipath owner or automatic target discovery.
- Caddy and direct SMTP retain certificate/hostname verification and the
  closed TLS policy. TLS modernization must come from supported upstream Go,
  Caddy and Python implementations: enable the upstream TLS 1.3 hybrid
  X25519MLKEM768 behavior where available, retain TLS interoperability and
  do not implement project cryptography. Caddy build metadata and a real TLS
  negotiation probe are required on amd64 and arm64 before acceptance.
- Post-quantum data encryption is mandatory for project-managed Age/SOPS and
  new recovery archives. Hybrid TLS key exchange is a separate bounded
  transport measure and does not replace storage/archive encryption or prove
  end-to-end application confidentiality.
