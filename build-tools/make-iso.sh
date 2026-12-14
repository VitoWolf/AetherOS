#!/usr/bin/env bash
# ROOTFS must be an unmounted, configured Debian live root.
set -Eeuo pipefail
[[ $# = 3 ]] || { echo 'Usage: make-iso.sh ROOTFS STAGING OUTPUT.iso' >&2; exit 2; }
rootfs=$(realpath "$1")
stage=$(realpath -m "$2")
output=$(realpath -m "$3")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
version=$(cat "$project/VERSION")
[[ -f "$rootfs/usr/share/aether/version" ]] || { echo 'Image configuration is incomplete.' >&2; exit 1; }
[[ ! -e "$output" ]] || { echo 'Refusing to overwrite an existing ISO.' >&2; exit 1; }
mkdir -p "$stage/live" "$stage/boot/grub" "$(dirname "$output")"
kernel=$(find "$rootfs/boot" -maxdepth 1 -type f -name 'vmlinuz-*' | sort -V | tail -1)
[[ -n "$kernel" ]] || exit 1
kernel_version=${kernel##*/vmlinuz-}
install -m 644 "$kernel" "$stage/live/vmlinuz"
install -m 644 "$rootfs/boot/initrd.img-$kernel_version" "$stage/live/initrd.img"
cp "$rootfs/usr/share/aether/package-manifest.tsv" "$stage/live/package-manifest.tsv"
du -sx --block-size=1 "$rootfs" | cut -f1 > "$stage/live/filesystem.size"
printf 'Aether OS %s amd64\n' "$version" > "$stage/AETHER_OS"
sed "s/@VERSION@/$version/g" "$project/build-tools/grub.cfg.in" > "$stage/boot/grub/grub.cfg"
cp "$project/docs/QUICKSTART.it.md" "$stage/LEGGIMI.txt"

# zstd reduces decompression work during live use. No periodic animation is
# embedded in the boot menu. Ownership must be preserved (root/fakeroot).
mksquashfs "$rootfs" "$stage/live/filesystem.squashfs" \
  -comp zstd -Xcompression-level 15 -b 1M -noappend -processors 2 \
  -wildcards -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'aether-source/*' \
  'workspace/*' 'var/cache/apt/archives/*' 'var/lib/apt/lists/*'
(
  cd "$stage"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
volume_id=$(printf '%s' "AETHER_OS_$version" | tr '[:lower:]' '[:upper:]' | tr -c 'A-Z0-9_' '_' | cut -c1-32)
grub-mkrescue --product-name='Aether OS' --product-version="$version" \
  -o "$output" "$stage" -- -volid "$volume_id"
(cd "$(dirname "$output")"; sha256sum "$(basename "$output")") > "$output.sha256"
cp "$rootfs/usr/share/aether/package-manifest.tsv" "${output%.iso}-packages.tsv"

