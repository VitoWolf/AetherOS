# Aether native applications

A compiled Qt 6 / C++ / QML desktop application for Aether OS `1.0.0-rc.5`.
It is a real native client, not a WebView, browser mockup or resident service.
The interface is in Italian. The release is explicitly a candidate pending
hardware validation; neither a battery-life figure nor stable certification
is invented.

## Prism / VITO DESIGN SYSTEM interface

The twelve Control sections share semantic tokens embedded directly from
`design/vds-aether.json`, with an original Prism illustration, frosted sidebar,
colored navigation symbols, native typography and responsive grouped controls.
Light is the default only when there is no explicit appearance preference. Dark
and OLED preferences remain supported. There is also a native File window and
a Welcome application; all three use the same compiled executable and each has
its own single-instance session D-Bus service. `Ctrl+K`
opens a searchable command palette for sections and installed apps; `Ctrl+R`
refreshes the current section. The minimum window is 820 × 640 pixels.

When KWin exposes blur, the app requests compositor blur and translucent
surfaces. OLED, reduced/off effects, Ultra Endurance, or an unavailable compositor
select opaque surfaces. There is no shader blur, timer-driven illustration or
continuous background animation in Aether Control. Rounded cards alone do not
claim physical glass refraction.

## Features

- Overview with actual machine information, battery and memory data.
- NetworkManager D-Bus Wi-Fi switching, BlueZ D-Bus Bluetooth switching and
  connected-device counts, PipeWire/WirePlumber volume and mute,
  PowerDevil D-Bus brightness where exposed, and native KDE settings panels.
- Four power profiles via the authenticated `aether-power` backend. Missing
  batteries, unknown watts and unsupported features remain unavailable. Passive
  CPU thermal data, battery cycles and Linux memory pressure are shown when
  the backend exposes them; no GPU or disk sensor polling is added.
- CPU, memory, process and 60-sample graphs from Linux `/proc`. CPU deltas
  exclude double-counted guest time and survive counter resets/PID reuse.
- Mounted volume information, SMB/NAS navigation, versioned personal-folder
  backup through `rsync`, and Btrfs snapshot capability via `aether-system`.
- APT index refresh and package upgrades through the authenticated maintenance
  backend. Real installed component versions, preflight blockers, recent
  transaction history and restart classification are displayed separately.
  A restart is always explicit and confirmed. Unknown restart state is never
  presented as proof that no restart is needed. The normal Update launcher opens this native section; `--advanced`
  opens the signed repository/channel workflow; Live package upgrades remain disabled.
- Optional client automation has explicit Off / Check / Download / Install
  choices. The UI calls fixed backend actions for protected updates of six
  Aether packages, with verified previous-version recovery, actual transaction
  state and explicit manual restore. Debian/kernel upgrades remain manual.
  The UI describes AC, unmetered-network and 15-minute-idle conditions and never
  claims that package compensation is whole-system or failed-boot rollback.
- Passive hardware diagnostics show actual graphics/network/audio driver
  binding and CPU idle driver once on page entry. They do not certify physical
  hardware, sleep, graphics performance or battery life.
- Recovery shows actual Btrfs snapshots, guide access and history. Snapshot
  deletion requires a confirmation and a strictly validated Aether snapshot ID;
  the privileged backend verifies ownership and read-only state again. Automatic
  boot rollback is not implemented. APT cache cleanup removes downloaded package
  archives, not installed applications or personal files.
- Optional Steam, 32-bit Mesa/Vulkan, VMware desktop integration and Flatpak
  installation use the fixed Aether Update admin helper and explicit confirmation.
  Package presence is read from dpkg; it does not certify game compatibility.
  No arbitrary command or package input is accepted by the native UI.
- Aether File is the directory/SMB handler and implements the freedesktop
  FileManager1 service. The catalog opens Aether Terminal through its themed
  Konsole profile. Other integrated applications retain upstream attribution.
