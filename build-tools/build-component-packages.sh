#!/usr/bin/env bash
# The image builder and upgrade bundle share one complete package definition.
set -Eeuo pipefail
[[ $# = 2 ]] || { echo 'Usage: build-component-packages.sh ROOTFS OUTPUT_DIR' >&2; exit 2; }
rootfs=$(realpath "$1")
output=$(realpath -m "$2")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
exec "$project/build-tools/build-upgrade.sh" "$output" "$rootfs/usr/bin"
