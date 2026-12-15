#!/usr/bin/env bash
# Build a Debian-derived live image on a dedicated Debian 13 amd64 builder.
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH PYTHONHOME APT_CONFIG
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
work="$project/.build/rebuild"
rootfs="$work/rootfs"
version=$(cat "$project/VERSION")
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1797246000}

[[ $# == 0 ]] || { echo 'Usage: sudo build-tools/build.sh (configuration through documented environment variables)' >&2; exit 2; }
[[ $(id -u) == 0 ]] || { echo 'Run as root on a dedicated Debian 13 build VM.' >&2; exit 1; }
[[ -f /etc/debian_version && $(cut -d. -f1 /etc/debian_version) == 13 && $(dpkg --print-architecture) == amd64 ]] || {
  echo 'This builder requires Debian 13 amd64; use a dedicated VM.' >&2
  exit 1
}
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.-]+)?$ ]] || { echo 'Invalid VERSION.' >&2; exit 2; }
[[ "$SOURCE_DATE_EPOCH" =~ ^[0-9]+$ ]] || { echo 'SOURCE_DATE_EPOCH must contain Unix seconds.' >&2; exit 2; }
if [[ -n ${AETHER_SNAPSHOT_DATE:-} && ! $AETHER_SNAPSHOT_DATE =~ ^[0-9]{8}T[0-9]{6}Z$ ]]; then
  echo 'AETHER_SNAPSHOT_DATE must have the form YYYYMMDDTHHMMSSZ.' >&2
  exit 2
fi
for tool in mmdebstrap mksquashfs xorriso grub-mkrescue mformat sq gpg gpgv \
  dpkg-scanpackages dpkg-deb python3 git chroot unshare mount umount mountpoint findmnt sha256sum; do
  command -v "$tool" >/dev/null || { echo "Missing builder tool: $tool" >&2; exit 1; }
done
output="$project/artifacts/Aether-OS-$version-amd64.iso"
[[ ! -e "$work" ]] || { echo "Move the previous build directory before rebuilding: $work" >&2; exit 1; }
[[ ! -e "$output" ]] || { echo "Refusing to overwrite an existing ISO: $output" >&2; exit 1; }

# Bind mounts never propagate to the host namespace. A failed build also loses
# its mounts when this process exits, without touching unrelated host mounts.
if [[ ${AETHER_BUILD_PRIVATE_MOUNTS:-} != 1 ]]; then
  exec unshare --mount --propagation private env AETHER_BUILD_PRIVATE_MOUNTS=1 "$project/build-tools/build.sh"
