# Aether Power and maintenance

Native Linux power integration for Aether OS `1.0.0-rc.1`, targeting Debian 13
with TLP 1.8. The implementation uses standard-library Python for short-lived
control operations and telemetry. It does not run a resident Python service.
The desktop itself is Qt/Plasma; these utilities are a command backend.

## Implemented

- Four source-aware power profiles with administrator authentication.
- Real battery percentage, current/full/design capacity, health, measured
  discharge, charging power, dual-battery aggregation and runtime estimates.
- CPU driver/EPP/platform capabilities, memory use, GPU runtime state and
  on-demand RAPL package-energy sampling where permitted.
- One-shot boot reconciliation; TLP owns kernel tunables and handles hardware
  events. A separate desktop path watcher adapts visual effects without polling.
- Signed-repository APT update checks, manual upgrades and honest capability
  reporting. No unsigned Aether release repository or OTA server is invented.
- Read-only Btrfs snapshots on installed Btrfs systems, including verification
  of the resulting read-only property. Live and ext4 are explicitly unsupported
  for this snapshot operation. No automatic bootable rollback is claimed.
- Privacy-conscious local diagnostics and on-demand power benchmark reports.
- AC-only index maintenance/trim/indexer service overrides. Automatic package
  installation is disabled; the user initiates upgrades.

## Profiles

Values are selected from features the kernel actually advertises. Missing EPP
or platform features are omitted, and the OS continues to operate normally.
Local administrator settings in `/etc/tlp.conf` retain TLP's normal precedence.

| Profile | CPU preference on AC / battery | Turbo | Platform preference |
| --- | --- | --- | --- |
| Ultra | `power` / `power` with supported fallbacks | Off | Low-power, quiet or balanced |
| Efficiency (default) | `balance_power` / `balance_power` | Available | Balanced |
| Balanced | `balance_performance` / `balance_power` | Available | Balanced |
| Performance | `balance_performance` / `balance_performance` | Available | Performance if supported |

Efficiency keeps work responsive and lets hardware return to idle. Ultra is an
explicit tradeoff: disabling boost may reduce instantaneous draw but can extend
a task, so it is not guaranteed to use fewer watt-hours for every workload.

PCIe ASPM stays on the kernel default. There is no forced GPU clock, universal
undervolt, custom fan curve, CPU frequency floor or forced suspend mode.
Driver-managed GPU sleep is preserved. Audio, Bluetooth and input-device
autosuspend exclusions protect daily usability; Wi-Fi power saving is used only
in Ultra. During Live USB sessions, USB autosuspend is disabled to keep the
running system's backing medium available. Test an installed system before
comparing final endurance with another OS.

The profile writer refuses to act while a competing power manager is active.
The image masks `power-profiles-daemon.service`; KDE PowerDevil still owns
brightness, screen blanking, user idle and lid interactions. TLP handles CPU
and device tunables. `aether-power.service` is `Type=oneshot`, then exits.
It explicitly starts after both `multi-user.target` and `tlp.service`: Debian's
TLP unit itself starts after that target. The explicit target order prevents
systemd's implicit target ordering from creating a cycle and dropping the
Aether startup job. The regression test exercises systemd's actual transaction
checker with the official TLP unit; no services are executed by that test.

## External monitor brightness

The image starts Plasma PowerDevil with `POWERDEVIL_NO_DDCUTIL=1`. This skips
libddcutil initialization and its display-watch threads. Debian's libddcutil
2.2 uses periodic waits even when no usable external monitor is attached.
Avoiding those wakeups is an implementation choice, not a measured watt or
battery-life saving. PowerDevil remains running: its laptop backlight,
keyboard brightness, lid handling and suspend paths remain available when
the hardware supports them.

The tradeoff is that Plasma does **not** control external monitors' hardware
brightness through DDC/CI by default. Use the monitor's own controls, or opt in
to DDC/CI for your user account:

```sh
systemctl --user edit plasma-powerdevil.service
```

Add the following to the editable override section, save, then **log out and
log back in**:

```ini
[Service]
Environment=POWERDEVIL_NO_DDCUTIL=0
```

