# Aether desktop

Version **1.0.0-rc.4**. A native Plasma 6.3 / Qt 6.8 shell layer with an original
Aether visual language, derived semantic VITO DESIGN SYSTEM tokens, and static
Prism artwork. Plasma, KWin, NetworkManager, BlueZ, PipeWire and SDDM retain their
native responsibilities. There is no browser engine in this desktop layer.

## Build and stage

```sh
python3 desktop/generate-assets.py
sh desktop/install-desktop.sh /absolute/path/to/new-rootfs
python3 -m unittest discover -s desktop/tests -p 'test_*.py' -v
```

The installer refuses `/`. It seeds a new image and new user profiles; it does
not write into a signed-in user's home. The asset generator consumes
`design/vds-aether.json`, shared with Aether's native applications. Generated
SVGs and colour schemes are reproducible and contain no external resources.

New accounts start in **Aether Light** with the Aether action accent. Existing
Dark, Light, OLED, wallpaper and effects preferences are preserved during OTA.
The original Prism wallpaper uses static vector gradients: no animation,
backdrop video, timer or renderer service runs for the background.

## Components

| Surface | Implementation |
|---|---|
| Menu bar | Compact native Plasma panel with exported application menus, system tray, clock, media Island and Quick Center |
| Dock | Centered floating Plasma panel, original Aether icons, native grouped task manager and Launchpad; dodges overlapping windows |
| Launchpad | Lazy native Kicker installed-application catalogue, search filter, Aether/Essentials sections, keyboard navigation, real application execution and session actions |
| Quick Center | Real NetworkManager Wi-Fi, BlueZ Bluetooth, preferred audio output and PowerDevil display brightness controls, plus six Aether application shortcuts and full KDE settings links |
| Crystal surfaces | Native KSVG nine-slice artwork, masks and KWin blur; matching opaque `aether-solid` theme when effects are disabled |
| Window chrome | Native Aurorae SVG decoration with rounded edges, left traffic-light controls and theme-aware text; no scripted decorative animation |
| Sign-in | Original Prism SDDM theme, native user/session/keyboard models, password input and SDDM authentication; standard power capabilities with restart/shutdown confirmation |
| Lock screen | Plasma's existing native authentication and lock-screen implementation, seeded with the same Prism wallpaper |
| Media Island | MPRIS metadata, artwork, player selection and real playback actions; hidden without active/paused media |

Aether Control, Files and Welcome are separate native applications in `apps/`.
Files is a real application (`org.aetheros.Files.desktop`), no longer the former
Dolphin shortcut alias. Galleria, Terminale, Store and Monitor aliases explicitly
open Gwenview, Konsole, Discover and KDE System Monitor. Their upstream desktop
IDs, file associations and normal update ownership remain intact.

Quick Center displays hardware state reported by its native services. Missing
hardware is explicitly unavailable; it never invents connectivity, volume,
brightness or charge readings. Adapter permissions and device drivers remain
under the upstream services. The audio slider is limited to 100%; it does not
turn on software over-amplification. External-display brightness appears only
when PowerDevil exposes a supported display control.

## Existing installations: selective RC4 migration

The one-shot user session migration runs once for this desktop version. The
same helper is available from Control or the terminal:

```sh
aether-desktop-migrate --status
aether-desktop-migrate --apply
```

Run it as the desktop user, without `sudo`. It first identifies Aether-marked
panels or the exact historical Aether menu-bar structure. Before any mutation,
it writes a private snapshot under
`$XDG_STATE_HOME/aether/desktop-backups/` (normally
`~/.local/state/aether/desktop-backups/`). The manifest records file presence,
SHA-256 hashes and the live panel inventory. Directory/file permissions are
0700/0600. A failed backup prevents all writes.

On recognized layouts, RC4 adds Launchpad, replaces the old stock launcher on
the menu bar, and adds Quick Center if missing. The launcher configuration's
favorites are carried across. The default 40-pixel menu bar becomes 36 pixels;
the default 68-pixel dock becomes 78 pixels. Explicit custom heights and panel
placement stay unchanged. Only the exact unchanged six-item default RC3 dock
list switches Dolphin's first pin to native Aether Files. Personal pins remain
byte-for-byte in their existing list. Unrecognized layouts and custom widgets
are left alone. Repeating the migration is idempotent.

Aether colour schemes are refreshed with the shared VDS palette. The old stock
Breeze icon overlay updates to Aether; other icon themes are preserved. On a
recognized Aether layout, stock Breeze / Aether Aurorae chrome switches to the
matching Aether Aurorae variant. Third-party decorations are preserved.
`appearance.json`, wallpaper selection and personal files are not reset.

The success marker is `~/.local/state/aether/desktop-v4.json`. Success is recorded
only after a second live Plasma inventory confirms the expected widgets in all
recognized panels. A backup can be restored by copying its listed configuration
files **after logging out of Plasma**. Do not copy panel configuration over a
running shell: the in-memory shell may overwrite it.

