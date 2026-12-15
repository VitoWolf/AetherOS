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
  "version": "1.0.0-rc.3",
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
    "conflicts": [],
    "conflict_check_available": null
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

RC3 additionally returns `thermal` and `pressure`. `thermal` contains
`available`, nullable `cpu_max_c`, and `sensors:[{id,label,celsius,source}]`.
Only passive CPU/ACPI sensor classes are read; disk and discrete-GPU temperature
devices are excluded. It provides no fan-control or throttling guarantee.
`pressure` contains `available`, `source`, and `cpu`, `memory`, `io`, each with
nullable `some`/`full` objects. A populated object has `avg10_percent`,
`avg60_percent`, `avg300_percent`, `total_us` from the kernel's PSI counters.
These are workload-stall measurements, not RAM-use percentages or health scores.
Each battery also includes nullable `cycle_count` and
`charge_thresholds:{start_percent,end_percent,reported,writable_via_aether:false}`.
Thresholds are reported only; this release does not change charge thresholds.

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
CPU means are weighted by the actual measured interval, including a shorter
final interval; `cpu_measurement_seconds` reports coverage. Samples add nullable
CPU temperature and 10-second CPU/memory PSI observations. RAPL readings already
obtained for a sample are reused without a second sensor read.

## Maintenance

`/usr/bin/aether-system status --json` returns:

| Object | Fields |
| --- | --- |
| `storage` | `root_filesystem`, `root_source`, `root_subvolume`, `is_live`, `total_gib`, `available_gib`, `used_gib` |
| `snapshots` | `supported`, `reason`, `count`, `items`, `rollback_available:false`, `recovery_method` |
| `updates` | `backend:"apt"`, `available`, `upgrade_allowed`, `last_refresh_utc`, `authentication_checks_disabled:false`, `aether_release_repository`, `repository`, `scope` |
| `security` | `secure_boot` (boolean or null), `kernel_lockdown` (text or null) |
| `release` | `os:{name,id,version_id}`, `manifest:{version,name,base,channel}`, `components:[{name,version,status}]`, `running_kernel` |
| `restart` | `level`, `required`, `recommended`, `reasons`, `packages`, `running_kernel`, `automatic_restart:false`, `certainty` |
| `preflight` | `allowed`, `blockers`, `warnings`, `available_gib`, `battery:{present,percent,power_source}`, `minimum_battery_percent:30`, `package_database_checked` |
| `history` | `count`, latest eight `items`, `limit:8`, `retention:40`, `source` |

The top level also includes `schema_version` and `version`.

| Command | Privilege | Effect |
| --- | --- | --- |
| `status --json` | User | Read combined capabilities |
| `storage --json` | User | Read root volume usage and filesystem |
| `snapshots --json` | User | List known snapshots; no automatic recovery claim |
| `check-updates --json` | User | APT simulation using existing indexes; no downloads |
| `preflight --json` | User | Check installed-session, available space, battery and `dpkg --audit` |
| `history --json` | User | Read up to 40 recent Aether maintenance transactions |
| `recovery-plan ID --json` | User | Validate the selected manifest and show manual recovery scope |
| `refresh` | `pkexec` | Refresh APT indexes with repository authentication checks enabled |
| `upgrade` | `pkexec` | Refresh indexes, create Btrfs snapshot when supported, upgrade without package removals |
| `snapshot` | `pkexec` | Create and verify a read-only Btrfs root snapshot |
| `clean-cache` | `pkexec` | Run fixed `apt-get clean`, report measured archive bytes removed |
| `remove-snapshot ID` | `pkexec` | Remove only a validated, manifest-owned, read-only Aether subvolume |

Checking updates returns `{ok,count,packages:[{name,installed,candidate,
download_bytes}],source,refreshed:false,message,restart,download_bytes,
download_size_kind,download_required_bytes,download_size_note}`. Sizes come
from exact candidate versions in local APT package metadata. A missing or
ambiguous size is `null`. `download_size_kind` is `archive-size-before-cache`:
cached archives can reduce network traffic, so `download_required_bytes` remains
null. The GUI must label this as package/archive size, not guaranteed remaining
network transfer. Refresh indexes before treating cached availability as current.

Mutations return `ok`, `operation`, `transaction_id`, `message` and their
operation-specific data. Upgrade also returns `snapshot` (or null), `upgraded`,
`restart`, `preflight`, `reboot_required` and `reboot_recommended`. It refreshes
authenticated indexes, checks package state, holds a logind sleep/shutdown
inhibitor on a running systemd system, snapshots supported Btrfs roots, upgrades
without removals, and verifies every planned candidate against installed dpkg
versions. A zero APT exit with incorrect or unconfigured versions is failure.
APT itself still enforces its package database locks and disk-space requirements.

