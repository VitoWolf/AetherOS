#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    echo "Usage: install-apps.sh ROOTFS [BUILD_DIR]" >&2
    exit 2
fi

aether_apps_source=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
aether_apps_target=$1
aether_apps_build=${2:-"$aether_apps_source/build"}
case "$aether_apps_target" in /*) ;; *) echo "ROOTFS must be an absolute path" >&2; exit 2 ;; esac
if [ ! -d "$aether_apps_target" ]; then
    echo "ROOTFS does not exist: $aether_apps_target" >&2
    exit 2
fi
if [ ! -x "$aether_apps_build/aether-control" ]; then
    echo "Compiled binary is missing. Build apps/ with CMake first." >&2
    exit 2
fi

install -d "$aether_apps_target/usr/bin" "$aether_apps_target/usr/share/applications" \
    "$aether_apps_target/usr/share/icons/hicolor/scalable/apps" "$aether_apps_target/usr/share/doc/aether-control"
install -m 0755 "$aether_apps_build/aether-control" "$aether_apps_target/usr/bin/aether-control"
for aether_apps_entry in "$aether_apps_source"/data/org.aetheros.*.desktop; do
    install -m 0644 "$aether_apps_entry" "$aether_apps_target/usr/share/applications/"
done
install -d "$aether_apps_target/usr/share/dbus-1/services"
install -m 0644 "$aether_apps_source/data/org.freedesktop.FileManager1.service" "$aether_apps_target/usr/share/dbus-1/services/"
install -m 0644 "$aether_apps_source/data/aether-control.svg" "$aether_apps_target/usr/share/icons/hicolor/scalable/apps/"
install -m 0644 "$aether_apps_source/README.md" "$aether_apps_target/usr/share/doc/aether-control/README.md"
echo "Aether Control installed into $aether_apps_target"
