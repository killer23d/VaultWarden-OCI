# Cloudflare tokens

VaultWarden-OCI uses two separate Cloudflare user API tokens for two different trust boundaries. Do not reuse one token for both jobs.

The token values are secrets and belong only in `/etc/vaultwarden-oci/secrets.sops.yaml` through `sudo vwctl secrets edit`. Do not put them in `config.toml`, shell arguments, service unit files, or documentation.

Cloudflare's token-creation flow (checked 2026-12-26) is **profile icon → Settings → User settings → API credentials → API tokens → Create token**. Choose a user token, then start from the appropriate template or create scoped policies. The current interface may use Write where earlier documentation used Edit. See Cloudflare's official [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/) documentation. Copy each token when Cloudflare displays it; the secret is shown only once.

## `cloudflare_dns_token` - certificates and DNS sync

This token has **two** narrow jobs: Caddy uses it for temporary ACME DNS-01 certificate challenge records, and the built-in Cloudflare DNS updater uses it to change the IPv4 content of **one existing Proxied A record** for the vault hostname. It does not create the site's A record or manage AAAA/IPv6 records.

Create a separate user API token. You can start from Cloudflare's **Edit zone DNS** template or create a custom token. The current `caddy-dns/cloudflare` module recommends one token with:

| Scope | Permission | Access |
| --- | --- | --- |
| Zone | Zone | Read |
| Zone | DNS | Edit |

Under **Zone Resources**, restrict the token to the specific DNS zone that contains the Vaultwarden hostname, for example `example.com`. Do not grant all-zone access unless the appliance genuinely manages certificates for all of those zones.

A descriptive name such as `VaultWarden-OCI Certificates and DNS` is recommended.

Store the resulting secret as:

```yaml
cloudflare_dns_token: "<token from Cloudflare>"
```

Reference: [the pinned caddy-dns/cloudflare README](https://github.com/caddy-dns/cloudflare/blob/v0.2.4/README.md) documents `Zone.Zone:Read` plus `Zone.DNS:Edit` for its recommended single-token configuration. First create exactly one Proxied (orange-cloud) A record for the vault hostname. Check it without writing using `sudo vwctl dns update --dry-run`; run the first live `sudo vwctl dns update` only after the new vault starts.

## `cloudflare_remediation_token` - CrowdSec Cloudflare remediation

This is a separate, broader token used by the standard production security baseline for CrowdSec Cloudflare remediation. It allows the supported Cloudflare Worker bouncer to discover the configured zone/account and manage the Cloudflare Worker/KV resources used for remediation.

The secret remains feature-specific in the runtime secret model because it is not materialized into Vaultwarden or Caddy. However, the supported fresh-install baseline includes the CrowdSec Cloudflare Worker, so generated-custody setup requires this token before it declares the initial credential recovery kit complete.

Create a second Cloudflare **user API token** with the current permissions required by CrowdSec's Cloudflare Worker bouncer:

| Scope | Permission | Access |
| --- | --- | --- |
| Account | Turnstile | Edit |
| Account | Workers KV Storage | Edit |
| Account | Workers Scripts | Edit |
| Account | Account Settings | Read |
| Account | Account Analytics | Read |
| User | User Details | Read |
| Zone | DNS | Read |
| Zone | Workers Routes | Edit |
| Zone | Zone | Read |

Restrict **Account Resources** to the Cloudflare account that owns the Vaultwarden zone and restrict **Zone Resources** to the specific zone being protected whenever the Cloudflare token builder allows it. CrowdSec explicitly recommends limiting the token to only the accounts and zones that are intended to be protected.

A descriptive name such as `VaultWarden-OCI CrowdSec Remediation` is recommended.

Store the resulting secret as:

```yaml
cloudflare_remediation_token: "<separate token from Cloudflare>"
```

Reference: CrowdSec's official [Cloudflare Worker Bouncer](https://docs.crowdsec.net/u/bouncers/cloudflare/) documentation is the permission authority for this token.

The remediation token is intentionally separate from `cloudflare_dns_token`. Its Worker/KV permissions are broader than Caddy needs, so using the same credential for both would unnecessarily expand the Caddy certificate-management trust boundary.

## Values you do not enter

The appliance does not require the administrator to paste Cloudflare Account ID or Zone ID. CrowdSec remediation resolves the configured DNS zone through the Cloudflare API and obtains both identifiers at runtime.

The local CrowdSec LAPI bouncer credential is also generated locally by the appliance. Do not create or copy a separate `cf_worker_bouncer_token` into SOPS.

## Other first-run secret fields

A fresh secrets document exposes the complete field map when opened with the
supported editor. These examples are YAML (a colon, a space, and a quoted value).
Replace empty values with your actual credentials. The two generated values
are illustrative placeholders below; **keep the actual values already generated
on your server**. Do not enter the example text or angle brackets.

```yaml
cloudflare_dns_token: ""
cloudflare_remediation_token: ""
smtp_username: ""
smtp_password: ""
email_api_token: ""
vaultwarden_admin_token: "<generated>"
admin_basic_auth_password: "<generated>"
```

`cloudflare_dns_token`, `cloudflare_remediation_token`, `smtp_username`, and `smtp_password` must be populated for the standard production first-run path. `cloudflare_remediation_token` remains a feature-specific/transient-only secret internally, but the supported production baseline uses that feature and generated-custody setup verifies the token before publishing the initial recovery kit. `email_api_token` is unrelated to Cloudflare and remains optional unless an HTTPS operational notification provider is configured; obtain that credential from the selected email provider.

For an explicit `--offline-recipient` install, complete the same Cloudflare remediation credential with `sudo vwctl secrets edit` before running `sudo vwctl crowdsec setup`.

See [Editing and applying changes](CONFIGURATION.md#editing-and-applying-changes)
for saving the editor safely, including passwords with quotation marks and
backslashes.

After entering or rotating Cloudflare credentials:

```bash
sudo vwctl secrets validate
sudo vwctl doctor --json
```

Restart or start the affected services only after validation succeeds.