### Recovery session compatibility

The system recovery engine retains a root-owned copy of
`aether-desktop-recovery-session` and its SHA-256 before a compensating package
downgrade. The retained helper runs as the signed-in user, never as root. It
requires a protected `restored` receipt, an exact helper hash, an exact installed
package version matching the restored target, and a per-user transaction marker.

For the RC4→RC3 handoff, the helper replaces only the new Launchpad widgets with
the old native Kickoff equivalent, carries their configured favorites across,
and restores compatibility with the older available Plasma theme. Custom dock
pins and unrelated panels are not changed. It retries the live shell a bounded
number of times and never records success while a Launchpad widget remains.
This is shell compatibility for verified package restoration, **not** a snapshot
or wholesale restoration of the user's home. The main recovery transaction and
its package verification are implemented by `system/`.

## Appearance and power

```sh
aether-appearance light
aether-appearance dark
aether-appearance oled
aether-appearance effects-auto
aether-appearance effects-reduced
aether-appearance effects-off
aether-appearance --wallpaper /absolute/path/to/wallpaper.jpg
aether-appearance accent-wallpaper
aether-appearance accent-scheme
aether-appearance --status
```

Preferences are stored atomically in
`~/.config/aether/appearance.json`. A systemd user path unit reacts to the power
profile via inotify; the helper is short-lived. There is no polling service.

| Profile / preference | Effective rendering |
|---|---|
| Ultra, regardless of requested effects | Blur disabled, opaque Crystal Solid surfaces, no backdrop contrast pass |
| Efficiency | Light native blur (strength 3) |
| Balanced / Performance | Moderate native blur (strength 5) |
| Reduced effects | Native blur strength 2; Ultra still disables it |
| Effects off | Blur disabled and opaque surfaces in every profile |
| Software renderer or inactive compositor | Blur disabled, opaque surfaces and native Breeze fallback for Aether Aurorae chrome; requested settings remain saved |

A bounded `supportInformation` query identifies llvmpipe/softpipe/software
renderers, QPainter and an inactive compositor when appearance is applied.
The report is cached for the current boot/session. `--status` only reads that
cache; it never queries KWin or starts a sampler. Software fallback leaves the
requested effects/profile intact, so the interface can distinguish intent from
effective rendering. The selective migration reapplies this policy after its
window-chrome change. A custom Plasma theme is never replaced by the opaque fallback. Switching
between Aether palettes also updates matching Aether Aurorae chrome. The global
KDE `AnimationDurationFactor` remains zero: the prior UEFI QA identified an
upstream animated-decoration failure, and this mitigation remains in place.
It is not a guarantee of zero CPU use or zero battery drain. Physical watts,
real suspend/resume and device-specific driver behaviour must be measured on
actual hardware.

Both Launchpad and Quick Center unload their catalogues/control plugins when
closed. The Island receives MPRIS property changes without polling track
position. Clock seconds, continuously animated wallpaper and decorative
animation loops are disabled. KDE Connect remains available on demand, with
its automatic background startup omitted from the initial user configuration.

## Runtime dependencies and tests

Baseline: Plasma workspace/desktop, KWin, Aurorae, Breeze and icon fallback,
Qt Quick/Controls/Layouts/Window/Templates, Qt SVG, Kirigami, KConfig tools and
QML, Inter fonts, KCMUtils, and Qt 6 D-Bus CLI tools. RC4 explicitly uses
`qml6-module-org-kde-kitemmodels`, `qml6-module-org-kde-bluezqt`, `plasma-nm`,
`plasma-pa` and `powerdevil`. Kicker and session-management bindings belong to
`plasma-workspace`. SDDM uses the same standard Qt modules; no custom privileged
login helper is installed.

The SDK runtime probes below create isolated XDG directories and remove all
child processes on completion. `--sdk /` works on a prepared Debian 13 host.

```sh
python3 desktop/tests/runtime-rc4.py --sdk /absolute/path/to/sdk
python3 desktop/tests/runtime-rc3.py --sdk /absolute/path/to/sdk
python3 desktop/tests/greeter-smoke.py --sdk /absolute/path/to/sdk
cmake -S desktop/tests -B build/desktop-tests
cmake --build build/desktop-tests
python3 desktop/tests/decoration-smoke.py --sdk / --binaries build/desktop-tests
```

The RC4 probe loads actual native Plasma modules, discovers desktop entries,
filters an installed-app catalogue, executes harmless fixture launchers and
captures light/dark output. The RC3-named retained probe verifies MPRIS media
commands as well. Greeter test mode does not authenticate to the host. The
native KSVG test checks stretched surfaces at multiple fractional scale factors;
its rendered pixels, not XML structure alone, detect transparent edge seams.
Full-image OTA/Wayland/recovery results and limits are documented separately in
the release QA report. Local host probes are not physical battery benchmarks.
