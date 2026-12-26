#!/usr/bin/env bash
# CI-only: the already-tested local custom image, never the base tag.
set -Eeuo pipefail
umask 077
image=vwoci-caddy-config-validation:local
out=$1
mkdir -p "$out"
out=$(realpath "$out")
work=$(mktemp -d)
cid=
cleanup() {
    local rc=$? manifest_rc=0 cleanup_rc=0
    trap - EXIT
    set +e
    printf '%s\n' "$rc" >"$out/primary-exit.txt"
    if [[ -n "$cid" ]]; then docker rm "$cid" >/dev/null 2>&1; fi
    # Scope permission repair to our own private disposable workspace.
    find "$work" -xdev -type d -user "$(id -u)" -exec chmod u+rwx {} + 2>/dev/null
    rm -rf -- "$work" || cleanup_rc=1
    printf '%s\n' "$cleanup_rc" >"$out/cleanup-exit.txt"
    (cd "$out"; find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS && sha256sum -c --strict SHA256SUMS --quiet) || manifest_rc=1
    echo "CI_SCAN_PRIMARY_EXIT=$rc CLEANUP_EXIT=$cleanup_rc MANIFEST_EXIT=$manifest_rc"
    if ((rc)); then exit "$rc"; fi
    if ((cleanup_rc || manifest_rc)); then exit 1; fi
    exit 0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

id=$(docker image inspect --format '{{.Id}}' "$image")
layers=$(docker image inspect --format '{{json .RootFS.Layers}}' "$id")
arch=$(docker image inspect --format '{{.Architecture}}' "$id")
case "$arch" in
    amd64) asset=trivy_0.77.0_Linux-64bit.tar.gz; sum=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 ;;
    arm64) asset=trivy_0.77.0_Linux-ARM64.tar.gz; sum=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595 ;;
    *) echo "Unsupported image architecture"; exit 1 ;;
esac
docker image save --output "$work/image.tar" "$id"
printf '%s\n' "$id" >"$out/docker-image-id.txt"
printf '%s\n' "$layers" >"$out/docker-rootfs-diffids.json"
docker version --format '{{.Server.Version}}' >"$out/docker-server-version.txt"
python3 tests/acceptance_image_identity.py "$work/image.tar" "$id" "$layers" "$arch" "$out/archive-identity.json" 2>&1 | tee "$out/archive-identity.log"
cid=$(docker create "$id")
docker cp "$cid:/usr/bin/caddy" "$work/caddy"
docker rm "$cid" >/dev/null
cid=
sha256sum "$work/caddy" | awk '{print $1}' >"$out/caddy-binary.sha256"
echo "CADDY_BINARY_SHA256=$(cat "$out/caddy-binary.sha256")"
docker run --rm --entrypoint caddy "$id" build-info >"$out/caddy-buildinfo.txt"

# The immutable builder already supplies the verified Go toolchain.
builder=$(python3 -c 'from pathlib import Path; from vaultwarden_oci.update_versions import resolve_pinned_file; print(resolve_pinned_file(Path("versions.toml")).caddy_builder_image.reference)')
docker run --rm --user "$(id -u):$(id -g)" --entrypoint /bin/sh \
    -e HOME=/tmp -e GOCACHE=/tmp/gocache -e GOMODCACHE=/tmp/gomodcache -e GOBIN=/tmp/bin \
    -e GOTOOLCHAIN=local -e GOSUMDB=sum.golang.org -e GOPROXY=https://proxy.golang.org \
    -e GOPRIVATE= -e GONOSUMDB= -e GONOPROXY= -e GOINSECURE= \
    -v "$work/caddy:/evidence/caddy:ro" "$builder" -ec \
    'go install golang.org/x/vuln/cmd/govulncheck@v1.11.0; /tmp/bin/govulncheck -mode=binary -json /evidence/caddy' \
    >"$out/govulncheck.json"
python3 - "$out/govulncheck.json" <<'PY'
import json,sys
s=open(sys.argv[1]).read(); decoder=json.JSONDecoder(); config=False; findings=set()
while s.strip():
    s=s.lstrip(); row,i=decoder.raw_decode(s); s=s[i:]
    if "config" in row: config=True
    f=row.get("finding")
    if f and f.get("osv"): findings.add(f["osv"])
