#!/usr/bin/env bash
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

python_image="python:3.12-alpine@sha256:d09d15e60962ca365d1cd544a48773bac9d33f2fb1b00f2aa0deec78ade7dc31"

# The hosted runner may already own :443. Keep the real published HTTPS port
# and production iptables rules, but give this test its own Docker daemon,
# network namespace, and mount namespace. Only pull/save on the runner daemon.
if [[ $# -eq 0 ]]; then
  [[ ${EUID} -eq 0 ]] || { echo "edge packet test requires root" >&2; exit 1; }
  work="$(mktemp -d /tmp/vwedge.XXXXXX)"
  trap 'rm -rf -- "$work"' EXIT
  host_netns="$(readlink /proc/self/ns/net)"
  host_mountns="$(readlink /proc/self/ns/mnt)"
  unset DOCKER_CONTEXT DOCKER_HOST
  docker --host unix:///var/run/docker.sock pull "${python_image}"
  source_id="$(docker --host unix:///var/run/docker.sock image inspect --format '{{.Id}}' "${python_image}")"
  docker --host unix:///var/run/docker.sock image save --output "$work/image.tar" "$source_id"
  # Docker's containerd image store reports a manifest ID; the private
  # classic vfs store uses the config ID. Derive the latter from the image
  # archive itself, not a tag or a hard-coded architecture-specific ID.
  image_id="$(python3 - "$work/image.tar" <<'PYIMAGE'
import hashlib
import json
import sys
import tarfile

with tarfile.open(sys.argv[1], "r:") as archive:
    manifest = json.load(archive.extractfile("manifest.json"))
    if len(manifest) != 1:
        raise SystemExit("expected exactly one saved fixture image")
    config = archive.extractfile(manifest[0]["Config"]).read()
    print("sha256:" + hashlib.sha256(config).hexdigest())
PYIMAGE
  )"
  unshare --net --mount --propagation private -- \
    bash "$0" --isolated "$work" "$host_netns" "$host_mountns" "$image_id"
  exit
fi

[[ $# -eq 5 && $1 == --isolated && ${EUID} -eq 0 ]] || exit 2
work="$2"
host_netns="$3"
host_mountns="$4"
image_id="$5"
[[ "$(readlink /proc/self/ns/net)" != "$host_netns" ]] || {
  echo "edge packet test network namespace isolation failed" >&2
  exit 1
}
[[ "$(readlink /proc/self/ns/mnt)" != "$host_mountns" ]] || {
  echo "edge packet test mount namespace isolation failed" >&2
  exit 1
}
# libnetwork and ip netns use these conventional paths. Hide the runner's
# namespace handles in the private mount namespace, not on the actual host.
mount -t tmpfs -o mode=0755 tmpfs /run/docker
# A runner may have a system containerd socket. Do not let the private
# daemon attach to the runner's containerd; allow dockerd to start its own.
if [[ -d /run/containerd ]]; then
  mount -t tmpfs -o mode=0755 tmpfs /run/containerd
fi
mkdir -p /run/netns
mount -t tmpfs -o mode=0755 tmpfs /run/netns
ip link set lo up
unset DOCKER_CONTEXT DOCKER_HOST
export DOCKER_HOST="unix://$work/docker.sock"

network="vwoci-edge-acceptance"
container="vwoci-edge-acceptance-target"
netns="vwoci-edge-client"
host_veth="vwehost0"
client_veth="vweclient0"
server_pid=""
daemon_pid=""

cleanup() {
  local status=$?
  if (( status != 0 )); then
    cat "$work/dockerd.log" >&2 || true
  fi
  if [[ -z "${daemon_pid}" ]]; then
    return
  fi
  if [[ -n "${server_pid}" ]]; then
    kill "${server_pid}" >/dev/null 2>&1 || true
    wait "${server_pid}" 2>/dev/null || true
  fi
  ip netns del "${netns}" >/dev/null 2>&1 || true
  ip link del "${host_veth}" >/dev/null 2>&1 || true
  docker rm -f "${container}" >/dev/null 2>&1 || true
  docker network rm "${network}" >/dev/null 2>&1 || true
  kill "${daemon_pid}" >/dev/null 2>&1 || true
  wait "${daemon_pid}" 2>/dev/null || true
}
trap cleanup EXIT

# No network route to a registry exists inside this namespace. Import the
# already verified fixture image by its exact image ID; never pull a tag here.
printf '{}\n' > "$work/daemon.json"
dockerd --config-file "$work/daemon.json" \
  --host "$DOCKER_HOST" --data-root "$work/data" --exec-root "$work/exec" \
  --pidfile "$work/docker.pid" --storage-driver vfs --bridge none \
  --iptables=true --ip6tables=true >"$work/dockerd.log" 2>&1 &
daemon_pid=$!
for _ in $(seq 1 30); do
  if docker info >/dev/null 2>&1; then
    break
  fi
  kill -0 "$daemon_pid" || { cat "$work/dockerd.log" >&2; exit 1; }
  sleep 1
done
if ! docker info >/dev/null 2>&1; then
  cat "$work/dockerd.log" >&2
  exit 1
fi
[[ "$(docker info --format '{{.DockerRootDir}}')" == "$work/data" ]]
[[ "$(readlink "/proc/$daemon_pid/ns/net")" == "$(readlink /proc/self/ns/net)" ]]
docker image load --input "$work/image.tar"
[[ "$(docker image inspect --format '{{.Id}}' "$image_id")" == "$image_id" ]]
echo "EDGE_PACKET_NAMESPACE_ISOLATION=PASS"

docker network create \
  --driver bridge \
  --subnet 172.30.250.0/24 \
  --ipv6 \
  --subnet fd42:5647:4f43:4900::/64 \
  --opt com.docker.network.bridge.name=vwoci0 \
  "${network}" >/dev/null

docker run -d \
  --name "${container}" \
  --network "${network}" \
  -p 443:8080/tcp \
  --pull never "$image_id" \
  python -m http.server 8080 --bind :: >/dev/null

for _ in $(seq 1 30); do
  if curl --noproxy '*' --fail --silent --max-time 1 http://127.0.0.1:443/ >/dev/null; then
    break
  fi
  sleep 1
done
curl --noproxy '*' --fail --silent --max-time 2 http://127.0.0.1:443/ >/dev/null

# Build a real external-client namespace. Cloudflare-range addresses are /32
# and /128 loopback sources routed through the veth peer, so Docker sees them unchanged.
ip netns add "${netns}"
ip link add "${host_veth}" type veth peer name "${client_veth}"
ip link set "${client_veth}" netns "${netns}"
ip addr add 192.0.2.1/30 dev "${host_veth}"
ip -6 addr add 2001:db8:ffff::1/64 dev "${host_veth}" nodad
ip link set "${host_veth}" up

ip netns exec "${netns}" ip link set lo up
ip netns exec "${netns}" ip addr add 192.0.2.2/30 dev "${client_veth}"
ip netns exec "${netns}" ip -6 addr add 2001:db8:ffff::2/64 dev "${client_veth}" nodad
ip netns exec "${netns}" ip link set "${client_veth}" up
ip netns exec "${netns}" ip addr add 173.245.48.10/32 dev lo
ip netns exec "${netns}" ip addr add 198.51.100.10/32 dev lo
ip netns exec "${netns}" ip -6 addr add 2400:cb00::10/128 dev lo nodad
ip netns exec "${netns}" ip -6 addr add 2001:4860::10/128 dev lo nodad
ip netns exec "${netns}" ip route add default via 192.0.2.1
ip netns exec "${netns}" ip -6 route add default via 2001:db8:ffff::1

ip route add 173.245.48.10/32 via 192.0.2.2 dev "${host_veth}"
ip route add 198.51.100.10/32 via 192.0.2.2 dev "${host_veth}"
ip -6 route add 2400:cb00::10/128 via 2001:db8:ffff::2 dev "${host_veth}"
ip -6 route add 2001:4860::10/128 via 2001:db8:ffff::2 dev "${host_veth}"
sysctl -q -w net.ipv6.conf.all.forwarding=1

# Prove both would-be denied sources can reach the actual target before
# applying the policy, so a broken route cannot masquerade as a firewall pass.
for source in 173.245.48.10 198.51.100.10; do
  ip netns exec "${netns}" curl --noproxy '*' --interface "$source" \
    --fail --silent --max-time 5 http://192.0.2.1:443/ >/dev/null
done
for source in 2400:cb00::10 2001:4860::10; do
  ip netns exec "${netns}" curl --noproxy '*' --interface "$source" \
    --fail --silent --max-time 5 'http://[2001:db8:ffff::1]:443/' >/dev/null
done
echo "EDGE_PACKET_PRE_POLICY_REACHABILITY=PASS"

PYTHONPATH=. python3 - <<'PY'
from vaultwarden_oci import edge

policy = edge.validate_policy(
    "173.245.48.0/20\n103.21.244.0/22",
    "2400:cb00::/32",
    fetched_at=1,
    source="acceptance",
)
edge.apply_origin_policy(policy)
PY

# Allowed IPv4 must complete both request and reply directions.
ip netns exec "${netns}" \
  curl --noproxy '*' --interface 173.245.48.10 --fail --silent --max-time 5 \
  http://192.0.2.1:443/ >/dev/null

# A non-Cloudflare IPv4 source must not reach the published port.
if ip netns exec "${netns}" \
  curl --noproxy '*' --interface 198.51.100.10 --silent --max-time 2 \
  http://192.0.2.1:443/ >/dev/null 2>&1; then
  echo "non-Cloudflare IPv4 unexpectedly reached published 443" >&2
  exit 1
fi

# Allowed IPv6 traverses the native IPv6 bridge/ip6tables forwarding path.
ip netns exec "${netns}" \
  curl --noproxy '*' --interface 2400:cb00::10 --fail --silent --max-time 5 \
  'http://[2001:db8:ffff::1]:443/' >/dev/null

# A non-Cloudflare IPv6 source must not reach the published port.
if ip netns exec "${netns}" \
  curl --noproxy '*' --interface 2001:4860::10 --silent --max-time 2 \
  'http://[2001:db8:ffff::1]:443/' >/dev/null 2>&1; then
  echo "non-Cloudflare IPv6 unexpectedly reached published 443" >&2
  exit 1
fi

# Container-originated traffic whose original destination port is 443 must
# remain usable because the origin policy is scoped to packets going *toward*
# vwoci0, not traffic leaving that bridge.
ip netns exec "${netns}" python3 -m http.server 443 --bind 192.0.2.2 >"$work/edge-http.log" 2>&1 &
server_pid=$!
for _ in $(seq 1 20); do
  if docker exec "${container}" python -c \
    "import urllib.request; assert urllib.request.urlopen('http://192.0.2.2:443/', timeout=1).status == 200" \
    >/dev/null 2>&1; then
    echo "EDGE_PACKET_IPV4_IPV6_AND_EGRESS=PASS"
    exit 0
  fi
  sleep 0.25
done

echo "container-originated :443 egress was not usable" >&2
exit 1
