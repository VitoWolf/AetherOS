#!/usr/bin/env bash
set -euo pipefail
release=$(cat "$(dirname "$0")/../VERSION")
version=${1:-${release/-rc./~rc}}
if [[ $# -ge 2 ]]; then out=$(realpath -m "$2"); else out=$(realpath -m "$(dirname "$0")/../dist"); fi
cd "$(dirname "$0")"
dpkg --validate-version "$version"
mkdir -p "$out"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/DEBIAN"
cat > "$stage/DEBIAN/control" <<EOF
Package: aether-update
Version: $version
Architecture: all
Maintainer: Aether OS project <build@localhost>
Depends: aether-control (= $version), aether-power (= $version), aether-desktop (= $version), aether-release (= $version), python3, python3-pyqt6, pkexec, gnupg
Section: admin
Priority: optional
Description: Aether update infrastructure and compatibility center
 Native Qt frontend, signed APT channel configuration and optional compatibility actions.
EOF
install -Dm755 aether-update-admin "$stage/usr/bin/aether-update-admin"
install -Dm755 aether-update "$stage/usr/bin/aether-update"
install -Dm755 aether-update-ui "$stage/usr/lib/aether/aether-update-advanced"
install -Dm644 update_model.py "$stage/usr/lib/aether/update_model.py"
mkdir -p "$stage/usr/share/applications"
cat > "$stage/usr/share/applications/org.aetheros.Update.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Aether Update
GenericName=Aggiornamento software
Comment=Aggiornamenti e compatibilita Aether OS
Exec=aether-update
Icon=aether-update
Terminal=false
Categories=Settings;System;
EOF
mkdir -p "$stage/usr/share/doc/aether-update"
install -m644 ../LICENSE "$stage/usr/share/doc/aether-update/copyright"
dpkg-deb --build --root-owner-group "$stage" "$out/"
