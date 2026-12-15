#!/usr/bin/env bash
# Runs only inside the new, offline image. The host builder installs component
# packages between the build and finalize stages.
# SPDX-License-Identifier: GPL-3.0-or-later
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH PYTHONHOME APT_CONFIG
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
[[ $(id -u) == 0 && ${AETHER_IMAGE_BUILD:-} == 1 && -f /aether-source/VERSION && -f /etc/debian_version ]] || {
  echo 'Run only inside the prepared image with AETHER_IMAGE_BUILD=1 and /aether-source mounted.' >&2
  exit 2
}
[[ ! -d /run/systemd/system ]] || { echo 'Refusing to configure a running systemd system.' >&2; exit 2; }
[[ $# == 1 && ( $1 == build || $1 == finalize ) ]] || {
  echo 'Usage inside the image: configure-image.sh build|finalize' >&2
  exit 2
}
project=/aether-source
version=$(cat "$project/VERSION")
evidence=/usr/share/aether/build
install -d "$evidence"

if [[ $1 == build ]]; then
  jobs=${AETHER_BUILD_JOBS:-2}
  [[ "$jobs" =~ ^[1-9][0-9]?$ ]] || { echo 'AETHER_BUILD_JOBS must be an integer from 1 to 99.' >&2; exit 2; }
  cmake -S "$project/apps" -B /tmp/aether-app-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_SKIP_RPATH=ON \
    -DCMAKE_CXX_FLAGS="-ffile-prefix-map=$project=. -fdebug-prefix-map=/tmp/aether-app-build=."
  cmake --build /tmp/aether-app-build --parallel "$jobs"
  ctest --test-dir /tmp/aether-app-build --output-on-failure 2>&1 | tee "$evidence/native-tests.log"
  python3 -m unittest discover -s "$project/system/tests" -v 2>&1 | tee "$evidence/system-tests.log"
  python3 -m unittest discover -s "$project/desktop/tests" -v 2>&1 | tee "$evidence/desktop-tests.log"
  python3 -m unittest discover -s "$project/build-tools/installer" -p 'test_*.py' -v 2>&1 | tee "$evidence/installer-tests.log"
  QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s "$project/updates" -p 'test_*.py' -v 2>&1 | tee "$evidence/update-tests.log"
  python3 -m unittest discover -s "$project/build-tools/tests" -p 'test_*.py' -v 2>&1 | tee "$evidence/build-tools-tests.log"
  cmake --install /tmp/aether-app-build
  "$project/apps/install-apps.sh" / /tmp/aether-app-build
  "$project/build-tools/configure-branding.sh"
  printf '%s\n' "$version" > "$evidence/native-build-complete"
  exit 0
fi

[[ -s "$evidence/native-build-complete" ]] || { echo 'The native build stage has not completed.' >&2; exit 1; }
for package in aether-runtime aether-release aether-power aether-desktop aether-control aether-update; do
  [[ $(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null) == installed ]] || {
    echo "Install the generated component package before finalizing: $package" >&2
    exit 1
  }
done
if [[ $(dpkg-query -W -f='${db:Status-Status}' power-profiles-daemon 2>/dev/null || true) == installed ]]; then
  echo 'power-profiles-daemon is installed; resolve its conflict with TLP before finalizing.' >&2
  exit 1
fi

"$project/build-tools/trim-image.sh" --apply
apt-get check > "$evidence/apt-check.log" 2>&1
dpkg --audit > "$evidence/dpkg-audit.log" 2>&1
[[ ! -s "$evidence/dpkg-audit.log" ]] || { cat "$evidence/dpkg-audit.log" >&2; exit 1; }

# Loader variables inherited from a fakeroot or build host can make initramfs
# hooks copy host libraries. The caller and this script clear those variables.
update-initramfs -u -k all 2>&1 | tee "$evidence/initramfs-build.log"
shopt -s nullglob
initramfs_images=(/boot/initrd.img-*)
[[ ${#initramfs_images[@]} -gt 0 ]] || { echo 'No initramfs image was generated.' >&2; exit 1; }
for archive in "${initramfs_images[@]}"; do
  listing="$evidence/$(basename "$archive").files.txt"
  lsinitramfs "$archive" > "$listing"
  if grep -E '(^|/)(workspace|aether-source|aether-components|aether-build-downloads|\.build)(/|$)|libfakeroot' "$listing"; then
    echo "Unexpected build-host or fakeroot files in $archive" >&2
    exit 1
  fi
done

# Generated machine identities and build caches must not be shared by all
# machines booting the ISO. Keep the explicit validation evidence above.
apt-get clean
rm -f /usr/sbin/policy-rc.d /etc/apt/apt.conf.d/99aether-build
rm -rf /tmp/aether-app-build
find /var/lib/apt/lists -mindepth 1 -maxdepth 1 -type f -delete
find /var/log -type f -exec truncate -s 0 {} +
truncate -s 0 /etc/machine-id
rm -f /var/lib/dbus/machine-id
ln -s /etc/machine-id /var/lib/dbus/machine-id
rm -f /etc/ssh/ssh_host_* /var/lib/systemd/random-seed /var/lib/urandom/random-seed
rm -f /etc/resolv.conf
ln -s /run/NetworkManager/resolv.conf /etc/resolv.conf
install -Dm644 "$project/docs/BUILD.it.md" /usr/share/doc/aether-os/BUILD.it.md
dpkg-query -W -f='${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n' > /usr/share/aether/package-manifest.tsv
printf '%s\n' "$version" > /usr/share/aether/version
printf '%s\n' "$version" > "$evidence/image-finalized"