- Mac / Windows / Custom layouts, event-driven Dock magnification and optional
  Aether Stage call the actual desktop policy. Unavailable Stage is disabled.
- Light/dark/OLED, adaptive effects, wallpaper and wallpaper accent settings
  through the single `aether-appearance` policy owner. An explicit desktop upgrade
  action uses the per-user migration helper, which backs up recognized Aether
  panels before updating them. It does not reboot or end the session.
- Security shows actual account and lock state. Standard / Personal access
  choices call the scoped privileged backend, with an explicit confirmation for
  persistent personal authorization and an explanation of its scope. A password
  can be set or changed (4–128 characters) through JSON on stdin, never argv.
  Password operations suppress command-output logs. The no-password local-login
  state is displayed separately from a remotely locked password hash. Standard
  access is unavailable until a password is set for a passwordless account.
  Firewall and disk-encryption status are not fabricated.
- Local, user-requested diagnostic JSON exports. No automatic telemetry.

## Native Aether File

`aether-control --app files [directory-or-uri…]` opens the native browser.
Multiple locations are retained in tabs. Local listings run on one worker;
remote SMB, SFTP, FTP, MTP and Trash locations use KDE KIO 6.13. Network credentials
are requested by KIO; passwords embedded in URLs are rejected and never saved in
bookmarks. No Dolphin launcher or fallback is used by these applications.

Grid/list views, multi-selection (Ctrl/Shift and Ctrl+A), tabs (Ctrl+T/Ctrl+W),
history, favorites, hidden files, natural sorting, sidebar volumes and an
information panel are included. Ctrl+L accepts a local path or server URL.
Search can include subdirectories, bounded to 50,000 visited local entries or
remote results; local recursion does not follow symlink loops. It is an explicit
search, not an indexer. A remote server can reject listing or require credentials;
errors remain visible and are never replaced with invented directory content.

Implemented file operations run as the signed-in user:

- Create folders and rename with validated names. Local rename uses
  `renameat2(RENAME_NOREPLACE)`, including the dangling-link collision case.
- Copy, move and duplicate files, symlinks and complete folder trees through KIO.
  Cross-volume moves use its copy/delete transaction. Progress and cancellation
  are real job state. Destination conflicts require KIO's interactive decision;
  the app never passes an unconditional overwrite flag. An interrupted multi-file
  transfer can retain already completed files, and the UI explicitly says so.
- The system URL clipboard interoperates with other applications, including the
  KDE cut-selection flag. A successful cut follows the moved files to their
  destination and becomes a copy selection, as in the other KIO applications;
  a newer unrelated clipboard selection is preserved. Operations accept up to
  10,000 selected items and never silently transfer only the first part of a
  larger or unsupported mixed selection. Whole folders can still be transferred
  recursively. Native URL drag/drop supports copies and explicit moves.
  A destination inside its source directory is rejected before transfer.
- Move to Trash after confirmation; unsupported Trash never silently becomes a
  permanent deletion. Browse and restore Trash within the same Aether window.
- Permanent deletion is a separate action with an explicit irreversible-delete
  confirmation. It is never a fallback for another operation.
- Mount/eject available storage through Solid, with real permission/error
  handling. KIO supplies network authentication and remote document opening.
- File properties and permission dialogs use native KIO widgets. Executable
  opening uses KIO's explicit open/execute confirmation; remote code execution is
  not enabled. There is no shell interpolation for paths or filenames.

The native instance implements `org.freedesktop.FileManager1` at
`/org/freedesktop/FileManager1` for ShowFolders, ShowItems and ShowItemProperties.
The on-demand DBus service starts the same File application. Desktop migration
installs a per-user service override when Aether is the default manager to avoid
competing service providers; an already running alternate manager is not killed.

