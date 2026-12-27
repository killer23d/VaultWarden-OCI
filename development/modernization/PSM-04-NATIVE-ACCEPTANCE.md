# PSM-04 — Subsequent transport and administrator acceptance

**NOT RUN.** This plan is not Cloudflare, SSH, appliance, host or release
acceptance. Native tests need separate authorization, an exact reviewed source
commit, disposable Ubuntu 26.04 assets, an approved non-production zone and
approved administration clients. Do not mutate a protected DNS zone, provider
account or existing host under this plan.

## Bound source and isolated qualification

Bind every case to the exact remote source tree and immutable generated
Caddy/versions artifacts. Record the Docker image ID, Caddy binary SHA-256,
linked Go version and the isolated TLS transcript:

- a normal Go client negotiated TLS 1.3 and `X25519MLKEM768`;
- a client with `GODEBUG=tlsmlkem=0` negotiated classical TLS 1.3;
- a TLS 1.2 client negotiated a Cloudflare-supported ECDHE AEAD cipher.

The exact AMD64/ARM64 CI Caddy jobs are the automated qualification boundary.
The isolated transcript proves capability of that Caddy server and a reviewed
client only. It does not prove Cloudflare currently uses the hybrid group,
visitor clients use it, server certificate authentication is post-quantum, or
the full browser-to-Vaultwarden path has quantum-safe public-key behavior.

## Cloudflare origin cases

Run only against an isolated approved zone, record the zone/route identifiers in
private acceptance evidence, and use disposable origin addresses.

| Case | Read-only or bounded observation |
| --- | --- |
| C1 | Confirm Cloudflare SSL/TLS mode is **Full (strict)** and the exact configured hostname receives a valid origin chain. Do not use Flexible or Full. |
| C2 | From the provider edge, record the negotiated origin TLS version, cipher and available key-exchange telemetry using a provider-supported diagnostic. If Cloudflare supplies no trustworthy key-exchange group evidence, record it `UNKNOWN`; do not infer hybrid negotiation from the Caddy binary or Go version. |
| C3 | Independently verify one public HTTPS request, then direct-origin denial through the project-owned Cloudflare source policy. Keep direct-origin and non-provider acceptance separate. |
| C4 | If AOP is considered later, use a separately approved certificate trust/revocation design and validate zone/hostname binding. Do not silently enable global AOP or add an experimental PKI to this candidate. |

Cloudflare authority: current
[Full (strict) mode](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/),
[origin cipher suites](https://developers.cloudflare.com/ssl/origin-configuration/cipher-suites/),
and
[Authenticated Origin Pulls](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/).
Provider state can change independently of the appliance.

## Ubuntu 26.04 OpenSSH cases

Use the exact native Ubuntu package and preserve at least one independently
working private administrator session plus console fallback. No custom OpenSSH
build, custom `KexAlgorithms`, host-key rotation, public SSH rule, private-key
collection or live SSH hardening is authorized here.

| Case | Expected observation |
| --- | --- |
| S1 | Record `ssh -V`, server `sshd -V`, `ssh -Q kex` and the effective `sudo sshd -T` KEX list. Confirm the shipped package advertises `mlkem768x25519-sha256` and compatibility fallbacks. |
| S2 | From an approved current client, establish a real connection and retain only `kex: algorithm: ...`, the exact client/server versions and independently verified host-key fingerprint. |
| S3 | From each supported older administration client, connect without changing server policy. If a client cannot agree on a KEX, retain the current session, record incompatibility and do not remove it from the supported client set by assumption. |
| S4 | Confirm host and user authentication still uses the separately verified existing Ed25519/classical public-key method. Hybrid KEX does not make certificate or identity authentication post-quantum. |

Keep the private key and full `ssh -vvv` transcript off acceptance reports.
Use current Ubuntu package information for the exact
[`openssh-server` Resolute package](https://packages.ubuntu.com/resolute/openssh-server);
do not infer server behavior solely from a client on another OS.

## Recovery custody boundary

Routine diagnosis must observe only public Age recipients, encrypted stanza
metadata, verified tool binaries, the operational key required for local
validation and persisted receipt summaries. It must not request the offline
private identity. Verified archive decryption and populated restore remain
separate explicit acceptance cases using disposable custody and test data.

No native OCI acceptance, live DNS/provider write, protected-host mutation,
merge, tag or release follows from this plan.
