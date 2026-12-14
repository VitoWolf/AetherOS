# Aether system API — schema 1

All commands emit UTF-8 JSON. An error returns exit code 1 and
`{"ok": false, "error": "human-readable reason"}`. Invalid CLI syntax returns 2.
Read-only status commands do not require root. Missing hardware measurements are
`null`, not zero. GUI clients must preserve that distinction.

## Power

`/usr/bin/aether-power status --json` returns:

```json
{
  "schema_version": 1,
  "version": "1.0.0-rc.1",
  "timestamp_utc": "ISO-8601 timestamp",
  "profile": "efficiency",
  "power_source": "unknown",
  "battery": {
    "present": false,
    "count": 0,
    "percent": null,
    "health_percent": null,
    "energy_now_wh": null,
    "energy_full_wh": null,
    "energy_full_design_wh": null,
    "power_w": null,
    "charge_power_w": null,
    "estimated_hours": null,
    "status": "Unavailable"
  },
  "batteries": [],
  "memory": {
    "total_mib": null,
    "available_mib": null,
    "used_mib": null,
    "swap_total_mib": 0,
    "swap_used_mib": 0
  },
  "cpu": {
    "driver": null,
    "governor": null,
    "epp": null,
    "policies": [],
    "platform_profile": null,
    "platform_profiles": [],
    "package_power_w": null
  },
  "sleep": {
    "suspend_modes": [],
    "current_mode": null,
    "kernel_states": [],
    "hibernate_available": false,
    "hibernate_reason": "Not verified with logind"
  },
  "graphics": [],
  "rapl_domains": [],
  "backend": {
    "name": "tlp",
    "available": false,
    "version": null,
    "conflicts": []
  },
  "capabilities": {
    "epp": false,
    "platform_profile": false,
    "rapl": false,
    "rapl_present": false,
    "hibernate": false
  }
}
```

The example shows absence, not representative performance values. The actual
command reads `/sys` and `/proc` and includes populated data when available.

`power_source` is `ac`, `battery` or `unknown`. A battery may discharge while
connected to AC, so battery discharge alone does not imply total AC draw.
`power_w` is the summed battery discharge reported by the hardware. Charging
uses the separate `charge_power_w`; it is not shown as computer consumption.
Runtime estimates are calculated only while discharging off AC. They are
instantaneous estimates, not measured endurance. `batteries` contains the same
per-pack measurements and a `telemetry_basis` field. Peripheral batteries are
excluded. RAPL reports package energy counters; package watts require two
samples, so status does not invent an instantaneous CPU power value.

Apply through Polkit with fixed arguments, never a shell:

```text
pkexec /usr/bin/aether-power apply ultra
pkexec /usr/bin/aether-power apply efficiency
pkexec /usr/bin/aether-power apply balanced
pkexec /usr/bin/aether-power apply performance
```

Success returns `ok`, `profile`, `backend`, `power_source`, `local_overrides` and
`message`. Selection is stored in `/var/lib/aether-power/profile`; the effective
tier is mirrored to `/run/aether-power/profile`, mode 0644. The desktop watches
that file with a user path unit. TLP handles AC/battery and resume events using
the selected profile's AC/BAT parameter pairs.

`aether-power doctor --json` returns `{schema_version,version,checks,status}`.
An unavailable battery on a desktop is a capability limit, not a failing OS.
The `hardware-validation` check is deliberately false until physical validation
has been performed separately; software tests do not alter it.

`aether-power benchmark --duration 60 --interval 5 --output report.json` measures
on demand and exits. Durations are 5–3600 seconds. Output files must be new,
are created mode 0600, and must be exported as a normal user. The report includes
interval samples, weighted mean battery watts, measured CPU utilization and
RAPL package watts when readable. No hostname, username, battery serial, IP/MAC
address or SSID is included. This command does not create a service or timer.

## Maintenance

`/usr/bin/aether-system status --json` returns:

| Object | Fields |
| --- | --- |
| `storage` | `root_filesystem`, `root_source`, `root_subvolume`, `is_live`, `total_gib`, `available_gib`, `used_gib` |
| `snapshots` | `supported`, `reason`, `count`, `items`, `rollback_available:false`, `recovery_method` |
| `updates` | `backend:"apt"`, `available`, `upgrade_allowed`, `last_refresh_utc`, `authentication_checks_disabled:false`, `aether_release_repository:false`, `scope` |
| `security` | `secure_boot` (boolean or null), `kernel_lockdown` (text or null) |

The top level also includes `schema_version` and `version`.

| Command | Privilege | Effect |
| --- | --- | --- |
| `status --json` | User | Read combined capabilities |
| `storage --json` | User | Read root volume usage and filesystem |
| `snapshots --json` | User | List known snapshots; no automatic recovery claim |
| `check-updates --json` | User | APT simulation using existing indexes; no downloads |
| `refresh` | `pkexec` | Refresh APT indexes with repository authentication checks enabled |
| `upgrade` | `pkexec` | Refresh indexes, create Btrfs snapshot when supported, upgrade without package removals |
| `snapshot` | `pkexec` | Create and verify a read-only Btrfs root snapshot |

Checking updates returns `{ok,count,packages:[{name,installed,candidate}],source,
refreshed:false,message}`. The GUI should offer index refresh before treating a
cached result as current. Mutations return `ok`, `operation`, `message` and their
operation-specific data. Upgrade returns `snapshot` (or null), `upgraded`,
`reboot_required` (true or null when no reliable marker exists) and
`reboot_recommended` for a changed kernel. Read the message even after success.

Live upgrades are disabled because their overlay is temporary. Snapshot controls
must be disabled when `snapshots.supported` is false. A Btrfs snapshot excludes
other subvolumes and separate EFI/boot partitions. No rollback operation is
exposed because an automatic bootable rollback has not been validated.

## Diagnostics export

`aether-diagnostics --output hardware.json` combines read-only power/system
status and non-identifying hardware model information. An optional
`--benchmark 60` adds a measured interval. New files only, normal user only.
The report's physical-test fields remain `not_run`; users can attach their
separate test results without representing fixtures or VM checks as real tests.

GUI polling should be active only while a relevant window is visible. The
utilities have no persistent background loop.
