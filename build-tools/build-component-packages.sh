#!/usr/bin/env bash
# Track Aether files in dpkg rather than leaving anonymous files in /usr.
set -Eeuo pipefail
[[ $# = 2 ]] || { echo 'Usage: build-component-packages.sh ROOTFS OUTPUT_DIR' >&2; exit 2; }
rootfs=$(realpath "$1")
output=$(realpath -m "$2")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
version=$(sed 's/-rc\./~rc/' "$project/VERSION")
stage=$(mktemp -d "$project/.build/components.XXXXXX")
trap 'rm -rf "$stage"' EXIT
mkdir -p "$output"

make_control() {
  local name=$1 architecture=$2 dependencies=$3 description=$4
  mkdir -p "$stage/$name/DEBIAN" "$stage/$name/usr/share/doc/$name"
  cat >"$stage/$name/DEBIAN/control" <<EOF
Package: $name
Version: $version
Architecture: $architecture
Maintainer: Aether OS local build <build@localhost>
Section: x11
Priority: optional
Depends: $dependencies
Description: $description
 Native components of Aether OS, based on Debian and KDE Plasma.
 Release candidate; hardware qualification is recorded separately.
EOF
  cp "$project/LICENSE" "$stage/$name/usr/share/doc/$name/copyright"
}
make_control aether-power all 'python3, tlp (>= 1.8), pkexec, polkitd, util-linux, btrfs-progs' \
  'Power profiles, real telemetry and authenticated system maintenance'
mkdir -p "$stage/aether-power/etc"
"$project/system/install-system.sh" "$stage/aether-power"

make_control aether-desktop all 'plasma-desktop (>= 4:6.3), plasma-workspace, kwin-wayland, breeze, python3, qdbus-qt6, fonts-inter' \
  'Aether glass desktop, palettes, layout and media island'
"$project/desktop/install-desktop.sh" "$stage/aether-desktop"
# The Control app owns its icon; two Debian packages must not own this path.
rm -f "$stage/aether-desktop/usr/share/icons/hicolor/scalable/apps/aether-control.svg"

make_control aether-control amd64 'aether-power, aether-desktop, libqt6core6t64 (>= 6.8), libqt6gui6 (>= 6.8), libqt6quick6 (>= 6.8), libqt6qml6 (>= 6.8), libqt6dbus6 (>= 6.8), libkf6windowsystem6, qml6-module-qtquick-controls, qml6-module-qtquick-layouts, qml6-module-qtquick-dialogs, qml6-module-qtqml-workerscript, rsync' \
  'Native Aether Control application for settings, power and backups'
for path in usr/bin/aether-control usr/share/applications/org.aetheros.Control.desktop \
            usr/share/icons/hicolor/scalable/apps/aether-control.svg; do
  install -D -m644 "$rootfs/$path" "$stage/aether-control/$path"
done
chmod 755 "$stage/aether-control/usr/bin/aether-control"
install -Dm644 "$project/apps/README.md" "$stage/aether-control/usr/share/doc/aether-control/README.md"

for package in aether-power aether-desktop aether-control; do
  # Let dpkg preserve administrator edits to configuration on future upgrades.
  (cd "$stage/$package"; find etc -type f -print 2>/dev/null | sed 's#^#/#') > "$stage/$package/DEBIAN/conffiles" || true
  [[ -s "$stage/$package/DEBIAN/conffiles" ]] || rm "$stage/$package/DEBIAN/conffiles"
  dpkg-deb --build --root-owner-group "$stage/$package" "$output/"
done