if not config: raise SystemExit("govulncheck config record missing")
print("GOVULNCHECK_ALL_FINDINGS="+",".join(sorted(findings)))
original={"GO-2026-6810","GO-2026-6811","GO-2026-6812","GO-2026-6813","GO-2026-6824","GO-2026-6974","GO-2026-6975"}
if original & findings: raise SystemExit("HOLD: original Go findings remain: "+",".join(sorted(original&findings)))
print("GOVULNCHECK_ORIGINAL_ADVISORIES=ABSENT_IN_BINARY_SCAN; OTHER_FINDINGS_PENDING_REVIEW")
PY

# Official release asset digest verified independently from the executable.
curl --fail --silent --show-error --location --retry 2 --max-time 180 \
    "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/$asset" -o "$work/$asset"
printf '%s  %s\n' "$sum" "$work/$asset" | sha256sum -c -
tar -xOzf "$work/$asset" trivy >"$work/trivy"
chmod 700 "$work/trivy"
trivy="$work/trivy"
cache="$work/cache"
"$trivy" image --cache-dir "$cache" --download-db-only --no-progress
"$trivy" --cache-dir "$cache" --version | tee "$out/trivy-version-db.txt"
cp "$cache/db/metadata.json" "$out/trivy-db-metadata.json"
printf '%s\n' "$asset $sum" >"$out/trivy-asset.txt"
# Always scan the file whose config and layers were just verified. Do not
# change the VM's images or use a moving registry tag for this check.
"$trivy" image --cache-dir "$cache" --skip-db-update --scanners vuln \
    --format json --list-all-pkgs --ignore-unfixed=false --ignorefile /dev/null \
    --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL --no-progress --timeout 10m \
    --output "$out/trivy.json" --input "$work/image.tar"
python3 tests/acceptance_image_identity.py "$work/image.tar" "$id" "$layers" "$arch" "$out/archive-identity.json" --scan "$out/trivy.json"

# Verify installed package corrections against the immutable base and the
# official supported-branch security database. Scanner row counts alone do
# not establish remediation.
curl --fail --silent --show-error --location --retry 2 --max-time 60 \
    https://secdb.alpinelinux.org/v3.24/main.json -o "$out/alpine-secdb-main.json"
python3 tests/acceptance_caddy_packages.py "$id" "$arch" "$out"

# Assess the actual official pinned Vaultwarden image separately. Never build
# a fork solely for unfixed Debian advisories.
vw=$(python3 -c 'from pathlib import Path; from vaultwarden_oci.update_versions import resolve_pinned_file; print(resolve_pinned_file(Path("versions.toml")).vaultwarden_image.reference)')
docker pull "$vw"
vw_id=$(docker image inspect --format '{{.Id}}' "$vw")
vw_layers=$(docker image inspect --format '{{json .RootFS.Layers}}' "$vw")
test "$(docker image inspect --format '{{.Architecture}}' "$vw")" = "$arch"
printf '%s\n' "$vw" >"$out/vaultwarden-pin.txt"
printf '%s\n' "$vw_id" >"$out/vaultwarden-image-id.txt"
docker image save --output "$work/vaultwarden.tar" "$vw"
python3 tests/acceptance_image_identity.py "$work/vaultwarden.tar" "$vw_id" "$vw_layers" "$arch" "$out/vaultwarden-archive-identity.json"
"$trivy" image --cache-dir "$cache" --skip-db-update --scanners vuln \
    --format json --list-all-pkgs --ignore-unfixed=false --ignorefile /dev/null \
    --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL --no-progress --timeout 10m \
    --output "$out/vaultwarden-trivy.json" --input "$work/vaultwarden.tar"
python3 tests/acceptance_image_identity.py "$work/vaultwarden.tar" "$vw_id" "$vw_layers" "$arch" "$out/vaultwarden-archive-identity.json" --scan "$out/vaultwarden-trivy.json"
