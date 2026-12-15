#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Install into a NEW image root. Never run this against a user's home directory.
set -eu

if [ "$#" -ne 1 ] || [ ! -d "$1" ]; then
    echo "Usage: $0 ROOTFS_DIRECTORY" >&2
    exit 2
fi
root=$(realpath "$1")
if [ "$root" = / ]; then
    echo "Refusing to overwrite the running host. Supply an image root directory." >&2
    exit 2
fi
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

install -d "$root/usr/share" "$root/usr/bin" "$root/usr/libexec" \
    "$root/usr/lib/systemd/user" "$root/etc/skel" "$root/etc/xdg/autostart"
cp -R "$base/share/." "$root/usr/share/"
cp -R "$base/skel/." "$root/etc/skel/"
install -m 0755 "$base/bin/aether-terminal" "$root/usr/bin/aether-terminal"
install -m 0755 "$base/bin/aether-appearance" "$root/usr/bin/aether-appearance"
install -m 0755 "$base/bin/aether-desktop-migrate" "$root/usr/bin/aether-desktop-migrate"
install -m 0755 "$base/bin/aether-desktop-recovery-session" "$root/usr/libexec/aether-desktop-recovery-session"
install -m 0755 "$base/bin/aether-session-start" "$root/usr/libexec/aether-session-start"
install -m 0644 "$base/systemd/aether-appearance.path" "$root/usr/lib/systemd/user/"
install -m 0644 "$base/systemd/aether-appearance.service" "$root/usr/lib/systemd/user/"
install -m 0644 "$base/systemd/aether-desktop-migration.service" "$root/usr/lib/systemd/user/"
install -m 0644 "$base/autostart/aether-session.desktop" "$root/etc/xdg/autostart/"

# Seed the full palette. Qt and GTK integration see the right colours from the
# first frame, before plasma-apply-colorscheme has ever run in a user session.
python3 - "$base" "$root" <<'PY'
import configparser
import json
import pathlib
import sys

source, target = map(pathlib.Path, sys.argv[1:])
config = configparser.ConfigParser(interpolation=None)
config.optionxform = str
config.read(source / 'share/color-schemes/AetherLight.colors', encoding='utf-8')
config['General']['ColorScheme'] = 'AetherLight'
config['General']['AccentColorFromWallpaper'] = 'false'
config['General']['font'] = 'Inter,10,-1,5,50,0,0,0,0,0'
config['General']['smallestReadableFont'] = 'Inter,9,-1,5,50,0,0,0,0,0'
config['General']['menuFont'] = 'Inter,10,-1,5,50,0,0,0,0,0'
config['General']['toolBarFont'] = 'Inter,10,-1,5,50,0,0,0,0,0'
config['General']['fixed'] = 'Monospace,10,-1,5,50,0,0,0,0,0'
config['KDE'].update({'LookAndFeelPackage': 'org.aetheros.glass.desktop',
                      'widgetStyle': 'Breeze', 'SingleClick': 'false',
                      'AnimationDurationFactor': '0'})
config['Icons'] = {'Theme': 'Aether'}
config['Toolbar style'] = {'ToolButtonStyle': 'IconOnly'}
config['KFileDialog Settings'] = {'Show Preview': 'true', 'Show hidden files': 'false'}
destination = target / 'etc/skel/.config/kdeglobals'
destination.parent.mkdir(parents=True, exist_ok=True)
with destination.open('w', encoding='utf-8') as stream:
    config.write(stream, space_around_delimiters=False)
prefs = target / 'etc/skel/.config/aether/appearance.json'
prefs.parent.mkdir(parents=True, exist_ok=True)
prefs.write_text(json.dumps({'scheme':'light', 'effects':'auto', 'accent':'scheme', 'wallpaper':'', 'layout':'mac', 'dockMagnification':True, 'stageEnabled':False}, indent=2) + '\n', encoding='utf-8')
PY

# These launchers are aliases to established native applications. Branding is
# explicit: Aether does not claim their code as a newly written file manager or
# image editor. Application association and upstream update ownership are kept.
install -d "$root/usr/share/applications"
python3 - "$root" <<'PY'
import pathlib
import sys
target = pathlib.Path(sys.argv[1]) / 'usr/share/applications'
entries = (
 ('Gallery', 'Galleria', 'aether-gallery', 'gwenview %U', 'gwenview', 'Graphics;Viewer;', 'Gwenview, il visualizzatore immagini nativo di Aether'),
 ('Terminal', 'Terminale', 'aether-terminal', 'aether-terminal', 'aether-terminal', 'System;TerminalEmulator;', 'Konsole, il terminale nativo di Aether'),
 ('Store', 'Applicazioni', 'aether-store', 'plasma-discover', 'plasma-discover', 'System;PackageManager;', 'Discover, installazione e aggiornamento di applicazioni'),
 ('SystemMonitor', 'Monitor di sistema', 'aether-monitor', 'plasma-systemmonitor', 'plasma-systemmonitor', 'System;Monitor;', 'KDE System Monitor con dati reali di processi e sensori'),
)
for ident, title, icon, command, executable, categories, comment in entries:
    (target / f'org.aetheros.{ident}.desktop').write_text(
        '[Desktop Entry]\nType=Application\n'
        f'Name=Aether {title}\nGenericName={title}\nComment={comment}\n'
        f'Exec={command}\nTryExec={executable}\nIcon={icon}\n'
        f'Categories={categories}\nTerminal=false\nStartupNotify=true\n'
        + ('NoDisplay=false\nStartupWMClass=konsole\n' if ident == 'Terminal' else 'NoDisplay=true\n'), encoding='utf-8')
PY

echo "Aether desktop files installed in $root"
