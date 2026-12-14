"""Sensor truthfulness, measured intervals and package state preservation."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


power = load("power_rc3", ROOT / "aether_power.py")
migration = load("power_migration", ROOT / "debian/preinst")
diagnostics = load("diagnostics_rc3", ROOT / "aether_diagnostics.py")


class SensorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.telemetry = power.Telemetry(self.root / "sys", self.root / "proc", self.root / "state", self.root / "run")

    def tearDown(self):
        self.temporary.cleanup()

    def put(self, path, value):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value))

    def test_passive_cpu_sensors_skip_gpu_and_disk_temperature_reads(self):
        for name, kind, value in (("hwmon0", "coretemp", 48500), ("hwmon1", "amdgpu", 75000), ("hwmon2", "nvme", 60000)):
            self.put("sys/class/hwmon/" + name + "/name", kind)
            self.put("sys/class/hwmon/" + name + "/temp1_input", value)
        self.put("sys/class/thermal/thermal_zone0/type", "x86_pkg_temp")
        self.put("sys/class/thermal/thermal_zone0/temp", 51000)
        original = power.number
        with mock.patch.object(power, "number", wraps=original) as reads:
            value = self.telemetry.thermal()
        self.assertEqual(value["cpu_max_c"], 51)
        self.assertEqual(len(value["sensors"]), 2)
        paths = [str(call.args[0]) for call in reads.call_args_list]
        self.assertFalse(any("hwmon1/temp" in path or "hwmon2/temp" in path for path in paths))
        self.assertFalse(value["fan_control"])

    def test_missing_and_invalid_temperature_remain_unknown(self):
        self.put("sys/class/thermal/thermal_zone0/type", "x86_pkg_temp")
        for invalid in ("nan", "inf", "-273150", "999999"):
            self.put("sys/class/thermal/thermal_zone0/temp", invalid)
            result = self.telemetry.thermal()
            self.assertFalse(result["available"])
            self.assertIsNone(result["cpu_max_c"])

    def test_pressure_reports_kernel_intervals_without_fabricated_values(self):
        self.put("proc/pressure/cpu", "some avg10=1.25 avg60=2.50 avg300=0.10 total=900\n")
        self.put("proc/pressure/memory", "some avg10=0.00 avg60=0.00 avg300=0.00 total=0\nfull avg10=nan avg60=0 avg300=0 total=1\n")
        result = self.telemetry.pressure()
        self.assertTrue(result["available"])
        self.assertEqual(result["cpu"]["some"]["avg10_percent"], 1.25)
        self.assertEqual(result["cpu"]["some"]["total_us"], 900)
        self.assertEqual(result["memory"]["some"]["avg10_percent"], 0)
        self.assertIsNone(result["memory"]["full"])
        self.assertIsNone(result["io"]["some"])

    def test_cycle_and_charge_threshold_values_are_nullable_and_readonly(self):
        for key, value in {"type": "Battery", "status": "Charging", "cycle_count": 240,
                           "charge_control_start_threshold": 70, "charge_control_end_threshold": 80}.items():
            self.put("sys/class/power_supply/BAT0/" + key, value)
        battery = self.telemetry.batteries()[0]
        self.assertEqual(battery["cycle_count"], 240)
        self.assertEqual(battery["charge_thresholds"]["end_percent"], 80)
        self.assertFalse(battery["charge_thresholds"]["writable_via_aether"])
        self.put("sys/class/power_supply/BAT0/cycle_count", -1)
        self.put("sys/class/power_supply/BAT0/charge_control_end_threshold", 101)
        battery = self.telemetry.batteries()[0]
        self.assertIsNone(battery["cycle_count"])
        self.assertIsNone(battery["charge_thresholds"]["end_percent"])

    def test_benchmark_weights_partial_interval_and_reuses_rapl_samples(self):
        state = self.telemetry.status(external=False)
        source = mock.Mock()
        source.status.return_value = state
        source.cpu_ticks.side_effect = [(100, 50), (200, 150), (300, 150)]
        clock = [0.0]
        def advance(seconds):
            clock[0] += seconds
        with mock.patch.object(power.time, "monotonic", side_effect=lambda: clock[0]), \
             mock.patch.object(power.time, "sleep", side_effect=advance):
            report = power.benchmark(source, duration=5, interval=4)
        self.assertEqual([sample["interval_s"] for sample in report["samples"]], [4, 1])
        self.assertEqual(report["mean_cpu_percent"], 20)
        self.assertEqual(report["cpu_measurement_seconds"], 5)
        self.assertIsNone(report["mean_battery_discharge_w"])
        source.rapl.assert_not_called()

    def test_inconsistent_cpu_idle_delta_is_unknown(self):
        self.assertIsNone(power.cpu_percent((100, 20), (110, 50)))

    def test_cannot_apply_policy_when_conflict_check_is_unavailable(self):
        source = mock.Mock()
        source.status.return_value = {"backend": {"conflicts": [], "conflict_check_available": False}}
        with mock.patch.object(power, "require_root"), mock.patch.object(power, "installed_command", return_value="/usr/sbin/tlp"), \
             mock.patch.object(power, "atomic_write") as write:
            with self.assertRaisesRegex(power.PowerError, "verify the active power managers"):
                power.apply_profile("efficiency", source)
            write.assert_not_called()

    def test_complete_service_states_are_usable_even_with_missing_optional_unit(self):
        response = "Id=power-profiles-daemon.service\nActiveState=inactive\n\nId=auto-cpufreq.service\nActiveState=inactive\n\nId=tuned.service\nActiveState=inactive\n"
        def execute(argv, **kwargs):
            if argv[0] == "/usr/bin/systemctl":
                return subprocess.CompletedProcess(argv, 1, response, "one optional unit is not installed")
            return subprocess.CompletedProcess(argv, 0, 's "no"' if argv[0] == "/usr/bin/busctl" else "1.8.0", "")
        with mock.patch.object(Path, "exists", return_value=True), mock.patch.object(power, "run", side_effect=execute) as commands:
            result = self.telemetry.status()
        self.assertTrue(result["backend"]["conflict_check_available"])
        self.assertEqual(result["backend"]["conflicts"], [])
        self.assertEqual(sum(call.args[0][0] == "/usr/bin/systemctl" for call in commands.call_args_list), 1)


class PackageMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name)
        self.original_read = migration.read_profile
        self.context = mock.patch.object(migration, "checked_directory")
        self.context.start()
        self.reader = mock.patch.object(migration, "read_profile", side_effect=lambda path: self.original_read(path, owner=os.geteuid()))
        self.reader.start()

    def tearDown(self):
        self.reader.stop()
        self.context.stop()
        self.temporary.cleanup()

    def test_upgrade_preserves_each_profile_across_dpkg_removal(self):
        for profile in migration.PROFILES:
            (self.path / "profile").write_text(profile + "\n")
            migration.migrate("preinst", "upgrade", self.path)
            (self.path / "profile").unlink()  # dpkg removes the RC1 ordinary data file.
            migration.migrate("postinst", "configure", self.path)
            self.assertEqual((self.path / "profile").read_text(), profile + "\n")
            self.assertFalse((self.path / "profile.upgrade-preserved").exists())

    def test_fresh_install_defaults_once_and_reconfigure_keeps_choice(self):
        migration.migrate("preinst", "install", self.path)
        migration.migrate("postinst", "configure", self.path)
        self.assertEqual((self.path / "profile").read_text(), "efficiency\n")
        (self.path / "profile").write_text("ultra\n")
        migration.migrate("postinst", "configure", self.path)
        self.assertEqual((self.path / "profile").read_text(), "ultra\n")

    def test_retry_after_interrupted_unpack_keeps_preserved_profile(self):
        (self.path / "profile").write_text("balanced\n")
        migration.migrate("preinst", "upgrade", self.path)
        (self.path / "profile").unlink()
        migration.migrate("preinst", "upgrade", self.path)
        migration.migrate("postinst", "configure", self.path)
        self.assertEqual((self.path / "profile").read_text(), "balanced\n")

    def test_symlink_and_world_writable_profile_are_refused(self):
        target = self.path / "personal-file"
        target.write_text("performance\n")
        profile = self.path / "profile"
        profile.symlink_to(target)
        with self.assertRaises((OSError, RuntimeError)):
            migration.migrate("preinst", "upgrade", self.path)
        profile.unlink()
        profile.write_text("performance\n")
        profile.chmod(0o666)
        with self.assertRaises(RuntimeError):
            migration.migrate("preinst", "upgrade", self.path)
        self.assertEqual(target.read_text(), "performance\n")

    def test_unprivileged_maintainer_invocation_is_refused(self):
        with mock.patch.object(migration.os, "geteuid", return_value=1000):
            with self.assertRaisesRegex(RuntimeError, "requires root"):
                migration.main(["configure"], stage="postinst")

    def test_chrootless_dpkg_root_cannot_modify_the_running_host(self):
        with mock.patch.object(migration.os, "geteuid", return_value=0), \
             mock.patch.dict(migration.os.environ, {"DPKG_ROOT": "/some/other/root"}), \
             mock.patch.object(migration, "migrate") as change:
            with self.assertRaisesRegex(RuntimeError, "refusing host modifications"):
                migration.main(["configure"], stage="postinst")
            change.assert_not_called()

    def test_both_debian_stages_use_the_same_verified_migration(self):
        self.assertEqual((ROOT / "debian/preinst").read_bytes(), (ROOT / "debian/postinst").read_bytes())

    def test_real_dpkg_script_names_dispatch_without_an_injected_stage(self):
        for script, stage, action in (
            ("/var/lib/dpkg/tmp.ci/preinst", "preinst", "upgrade"),
            ("/var/lib/dpkg/tmp.ci/postinst", "postinst", "configure"),
            ("/var/lib/dpkg/info/aether-power.preinst", "preinst", "upgrade"),
            ("/var/lib/dpkg/info/aether-power.postinst", "postinst", "configure"),
        ):
            with self.subTest(script=script), \
                 mock.patch.object(migration.os, "geteuid", return_value=0), \
                 mock.patch.dict(migration.os.environ, {"DPKG_ROOT": ""}), \
                 mock.patch.object(migration.sys, "argv", [script, action]), \
                 mock.patch.object(migration, "migrate") as change, \
                 mock.patch.object(migration, "configure_service") as service:
                self.assertEqual(migration.main(), 0)
                change.assert_called_once_with(stage, action)
                self.assertEqual(service.call_count, int(stage == "postinst"))

    def test_unrelated_package_script_name_is_not_accepted(self):
        with mock.patch.object(migration.os, "geteuid", return_value=0), \
             mock.patch.dict(migration.os.environ, {"DPKG_ROOT": ""}), \
             mock.patch.object(migration.sys, "argv", ["/var/lib/dpkg/info/other.postinst", "configure"]), \
             mock.patch.object(migration, "migrate") as change:
            with self.assertRaisesRegex(RuntimeError, "Expected a preinst or postinst"):
                migration.main()
            change.assert_not_called()


class DiagnosticsTests(unittest.TestCase):
    def test_export_omits_error_output_private_repository_url_and_boot_id(self):
        original = {"updates": {"repository": {"url": "https://private.example/repo", "channel": "preview"}},
                    "history": {"count": 1, "items": [{"id": "txn-1", "operation": "upgrade", "status": "failed",
                                "error": "private path", "output": "private package log", "boot_id": "unique-id"}]}}
        exported = diagnostics.redact_maintenance(original)
        encoded = json.dumps(exported)
        self.assertNotIn("private", encoded)
        self.assertNotIn("unique-id", encoded)
        self.assertEqual(exported["history"]["items"][0]["status"], "failed")
        self.assertIn("url", original["updates"]["repository"])


if __name__ == "__main__":
    unittest.main()
