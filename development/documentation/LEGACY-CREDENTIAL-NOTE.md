# Maintainer-only credential boundary

## Development-only DNS credential rename

For an authorized **stopped, disposable development host** already running
this candidate's command owner, an older encrypted document may still have
`cloudflare_api_token` instead of `cloudflare_dns_token`. Preserve the original
encrypted document and verified off-host recovery custody before editing.
Run `sudo vwctl secrets edit` and change **only the key name**, not the
quoted value. Retain the separate `cloudflare_remediation_token` unchanged.
Save and validate with:

```bash
sudo vwctl secrets validate
```

Both key names in a single document are an error, even if their values match.
Do not add the second key. An already ambiguous document is rejected; recover
the trusted original document rather than manually modifying ciphertext.
SOPS preserves the recipient set; if validation fails, stop and investigate.
This is a pre-publication schema correction, **not** an in-place migration
from an older development release or a way to rewrite historical backups.
Older recovery points using the previous schema require their matching
reviewed recovery implementation; direct restore into this candidate is not
qualified. Never rewrite an existing archive to make it pass.
