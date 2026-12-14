"""Meaningful fixture-based tests: hardware math, profile fallbacks and trust boundaries."""
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

MODULE = Path(__file__).resolve().parents[1] / "aether_power.py"
SPEC = importlib.util.spec_from_file_location("aether_power", MODULE)
power = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(power)


class HardwareFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.telemetry = power.Telemetry(self.root / "sys", self.root / "proc", self.root / "state", self.root / "run")

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, path, text):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(text), encoding="utf-8")

    def battery(self, identifier="BAT0", **values):
        defaults = dict(type="Battery", present=1, status="Discharging",
                        energy_now=30_000_000, energy_full=50_000_000, energy_full_design=60_000_000,
                        power_now=5_000_000, capacity=60)
        defaults.update(values)
        for key, value in defaults.items():
            if value is not None:
                self.put(f"sys/class/power_supply/{identifier}/{key}", value)

    def status(self):
        return self.telemetry.status(external=False)

    def test_no_battery_returns_null_not_zero_or_fabricated_watts(self):
        result = self.status()
        self.assertFalse(result["battery"]["present"])
        self.assertIsNone(result["battery"]["power_w"])
        self.assertIsNone(result["battery"]["percent"])
        self.assertEqual(result["power_source"], "unknown")

    def test_energy_units_health_and_runtime(self):
        self.battery()
        result = self.status()
        self.assertEqual(result["power_source"], "battery")
        self.assertEqual(result["battery"]["percent"], 60)
        self.assertEqual(result["battery"]["power_w"], 5)
        self.assertEqual(result["battery"]["estimated_hours"], 6)
        self.assertEqual(result["battery"]["health_percent"], 83.3)

    def test_charging_is_not_reported_as_discharge(self):
        self.battery(status="Charging", power_now=18_000_000)
        battery = self.status()["battery"]
        self.assertIsNone(battery["power_w"])
        self.assertEqual(battery["charge_power_w"], 18)
        self.assertIsNone(battery["estimated_hours"])

    def test_online_mains_disallows_battery_only_estimate(self):
        self.battery()
        self.put("sys/class/power_supply/AC/type", "Mains")
        self.put("sys/class/power_supply/AC/online", 1)
        state = self.status()
        self.assertEqual(state["power_source"], "ac")
        self.assertEqual(state["battery"]["power_w"], 5)
        self.assertIsNone(state["battery"]["estimated_hours"])

    def test_unplugged_mains_detects_source(self):
        self.battery(status="Full")
        self.put("sys/class/power_supply/AC/type", "Mains")
        self.put("sys/class/power_supply/AC/online", 0)
        self.assertEqual(self.status()["power_source"], "battery")

    def test_charge_conversion_uses_design_voltage_for_capacity(self):
        self.battery(energy_now=None, energy_full=None, energy_full_design=None,
                     power_now=None, charge_now=3_000_000, charge_full=5_000_000,
                     charge_full_design=6_000_000, voltage_min_design=10_000_000,
                     voltage_now=12_000_000, current_now=-500_000)
        battery = self.status()["battery"]
        self.assertEqual(battery["energy_now_wh"], 30)
        self.assertEqual(battery["energy_full_wh"], 50)
        self.assertEqual(battery["power_w"], 6)
        self.assertEqual(battery["estimated_hours"], 5)

    def test_charge_without_voltage_does_not_invent_watt_hours(self):
        self.battery(energy_now=None, energy_full=None, energy_full_design=None,
                     power_now=None, charge_now=3_000_000, charge_full=5_000_000, current_now=500_000)
        battery = self.status()["battery"]
        self.assertIsNone(battery["energy_now_wh"])
        self.assertIsNone(battery["power_w"])
        self.assertEqual(battery["percent"], 60)

    def test_two_packs_are_weighted_by_actual_capacity(self):
        self.battery("BAT0", energy_now=10_000_000, energy_full=20_000_000, power_now=2_000_000)
        self.battery("BAT1", energy_now=80_000_000, energy_full=80_000_000, power_now=3_000_000)
        result = self.status()["battery"]
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["percent"], 90)
        self.assertEqual(result["power_w"], 5)
        self.assertEqual(result["estimated_hours"], 18)

    def test_mixed_charge_discharge_is_explicit(self):
        self.battery("BAT0")
        self.battery("BAT1", status="Charging")
        battery = self.status()["battery"]
        self.assertEqual(battery["status"], "Mixed")
        self.assertIsNone(battery["power_w"])
        self.assertIsNone(battery["estimated_hours"])

    def test_incomplete_dual_battery_total_is_unknown(self):
        self.battery("BAT0")
        self.battery("BAT1", power_now=None)
        self.assertIsNone(self.status()["battery"]["power_w"])

    def test_unknown_pack_does_not_understate_total_discharge(self):
        self.battery("BAT0")
        self.battery("BAT1", status="Unknown")
        self.assertIsNone(self.status()["battery"]["power_w"])

    def test_peripheral_and_absent_batteries_are_excluded(self):
        self.battery("MOUSE", scope="Device")
        self.battery("BAT0", present=0)
        self.assertFalse(self.status()["battery"]["present"])

    def test_nan_and_infinity_never_leak_into_json(self):
        self.battery(power_now="nan", energy_full_design="inf")
        state = self.status()
        self.assertIsNone(state["battery"]["power_w"])
        self.assertIsNone(state["battery"]["health_percent"])
        json.dumps(state, allow_nan=False)

    def test_zero_discharge_cannot_produce_infinite_runtime(self):
        self.battery(power_now=0)
        self.assertEqual(self.status()["battery"]["power_w"], 0)
        self.assertIsNone(self.status()["battery"]["estimated_hours"])

    def test_memory_uses_memavailable_not_cache_as_used(self):
        self.put("proc/meminfo", "MemTotal: 1048576 kB\nMemAvailable: 786432 kB\nMemFree: 500000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n")
        self.assertEqual(self.status()["memory"]["used_mib"], 256)

    def test_kernel_disk_state_does_not_claim_hibernate_works(self):
        self.put("sys/power/state", "freeze mem disk")
        self.put("sys/power/mem_sleep", "[s2idle] deep")
        state = self.status()
        self.assertEqual(state["sleep"]["current_mode"], "s2idle")
        self.assertFalse(state["sleep"]["hibernate_available"])

    def test_profile_file_whitelist(self):
        self.put("state/profile", "../performance; id")
        self.assertEqual(self.telemetry.profile(), "efficiency")
        self.put("state/profile", "ultra")
        self.assertEqual(self.telemetry.profile(), "ultra")

    def test_rapl_ignores_overlapping_core_and_psys_counters(self):
        for identifier, name in [("intel-rapl:0", "package-0"), ("intel-rapl:0:0", "core"), ("intel-rapl:1", "psys")]:
            self.put(f"sys/class/powercap/{identifier}/name", name)
            self.put(f"sys/class/powercap/{identifier}/energy_uj", 100)
        self.assertEqual(len(self.telemetry.rapl()), 1)


