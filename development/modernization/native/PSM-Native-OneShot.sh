#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $# -lt 3 || ! "$1" =~ ^[a-f0-9]{64}$ ]]; then
  printf 'HOLD: usage: PSM-Native-OneShot.sh TRUSTED_MANIFEST_SHA256 STAGE PHASE [arguments]\n' >&2
  exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
trusted=$1; shift
cd -- "$here"
printf '%s  %s\n' "$trusted" INSTRUMENTS.sha256 | sha256sum --check --strict
sha256sum --check --strict INSTRUMENTS.sha256
exec python3 -B -I "$here/native-single-slot.py" "$@"
