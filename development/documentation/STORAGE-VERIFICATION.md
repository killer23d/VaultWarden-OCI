# Storage instructions — implementation-grounded verification

Reviewed 2026-12-27 for the pre-release storage modernization candidate.

| Instruction | Authority and validation |
| --- | --- |
| Dedicated device selection, persistent alias, explicit formatting/adoption | `vaultwarden_oci/setup.py` parser and selection, `vaultwarden_oci/storage.py` device and filesystem gates; storage/setup tests. |
| UUID mount and no root fallback | Storage owner generates the fstab entry and Docker drop-in, validates host/volume identity, UUID uniqueness, kernel transport and read/write mount. Lifecycle service and Docker drop-in bind to the mount. Existing recovery/update/storage callers remain authoritative. |
| Ubuntu connection prerequisite | [Ubuntu iSCSI initiator documentation](https://ubuntu.com/server/docs/how-to/storage/iscsi-initiator-or-client/) documents the distro package, native initiator, per-node automatic startup and service enablement. [Open-iSCSI upstream](https://github.com/open-iscsi/open-iscsi/blob/master/README) documents the session and node operations. Appliance reads only the selected session's persistent startup setting; no discovery/login/logout or CHAP ownership. |
| OCI attachment | [Oracle's connection instructions](https://docs.oracle.com/en-us/iaas/Content/Block/Tasks/connectingtoavolume_topic-Connecting_to_iSCSIAttached_Volumes.htm) document the Console attachment information, authorized login and automatic node startup. OCI-only instructions remain in the OCI runbook. CHAP credentials are not included in example commands or evidence. |
| Network-aware fstab behavior | [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html) documents _netdev, nofail, device timeout, device binding, read/write-only and explicit service requirements. `tests/test_storage_transport.py` exercises the actual local generator against temporary fstab inputs, no host mutation. |
| Read-only troubleshooting and resume | Existing `vwctl diagnose --subsystem storage`, `findmnt` exact mountpoint, `lsblk`, and native systemctl/session status. The mount unit name follows the generated canonical path. Operator confirms the expected UUID before retrying the existing unit. |

The revised administrator instructions are in the OCI setup, installation and
troubleshooting runbooks. Commands were checked against actual implementation,
official documentation and the repository link/command validation tests.
Exact Ubuntu 26.04 OCI systemd/login/reboot and recovery behavior is not yet
native-qualified; see the [subsequent qualification plan](../modernization/PSM-03-NATIVE-ACCEPTANCE.md).
