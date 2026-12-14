#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run INSIDE the build chroot. Writes all reports to desktop/.reference.
set -Eeuo pipefail
destination=/aether-source/desktop/.reference
mkdir -p "$destination"
g++ -std=c++17 -fPIC /aether-source/desktop/tests/capture-screen.cpp \
    -I/usr/include/x86_64-linux-gnu/qt6 \
    -I/usr/include/x86_64-linux-gnu/qt6/QtCore \
    -I/usr/include/x86_64-linux-gnu/qt6/QtGui \
    -o "$destination/capture-screen" -lQt6Gui -lQt6Core
test_run=$(mktemp -d /tmp/aether-desktop-smoke.XXXXXXXX)
export XDG_CONFIG_HOME="$test_run/config"
export XDG_DATA_HOME="$test_run/data"
export XDG_CACHE_HOME="$test_run/cache"
export XDG_RUNTIME_DIR="$test_run/runtime"
export XDG_CURRENT_DESKTOP=KDE
export XDG_SESSION_DESKTOP=KDE
export XDG_MENU_PREFIX=plasma-
export KDE_FULL_SESSION=true
export KDE_SESSION_VERSION=6
export QT_QPA_PLATFORM=xcb
export QT_QUICK_BACKEND=software
export LIBGL_ALWAYS_SOFTWARE=1
export DISPLAY=127.0.0.1:92
export XAUTHORITY="$test_run/Xauthority"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
cp -R /etc/skel/.config/. "$XDG_CONFIG_HOME/"
python3 - "$XAUTHORITY" <<'PY'
import os, struct, sys
def field(value):
    return struct.pack('>H', len(value)) + value
data = struct.pack('>H', 65535) + field(b'') + field(b'92') + field(b'MIT-MAGIC-COOKIE-1') + field(os.urandom(16))
with open(sys.argv[1], 'wb') as stream:
    stream.write(data)
os.chmod(sys.argv[1], 0o600)
PY
Xvfb :92 -screen 0 1600x1000x24 -listen tcp -nolisten unix -auth "$XAUTHORITY" >"$destination/xvfb.log" 2>&1 &
xvfb_pid=$!
trap 'kill "$xvfb_pid" 2>/dev/null || true' EXIT
sleep 1
# Local test bus: the host build sandbox cannot create AF_UNIX sockets. The real
# ISO uses the standard authenticated Unix session bus, not this test config.
cat > "$test_run/dbus.conf" <<'DBUS'
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
 <type>session</type>
 <listen>tcp:host=127.0.0.1,bind=127.0.0.1,port=0</listen>
 <auth>ANONYMOUS</auth><allow_anonymous/>
 <policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy>
 <servicedir>/usr/share/dbus-1/services</servicedir>
</busconfig>
DBUS
dbus-daemon --config-file="$test_run/dbus.conf" --nofork --print-address=1 >"$destination/dbus-address" 2>"$destination/dbus.log" &
dbus_pid=$!
trap 'kill "$dbus_pid" "$xvfb_pid" 2>/dev/null || true' EXIT
for attempt in $(seq 1 5); do
    [ -s "$destination/dbus-address" ] && break
    sleep 1
done
export DBUS_SESSION_BUS_ADDRESS=$(head -n1 "$destination/dbus-address")
/bin/bash -c '
    set -Eeuo pipefail
    destination=/aether-source/desktop/.reference
    kwin_x11 --replace >"$destination/kwin.log" 2>&1 &
    kwin_pid=$!
    plasmashell --replace >"$destination/plasmashell.log" 2>&1 &
    plasma_pid=$!
    trap '\''kill "$plasma_pid" "$kwin_pid" 2>/dev/null || true'\'' EXIT
    ready=0
    for attempt in $(seq 1 20); do
        if /usr/bin/qdbus6 org.kde.plasmashell /PlasmaShell \
          org.kde.PlasmaShell.evaluateScript "print(panelIds.length)" >"$destination/layout.txt" 2>/dev/null; then
            ready=1
            break
        fi
        sleep 1
    done
    if [ "$ready" != 1 ]; then
        echo "Plasma did not acquire its D-Bus service" >&2
        exit 1
    fi
    sleep 5
    /usr/bin/qdbus6 org.kde.plasmashell /PlasmaShell \
      org.kde.PlasmaShell.evaluateScript "print(JSON.stringify(panels().map(function(p) { return {location:p.location, height:p.height, widgets:p.widgetIds.map(function(id) { return p.widgetById(id).type; })}; })))" >"$destination/layout.json"
    "$destination/capture-screen" "$destination/desktop-smoke.png"
    /usr/bin/aether-appearance effects-off >"$destination/appearance-off.json"
    sleep 1
    "$destination/capture-screen" "$destination/desktop-effects-off-smoke.png"
    /usr/bin/aether-appearance effects-auto >"$destination/appearance-auto.json"
    /usr/bin/aether-appearance light >"$destination/appearance-light.json"
    sleep 2
    "$destination/capture-screen" "$destination/desktop-light-smoke.png"
    /usr/bin/aether-appearance dark >"$destination/appearance-dark.json"
    echo "NESTED_DESKTOP_SMOKE_OK"
'
