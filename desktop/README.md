# Aether desktop

Version **1.0.0-rc.1**. This directory is a native Plasma 6.3 desktop layer, not a
standalone replacement for Plasma or KWin. It contains original Aether artwork,
configuration, a media widget and an unprivileged appearance controller.

## Install into an image

```sh
python3 desktop/generate-assets.py
sh desktop/install-desktop.sh /absolute/path/to/new-rootfs
python3 desktop/tests/test_desktop.py
```

The installer deliberately refuses `/`. It installs only under the supplied
image root, seeds new user preferences and leaves existing personal accounts
outside that image untouched. The initial panel script runs for new Plasma
sessions; it is not re-run at every login.

The native Control application is a separate component. Its desktop file is
`org.aetheros.Control.desktop`, and it starts `/usr/bin/aether-control`.

## Implemented components

| Component | Implementation |
|---|---|
| Top menu bar and floating centered dock | Aether layout, upstream Plasma panels, icon task manager, global menu and system tray |
| Glass | Original SVG surfaces and masks, KWin blur; static highlights; opaque fallback |
| Appearance | AetherDark, AetherLight and AetherOLED palettes; wallpaper accent extraction through Plasma |
| Desktop wallpaper | Original 4K SVG “Stillwater”; no animation, videos, web content or background network access |
| Window controls | Native compiled Breeze with controls on the left; optional original Aether Aurorae themes are installed for later graphical qualification |
| Spotlight | KRunner on Meta+Space and Alt+Space, local application/calculator/file search |
| File indexing | Baloo basic filename indexing only; expensive content extraction disabled |
| Mission Control and desktops | KWin Overview, four virtual desktops, native touchpad gestures on Wayland when supported |
| Lock screen | KDE Breeze's upstream authentication and lock security, Aether wallpaper |
| Notifications | Native Plasma notification service and privacy-conscious presentation defaults |
| Boot surface | Optional static Aether Plymouth theme, including password/question prompts; no animation loop |
| Aether Island | Original QML media widget using Plasma's MPRIS model; artwork and previous/play/pause/next/open-player controls |
| File, terminal, gallery, store and full process monitor | Dolphin, Konsole, Gwenview, Discover and KDE System Monitor; the original application ownership is retained |

These are real native components. The project does **not** describe Dolphin,
KWin, Discover or KDE System Monitor as applications newly written by Aether.
The glass treatment is translucent surface design with native blur. It is not
Apple's proprietary Liquid Glass renderer or a full-screen refractive shader.

## Power-aware effects without a resident helper

`aether-appearance` is a short-lived Python CLI. It calls `kwriteconfig6`,
`plasma-apply-colorscheme` and KWin's D-Bus reload. The systemd user `.path` unit
uses inotify to start it when `/run/aether-power/profile` changes. A one-shot
autostart initializes the first session; there is no timer, busy loop or second
power-management daemon.

```sh
aether-appearance dark
aether-appearance light
aether-appearance oled
aether-appearance effects-auto
aether-appearance effects-full
aether-appearance effects-reduced
aether-appearance effects-off
aether-appearance --wallpaper /absolute/path/to/local-wallpaper.jpg
aether-appearance accent-wallpaper
aether-appearance accent-scheme
aether-appearance --status
```

Preferences are saved atomically to
`$XDG_CONFIG_HOME/aether/appearance.json`, normally
`~/.config/aether/appearance.json`, as
`{"scheme":"dark","effects":"auto","accent":"wallpaper","wallpaper":""}`.
The status command returns these preferences plus the effective profile,
blur state/strength and animation factor. Wallpaper selection accepts a local
PNG, JPEG, WebP, BMP or SVG and uses Plasma's own wallpaper utility; extracted
accent colour is published by Plasma to `kdeglobals` after the image is loaded.
The OLED scheme is black in
application surfaces; it does not automatically replace a user's wallpaper.

| Power tier | Glass and animation policy |
|---|---|
| Ultra | Blur and contrast off; animation duration zero even when “full” was requested |
| Efficiency | Light blur, no contrast pass, animation duration zero |
| Balanced / Performance | Moderate blur, no contrast pass, animation duration zero |
| User chose reduced effects | Lighter blur, animation duration zero; Ultra still disables blur |
| User chose effects off | Stays off in every power tier |

This RC sets the **global KDE `AnimationDurationFactor` to zero** in the initial
configuration and every appearance policy. A UEFI installation test encountered
a KWin crash in Breeze 6.3.5's animated shadow drawing. Breeze reads this global
factor for its shadow animation; this is not a decoration-only setting. The
mitigation preserves all blur strengths, transparency and palettes. The
configuration regression passes. The final candidate identified in the
distribution QA report completed a fresh offline UEFI installation, booted
from its installed disk without the ISO, and rendered the desktop and Control.