To return to the image default, remove that environment override and log in
again. This setting does not remove packages or disable PowerDevil. If external
monitor brightness automation matters, enabling it can be preferable despite
the extra wakeups; total monitor energy depends on its brightness and hardware.

## What measurements mean

Battery watts describe discharge from the battery. On an AC-powered desktop
without battery telemetry, total system watts are unavailable and displayed as
unknown. RAPL covers CPU packages and cannot be substituted for whole-system
consumption. Charging watts are shown separately. RAM usage is `MemTotal` minus
`MemAvailable`, not an arbitrary subtraction of caches. Reports never substitute
a benchmark target for a measurement.

For a comparison, use the same physical PC, brightness, refresh rate, radios,
peripherals, battery condition, browser/video workload and ambient conditions.
Let background setup complete, unplug AC, then measure for several minutes.
A short idle reading cannot prove all-day autonomy or suspend drain.

```sh
aether-power status --json
aether-power benchmark --duration 300 --output power-efficiency.json
aether-diagnostics --output hardware-report.json
```

Each output file must be new. No admin access is needed for battery reports.
RAPL counters may be unreadable without root; the tool reports that limitation
instead of changing kernel permissions.

## Suspend and hibernation

The kernel's selected suspend mode is kept. Closing an undocked laptop requests
suspend through the normal logind/desktop mechanism. Hibernation is reported
available only when logind says it is available, not merely when `/sys/power/state`
contains `disk`. Resume reliability still requires a real hardware test.

No sleep-to-hibernate policy is enabled until suitable swap/resume configuration
and the target machine's resume behavior are verified. This is especially
important on encrypted systems and Live USB. No consumption or endurance target
is presented as achieved by this code alone.

## Maintenance and recovery

APT uses existing Debian repositories with authentication checks enabled. The
upgrader refreshes indexes, optionally snapshots a supported Btrfs root, and
uses `upgrade --with-new-pkgs --no-remove`. It preserves modified configuration
files and does not automatically reboot. APT errors are surfaced to the GUI;
logs are stored root-only in `/var/log/aether/maintenance.log`.

Snapshotted root data is not a full machine backup. Separate `/home`, `/boot`
and EFI partitions are not included. Recoverability requires matching kernel,
initramfs and boot configuration. Read [RECOVERY.md](RECOVERY.md) for what this
build actually supports. Automatic atomic OS release rollback is not implemented.

## Install into an image

Required packages: `python3`, `tlp`, `polkitd`, `pkexec`, `util-linux` and the
standard Debian APT stack. Add `btrfs-progs` for Btrfs snapshots. `powertop` is
useful for optional manual investigation but is never run with blanket autotune.
The installer is for a prepared image tree and refuses `/` as the build target.

```sh
sh system/install-system.sh /absolute/path/to/rootfs
python3 -m unittest discover -s system/tests -v
```

Tests cover sensor conversion, multiple batteries, absence/error cases,
privilege boundaries, TLP failure rollback, signed APT options, snapshot guards,
counter calculations, Polkit scope and the TLP/systemd boot ordering. They do not prove physical battery or
resume behavior. [API.md](API.md) defines the UI integration contract.

## Primary implementation references

- [TLP processor settings, including the 1.8 parameter names](https://linrunner.de/tlp/settings/processor.html)
- [TLP source switching and profile behavior](https://linrunner.de/tlp/faq/operation.html)
- [TLP PCIe runtime power management and driver exclusions](https://linrunner.de/tlp/settings/runtimepm.html)
- [TLP USB exclusions](https://linrunner.de/tlp/settings/usb.html)
- [TLP suspend-mode compatibility guidance](https://linrunner.de/tlp/settings/platform.html)
- [Linux power supply class](https://docs.kernel.org/power/power_supply_class.html)
- [Btrfs subvolume documentation](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html)
- [Polkit pkexec manual](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html)
- [KDE PowerDevil DDC/CI documentation](https://github.com/KDE/powerdevil#troubleshooting-ddcci-monitor-brightness-controls)
- [libddcutil 2.2 display-watch behavior](https://www.ddcutil.com/c_api_220/)

License: GPL-3.0-or-later for the new Aether code. TLP, Linux, Debian and other
upstream packages retain their own licenses and attribution.
