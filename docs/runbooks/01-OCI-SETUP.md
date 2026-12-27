# 01 — Prepare an OCI server

Use this once for a new Oracle Cloud Infrastructure (OCI) server. Allow additional time for account approvals, provisioning and Ubuntu updates. If you already have a supported Ubuntu server and private administrator access, go to [installation](02-INSTALLATION.md).

## Before you begin

You need an OCI account with authorized access to networking, compute, block volumes and Cloud Shell. Ask your tenancy administrator to make or approve these resources if necessary. Record the selected region and compartment (the OCI resource container). Private Network Access requires a tenancy-approved Cloud Shell policy and permissions to use subnets and VNICs in the selected compartments; consult Oracle’s linked networking requirements and have the tenancy administrator grant only the approved scope.

For this OCI deployment, the server needs a public IPv4 address for Cloudflare-proxied HTTPS, but **SSH must use a private management path**. A VCN is the cloud network; a subnet is a portion of it.

## 1. Create the network

In the OCI Console go to **Networking → Virtual cloud networks → Start VCN Wizard** (or Actions → Start VCN Wizard). Select **Create VCN with Internet Connectivity**. See the [VCN wizard](https://docs.oracle.com/en-us/iaas/Content/Network/Tasks/quickstartnetworking.htm) or [create a VCN](https://docs.oracle.com/en-us/iaas/Content/Network/Tasks/create_vcn.htm) manually. Review the wizard's default rules before creating your server.

| Setting | Recommended |
| --- | --- |
| Region and compartment | Your authorized deployment location |
| VCN CIDR | Non-overlapping private address range |
| Subnet | Dedicated public IPv4 subnet for the origin; use a dedicated security list |
| Internet gateway and route | Enabled gateway and route to it for public IPv4 |
| IPv6 | Do not provision unnecessary public IPv6 |

Under the selected VCN, review **Security Lists**, and the network security groups (NSGs) assigned to every instance network interface. OCI allows traffic if any applicable rule allows it; an NSG does not cancel a security-list allow.

| Direction | Port/protocol | Allow |
| --- | --- | --- |
| Ingress | TCP 22 (SSH) | Only the approved private management source CIDR |
| Ingress | TCP 80 | No public allow |
| Ingress | TCP 443 | HTTPS transport, after host Cloudflare-only filtering is verified |
| Ingress | ICMP | Required network error/path MTU signaling |
| Egress | Required services | Ubuntu packages, GitHub, Cloudflare, DNS, SMTP and backup provider |

Do not add public SSH, public HTTP or an unrestricted inbound rule. Use the actual private Cloud Shell management source, not an assumed subnet. Ensure TCP 443 is not enabled publicly until the protected host is ready. The host can still establish trusted local TLS through DNS-01 before making public traffic available. Review the effective IPv6 policy as well. See [Oracle security lists](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/securitylists.htm) and [appliance security](../reference/SECURITY.md). The host maintains Cloudflare IP ranges; do not copy a static range list into OCI.

## 2. Create the server and storage

If you need a new SSH key, run this in **OCI Cloud Shell** (or on your trusted computer), choosing a new filename and protecting the key and passphrase:

```bash
ssh-keygen -t ed25519 -f "$HOME/vault-oci-ssh"
```

Display the public key using `cat "$HOME/vault-oci-ssh.pub"` if you used that filename. Provide only the contents of the corresponding `.pub` file to the instance creation workflow. Never upload the private key to a ticket or repository. If you generated the key outside Cloud Shell, use your approved secure method of making it available in Cloud Shell; do not overwrite an existing key.

In **Compute → Instances → Create instance**, use the [instance creation workflow](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/launchinginstance.htm).

| Setting | Recommended |
| --- | --- |
| Image/architecture | Ubuntu 26.04 LTS ARM64 |
| Shape | Available Arm VM shape appropriate for your small team |
| Network | Dedicated origin subnet and reviewed ingress policy |
| SSH authentication | Your approved public SSH key; keep the private key protected |
| Data storage | A separate block volume, never the boot volume |

OCI shape and size availability depend on your region, tenancy and quota; the installer has no fixed CPU/RAM sizing gate. Allow memory for Ubuntu, Docker, CrowdSec and Caddy builds (the two runtime container memory limits alone total 768 MiB). Size the data volume for vault attachments, retained recovery points and recovery staging; a 50 GiB separate volume has been used in scoped testing, not a guaranteed minimum. Monitor available disk space. Provision a blank block volume. In the instance details, open Storage or Attached Block Volumes, choose Attach block volume, select the separate created volume, then [complete attachment](https://docs.oracle.com/en-us/iaas/Content/Block/Tasks/attach-compute-volume-attachment.htm). **Paravirtualized** is recommended. It avoids the guest iSCSI connection steps. Use iSCSI only when required by your deployment; complete the optional connection steps below before setup. Do not format the disk in OCI or Ubuntu; let setup confirm the actual device.

## 3. Establish private SSH

Oracle's [Cloud Shell networking instructions](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/cloudshellintro_topic-Cloud_Shell_Networking.htm) cover region, IAM and subnet prerequisites.

1. Open Cloud Shell in the correct Console region. In its **Network** dropdown, choose **Private network definition list → Create private network definition**. Select the authorized VCN and subnet with a free address, and use the active network option (or select the saved private definition). Allow time for connection.
2. Confirm that the private source CIDR is allowed to reach the VM private IPv4 on TCP 22.
3. Independently establish the server's SSH host-key fingerprint via a trusted console or administrator. For example, at the trusted **server console** read the Ed25519 host fingerprint:

   ```bash
   sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
   ```

   On the first Cloud Shell connection, use the following SSH command with StrictHostKeyChecking=ask instead of yes, compare the presented host fingerprint to the trusted value (and key type), and accept only an exact match. This records the host key in known_hosts. For all subsequent connections use yes; if the expected key type is different, get the matching trusted fingerprint before accepting. Do not accept an unverified or changed key.
4. Run this in **Cloud Shell Private Network Access**, replacing PRIVATE_VM_IPV4 with the server's private IPv4 and the key path if different:

```bash
chmod 600 "$HOME/vault-oci-ssh"
ssh -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i "$HOME/vault-oci-ssh" ubuntu@PRIVATE_VM_IPV4
```

In the **Ubuntu server session**, verify that this is the right machine:

```bash
hostname -s
printf '%s\n' "$SSH_CONNECTION"
```

Confirm expected private addresses without posting them publicly. A changed key or failed connection means stop; do not bypass host-key checking. See [Oracle Linux SSH](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/connect-to-linux-instance.htm).

Cloud Shell network modes have different purposes: Private Network Access for private SSH, OCI Service Network for authorized OCI API reads, Public Network for public downloads when permitted. Public downloads do not justify public SSH. Switch modes if required; an ephemeral regional Cloud Shell session may not retain files.

Ubuntu 26.04's supported OpenSSH package includes the NIST
ML-KEM-768 + X25519 hybrid key exchange in its normal defaults. Keep Ubuntu's
defaults; do not replace `KexAlgorithms`, restrict SSH to one hybrid, or
install a custom OpenSSH build. Current clients can negotiate the hybrid,
while supported older clients can retain a mutually supported classical
fallback. SSH host and user-key authentication remains classical, and no
single session establishes that a future client or a different host uses the
same key exchange.

For separately authorized native qualification, the read-only evidence on the
server is:

```bash
ssh -Q kex
sudo sshd -T | grep '^kexalgorithms '
```

Then run one actual connection with `ssh -vvv` from the approved client and
retain only the `kex: algorithm:` line, host identity and exact OpenSSH
versions in the receipt. Do not paste private keys or full verbose logs into
support material.

## 4. Confirm SSH is private-only

For a new isolated subnet, verify all security lists and NSGs allow TCP 22 only from the approved private source. For an existing server, **do not remove a public SSH rule until private SSH is proven and console/serial fallback works**. First record the exact instance, VNICs, all attached rules, other subnet consumers, and an approved private rollback plan. Never edit a shared default list to close SSH on one server. Have the tenancy administrator approve and apply the change; verify the union again, reconnect privately and independently confirm public SSH and HTTP are denied. If anything is uncertain, stop before changing the policy.

## 5. Prepare Ubuntu

Run on the **Ubuntu server**:

```bash
sudo apt-get update
sudo apt-get -s --with-new-pkgs --no-remove upgrade
```

Review the preview. If appropriate, apply the updates:

```bash
sudo apt-get --with-new-pkgs --no-remove upgrade
```

Do not continue after an interrupted package operation. If `/var/run/reboot-required` exists, arrange a deliberate reboot with `sudo reboot`, reconnect privately, and repeat the review. Inspect the server:

```bash
cat /etc/os-release
uname -m
findmnt -n -o SOURCE,FSTYPE,TARGET --target /
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID,MODEL
```

Identify the separate data volume against the OCI attachment. Never select the boot disk.

### Optional — Connect an iSCSI attachment

Skip this section for a paravirtualized attachment. Run these steps on the
**Ubuntu server**, not Cloud Shell itself. Check the exact volume and instance
in the OCI Console under the instance's attached volumes.

1. Install Ubuntu's iSCSI initiator only if needed:

   ```bash
   sudo apt-get update
   sudo apt-get install open-iscsi
   ```

2. In the OCI Console, open **iSCSI information** for that specific attachment.
   Follow Oracle's [authorized connection procedure](https://docs.oracle.com/en-us/iaas/Content/Block/Tasks/connectingtoavolume_topic-Connecting_to_iSCSIAttached_Volumes.htm)
   to create the node and log in. If the attachment uses CHAP, have the
   authorized administrator configure the node with approved private credential
   handling; do not copy credential-bearing commands into shell history,
   logs, tickets, the appliance or a shared terminal. CHAP authenticates an
   initiator; it does not encrypt storage traffic.

3. For that node only, make the login persistent. Replace `VOLUME_IQN` and
   `PORTAL_IP:PORT` with the attachment's actual values (not credentials):

   ```bash
   sudo iscsiadm -m node -T VOLUME_IQN -p PORTAL_IP:PORT -o update -n node.startup -v automatic
   sudo systemctl enable --now iscsid.service open-iscsi.service
   ```

   Do not enable or discover unrelated targets. Do not restart or logout an
   iSCSI session while a mounted volume is in use.

4. Confirm the session and data device are present:

   ```bash
   sudo systemctl is-enabled open-iscsi.service
   sudo systemctl is-active open-iscsi.service
   sudo iscsiadm -m session
   lsblk -p -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,UUID
   ls -l /dev/disk/by-id/ /dev/disk/by-path/
   ```

   Expect `enabled`, `active`, the authorized session, and the intended
   separate device. Keep session and attachment identifiers private.
   If the device is absent, wait for Ubuntu to expose it and verify
   attachment/connectivity; do not select another disk.

Setup verifies the selected Linux session and its automatic-login record
before formatting or adopting it. Ubuntu reconnects the session after reboot;
the appliance configures the filesystem UUID mount with network-aware
dependencies. The release's native OCI reboot and missing-volume tests remain
a separate qualification gate. See [Ubuntu iSCSI documentation](https://ubuntu.com/server/docs/how-to/storage/iscsi-initiator-or-client/).

Do not format or manually create a replacement filesystem in this workflow.

## 6. Transfer files, if needed

Use the same verified private SSH connection for SCP from Cloud Shell. For example, substitute the actual local filename, key path and private address:

```bash
scp -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i "$HOME/vault-oci-ssh" ./FILE ubuntu@PRIVATE_VM_IPV4:~/
```

Use a protected location for recovery artifacts and check their identity; do not leave plaintext credentials on the server.

## Completion checklist

- [ ] Supported Ubuntu and separate device identified; package maintenance completed.
- [ ] If using iSCSI, the authorized node is logged in, persistent and both required services are enabled.
- [ ] Private SSH and fallback verified; no effective public SSH/HTTP allow.
- [ ] HTTPS transport planned; independent direct-origin denial will be checked after appliance security setup.
- [ ] Correct Cloud Shell region and private network definition recorded.

**If blocked:** use [troubleshooting](07-TROUBLESHOOTING.md); do not weaken ingress or key verification. Next: [install VaultWarden-OCI](02-INSTALLATION.md).