class PolicyTests(unittest.TestCase):
    def cpu(self):
        return {"policies": [{"available_epp": ["power", "balance_power", "balance_performance", "performance"]}],
                "platform_profiles": ["low-power", "balanced", "performance"]}

    def test_ultra_selects_supported_power_preferences(self):
        result = power.render_profile("ultra", self.cpu())
        self.assertIn("CPU_ENERGY_PERF_POLICY_ON_BAT=power", result)
        self.assertIn("PLATFORM_PROFILE_ON_BAT=low-power", result)
        self.assertIn("CPU_BOOST_ON_BAT=0", result)

    def test_balanced_keeps_source_aware_epp(self):
        result = power.render_profile("balanced", self.cpu())
        self.assertIn("CPU_ENERGY_PERF_POLICY_ON_AC=balance_performance", result)
        self.assertIn("CPU_ENERGY_PERF_POLICY_ON_BAT=balance_power", result)

    def test_unsupported_features_are_omitted(self):
        result = power.render_profile("ultra", {"policies": [], "platform_profiles": []})
        self.assertNotIn("CPU_ENERGY_PERF_POLICY_ON", result)
        self.assertNotIn("PLATFORM_PROFILE_ON", result)

    def test_policy_intersection_for_heterogeneous_cpu(self):
        cpu = self.cpu()
        cpu["policies"].append({"available_epp": ["balance_power"]})
        result = power.render_profile("ultra", cpu)
        self.assertIn("CPU_ENERGY_PERF_POLICY_ON_AC=balance_power", result)

    def test_profiles_do_not_force_suspend_aspm_or_fan_overrides(self):
        for profile in power.PROFILES:
            result = power.render_profile(profile, self.cpu())
            self.assertIn("PCIE_ASPM_ON_BAT=default", result)
            self.assertNotIn("MEM_SLEEP_", result)
            self.assertNotIn("CPU_SCALING_MAX_FREQ", result)
            self.assertNotIn("powersupersave", result)
            self.assertIn("USB_EXCLUDE_AUDIO=1", result)
            self.assertIn("USB_EXCLUDE_BTUSB=1", result)

    def test_untrusted_profile_is_rejected(self):
        with self.assertRaises(power.PowerError):
            power.render_profile("ultra\nUSB_ALLOWLIST=anything", self.cpu())

    def test_unprivileged_apply_cannot_write(self):
        with mock.patch.object(power.os, "geteuid", return_value=1000), mock.patch.object(power, "atomic_write") as write:
            with self.assertRaises(power.PowerError):
                power.apply_profile("ultra")
            write.assert_not_called()

    def test_conflicting_manager_prevents_any_mutation(self):
        telemetry = mock.Mock()
        telemetry.status.return_value = {"backend": {"conflicts": ["tuned.service"]}}
        with mock.patch.object(power, "require_root"), mock.patch.object(power, "installed_command", return_value="/usr/sbin/tlp"), mock.patch.object(power, "atomic_write") as write:
            with self.assertRaises(power.PowerError):
                power.apply_profile("ultra", telemetry)
            write.assert_not_called()

    def test_tlp_failure_restores_previous_configuration(self):
        telemetry = mock.Mock()
        telemetry.proc = Path("/proc")
        telemetry.status.return_value = {"backend": {"conflicts": []}, "power_source": "battery"}
        telemetry.cpu.return_value = self.cpu()
        failed = subprocess.CompletedProcess(["tlp"], 1, "", "Failed")
        succeeded = subprocess.CompletedProcess(["tlp"], 0, "", "")
        with mock.patch.object(power, "require_root"), \
             mock.patch.object(power, "installed_command", return_value="/usr/sbin/tlp"), \
             mock.patch.object(power, "checked_directory"), \
             mock.patch.object(power.os, "open", return_value=99), \
             mock.patch.object(power.os, "close"), \
             mock.patch.object(power.fcntl, "flock"), \
             mock.patch.object(power, "read_text", return_value="OLD_SETTING=1"), \
             mock.patch.object(power, "atomic_write") as write, \
             mock.patch.object(power, "run", side_effect=[failed, succeeded]):
            with self.assertRaises(power.PowerError):
                power.apply_profile("ultra", telemetry)
            self.assertEqual(write.call_args_list[-1], mock.call(Path("/etc/tlp.d/90-aether.conf"), "OLD_SETTING=1\n"))
            self.assertFalse(any("/var/lib/aether-power/profile" in str(c) for c in write.call_args_list))

    def test_privileged_report_cannot_write_user_selected_paths(self):
        with mock.patch.object(power.os, "geteuid", return_value=0), mock.patch.object(power.os, "open") as opened:
            with self.assertRaises(power.PowerError):
                power.write_user_report(Path("/etc/anything"), "{}")
            opened.assert_not_called()

    def test_report_never_overwrites_existing_file(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(power.os, "geteuid", return_value=1000):
            output = Path(temporary) / "report.json"
            output.write_text("original")
            with self.assertRaises(FileExistsError):
                power.write_user_report(output, "replacement")
            self.assertEqual(output.read_text(), "original")

    def test_report_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(power.os, "geteuid", return_value=1000):
            original = Path(temporary) / "original"
            original.write_text("untouched")
            link = Path(temporary) / "report.json"
            link.symlink_to(original)
            with self.assertRaises(OSError):
                power.write_user_report(link, "replacement")
            self.assertEqual(original.read_text(), "untouched")

    def test_relative_privileged_directory_is_rejected(self):
        with self.assertRaises(power.PowerError):
            power.checked_directory(Path("relative/path"))

    def test_subprocess_uses_sanitized_environment_without_shell(self):
        result = subprocess.CompletedProcess(["test"], 0, "", "")
        with mock.patch.object(power.subprocess, "run", return_value=result) as process:
            power.run(["/usr/sbin/tlp", "start"])
            self.assertNotIn("shell", process.call_args.kwargs)
            self.assertEqual(process.call_args.kwargs["env"], power.SAFE_ENV)
            self.assertNotIn("PYTHONPATH", process.call_args.kwargs["env"])


class CounterTests(unittest.TestCase):
    def test_cpu_normalization(self):
        self.assertEqual(power.cpu_percent((1000, 800), (2000, 1700)), 10)

    def test_guest_time_not_double_counted(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "stat").write_text("cpu 100 0 50 800 10 5 5 30 20 0\n")
            self.assertEqual(power.Telemetry(proc_root=directory).cpu_ticks(), (1000, 810))

    def test_counter_reset_is_unknown(self):
        self.assertIsNone(power.cpu_percent((1000, 800), (500, 300)))

    def test_rapl_wraparound(self):
        before = [{"id": "package0", "energy_uj": 900_000, "max_energy_range_uj": 1_000_000}]
        after = [{"id": "package0", "energy_uj": 100_000, "max_energy_range_uj": 1_000_000}]
        self.assertEqual(power.rapl_power(before, after, 0.1), 2)

    def test_rapl_missing_privileges_is_unknown(self):
        values = [{"id": "package0", "energy_uj": None, "max_energy_range_uj": None}]
        self.assertIsNone(power.rapl_power(values, values, 1))

    def test_invalid_benchmark_bounds_fail_before_sleep(self):
        for duration, interval in [(0, 1), (3601, 5), (10, 0), (10, 11)]:
            with self.assertRaises(power.PowerError), mock.patch.object(power.time, "sleep") as sleep:
                power.benchmark(mock.Mock(), duration, interval)
                sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