`restart.level` is `none`, `app`, `session`, `reboot` or `unknown`. A real
`/run/reboot-required` marker sets `required:true`. Otherwise `required` is
`null`, never a certification that no restart is needed. Known Aether upgrades
since this boot determine recommendations: application changes suggest reopening
apps, desktop/graphics changes suggest a new session, and kernel, firmware,
drivers or core runtime changes suggest rebooting. An unfinished operation adds
an uncertainty reason. `certainty` is `system-marker` or
`known-Aether-transactions-only`; changes made by other package managers are not
inferred from absence of a marker. A session recommendation is retained until
the next boot; no claim is made to track every application's lifetime. The
maintenance helper never restarts the computer automatically.
When no verified Aether upgrade transaction exists for this boot, `level` is
`unknown` and `required` stays `null` unless the concrete system marker exists.
In particular, the first local RC1/RC2 bundle installation does not invent an
Aether transaction history. Its installer verifies component versions and gives
explicit manual restart guidance; the next Update Center read remains honest
about the missing transaction history.

History items contain `id`, `operation`, `status`, `started_at_utc`,
`finished_at_utc`, `aether_version`, `boot_id`, `phase`, `package_count`,
`packages`, `snapshot_id`. Upgrade records add `packages_verified`,
`packages_truncated`, `preflight`, `inhibitor`, and `restart`; failures add
`error` and may add `verification_failures`. A record's `status` is `running`,
`succeeded`, `failed` or `interrupted`. The next locked writer marks an abandoned
running record interrupted. History is atomically replaced under the shared
maintenance lock, capped at 40 records and 2 MiB. Displayed package lists are
capped at 200; counts and restart classification use the full transaction.
An Aether transaction history is not a complete audit of unrelated package tools.

`release.manifest` prefers `/usr/share/aether/release.json`; installed component
versions come from dpkg, not UI version labels. Repository status requires
consistent remote configuration, Deb822 source and key presence. It does not
replace APT's signature verification during actual index refresh.

### Progress stream

The final stdout is exactly one JSON value. During mutations, stderr can contain
newline-delimited events prefixed with `AETHER_PROGRESS `:

```json
{"schema_version":1,"type":"progress","phase":"install","percent":42.5,"source":"APT::Status-Fd","message":"Configuring curl","package":"curl"}
```

This example documents the shape; it is not a measured result. Numeric progress
comes only from APT `pmstatus`/`dlstatus` on a dedicated inherited descriptor.
Ordinary package output cannot impersonate progress. Percentages apply to the
current APT download/install phase. Preflight, refresh, check, snapshot, verify,
clean-cache and complete phases normally have `percent:null` and `type:"phase"`.
The frontend must not invent an overall completion percentage from elapsed time.
Detailed APT logs are root-only and bounded in `/var/log/aether/maintenance.log`.

Live upgrades are disabled because their overlay is temporary. Snapshot controls
must be disabled when `snapshots.supported` is false. A Btrfs snapshot excludes
other subvolumes and separate EFI/boot partitions. A full-filesystem rollback
is not exposed; the separately scoped Aether package recovery is described below.

## Diagnostics export

`aether-diagnostics --output hardware.json` combines read-only power/system
status and non-identifying hardware model information. An optional
`--benchmark 60` adds a measured interval. New files only, normal user only.
The report's physical-test fields remain `not_run`; users can attach their
separate test results without representing fixtures or VM checks as real tests.
Repository URLs, boot IDs and maintenance error/output details are omitted from
exported history. The local GUI can still inspect the maintenance outcomes.

GUI polling should be active only while a relevant window is visible. The
utilities have no persistent background loop.

## RC4 optional automation and package recovery

The `aether-system status` response adds `automation` and `recovery`. The same
read-only automation object is returned by `aether-system automation --json`.

| Field | Values / meaning |
| --- | --- |
| `mode` | `off`, `check`, `download`, `install`; default `off` |
| `enabled`, `available`, `reason` | Stored opt-in and installed-system/repository capability |
| `scope` | `aether-components`; Debian/kernel maintenance remains explicit |
| `automatic_restart` | Always `false` |
| `conditions` | `ac_only:true`, `unmetered_only:true`, `idle_minutes:15` |
| `last_run` | `status`, `reason`, UTC timestamp, installed/candidate versions when checked |
| `recovery.state` | `none`, `prepared`, `installing`, `succeeded`, `restoring`, `restored`, `failed`, `unavailable` |
| `recovery.available` | Explicit rollback can be attempted; archives are reverified on action |
| `recovery.automatic_available` | A pending transaction has the required retained package set |
| `recovery.from_version`, `to_version` | Exact Debian package versions for the retained transaction |
| `recovery.full_system_rollback` | Always `false`; this is Aether package recovery |

