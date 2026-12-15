#!/usr/bin/env bash
# Build real Debian packages from an already compiled native application.
set -Eeuo pipefail
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
output=$(realpath -m "${1:-$project/dist/upgrade}")
build=$(realpath -m "${2:-$project/.build/native}")
release=$(cat "$project/VERSION")
version=${release/-rc./~rc}
dpkg --validate-version "$version"
[[ -f "$build/aether-control" && -x "$build/aether-control" ]] || { echo 'Build the native application with CMake first.' >&2; exit 1; }
mkdir -p "$output" "$project/.build"
stage=$(mktemp -d "$project/.build/upgrade.XXXXXX")
trap 'rm -rf "$stage"' EXIT
make_control() {
  local name=$1 arch=$2 dependencies=$3 description=$4
  mkdir -p "$stage/$name/DEBIAN" "$stage/$name/usr/share/doc/$name"
  cat > "$stage/$name/DEBIAN/control" <<EOF
Package: $name
Version: $version
Architecture: $arch
Maintainer: Aether OS project <build@localhost>
Section: x11
Priority: optional
Depends: $dependencies
Description: $description
 Native Aether OS components for Debian 13.
 Release candidate: see the accompanying validation report.
EOF
  install -m644 "$project/LICENSE" "$stage/$name/usr/share/doc/$name/copyright"
}
runtime_deps=$(python3 - "$project/build-tools/runtime-rc3.txt" <<'PY'
import sys
from pathlib import Path
print(', '.join(x.strip() for x in Path(sys.argv[1]).read_text().splitlines() if x.strip() and not x.startswith('#')))
PY
)
make_control aether-runtime all "$runtime_deps" 'Runtime libraries, multimedia and connectivity integration'
make_control aether-release all "aether-runtime (= $version), python3" 'Coordinated Aether release identity'
mkdir -p "$stage/aether-release/usr/share/aether"
printf '%s\n' "$release" > "$stage/aether-release/usr/share/aether/version"
python3 - "$release" "$version" "$stage/aether-release/usr/share/aether/release.json" <<'PY'
import json,sys
from pathlib import Path
names=('aether-release','aether-runtime','aether-power','aether-desktop','aether-control','aether-update')
Path(sys.argv[3]).write_text(json.dumps({'schema_version':1,'name':'Aether OS','version':sys.argv[1],
    'base':'Debian 13','channel':'preview','components':dict.fromkeys(names,sys.argv[2])},indent=2)+'\n')
PY
cat > "$stage/aether-release/usr/share/aether/os-release" <<EOF
PRETTY_NAME="Aether OS $release (Debian 13)"
NAME="Aether OS"
VERSION_ID="$release"
VERSION="$release"
VERSION_CODENAME=trixie
ID=aether
ID_LIKE=debian
DEBIAN_CODENAME=trixie
LOGO=aether
HOME_URL="https://github.com/VitoWolf/AetherOS"
SUPPORT_URL="https://github.com/VitoWolf/AetherOS/issues"
BUG_REPORT_URL="https://github.com/VitoWolf/AetherOS/issues"
EOF
install -m755 "$project/build-tools/release/postinst" "$stage/aether-release/DEBIAN/postinst"
install -Dm644 "$project/design/vds-aether.json" "$stage/aether-release/usr/share/aether/design/vds-aether.json"
make_control aether-power all 'python3, tlp (>= 1.8), pkexec, polkitd, util-linux, btrfs-progs, gpgv, ca-certificates' 'Power policy, verified maintenance and real telemetry'
printf 'Pre-Depends: python3\n' >> "$stage/aether-power/DEBIAN/control"
mkdir -p "$stage/aether-power/etc"
"$project/system/install-system.sh" "$stage/aether-power"
# Mutable policy is captured by preinst and restored by postinst, never shipped as payload.
rm -f "$stage/aether-power/var/lib/aether-power/profile"
for script in preinst postinst; do
  install -m755 "$project/system/debian/$script" "$stage/aether-power/DEBIAN/$script"
done
make_control aether-desktop all "aether-release (= $version), plasma-desktop (>= 4:6.3), plasma-workspace, kwin-wayland, breeze, python3, qdbus-qt6, fonts-inter, qml6-module-org-kde-kcmutils" 'Aether glass desktop, quick center and preserved user migration'
"$project/desktop/install-desktop.sh" "$stage/aether-desktop"
install -m755 "$project/build-tools/desktop/postinst" "$stage/aether-desktop/DEBIAN/postinst"
# Keep the historical desktop-entry owner across upgrades and downgrades.
# Its target is now the native File app; moving ownership to Control would
# conflict when immutable RC3 packages are restored in the opposite order.
install -Dm644 "$project/apps/data/org.aetheros.Files.desktop" "$stage/aether-desktop/usr/share/applications/org.aetheros.Files.desktop"
rm -f "$stage/aether-desktop/usr/share/icons/hicolor/scalable/apps/aether-control.svg"
make_control aether-control amd64 "aether-power (= $version), aether-desktop (= $version), aether-runtime (= $version), libqt6core6t64 (>= 6.8), libqt6gui6 (>= 6.8), libqt6quick6 (>= 6.8), libqt6qml6 (>= 6.8), libqt6dbus6 (>= 6.8), libqt6widgets6 (>= 6.8), libqt6quickcontrols2-6 (>= 6.8), libkf6windowsystem6, libkf6kiocore6, libkf6kiogui6, libkf6kiowidgets6, libkf6solid6, rsync" 'Native Aether Control with recovery, gaming and system diagnostics'
install -Dm755 "$build/aether-control" "$stage/aether-control/usr/bin/aether-control"
for path in "$project/apps/data/"*.desktop; do
  [[ $(basename "$path") != org.aetheros.Files.desktop ]] || continue
  install -Dm644 "$path" "$stage/aether-control/usr/share/applications/$(basename "$path")"
done
install -Dm644 "$project/apps/data/org.freedesktop.FileManager1.service" "$stage/aether-control/usr/share/dbus-1/services/org.freedesktop.FileManager1.service"
install -Dm644 "$project/apps/data/aether-control.svg" "$stage/aether-control/usr/share/icons/hicolor/scalable/apps/aether-control.svg"
install -Dm644 "$project/apps/README.md" "$stage/aether-control/usr/share/doc/aether-control/README.md"
for package in aether-runtime aether-release aether-power aether-desktop aether-control; do
  if [[ -d "$stage/$package/etc" ]]; then
    (cd "$stage/$package"; find etc -type f -print | sed 's#^#/#') > "$stage/$package/DEBIAN/conffiles"
    [[ -s "$stage/$package/DEBIAN/conffiles" ]] || rm "$stage/$package/DEBIAN/conffiles"
  fi
  dpkg-deb --build --root-owner-group "$stage/$package" "$output/"
done
"$project/updates/build-package.sh" "$version" "$output"
python3 "$project/build-tools/validate-upgrade.py" "$output" "$version"
(cd "$output"; sha256sum ./*.deb > SHA256SUMS)
echo "Built and validated Aether $release upgrade packages in $output"
