# Aether Control

A compiled Qt 6 / C++ / QML desktop application for Aether OS `1.0.0-rc.1`.
It is a real native client, not a WebView, browser mockup or resident service.
The interface is in Italian. The release is explicitly a candidate pending
hardware validation; neither a battery-life figure nor stable certification
is invented.

## Features

- Overview with actual machine information, battery and memory data.
- NetworkManager D-Bus Wi-Fi switching, PipeWire/WirePlumber volume and mute,
  PowerDevil D-Bus brightness where exposed, and native KDE settings panels.
- Four power profiles via the authenticated `aether-power` backend. Missing
  batteries, unknown watts and unsupported features remain unavailable.
- CPU, memory, process and 60-sample graphs from Linux `/proc`. CPU deltas
  exclude double-counted guest time and survive counter resets/PID reuse.
- Mounted volume information, SMB/NAS navigation, versioned personal-folder
  backup through `rsync`, and Btrfs snapshot capability via `aether-system`.
- APT index refresh and package upgrades through the authenticated maintenance
  backend. Live upgrades are disabled. Automatic bootable rollback and an
  Aether release repository are explicitly unavailable in this candidate.
- Native application catalog: Dolphin, Gwenview, Konsole, Discover, Firefox
  ESR, Kate, Elisa and other installed packages retain their upstream names.
- Light/dark/OLED, adaptive effects, wallpaper and wallpaper accent settings
  through the single `aether-appearance` policy owner.
- Security section with actual account information, saved screen-lock
  settings and working native account/lock/update/backup actions. It does not
  fabricate firewall or disk-encryption status.
- Local, user-requested diagnostic JSON exports. No automatic telemetry.

## Resource behavior

The application starts on demand and is single-instance through the session
D-Bus. CPU/process sampling runs every two seconds **only** on the Monitor
page while the window is active and visible. Battery status is refreshed every
15 seconds only on an active Overview, Control or Power page. Hidden or
minimized windows stop periodic timers. Graphs repaint only on new samples or
resize. No endless animation or wallpaper processing loop runs in this app.

Real RAM and CPU overhead must be measured on the resulting desktop; the code
does not claim the entire OS will fit an arbitrary memory budget.

## Privilege boundaries

External commands use fixed executable paths and separate argument arrays,
never shell interpolation. Power and maintenance accept allowlisted verbs and
profiles, executed via `pkexec` and the backend's narrow policy. System settings
use their existing desktop authorization. The UI prevents ordinary closure
while an administrative process is running. It never writes raw sysfs tunables.

File backups run as the user, create a unique dated directory and use no delete
or overwrite-of-previous-backup option. Same/nested destination paths and `/`
as the source are rejected. `--one-file-system` avoids unintentionally backing
up mounted subtrees; `--safe-links`, `--no-devices` and `--no-specials` exclude
unsafe special entries. This is a personal-file copy, not a bootable system
image, full ACL-preserving archive or verified restore workflow. An interrupted
copy is explicitly reported as partial.

## Build

Build packages: `cmake ninja-build g++ qt6-base-dev qt6-declarative-dev`.
Optional compositor blur integration: `libkf6windowsystem-dev`.

Runtime QML modules: `qml6-module-qtquick`, `qml6-module-qtquick-controls`,
`qml6-module-qtquick-layouts`, `qml6-module-qtquick-window`,
`qml6-module-qtquick-templates`, `qml6-module-qtqml-workerscript`,
`qml6-module-qtquick-dialogs`. SVG images require Qt's SVG image plugin.

```sh
cmake -S apps -B apps/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr
cmake --build apps/build --parallel 2
ctest --test-dir apps/build --output-on-failure
sh apps/install-apps.sh /absolute/path/to/rootfs apps/build
```

Inside an already isolated build chroot, `ROOTFS=/` is supported intentionally.
`install-apps.sh ROOTFS BUILD_DIR` installs the binary, desktop entry, icon and
README. It does not change APT or host system configuration.

## Runtime verification

`aether-control --smoke-test` loads every real QML page and exits nonzero if the
engine reports QML warnings. It does not substitute fake system readings.
`aether-control --page power --screenshot /path/to/power.png` captures the actual
Qt window and exits. On a headless build host use
`QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software`; actual session D-Bus and
hardware functions must still be tested in the guest or on a physical PC.

The standalone C++ test covers CPU counters, counter resets, kernel guest-time
semantics, memory fallbacks, invalid input, process names containing parentheses,
PID fields and resident-memory conversion. It uses the same production parser.
The native backend test checks that real CPU samples stop when the window is
inactive and resume on the active Monitor page, that leaving the page stops the
timer, and that unknown privileged actions and remote backup sources are rejected.

## Sources and license

- KDE [KWindowEffects](https://api.kde.org/kwindoweffects.html).
- NetworkManager [D-Bus API](https://networkmanager.dev/docs/api/latest/spec.html).
- Linux [procfs documentation](https://docs.kernel.org/filesystems/proc.html).
- Qt [Qt Quick documentation](https://doc.qt.io/qt-6/qtquick-index.html).

Original Aether application code: GPL-3.0-or-later. Upstream components retain
their respective licenses and attribution.