New administrator actions use fixed executable/argument-one Polkit rules:

| Command | Behavior |
| --- | --- |
| `set-automation MODE` | Save an allowed mode and enable/disable its systemd timer; restore prior preference on timer failure |
| `upgrade-aether` | Check the pinned signed release, retain old/new packages, simulate an exact six-component update, install and verify |
| `rollback-aether` | Restore the previous retained six-package set after explicit user confirmation |
| `automation-run` | Internal root timer action; no separate GUI Polkit annotation |

Progress uses the existing `AETHER_PROGRESS` stderr protocol, including the
`recovery` phase. Public status does not contain signing keys, passphrases or
full APT output. The root-owned recovery receipt is readable by the normal
user so native UI does not need elevation to display it. Root-owned archives
are public package payloads; the detailed recovery log is mode0600.

`aether-power hardware --json` is an additional read-only, on-demand command.
It returns `vendor`, `model`, `virtualization`, relevant PCI `devices`
(`category`, `vendor_id`, `device_id`, `driver`, `driver_bound`,
`runtime_status`, `runtime_policy`), `checks`, CPU idle driver/governor,
`driver_binding_verified` and `physical_compatibility_verified:false`.
No device serials, MAC addresses, SSIDs, GPU temperature or disk probes are
performed. `aether-power doctor` includes this hardware object.

## RC5 personal access and account password

`pkexec /usr/bin/aether-system access --json` is read-only and returns the
invoking account's settings without an authentication prompt in an active
local session. Its dedicated `org.aetheros.system.access-status` action grants
only this fixed read: the caller cannot select a different UID or path.
Elevation is needed to verify the matching rule inside Debian's private
`root:polkitd 0750` rules directory; the directory's permissions stay unchanged.
`available` requires a local active administrator session. The query does not
authorize any mutation; those keep their own polkit actions and caller checks.

| Field | Meaning |
| --- | --- |
| `ok` | Successful query |
| `mode`, `personal` | `standard` / `personal`, and effective persistent opt-in |
| `uid`, `user` | Exact initiating personal account |
| `available` | Administrator in an active local user session |
| `scope` | Italian list of the classes of operations covered |
| `password_state` | `set`, `unset`, `locked`, `unknown`; no password hash returned |
| `passwordless_local` | Actual presence of this account's SDDM/KDE passwordless exception |
| `access_repair_required` | Stored preference and actual local authentication need reconciliation; read `message` |
| `autologin` | Effective SDDM autologin configuration for the current account |
| `message` | Human-readable Italian explanation |

`pkexec /usr/bin/aether-system set-access personal|standard` changes only that
account. An active local administrator authenticates the initial opt-in.
Personal mode uses literal action IDs and checks the name, UID, `sudo`
membership, local seat and active session for every grant. It never grants
generic `org.freedesktop.policykit.exec`. Existing installations remain
Standard until the user chooses Personal. Revoking Personal requires an
account password to be set first, preventing lockout of passwordless accounts.

`pkexec /usr/bin/aether-system set-password` takes one JSON object with the
single field `password` on **stdin**, closed at the end of the input. The GUI
must never place it in arguments, environment variables, telemetry or output.
Input is bounded to 4096 characters and accepts passwords from 4 to 128
characters without control characters. The helper uses YESCRYPT and suppresses
the password utility's output. Only the caller's account can be changed.

Setters return the same access object with a completion `message` on success
(exit 0), or `{ "ok": false, "error": "Italian explanation" }` (exit 1).
Pkexec cancellation/denial may terminate before the helper (exit 126/127).
After setting a password, the per-user SDDM/KDE passwordless exceptions are
removed. Personal authorization and autologin remain the user's existing
choices. No periodic service or polling loop is introduced.

The helper prepares and removes the account's PAM exceptions before changing
the credential, restoring the original files if preparation fails. After a
timeout or failed password utility, a usable password is never paired with a
restored no-password bypass. A failed final state save is reported explicitly;
read-only status checks actual local exceptions and a retry is supported. KDE
may supply its PAM configuration under `/usr/lib/pam.d`; only a generated
`/etc/pam.d` override is changed. Removing an unchanged override returns control
to the current vendor file, while unrelated administrator edits are retained.
