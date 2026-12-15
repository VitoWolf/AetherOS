#!/bin/bash
# Upgrade only a prepared disposable Aether Live image, never the running root.
# INPUT must contain remaster-chroot.py, bundle/packages and the signed Debian
# mirror directories debian/ and debian-security/. An optional mapped-xattr 9p
# share permits real-root package scripts from an unprivileged build host.
set -euo pipefail
if [ "$(id -u)" != 0 ]; then
  echo 'Run inside the build guest or another real-root image builder.' >&2
  exit 1
fi
tag=
if [ "${1:-}" = --mount-tag ]; then
  [ "$#" -ge 4 ] || exit 2
  tag=$2
  [[ "$tag" =~ ^[a-zA-Z0-9._-]+$ ]] || exit 2
  shift 2
fi
if [ "$#" != 2 ]; then
  echo 'Usage: remaster-chroot.sh [--mount-tag TAG] ROOTFS INPUT' >&2
  exit 2
fi
[ ! -L "$1" ]
root=$(realpath -m "$1")
input=$(realpath "$2")
[ "$root" != / ]
[ "$input" != "$root" ]
case "$input/" in "$root/"*) echo 'INPUT must be outside ROOTFS.' >&2; exit 1;; esac
[ -f "$input/remaster-chroot.py" ]
[ -f "$input/debian/dists/trixie/InRelease" ]
[ -f "$input/bundle/packages/SHA256SUMS" ]
mkdir -p "$root"
mounts=()
cleanup() {
  status=$?
  trap - EXIT
  for ((index=${#mounts[@]}-1; index>=0; index--)); do
    if mountpoint -q "${mounts[index]}"; then umount "${mounts[index]}" || status=1; fi
  done
  sync
  if [ "$status" = 0 ]; then
    printf '\nAETHER_IMAGE_REMASTER_UNMOUNTED_PASS\n'
  else
    printf '\nAETHER_IMAGE_REMASTER_FAILED_%s\n' "$status"
  fi
  exit "$status"
}
trap cleanup EXIT
if [ -n "$tag" ]; then
  ! mountpoint -q "$root"
  [ -z "$(find "$root" -mindepth 1 -maxdepth 1 -print -quit)" ]
  mount -t 9p -o trans=virtio,version=9p2000.L,cache=none "$tag" "$root"
  mounts+=("$root")
fi
[ -f "$root/usr/share/aether/build/image-remaster/provenance.json" ]
[ "$(readlink "$root/bin")" = usr/bin ]
[ "$(stat -c '%u:%g:%a' "$root/usr/bin/sudo")" = 0:0:4755 ]
[ "$(stat -c '%u:%g:%a' "$root/usr/bin/pkexec")" = 0:0:4755 ]
[ "$(stat -c '%u:%g:%a' "$root/etc/shadow")" = 0:42:640 ]
[ "$(cat "$root/usr/sbin/policy-rc.d")" = "$(printf '#!/bin/sh\nexit 101')" ]
for path in run dev proc sys; do
  [ -d "$root/$path" ] && [ ! -L "$root/$path" ]
  ! mountpoint -q "$root/$path"
done
mount -t tmpfs -o mode=0755 tmpfs "$root/run"
mounts+=("$root/run")
mkdir -p "$root/run/aether-remaster-input"
mount --bind "$input" "$root/run/aether-remaster-input"
mounts+=("$root/run/aether-remaster-input")
mount --make-private "$root/run/aether-remaster-input"
mount -o remount,bind,ro "$root/run/aether-remaster-input"
mount --bind /dev "$root/dev"
mounts+=("$root/dev")
mount --make-rslave "$root/dev"
mount --bind /dev/pts "$root/dev/pts"
mounts+=("$root/dev/pts")
mount -t proc proc "$root/proc"
mounts+=("$root/proc")
mount --bind /sys "$root/sys"
mounts+=("$root/sys")
mount --make-private "$root/sys"
mount -o remount,bind,ro "$root/sys"
env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 LANG=C.UTF-8 \
  DEBIAN_FRONTEND=noninteractive SYSTEMD_OFFLINE=1 \
  /usr/sbin/chroot "$root" /usr/bin/python3 -I /run/aether-remaster-input/remaster-chroot.py
