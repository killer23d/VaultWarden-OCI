# PSM — Next native ARM64 acceptance stage

**NOT RUN. Requires separate authorization.** This is a run order and the
cases added by PSM-04R. It is not acceptance evidence. The storage cases stay
in [PSM-03-NATIVE-ACCEPTANCE.md](PSM-03-NATIVE-ACCEPTANCE.md) and the
Cloudflare and SSH cases in
[PSM-04-NATIVE-ACCEPTANCE.md](PSM-04-NATIVE-ACCEPTANCE.md).

## Entry conditions

- The exact candidate commit and tree, with all 12 CI jobs passing, as recorded
  in [PSM-STATUS.md](PSM-STATUS.md). Record the release artifact SHA-256.
- Two disposable OCI Ubuntu 26.04 ARM64 instances with dedicated test volumes:
  host P (paravirtualized) and host I (single-path iSCSI). Console access.
- An approved non-production Cloudflare zone, test SMTP mailbox, isolated
  offsite rclone destination and approved SSH administration clients.
- A trusted off-host Linux workstation prepared with the
  [offline recovery identity](../../docs/runbooks/02-INSTALLATION.md#create-an-offline-recovery-identity)
  instructions. Disposable test data only.

Do not contact production or earlier protected hosts.

## Run order

Stop at the first failure, preserve sanitized evidence and report it.

1. **Install.** Follow the [installation runbook](../../docs/runbooks/02-INSTALLATION.md)
   exactly. Host P: headless `--auto` with the workstation recipient. Host I:
   interactive with setup-generated custody and verified kit export.
2. **Interrupted setup** (R1–R4 below), on disposable hosts before populating data.
3. **Storage:** PSM-03 cases N1–N10.
4. **Transport:** PSM-04 cases C1–C4 and S1–S4.
5. **Populated recovery:** D1–D4 below.

## Interrupted setup

| Case | Action and expected result |
| --- | --- |
| R1 | Interrupt after the release is installed but before the operational key exists. Rerun with the same values: setup completes and reuses the recorded data volume without reformatting. |
| R2 | Interrupt after key generation, before secrets exist. Record the operational public recipient first. Rerun: the same recipient remains and setup completes. |
| R3 | Terminal-driven generated custody: interrupt, then follow [resume an interrupted setup](../../docs/runbooks/02-INSTALLATION.md#resume-an-interrupted-setup) before reboot. No second identity is generated; the kit export verifies. |
| R4 | On a completed, stopped disposable host, record hashes, then move `secrets.sops.yaml` aside (repeat for `age-key.txt`). Rerun setup with the existing recipient: it refuses before storage mutation and changes nothing. Restore the original and verify hashes. |

## Populated recovery and independent off-host decryption

| Case | Action and expected result |
| --- | --- |
| D1 | With a supported client, create items, a folder, an attachment, a Send and two-factor enrollment. |
| D2 | Create and verify a `.vwrec`, publish it offsite, and retrieve it to the workstation without using either server. |
| D3 | On the workstation, using only the offline identity: `./age/age -d -i offline-age-identity.txt -o recovery.tar SELECTED.vwrec`; list and extract into a private directory; run `sqlite3 payload/data/db.sqlite3 "PRAGMA integrity_check;"` (expect `ok`) and `SOPS_AGE_KEY_FILE=offline-age-identity.txt sops --decrypt --output /dev/null payload/etc/secrets.sops.yaml` (expect exit 0). Then securely remove the plaintext. |
| D4 | Restore the retrieved archive on a fresh replacement host per [disaster recovery](../../docs/runbooks/06-DISASTER-RECOVERY.md#3-replacement-host-after-total-loss). The D1 data, attachment and two-factor login work. |

SOPS 3.13.3 must be obtained and verified on the workstation from the official
release before D3.

## Disposition

Record each case as PASS, FAIL or NOT RUN with the bound commit. PSM-05 release
reconciliation, merge, tag and publication remain separate authorizations.
