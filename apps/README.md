# Aether native applications

A compiled Qt 6 / C++ / QML desktop application for Aether OS `1.0.0-rc.4+aurora.1` (Aurora development).
It is a real native client, not a WebView, browser mockup or resident service.
The interface is in Italian. The release is explicitly a candidate pending
hardware validation; neither a battery-life figure nor stable certification
is invented.

## Prism / VITO DESIGN SYSTEM interface

The Control sections share semantic tokens embedded directly from
`design/vds-aether.json`, with an original Prism illustration, frosted sidebar,
colored navigation symbols, native typography and responsive grouped controls.
Light is the default only when there is no explicit appearance preference. Dark
and OLED preferences remain supported. There is also a native File window and
a Welcome application and a local Notes application; all four use the same compiled executable and each has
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
- Native application catalog: Dolphin, Gwenview, Konsole, Discover, Firefox
  ESR, Kate, Elisa and other installed packages retain their upstream names.
- Light/dark/OLED, adaptive effects, wallpaper and wallpaper accent settings
  through the single `aether-appearance` policy owner. An explicit desktop upgrade
  action uses the per-user migration helper, which backs up recognized Aether
  panels before updating them. It does not reboot or end the session.
- Security section with actual account information, saved screen-lock
  settings and working native account/lock/update/backup actions. It does not
  fabricate firewall or disk-encryption status.
- Local, user-requested diagnostic JSON exports. No automatic telemetry.

## Native Aether File

`aether-control --app files [directory]` opens a real local file browser, with
asynchronous directory listing, grid/list views, search within the current
folder, hidden files, sort options, navigation history, mounted locations,
persistent bookmarks and an optional information panel. The window minimum is
880 × 620; the information panel hides below 1090 pixels. Names are rendered as
plain text. Images and bounded text can be viewed using Space / quick preview.

Implemented file operations run as the signed-in user:

- Create a folder with a validated single-component name.
- Rename and same-volume move using Linux `renameat2(RENAME_NOREPLACE)`;
  existing destinations and dangling links are never overwritten.
- Copy one regular file into a private temporary file, fsync, then commit with
  an atomic no-replace rename. Progress is based on copied bytes. Cancellation
  removes the temporary file while preserving the original and existing files.
- Move an element to the platform Trash after confirmation. Failure never
  falls back to permanent deletion. The Trash and SMB/NAS browser are opened in
  Dolphin, where the normal restore/network functionality remains available.
- Copying entire folder trees, cross-volume moves, symbolic-link transfers,
  execution of binaries/scripts and advanced operations open/use Dolphin or
  Terminal explicitly. The UI explains these boundaries instead of pretending
  to have completed an unsupported operation.

Previews open only verified regular descriptors with `O_NOFOLLOW|O_NONBLOCK` and
`fstat`, so a FIFO or a file replaced by a FIFO cannot freeze the UI. Raster
previews are asynchronous, restricted to PNG/JPEG/WebP/BMP, limited to 20 MiB and
16 million input pixels, with scaled output bounded to 1600 × 1200. SVG is not
accepted from arbitrary user files by this preview provider. Text previews read
at most 32 KiB from files up to 1 MiB. There is no recursive index or daemon.
A directory watcher coalesces updates while the window is active and records a
dirty flag while hidden; it does not run periodic scans.

## Native Aether Notes (Aurora development)

`aether-control --app notes` opens a local notebook with title/body search,
pinned notes, reversible archive, UTF-8 import and Markdown export. A 700 ms
single-shot debounce commits a private JSON document using `QSaveFile` with no
direct-write fallback. A process lock and saved-content hash reject concurrent
writers and external modifications. A failed save keeps the text open; a corrupt
archive is never silently replaced. Export uses a new file and never overwrites.
The store is limited to 500 notes, 1 MiB per body and 16 MiB total. It is local
plaintext with private permissions, not an encrypted vault or a cloud service.
Imports reject symlinks, special files, oversized content and invalid UTF-8.

## Local health and measurement

The Health section (`--page health`) calls the read-only local diagnostics helper.
Explainable rules show observations, evidence requiring attention and unknown
conditions separately. The helper does not contact update servers or change any
setting. Passive measurements run only after choosing 15, 30 or 60 seconds; they
can be cancelled and do not stress the hardware or change power profiles.
Diagnostic exports use an explicit nested field allowlist, private permissions
and a new filename; usernames, paths, command logs and private repository URLs
are excluded. Missing battery watts are reported as unavailable.

See [the Aurora implementation matrix](../docs/AURORA-STATUS.it.md) for precise
boundaries between new native code, integrated KDE engines and future work.

## Optional local Assistant

The Assistant section (`--page assistant`) lists already installed local Ollama
models. A person must select a model, enter a question and consent before each
submission. The bounded prompt travels on stdin, not command-line arguments;
answers are plain text and are never interpreted as system commands. Aether does
not install Ollama, download a model, scan files or persist chat history. The
helper restricts transport to loopback and rejects cloud model metadata. Missing
runtime/models are explicit states, not demonstration answers. A session can
cancel its request; the local model runtime controls its own compute lifecycle.
See the [Aurora matrix](../docs/AURORA-STATUS.it.md) and the dedicated assistant
[assistant guide](../docs/ASSISTANT.it.md) for configuration and limits.

## Native Welcome

`aether-control --app welcome` opens a three-step introduction with real
appearance/profile controls and links to File, applications and optional update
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
README, File, Welcome and Notes launchers, plus hidden Power/Recovery/Gaming/Appearance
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

Additional native tests cover no-replace renames/copies, broken links, navigation,
filtering, canceled-copy cleanup, inactive directory-watcher behavior and
nonblocking preview rejection of FIFOs (including a replacement race), symlinks,
large files and non-raster formats. `apps/tests/render_native.py` loads all four
applications and Control pages in light/dark/OLED with isolated preferences,
checks QML warnings, and produces real software-rendered screenshots. It does
not substitute invented telemetry; RAM visible there belongs to the build host.

## Sources and license

- KDE [KWindowEffects](https://api.kde.org/kwindoweffects.html).
- NetworkManager [D-Bus API](https://networkmanager.dev/docs/api/latest/spec.html).
- Linux [procfs documentation](https://docs.kernel.org/filesystems/proc.html).
- Qt [QFile Trash behavior](https://doc.qt.io/qt-6/qfile.html#moveToTrash).
- Qt [model thread-safety](https://doc.qt.io/qt-6/qabstractitemmodel.html#thread-safety).
- Qt [bounded image reader](https://doc.qt.io/qt-6/qimagereader.html#setAllocationLimit).
- Qt [Qt Quick documentation](https://doc.qt.io/qt-6/qtquick-index.html).

Original Aether application code: GPL-3.0-or-later. Upstream components retain
their respective licenses and attribution.
