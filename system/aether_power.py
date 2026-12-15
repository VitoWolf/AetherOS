#!/usr/bin/python3 -I
"""Aether power policy and on-demand telemetry. SPDX-License-Identifier: GPL-3.0-or-later.

No background polling. TLP owns kernel power tunables and handles hardware events.
Only apply/reconcile modify system state; all their values and paths are fixed.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any

VERSION = "1.0.0-rc.4+aurora.1"
PROFILES = ("ultra", "efficiency", "balanced", "performance")
DEFAULT_PROFILE = "efficiency"
SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"}


class PowerError(Exception):
    pass


def read_text(path: Path, default: str | None = None) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except (OSError, ValueError):
        return default


def number(path: Path) -> float | None:
    text = read_text(path)
    try:
        value = float(text) if text is not None else None
        return value if value is not None and math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def rounded(value: float | None, digits: int = 3) -> float | None:
    return round(value, digits) if value is not None and math.isfinite(value) else None


def run(argv: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              env=SAFE_ENV, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PowerError(f"Cannot execute {Path(argv[0]).name}: {exc}") from exc


def installed_command(*paths: str) -> str | None:
    return next((p for p in paths if os.path.isfile(p) and os.access(p, os.X_OK)), None)


def checked_directory(path: Path, owner: int = 0, create: bool = True) -> None:
    """Reject symlinked or untrusted parents before privileged file writes."""
    if not path.is_absolute():
        raise PowerError("An absolute system directory is required")
    current = Path("/")
    for component in path.parts[1:]:
        current /= component
        if not current.exists() and not current.is_symlink():
            if not create:
                raise PowerError(f"Missing directory: {current}")
            current.mkdir(mode=0o755)
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise PowerError(f"Unsafe directory: {current}")
        # /tmp may be sticky world-writable for tests, but no production path uses it.
        if info.st_uid != owner or info.st_mode & 0o022:
            raise PowerError(f"Directory must be owned by root and not writable by others: {current}")


def atomic_write(path: Path, data: str, mode: int = 0o644) -> None:
    checked_directory(path.parent)
    if path.is_symlink():
        raise PowerError(f"Refusing a symbolic link: {path}")
    descriptor, temporary = tempfile.mkstemp(prefix=".aether-", dir=path.parent)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)


def require_root() -> None:
    if os.geteuid() != 0:
        raise PowerError("Administrator authentication is required. Use pkexec aether-power apply PROFILE.")


class Telemetry:
    def __init__(self, sys_root: Path = Path("/sys"), proc_root: Path = Path("/proc"),
                 state_root: Path = Path("/var/lib/aether-power"),
                 runtime_root: Path = Path("/run/aether-power")) -> None:
        # Injectable paths exist for unit tests only; CLI exposes no path override.
        self.sys = sys_root
        self.proc = proc_root
        self.state = state_root
        self.runtime = runtime_root

    def profile(self) -> str:
        profile = read_text(self.runtime / "profile") or read_text(self.state / "profile")
        return profile if profile in PROFILES else DEFAULT_PROFILE

    def batteries(self) -> list[dict[str, Any]]:
        batteries: list[dict[str, Any]] = []
        for path in sorted((self.sys / "class/power_supply").glob("*")):
            if read_text(path / "type") != "Battery" or read_text(path / "scope") == "Device":
                continue
            if read_text(path / "present", "1") == "0":
                continue
            status = read_text(path / "status", "Unknown")
            voltage_now = number(path / "voltage_now")
            voltage_reference = number(path / "voltage_min_design") or voltage_now
            energy: dict[str, float | None] = {}
            for key in ("now", "full", "full_design"):
                raw = number(path / f"energy_{key}")
                if raw is not None and raw >= 0:
                    energy[key] = raw / 1_000_000
                else:
                    charge = number(path / f"charge_{key}")
                    energy[key] = (charge * voltage_reference / 1_000_000_000_000
                                   if charge is not None and charge >= 0 and
                                   voltage_reference is not None and voltage_reference > 0 else None)
            raw_power = number(path / "power_now")
            if raw_power is not None:
                raw_power = abs(raw_power) / 1_000_000
            else:
                current = number(path / "current_now")
                raw_power = (abs(current * voltage_now) / 1_000_000_000_000
                             if current is not None and voltage_now is not None and
                             voltage_now > 0 else None)
            percent = number(path / "capacity")
            if energy["now"] is not None and energy["full"] is not None and energy["full"] > 0:
                percent = 100 * energy["now"] / energy["full"]
            percent = max(0, min(100, percent)) if percent is not None else None
            health = (min(100, 100 * energy["full"] / energy["full_design"])
                      if energy["full"] is not None and energy["full_design"] is not None and
                      energy["full_design"] > 0 else None)
            cycles = number(path / "cycle_count")
            thresholds = {}
            for name in ("start", "end"):
                threshold = number(path / f"charge_control_{name}_threshold")
                thresholds[name + "_percent"] = int(threshold) if threshold is not None and threshold.is_integer() and 0 <= threshold <= 100 else None
            batteries.append({
                "id": path.name, "status": status, "percent": rounded(percent, 1),
                "energy_now_wh": rounded(energy["now"]),
                "energy_full_wh": rounded(energy["full"]),
                "energy_full_design_wh": rounded(energy["full_design"]),
                "health_percent": rounded(health, 1),
                "power_w": rounded(raw_power) if status == "Discharging" else None,
                "charge_power_w": rounded(raw_power) if status == "Charging" else None,
                "cycle_count": int(cycles) if cycles is not None and cycles.is_integer() and cycles >= 0 else None,
                "charge_thresholds": dict(thresholds, reported=any(v is not None for v in thresholds.values()),
                                          writable_via_aether=False),
                "telemetry_basis": "energy" if number(path / "energy_full") is not None else "charge_voltage",
            })
        return batteries

    def power_source(self, batteries: list[dict[str, Any]]) -> str:
        online: list[float] = []
        for path in (self.sys / "class/power_supply").glob("*"):
            if read_text(path / "type") != "Battery" and read_text(path / "scope") != "Device":
                value = number(path / "online")
                if value is not None:
                    online.append(value)
        if any(value > 0 for value in online):
            return "ac"
        if online and batteries:
            return "battery"
        if any(b["status"] == "Discharging" for b in batteries):
            return "battery"
        if any(b["status"] == "Charging" for b in batteries):
            return "ac"
        return "unknown"

    @staticmethod
    def aggregate(batteries: list[dict[str, Any]], source: str) -> dict[str, Any]:
        result: dict[str, Any] = {
            "present": bool(batteries), "count": len(batteries), "percent": None,
            "health_percent": None, "energy_now_wh": None, "energy_full_wh": None,
            "energy_full_design_wh": None, "power_w": None, "charge_power_w": None,
            "estimated_hours": None, "status": "Unavailable",
        }
        if not batteries:
            return result
        for key in ("energy_now_wh", "energy_full_wh", "energy_full_design_wh"):
            if all(b[key] is not None for b in batteries):
                result[key] = rounded(sum(b[key] for b in batteries))
        now, full, design = (result[k] for k in ("energy_now_wh", "energy_full_wh", "energy_full_design_wh"))
        if now is not None and full is not None and full > 0:
            result["percent"] = rounded(max(0, min(100, 100 * now / full)), 1)
        elif len(batteries) == 1:
            result["percent"] = batteries[0]["percent"]
        if full is not None and design is not None and design > 0:
            result["health_percent"] = rounded(max(0, min(100, 100 * full / design)), 1)
        statuses = {b["status"] for b in batteries}
        if "Charging" in statuses and "Discharging" in statuses:
            result["status"] = "Mixed"
        elif "Charging" in statuses:
            result["status"] = "Charging"
            charging = [b for b in batteries if b["status"] == "Charging"]
            if all(b["charge_power_w"] is not None for b in charging):
                result["charge_power_w"] = rounded(sum(b["charge_power_w"] for b in charging))
        elif "Discharging" in statuses:
            result["status"] = "Discharging"
            # Unknown or not-charging packs can still supply power: avoid an incomplete total.
            discharging = [b for b in batteries if b["status"] == "Discharging"]
            if statuses <= {"Discharging", "Full"} and all(b["power_w"] is not None for b in discharging):
                result["power_w"] = rounded(sum(b["power_w"] for b in discharging))
        elif statuses == {"Full"}:
            result["status"] = "Full"
        elif statuses == {"Not charging"}:
            result["status"] = "Not charging"
        else:
            result["status"] = "Unknown"
        if (source == "battery" and result["status"] == "Discharging" and
                now is not None and result["power_w"] is not None and result["power_w"] > 0.05):
            result["estimated_hours"] = rounded(now / result["power_w"], 2)
        return result

    def memory(self) -> dict[str, Any]:
        values: dict[str, int] = {}
        for line in (read_text(self.proc / "meminfo", "") or "").splitlines():
            parts = line.replace(":", "").split()
            if len(parts) >= 2 and parts[1].isdigit():
                values[parts[0]] = int(parts[1])
        total, available = values.get("MemTotal"), values.get("MemAvailable")
        return {
            "total_mib": rounded(total / 1024, 1) if total is not None else None,
            "available_mib": rounded(available / 1024, 1) if available is not None else None,
            "used_mib": rounded((total - available) / 1024, 1) if total is not None and available is not None else None,
            "swap_total_mib": rounded(values.get("SwapTotal", 0) / 1024, 1),
            "swap_used_mib": rounded((values.get("SwapTotal", 0) - values.get("SwapFree", 0)) / 1024, 1),
        }

    def pressure(self) -> dict[str, Any]:
        """Kernel PSI reports workload stalls, not an invented health percentage."""
        result: dict[str, Any] = {"available": False, "source": "Linux pressure stall information"}
        for resource in ("cpu", "memory", "io"):
            values = {"some": None, "full": None}
            for line in (read_text(self.proc / "pressure" / resource, "") or "").splitlines():
                parts = line.split()
                if not parts or parts[0] not in values:
                    continue
                fields = dict(part.split("=", 1) for part in parts[1:] if "=" in part)
                try:
                    averages = {key + "_percent": float(fields[key]) for key in ("avg10", "avg60", "avg300")}
                    total = int(fields["total"])
                    if total < 0 or any(not math.isfinite(value) or not 0 <= value <= 100 for value in averages.values()):
                        continue
                    values[parts[0]] = dict(averages, total_us=total)
                    result["available"] = True
                except (KeyError, ValueError):
                    pass
            result[resource] = values
        return result

    def thermal(self) -> dict[str, Any]:
        """Read passive CPU/ACPI sensors only; do not wake a discrete GPU or disk."""
        sensors = []
        accepted = {"x86_pkg_temp", "acpitz", "cpu-thermal", "cpu_thermal", "soc_thermal", "coretemp", "k10temp", "zenpower"}
        def append(path: Path, label: str, origin: str) -> None:
            raw = number(path)
            if raw is not None and -20_000 <= raw <= 150_000:
                sensors.append({"id": str(path.relative_to(self.sys)), "label": label[:80],
                                "celsius": rounded(raw / 1000, 1), "source": origin})
        for zone in sorted((self.sys / "class/thermal").glob("thermal_zone*")):
            kind = read_text(zone / "type", "") or ""
            if kind in accepted:
                append(zone / "temp", kind, "thermal")
        for device in sorted((self.sys / "class/hwmon").glob("hwmon*")):
            kind = read_text(device / "name", "") or ""
            if kind not in accepted:
                continue
            for path in sorted(device.glob("temp*_input")):
                if re.fullmatch(r"temp[0-9]+_input", path.name):
                    label = read_text(path.with_name(path.name.replace("_input", "_label")), kind) or kind
                    append(path, label, "hwmon")
        return {"available": bool(sensors), "cpu_max_c": max((item["celsius"] for item in sensors), default=None),
                "sensors": sensors, "source": "Passive kernel CPU/ACPI sensors", "fan_control": False}

    def cpu_ticks(self) -> tuple[int, int] | None:
        for line in (read_text(self.proc / "stat", "") or "").splitlines():
            if line.startswith("cpu "):
                try:
                    values = list(map(int, line.split()[1:9]))
                    return (sum(values), values[3] + (values[4] if len(values) > 4 else 0))
                except (ValueError, IndexError):
                    return None
        return None

    def cpu(self) -> dict[str, Any]:
        policies = []
        for path in sorted((self.sys / "devices/system/cpu/cpufreq").glob("policy*")):
            policies.append({
                "id": path.name, "driver": read_text(path / "scaling_driver"),
                "governor": read_text(path / "scaling_governor"),
                "epp": read_text(path / "energy_performance_preference"),
                "available_epp": (read_text(path / "energy_performance_available_preferences", "") or "").split(),
            })
        first = policies[0] if policies else {}
        return {
            "driver": first.get("driver"), "governor": first.get("governor"),
            "epp": first.get("epp"), "policies": policies,
            "platform_profile": read_text(self.sys / "firmware/acpi/platform_profile"),
            "platform_profiles": (read_text(self.sys / "firmware/acpi/platform_profile_choices", "") or "").split(),
            "package_power_w": None,
        }

    def rapl(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        base = self.sys / "class/powercap"
        for path in list(base.glob("*/energy_uj")) + list(base.glob("*/*/energy_uj")):
            resolved = str(path.resolve())
            if resolved in seen:
                continue
            seen.add(resolved)
            name = read_text(path.parent / "name", "") or ""
            # Sum package counters only, not overlapping cores/uncore/psys counters.
            if not name.startswith("package-"):
                continue
            energy = number(path)
            result.append({"id": path.parent.name, "name": name, "energy_uj": energy,
                           "max_energy_range_uj": number(path.parent / "max_energy_range_uj"),
                           "readable": energy is not None})
        return result

    def sleep(self) -> dict[str, Any]:
        text = read_text(self.sys / "power/mem_sleep", "") or ""
        current = re.search(r"\[([^]]+)\]", text)
        return {
            "suspend_modes": text.replace("[", "").replace("]", "").split(),
            "current_mode": current.group(1) if current else None,
            "kernel_states": (read_text(self.sys / "power/state", "") or "").split(),
            # The kernel exposing 'disk' does not prove that swap/resume is configured.
            "hibernate_available": False,
            "hibernate_reason": "Not verified with logind",
        }

    def graphics(self) -> list[dict[str, Any]]:
        result = []
        for path in sorted((self.sys / "class/drm").glob("card[0-9]*")):
            if not re.fullmatch(r"card\d+", path.name) or not (path / "device").exists():
                continue
            driver_path = path / "device/driver"
            result.append({"id": path.name,
                           "driver": driver_path.resolve().name if driver_path.is_symlink() else None,
                           "runtime_status": read_text(path / "device/power/runtime_status")})
        return result

    def hardware(self) -> dict[str, Any]:
        """On-demand compatibility evidence without waking disks or probing GPUs.

        PCI driver bindings and passive runtime-power attributes are observations,
        not a claim that suspend, video decoding or external displays were tested.
        No serial number, MAC address, SSID or device firmware dump is read.
        """
        categories = {0x02: "network", 0x03: "graphics", 0x04: "audio"}
        devices = []
        for path in sorted((self.sys / "bus/pci/devices").glob("*")):
            try:
                category = categories.get((int(read_text(path / "class", ""), 16) >> 16) & 0xFF)
            except (TypeError, ValueError):
                continue
            if not category:
                continue
            driver_path = path / "driver"
            driver = driver_path.resolve().name if driver_path.is_symlink() else None
            devices.append({"category": category, "vendor_id": read_text(path / "vendor"),
                            "device_id": read_text(path / "device"), "driver": driver,
                            "driver_bound": driver is not None,
                            "runtime_status": read_text(path / "power/runtime_status"),
                            "runtime_policy": read_text(path / "power/control")})
            if len(devices) >= 64:
                break
        vendor = read_text(self.sys / "class/dmi/id/sys_vendor")
        model = read_text(self.sys / "class/dmi/id/product_name")
        identity = ((vendor or "") + " " + (model or "")).lower()
        virtual = ("vmware" if "vmware" in identity else "virtualbox" if "virtualbox" in identity else
                   "kvm" if "kvm" in identity or "qemu" in identity else "hyper-v" if "virtual machine" in identity and "microsoft" in identity else
                   "unknown")
        unbound = [item for item in devices if not item["driver_bound"]]
        cpu = self.cpu()
        sleep = self.sleep()
        checks = [
            {"id": "pci-drivers", "state": "attention" if unbound else "observed" if devices else "unknown",
             "message": (str(len(unbound)) + " graphics/network/audio devices have no bound kernel driver" if unbound else
                         "Detected graphics, network and audio PCI devices have kernel drivers" if devices else
                         "No relevant PCI devices are exposed by this environment")},
            {"id": "cpu-policy", "state": "observed" if cpu["driver"] else "unknown",
             "message": "Kernel CPU power driver: " + cpu["driver"] if cpu["driver"] else
                        "CPU power policy is not exposed; common inside a virtual machine"},
            {"id": "sleep", "state": "requires-physical-test",
             "message": "Suspend mode " + str(sleep["current_mode"] or "unavailable") + "; successful wake-up must be tested on this computer"},
            {"id": "firmware", "state": "requires-physical-test",
             "message": "Debian firmware packages are supplied; a bound driver alone does not certify every device function"},
        ]
        if virtual == "vmware":
            checks.append({"id": "vmware-tools", "state": "recommended",
                           "message": "VMware integration is available from Gaming and compatibility; it does not measure physical battery life"})
        return {"schema_version": 1, "version": VERSION, "vendor": vendor, "model": model,
                "virtualization": virtual, "devices": devices, "checks": checks,
                "cpu_idle_driver": read_text(self.sys / "devices/system/cpu/cpuidle/current_driver"),
                "cpu_idle_governor": read_text(self.sys / "devices/system/cpu/cpuidle/current_governor_ro") or
                                     read_text(self.sys / "devices/system/cpu/cpuidle/current_governor"),
                "driver_binding_verified": bool(devices) and not unbound,
                "physical_compatibility_verified": False,
                "source": "Passive kernel sysfs attributes; no writes, driver installation or background scan"}

    def status(self, external: bool = True) -> dict[str, Any]:
        batteries = self.batteries()
        source = self.power_source(batteries)
        cpu = self.cpu()
        rapl = self.rapl()
        sleep = self.sleep()
        backend: dict[str, Any] = {"name": "tlp", "available": bool(installed_command("/usr/sbin/tlp", "/usr/bin/tlp")),
                                   "version": None, "conflicts": [], "conflict_check_available": None}
        if external:
            if Path("/usr/bin/dpkg-query").exists():
                try:
                    query = run(["/usr/bin/dpkg-query", "-W", "-f=${Version}", "tlp"], timeout=3)
                    backend["version"] = query.stdout.strip() if query.returncode == 0 else None
                except PowerError:
                    pass
            if Path("/run/systemd/system").exists():
                try:
                    services = ("power-profiles-daemon.service", "auto-cpufreq.service", "tuned.service")
                    response = run(["/usr/bin/systemctl", "show", "--no-pager", "--property=Id,ActiveState"] + list(services), timeout=3)
                    observed = set()
                    for block in response.stdout.strip().split("\n\n"):
                        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
                        if fields.get("Id") in services and fields.get("ActiveState") in ("active", "activating", "reloading", "inactive", "failed", "deactivating", "maintenance"):
                            observed.add(fields["Id"])
                        if fields.get("Id") in services and fields.get("ActiveState") in ("active", "activating", "reloading", "deactivating"):
                            backend["conflicts"].append(fields["Id"])
                    # Missing optional units can make systemctl return nonzero;
                    # complete per-unit states are the evidence that matters.
                    backend["conflict_check_available"] = observed == set(services)
                except PowerError:
                    backend["conflict_check_available"] = False
                try:
                    response = run(["/usr/bin/busctl", "--system", "call", "org.freedesktop.login1",
                                    "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "CanHibernate"], timeout=3)
                    sleep["hibernate_available"] = response.returncode == 0 and response.stdout.strip() in ('s "yes"', 's "challenge"')
                    sleep["hibernate_reason"] = ("logind reports available; actual resume still needs a hardware test"
                                                  if sleep["hibernate_available"] else "logind does not report usable hibernation")
                except PowerError:
                    pass
        return {
            "schema_version": 1, "version": VERSION,
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "profile": self.profile(), "power_source": source,
            "battery": self.aggregate(batteries, source), "batteries": batteries,
            "memory": self.memory(), "cpu": cpu, "sleep": sleep,
            "pressure": self.pressure(), "thermal": self.thermal(),
            "graphics": self.graphics(), "rapl_domains": rapl, "backend": backend,
            "capabilities": {"epp": any(p["available_epp"] for p in cpu["policies"]),
                             "platform_profile": bool(cpu["platform_profiles"]),
                             "rapl": any(p["readable"] for p in rapl),
                             "rapl_present": bool(rapl), "hibernate": sleep["hibernate_available"]},
        }


def choose(available: list[str], preferences: tuple[str, ...]) -> str | None:
    return next((p for p in preferences if p in available), None)


def render_profile(profile: str, cpu: dict[str, Any]) -> str:
    if profile not in PROFILES:
        raise PowerError("Unsupported power profile")
    lines = [
        "# Generated by Aether Power; put intentional local overrides in /etc/tlp.conf.",
        "# TLP 1.8: source-aware settings; no polling daemon and no forced ASPM.",
        f"# Aether profile: {profile}",
        "TLP_ENABLE=1", "TLP_DEFAULT_MODE=BAT", "TLP_PERSISTENT_DEFAULT=0",
        "PCIE_ASPM_ON_AC=default", "PCIE_ASPM_ON_BAT=default",
        # Do not let TLP override driver-specific GPU power-down defaults.
        'RUNTIME_PM_DRIVER_DENYLIST="amdgpu mei_me nouveau nvidia radeon xhci_hcd"',
        "USB_AUTOSUSPEND=1", "USB_EXCLUDE_AUDIO=1", "USB_EXCLUDE_BTUSB=1",
        "USB_EXCLUDE_PRINTER=1", "USB_EXCLUDE_WWAN=1",
        "SATA_LINKPWR_ON_AC=med_power_with_dipm", "SATA_LINKPWR_ON_BAT=med_power_with_dipm",
        "WIFI_PWR_ON_AC=off", "WIFI_PWR_ON_BAT=off",
        "WOL_DISABLE=Y",
    ]
    epp_preferences = {
        "ultra": {"AC": ("power", "balance_power", "default"), "BAT": ("power", "balance_power", "default")},
        "efficiency": {"AC": ("balance_power", "balance_performance", "default"), "BAT": ("balance_power", "power", "default")},
        "balanced": {"AC": ("balance_performance", "balance_power", "default"), "BAT": ("balance_power", "balance_performance", "default")},
        "performance": {"AC": ("balance_performance", "performance", "default"), "BAT": ("balance_performance", "performance", "default")},
    }
    platform_preferences = {
        "ultra": ("low-power", "quiet", "cool", "balanced"),
        "efficiency": ("balanced", "low-power", "quiet"),
        "balanced": ("balanced", "balanced-performance"),
        "performance": ("performance", "balanced-performance", "balanced"),
    }
    supported_lists = [set(p["available_epp"]) for p in cpu.get("policies", []) if p.get("available_epp")]
    epp_available = sorted(set.intersection(*supported_lists)) if supported_lists else []
    for source in ("AC", "BAT"):
        epp = choose(epp_available, epp_preferences[profile][source])
        if epp:
            lines.append(f"CPU_ENERGY_PERF_POLICY_ON_{source}={epp}")
        platform = choose(cpu.get("platform_profiles", []), platform_preferences[profile])
        if platform:
            lines.append(f"PLATFORM_PROFILE_ON_{source}={platform}")
        lines.extend([
            f"CPU_BOOST_ON_{source}={0 if profile == 'ultra' else 1}",
            f"RUNTIME_PM_ON_{source}={'auto' if source == 'BAT' or profile in ('ultra', 'efficiency') else 'on'}",
            f"AHCI_RUNTIME_PM_ON_{source}={'auto' if source == 'BAT' else 'on'}",
            f"SOUND_POWER_SAVE_ON_{source}={1 if profile == 'ultra' else 5}",
        ])
    if profile == "ultra":
        lines = [line if line != "WIFI_PWR_ON_BAT=off" else "WIFI_PWR_ON_BAT=on" for line in lines]
    # No MEM_SLEEP, frequency caps, GPU clocks, fan control, USB allowlist or ASPM force.
    return "\n".join(lines) + "\n"


def apply_profile(profile: str, telemetry: Telemetry | None = None) -> dict[str, Any]:
    require_root()
    if profile not in PROFILES:
        raise PowerError("Unsupported power profile")
    telemetry = telemetry or Telemetry()
    command = installed_command("/usr/sbin/tlp", "/usr/bin/tlp")
    if not command:
        raise PowerError("TLP is not installed")
    status = telemetry.status()
    if status["backend"].get("conflict_check_available") is False:
        raise PowerError("Cannot verify the active power managers. Check systemd before applying a competing policy.")
    if status["backend"]["conflicts"]:
        raise PowerError("Another power manager is active: " + ", ".join(status["backend"]["conflicts"]))
    checked_directory(Path("/run/aether-power"))
    lock_fd = os.open("/run/aether-power/change.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        config_path = Path("/etc/tlp.d/90-aether.conf")
        previous = read_text(config_path)
        new_config = render_profile(profile, telemetry.cpu())
        # A Live USB is the running system's backing store. Keep USB links awake
        # during this test session; installed systems use TLP's normal exclusions.
        if "boot=live" in (read_text(telemetry.proc / "cmdline", "") or "").split():
            new_config = new_config.replace("USB_AUTOSUSPEND=1", "USB_AUTOSUSPEND=0")
            new_config += "# Live media: USB autosuspend is intentionally disabled.\n"
        atomic_write(config_path, new_config)
        try:
            result = run([command, "start"], timeout=30)
            if result.returncode:
                raise PowerError("TLP rejected the profile: " + (result.stderr or result.stdout)[-2000:].strip())
        except PowerError:
            if previous is not None:
                atomic_write(config_path, previous + "\n")
            else:
                config_path.unlink(missing_ok=True)
            with contextlib.suppress(PowerError):
                run([command, "start"], timeout=30)
            raise
        try:
            atomic_write(Path("/var/lib/aether-power/profile"), profile + "\n")
            atomic_write(Path("/run/aether-power/profile"), profile + "\n")
        except (OSError, PowerError) as exc:
            # Report a partial persistence failure explicitly, never a false success.
            raise PowerError(f"TLP applied {profile}, but saving profile state failed: {exc}") from exc
        return {"ok": True, "profile": profile, "backend": "tlp",
                "power_source": status["power_source"],
                "message": "Profile applied. Actual savings depend on hardware and workload.",
                "local_overrides": bool(read_text(Path("/etc/tlp.conf"), "") and
                                        any(line.strip() and not line.lstrip().startswith("#")
                                            for line in (read_text(Path("/etc/tlp.conf"), "") or "").splitlines()))}
    finally:
        os.close(lock_fd)


def cpu_percent(before: tuple[int, int] | None, after: tuple[int, int] | None) -> float | None:
    if before is None or after is None:
        return None
    total, idle = after[0] - before[0], after[1] - before[1]
    return rounded(100 * (total - idle) / total, 2) if total > 0 and 0 <= idle <= total else None


def rapl_power(before: list[dict[str, Any]], after: list[dict[str, Any]], seconds: float) -> float | None:
    if seconds <= 0 or not before or len(before) != len(after):
        return None
    previous = {entry["id"]: entry for entry in before}
    total = 0.0
    for current in after:
        old = previous.get(current["id"])
        if not old or current["energy_uj"] is None or old["energy_uj"] is None:
            return None
        delta = current["energy_uj"] - old["energy_uj"]
        if delta < 0:
            maximum = current["max_energy_range_uj"]
            if maximum is None or maximum <= 0:
                return None
            delta += maximum
        if delta < 0:
            return None
        total += delta / 1_000_000 / seconds
    return rounded(total)


def benchmark(telemetry: Telemetry, duration: float, interval: float) -> dict[str, Any]:
    if not 5 <= duration <= 3600 or not 1 <= interval <= min(60, duration):
        raise PowerError("Duration must be 5–3600 seconds; interval must be 1–60 seconds and <= duration")
    start = time.monotonic()
    status = telemetry.status()
    previous_cpu = telemetry.cpu_ticks()
    previous_rapl = status["rapl_domains"]
    previous_time = start
    samples = []
    while True:
        remaining = duration - (time.monotonic() - start)
        if remaining <= 0:
            break
        time.sleep(min(interval, remaining))
        now = time.monotonic()
        current = telemetry.status(external=False)
        ticks = telemetry.cpu_ticks()
        rapl = current["rapl_domains"]
        samples.append({"elapsed_s": rounded(now - start), "interval_s": rounded(now - previous_time),
                        "profile": current["profile"], "power_source": current["power_source"],
                        "battery_power_w": current["battery"]["power_w"],
                        "battery_energy_wh": current["battery"]["energy_now_wh"],
                        "cpu_percent": cpu_percent(previous_cpu, ticks),
                        "cpu_package_power_w": rapl_power(previous_rapl, rapl, now - previous_time),
                        "memory_used_mib": current["memory"]["used_mib"],
                        "cpu_temperature_c": current["thermal"]["cpu_max_c"],
                        "cpu_pressure_avg10_percent": (current["pressure"]["cpu"]["some"] or {}).get("avg10_percent"),
                        "memory_pressure_avg10_percent": (current["pressure"]["memory"]["some"] or {}).get("avg10_percent")})
        previous_cpu, previous_rapl, previous_time = ticks, rapl, now
    valid_power = [s for s in samples if s["power_source"] == "battery" and s["battery_power_w"] is not None]
    weighted_duration = sum(s["interval_s"] for s in valid_power)
    mean_w = (sum(s["battery_power_w"] * s["interval_s"] for s in valid_power) / weighted_duration
              if weighted_duration > 0 else None)
    cpus = [s for s in samples if s["cpu_percent"] is not None]
    cpu_duration = sum(sample["interval_s"] for sample in cpus)
    report = {
        "schema_version": 1, "aether_version": VERSION, "kind": "on-demand-power-benchmark",
        "started_at_utc": status["timestamp_utc"], "duration_s": rounded(time.monotonic() - start),
        "profile_at_start": status["profile"], "sample_count": len(samples),
        "battery_measurement_seconds": rounded(weighted_duration),
        "mean_battery_discharge_w": rounded(mean_w),
        "mean_cpu_percent": rounded(sum(sample["cpu_percent"] * sample["interval_s"] for sample in cpus) / cpu_duration, 2) if cpu_duration > 0 else None,
        "cpu_measurement_seconds": rounded(cpu_duration),
        "initial_battery": status["battery"], "samples": samples,
        "notes": ["Battery telemetry measures whole-machine discharge; RAPL measures CPU packages only.",
                  "No hostname, username, battery serial, IP address or network names are collected.",
                  "Results apply only to this hardware, brightness and workload; not a battery-life guarantee."],
    }
    if not valid_power:
        report["notes"].append("No usable battery-discharge telemetry: total system watts are unavailable.")
    if len({s["profile"] for s in samples}) > 1:
        report["notes"].append("Profile changed during the measurement; results combine more than one profile.")
    return report


def doctor(telemetry: Telemetry) -> dict[str, Any]:
    state = telemetry.status()
    checks = [
        {"id": "tlp", "ok": state["backend"]["available"],
         "message": "TLP is installed" if state["backend"]["available"] else "TLP is missing"},
        {"id": "power-manager-conflict", "ok": state["backend"]["conflict_check_available"] is True and not state["backend"]["conflicts"],
         "message": "Conflicting services: " + ", ".join(state["backend"]["conflicts"]) if state["backend"]["conflicts"] else
                    "One kernel power policy owner" if state["backend"]["conflict_check_available"] is True else
                    "Active power managers could not be verified in this environment"},
        {"id": "battery-telemetry", "ok": state["battery"]["power_w"] is not None,
         "message": "Discharge measured" if state["battery"]["power_w"] is not None else
                    "Discharge watts are not available (normal without a battery or while charging)"},
        {"id": "suspend-mode", "ok": bool(state["sleep"]["current_mode"]),
         "message": "Kernel-selected suspend mode is retained; resume needs a physical test"},
        {"id": "hardware-validation", "ok": False,
         "message": "A VM or software check cannot certify Wi-Fi, display, battery, thermals or suspend/resume on your PC"},
    ]
    return {"schema_version": 1, "version": VERSION, "checks": checks, "status": state,
            "hardware": telemetry.hardware()}


def write_user_report(path: Path, data: str) -> None:
    if os.geteuid() == 0:
        raise PowerError("Saving a benchmark to an arbitrary path must run as the normal user")
    path = path.expanduser()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(data + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aether Power — event-driven policies and real telemetry")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "doctor", "hardware"):
        sub.add_parser(name).add_argument("--json", action="store_true", help="JSON output (also the default)")
    apply = sub.add_parser("apply")
    apply.add_argument("profile", choices=PROFILES)
    apply.add_argument("--json", action="store_true")
    sub.add_parser("reconcile", help="Restore the saved policy at boot; root only")
    bench = sub.add_parser("benchmark")
    bench.add_argument("--duration", type=float, default=60)
    bench.add_argument("--interval", type=float, default=5)
    bench.add_argument("--output", type=Path)
    bench.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    telemetry = Telemetry()
    try:
        if args.command == "status":
            result = telemetry.status()
        elif args.command == "doctor":
            result = doctor(telemetry)
        elif args.command == "hardware":
            result = telemetry.hardware()
        elif args.command == "apply":
            result = apply_profile(args.profile, telemetry)
        elif args.command == "reconcile":
            result = apply_profile(telemetry.profile(), telemetry)
        else:
            result = benchmark(telemetry, args.duration, args.interval)
        encoded = json.dumps(result, indent=2, allow_nan=False)
        if args.command == "benchmark" and args.output:
            write_user_report(args.output, encoded)
        print(encoded)
        return 0
    except (PowerError, OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, allow_nan=False))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": "Cancelled"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