Previews open only verified regular descriptors with `O_NOFOLLOW|O_NONBLOCK` and
`fstat`, so a FIFO or a file replaced by a FIFO cannot freeze the UI. Raster
previews are asynchronous, restricted to PNG/JPEG/WebP/BMP, limited to 20 MiB and
16 million input pixels, with scaled output bounded to 1600 × 1200. SVG is not
accepted from arbitrary user files by this preview provider. Text previews read
at most 32 KiB from files up to 1 MiB. There is no recursive index or daemon.
A directory watcher coalesces updates while the window is active and records a
dirty flag while hidden; it does not run periodic scans.

## Native Welcome

`aether-control --app welcome` opens a three-step introduction with real
appearance/profile controls, a prominent Live installation action with explicit
password guidance, and links to File, applications and optional update
settings. Power changes use the existing authorization path. Nothing is enabled
silently. A new process is not kept resident after closing the welcome window.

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

Build packages: `cmake ninja-build g++ qt6-base-dev qt6-declarative-dev
libkf6kio-dev libkf6solid-dev libkf6guiaddons-dev`. Tests need `dbus-run-session` and KIO workers.
File runtime includes `kio6 kio-extras kio-fuse`, Qt Widgets and KF6 KIO/Solid.
SMB availability depends on the installed KIO SMB worker and reachable server;
SFTP uses the system SSH stack. No network test substitutes a real NAS login.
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
README, File and Welcome launchers, plus hidden Power/Recovery/Gaming/Appearance
desktop entry points for the Plasma quick center. It does not change APT or host system configuration.

## Runtime verification

`aether-control --smoke-test` loads every real QML page and exits nonzero if the
engine reports QML warnings. It does not substitute fake system readings.
`aether-control --page power --window-size 1200x820 --screenshot /path/to/power.png` captures the actual
Qt window and exits. On a headless build host use
`QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software`; actual session D-Bus and
hardware functions must still be tested in the guest or on a physical PC.

The standalone C++ test covers CPU counters, counter resets, kernel guest-time
semantics, memory fallbacks, invalid input, process names containing parentheses,
PID fields and resident-memory conversion. It uses the same production parser.
The native backend test checks that real CPU samples stop when the window is
inactive and resume on the active Monitor page, that leaving the page stops the
timer, that the Recovery/Gaming pages do not start monitor sampling, that opaque
fallback works, and that unknown privileged actions, invalid snapshot IDs and
remote backup sources are rejected.

Additional native tests cover no-replace renames/copies, recursive folder and
symlink-loop copies, multi-selection and system clipboard, cross-volume moves
when a second filesystem exists, search, tabs, URI credential rejection, permanent
delete boundaries, canceled-copy cleanup, inactive directory-watcher behavior and
nonblocking preview rejection of FIFOs (including a replacement race), symlinks,
large files and non-raster formats. `apps/tests/render_native.py` loads all three
applications and Control pages in light/dark/OLED with isolated preferences,
checks QML warnings, and produces real software-rendered screenshots. It does
not substitute invented telemetry; RAM visible there belongs to the build host.

## Sources and license

- KDE [KWindowEffects](https://api.kde.org/kwindoweffects.html).
- NetworkManager [D-Bus API](https://networkmanager.dev/docs/api/latest/spec.html).
- Linux [procfs documentation](https://docs.kernel.org/filesystems/proc.html).
- KDE [KIO 6.13 job interfaces](https://github.com/KDE/kio/tree/v6.13.0/src/core).
- KDE [KIO native dialogs](https://github.com/KDE/kio/tree/v6.13.0/src/widgets).
- KDE [Solid StorageAccess](https://api.kde.org/solid-storageaccess.html).
- Qt [model thread-safety](https://doc.qt.io/qt-6/qabstractitemmodel.html#thread-safety).
- Qt [bounded image reader](https://doc.qt.io/qt-6/qimagereader.html#setAllocationLimit).
- Qt [Qt Quick documentation](https://doc.qt.io/qt-6/qtquick-index.html).

Original Aether application code: GPL-3.0-or-later. Upstream components retain
their respective licenses and attribution.