The Island has **no timer**. Track updates arrive from MPRIS D-Bus notifications.
It renders only the current artwork and text and is hidden when no player has
active or paused media. It does not show a fake audio waveform or poll track
position merely to animate a progress bar.

The clock has seconds disabled. There are no live wallpapers, constant resource
widgets or animated launch/splash sequences. Hardware watts, GPU clocks and
refresh-rate support are not guessed by the desktop layer. RAM and battery
figures must be measured on the resulting booted system.

KDE Connect's user autostart is disabled and its tray widget is omitted from the
initial layout. Users can still start KDE Connect from Applications and enable
its background service or widget when device integration is useful. Plasma can
still activate the service while it creates the initial tray; this was observed
on the first VM login, so these settings do not guarantee its process is absent.

## Packages

Use the Debian 13 packages providing Plasma workspace/desktop, KWin Wayland,
Breeze, KDE GTK integration, `libqt6svg6`, Kirigami QML modules, the Plasma add-on
widgets and runners, Inter fonts, KConfig CLI tools and Qt 6 D-Bus CLI tools.
The built-in MPRIS QML module belongs to `plasma-workspace`. An X11 session may be
included as a compatibility fallback, with fewer native gesture capabilities.

## Validation boundaries

The eleven tests cover appearance clamping and command safety, atomic preference
storage, metadata/installation references, SVG masks and the complete staging
installer. A separate targeted regression verifies that the RC animation
mitigation is present in both initial configurations and all 16 combinations of
power tier and effects preference, while preserving the previous blur policy.
It passed; this configuration check does not prove that the runtime crash is
resolved. A nested Plasma 6.3 session loaded the theme, created both configured
panels, displayed the wallpaper and successfully changed palettes and effects.
The host's Unix-socket restrictions prevent KIO/audio/system-service operation
and proper nested compositor validation, so that session is not an ISO boot test.

The actual UEFI ISO later reached a complete Wayland desktop in QEMU: Stillwater,
the top panel with clock and the centered dock with all six launchers rendered.
The first black and incomplete frames preceded completion of the initial load
under TCG CPU emulation and Mesa llvmpipe. They are not a physical performance
measurement. See `VALIDATION.it.md` for the precise scope and evidence.

The final candidate also passed all 38 installer jobs and booted its installed
Btrfs root without Live media. The Wayland desktop and Aether Control rendered
with the global animation factor at zero and Efficiency blur enabled.
A separate BIOS Live USB boot of that exact ISO also passed with a rendered
desktop and active system/desktop services, using 2 virtual CPUs and 3072 MiB
assigned under TCG. BIOS installation was not tested; assigned memory is not
a certified minimum requirement.
A separate S3/deep cycle in the QEMU guest resumed the kernel and services,
but its display remained inactive/black with virtio_gpu page-flip timeouts,
even after the screen locker reported inactive. That graphical resume test
failed; the overall suspend/resume result is partial. This does not establish
the behavior of physical GPUs or laptop sleep power.

A visible seam in the dock was reproduced with the real KSvg renderer and fixed
by keeping SVG border artwork inside each slice's exact bounds. The optional
`tests/frame-render.cpp` test passed 192 frame combinations over four scale
factors; the original artwork fails this regression check. Build that test with
Qt 6 and KF6Svg development packages using `cmake -S desktop/tests -B build/frame`
and `cmake --build build/frame`, then pass the SVG paths to `frame-render` with
`QT_QPA_PLATFORM=offscreen` for a headless check.

The actual Island QML passed a separate live MPRIS D-Bus fixture test:
metadata/artwork rendered and the exact Pause → Play → Next → Previous → Raise
sequence reached the player. The test injects callbacks only into a temporary
copy of the widget. No simulated data or test instrumentation is installed.

Screen locking, CPU/GPU usage on hardware, touchpad gestures, multi-monitor
behavior and suspend/resume require separate qualification. The visual test
does not establish the stability or battery life of the complete distribution.

## Primary references used

- [Plasma style structure and fallback](https://develop.kde.org/docs/plasma/theme/theme-details/)
- [Plasma frame SVG contract](https://develop.kde.org/docs/plasma/theme/background-svg/)
- [Plasma 6 theme changes](https://develop.kde.org/docs/plasma/theme/theme-porting-to-plasma6/)
- [Plasma scripting API](https://develop.kde.org/docs/plasma/scripting/api/)
- [Aurorae SVG decorations](https://develop.kde.org/docs/plasma/aurorae/)
- [Upstream Plasma 6.3 MPRIS widget API usage](https://github.com/KDE/plasma-workspace/blob/Plasma/6.3/applets/mediacontroller/package/contents/ui/main.qml)
- [Breeze 6.3.5 decoration and shadow animation configuration](https://github.com/KDE/breeze/blob/v6.3.5/kdecoration/breezedecoration.cpp)

All Aether artwork and new code in this directory are GPL-3.0-or-later. The
upstream packages retain their own licenses. Reference downloads are development
notes and must not be included in the ISO or source release archive.