fi
mkdir -p "$work/installer-packages" "$work/components" "$work/iso" "$work/evidence" "$project/artifacts"
mounted=()
cleanup() {
  local failed=0 item
  for ((item=${#mounted[@]}-1; item>=0; item--)); do
    if mountpoint -q "${mounted[item]}"; then
      umount -R "${mounted[item]}" || failed=1
    fi
  done
  if [[ $failed == 0 ]]; then mounted=(); fi
  return "$failed"
}
trap 'status=$?; cleanup || status=1; exit "$status"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python3 - "$project" "$work" <<'PY'
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
project, work = map(Path, sys.argv[1:])
packages = set()
for name in ('packages-runtime.txt', 'runtime-rc3.txt', 'packages-build.txt'):
    for line in (project / 'build-tools' / name).read_text().splitlines():
        value = line.split('#', 1)[0].strip()
        if not value:
            continue
        if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', value):
            raise SystemExit('Invalid package name in ' + name + ': ' + value)
        packages.add(value)
if not packages:
    raise SystemExit('Empty package manifests')
(work / 'evidence/bootstrap-packages.txt').write_text(''.join(p + '\n' for p in sorted(packages)))
ignored = {'.git', '.build', '.reference', '__pycache__', 'artifacts', 'build', 'dist'}
hashes = []
for directory, children, files in os.walk(project):
    children[:] = sorted(child for child in children if child not in ignored)
    for filename in sorted(files):
        path = Path(directory) / filename
        if path.is_symlink() or path.suffix in {'.pyc', '.o'} or filename == 'test-metrics':
            continue
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + str(path.relative_to(project)))
(work / 'evidence/source-SHA256SUMS').write_text('\n'.join(hashes) + '\n')
commit = subprocess.run(['git', '-C', str(project), 'rev-parse', 'HEAD'], text=True, capture_output=True)
dirty = subprocess.run(['git', '-C', str(project), 'status', '--porcelain'], text=True, capture_output=True)
state = {'version': (project / 'VERSION').read_text().strip(),
         'source_date_epoch': int(os.environ['SOURCE_DATE_EPOCH']),
         'snapshot_date': os.environ.get('AETHER_SNAPSHOT_DATE'),
         'git_commit': commit.stdout.strip() if commit.returncode == 0 else None,
         'git_worktree_dirty': bool(dirty.stdout.strip()) if dirty.returncode == 0 else None,
         'bit_identical_rebuild_certified': False}
(work / 'evidence/source-state.json').write_text(json.dumps(state, indent=2) + '\n')
PY
mapfile -t packages < "$work/evidence/bootstrap-packages.txt"
include=$(IFS=,; echo "${packages[*]}")
if [[ -n ${AETHER_SNAPSHOT_DATE:-} ]]; then
  sources=(
    "deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/$AETHER_SNAPSHOT_DATE/ trixie main contrib non-free non-free-firmware"
    "deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/$AETHER_SNAPSHOT_DATE/ trixie-updates main contrib non-free non-free-firmware"
    "deb [check-valid-until=no] https://snapshot.debian.org/archive/debian-security/$AETHER_SNAPSHOT_DATE/ trixie-security main contrib non-free non-free-firmware"
  )
else
  sources=(
    'deb https://deb.debian.org/debian trixie main contrib non-free non-free-firmware'
    'deb https://deb.debian.org/debian trixie-updates main contrib non-free non-free-firmware'
    'deb https://deb.debian.org/debian-security trixie-security main contrib non-free non-free-firmware'
  )
fi
printf '%s\n' "${sources[@]}" > "$work/evidence/bootstrap-sources.list"
mmdebstrap --mode=root --variant=minbase --format=directory \
  --components=main,contrib,non-free,non-free-firmware \
  --skip=cleanup/apt/lists \
  --keyring=/usr/share/keyrings/debian-archive-keyring.gpg \
  --aptopt='APT::Install-Recommends "false"' \
  --aptopt='APT::Get::AllowUnauthenticated "false"' \
  --aptopt='Acquire::AllowInsecureRepositories "false"' \
  --include="$include" trixie "$rootfs" "${sources[@]}" 2>&1 | tee "$work/evidence/bootstrap.log"

# Package scripts may configure files but must never start daemons in a chroot.
printf '#!/bin/sh\nexit 101\n' > "$rootfs/usr/sbin/policy-rc.d"
chmod 755 "$rootfs/usr/sbin/policy-rc.d"
"$project/system/install-system.sh" "$rootfs"
"$project/desktop/install-desktop.sh" "$rootfs"
python3 "$project/build-tools/configure-installer.py" "$rootfs"

mkdir -p "$rootfs"/{dev,proc,sys,run,aether-source,aether-build-downloads,aether-components,aether-media}
mount --rbind /dev "$rootfs/dev"; mounted+=("$rootfs/dev")
mount --make-rslave "$rootfs/dev"
mount -t proc proc "$rootfs/proc"; mounted+=("$rootfs/proc")
mount -t sysfs -o ro,nosuid,nodev,noexec sysfs "$rootfs/sys"; mounted+=("$rootfs/sys")
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs "$rootfs/run"; mounted+=("$rootfs/run")
for mapping in "$project:aether-source" "$work/installer-packages:aether-build-downloads" \
  "$work/components:aether-components" "$work/iso:aether-media"; do
  origin=${mapping%:*}
  destination="$rootfs/${mapping##*:}"
  mount --bind "$origin" "$destination"; mounted+=("$destination")
  if [[ ${mapping##*:} != aether-build-downloads ]]; then
    mount -o remount,bind,ro "$destination"
  fi
done
image_command() {
  chroot "$rootfs" /usr/bin/env -i \
    PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 \
    DEBIAN_FRONTEND=noninteractive SYSTEMD_OFFLINE=1 AETHER_IMAGE_BUILD=1 \
    PYTHONDONTWRITEBYTECODE=1 SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" \
    AETHER_BUILD_JOBS="${AETHER_BUILD_JOBS:-2}" "$@"
}

# Download from the image's authenticated Debian indexes before branding
# switches installed machines to the normal update mirrors. Pin GRUB packages
# to the already installed grub-common version, including snapshot builds.
image_command /usr/bin/python3 - <<'PY' 2>&1 | tee "$work/evidence/media-download.log"
from pathlib import Path
import re, subprocess
version = subprocess.check_output(['/usr/bin/dpkg-query', '-W', '-f=${Version}', 'grub-common'], text=True).strip()
requests = []
for line in Path('/aether-source/build-tools/packages-media.txt').read_text().splitlines():
    name = line.split('#', 1)[0].strip()
    if not name:
        continue
    if not re.fullmatch(r'grub[a-z0-9+.-]*', name):
        raise SystemExit('Media manifest contains an unsupported package: ' + name)
    requests.append(name + '=' + version)
if not requests:
    raise SystemExit('Empty media manifest')
subprocess.run(['/usr/bin/apt-get', 'download'] + requests, cwd='/aether-build-downloads', check=True)
PY
"$project/build-tools/make-media-repo.sh" "$work/installer-packages" "$rootfs" "$work/iso" "$work/media-key" \
  2>&1 | tee "$work/evidence/media-signing.log"

image_command /bin/bash /aether-source/build-tools/configure-image.sh build \
  2>&1 | tee "$work/evidence/configure-build.log"
"$project/build-tools/build-component-packages.sh" "$rootfs" "$work/components" \
  2>&1 | tee "$work/evidence/component-packages.log"
image_command /bin/bash -euo pipefail -c '
  dpkg --force-confold -i /aether-components/*.deb
' 2>&1 | tee "$work/evidence/component-install.log"
# Public trust only: the existing Preview signing key is pinned, and its
# current Release/index must verify before this image can be distributed.
python3 -I "$project/build-tools/enroll-image-ota.py" "$rootfs" --evidence "$work/evidence" \
  2>&1 | tee "$work/evidence/ota-enrollment.log"
image_command /bin/bash /aether-source/build-tools/configure-image.sh finalize \
  2>&1 | tee "$work/evidence/configure-finalize.log"

# Exercise the exact signed local-repository preflight used before Calamares
# partitions a disk, once for each supported firmware family. No disk is used.
image_command /usr/bin/python3 - <<'PY' 2>&1 | tee "$work/evidence/offline-installer-preflight.log"
from pathlib import Path
import importlib.util
spec = importlib.util.spec_from_file_location('installer', '/usr/share/calamares/aether/installer.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
installer.verify_runtime_tools()
print('Installer runtime preflight PASS: executable hwclock --version (no RTC access)')
for firmware in ('bios', 'efi'):
    installer.verify_repository(Path('/aether-media'), Path('/usr/share/keyrings/aether-media-keyring.gpg'), firmware)
    print('Signed offline repository preflight PASS:', firmware)
PY
install -m644 "$work/evidence/source-state.json" "$work/evidence/source-SHA256SUMS" \
  "$work/evidence/bootstrap-sources.list" "$rootfs/usr/share/aether/build/"
cp "$rootfs/usr/share/aether/package-manifest.tsv" "$work/evidence/package-manifest.tsv"
(cd "$work/components"; sha256sum ./*.deb) > "$work/evidence/component-SHA256SUMS"
(cd "$work/installer-packages"; sha256sum ./*.deb) > "$work/evidence/media-package-SHA256SUMS"
cleanup || { echo 'Unable to unmount the image; ISO assembly cancelled.' >&2; exit 1; }
if findmnt -rn -o TARGET | awk -v root="$rootfs" '$0 == root || index($0, root "/") == 1 {found=1} END {exit !found}'; then
  echo 'The root tree still contains mounts; ISO assembly cancelled.' >&2
  exit 1
fi
"$project/build-tools/make-iso.sh" "$rootfs" "$work/iso" "$output" 2>&1 | tee "$work/evidence/iso-build.log"
echo "Built Aether OS $version: $output"
echo "Build evidence: $work/evidence; image validation: $rootfs/usr/share/aether/build"
echo 'A completed build does not certify physical hardware, battery life or a bit-identical rebuild.'
