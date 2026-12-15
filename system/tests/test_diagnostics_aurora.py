"""Local advice, explicit uncertainty and report privacy boundaries."""
import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("diagnostics_aurora", Path(__file__).resolve().parents[1] / "aether_diagnostics.py")
diagnostics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnostics)


class AuroraDiagnosticsTests(unittest.TestCase):
    def test_unknown_data_never_produces_a_pass_or_watt_estimate(self):
        report = diagnostics.report_for({"error": "no helper"}, {"error": "no helper"}, [])
        self.assertEqual(report["summary"]["observed"], 0)
        self.assertTrue(all(item["state"] == "unknown" for item in report["insights"]))
        self.assertEqual(set(report["physical_validation"].values()), {"not_run"})
        self.assertFalse(report["intelligence"]["model_used"])
        self.assertFalse(report["intelligence"]["network_used"])
        self.assertNotIn("benchmark", report)

    def test_advice_is_actionable_explained_and_never_mutates_inputs(self):
        power = {"status": {"profile": "performance", "power_source": "battery", "battery": {"percent": 21},
                            "backend": {"available": True}, "pressure": {"memory": {"some": {"avg10_percent": 12.5}}}},
                 "hardware": {"devices": [{"category": "graphics", "driver_bound": False}]}}
        system = {"storage": {"available_gib": 1.5}, "updates": {"aether_release_repository": False},
                  "security": {"secure_boot": False}, "restart": {"required": True},
                  "history": {"items": [{"status": "failed"}]}, "recovery": {"available": False}}
        original = copy.deepcopy((power, system))
        report = diagnostics.report_for(power, system, [])
        by_id = {item["id"]: item for item in report["insights"]}
        for key in ("battery-low", "memory-pressure", "storage-space", "update-enrollment", "secure-boot", "restart-required", "maintenance-history", "driver-binding"):
            self.assertEqual(by_id[key]["state"], "attention")
            self.assertTrue(by_id[key]["evidence"])
            self.assertFalse(by_id[key]["automatic_changes"])
        self.assertEqual((power, system), original)
        self.assertTrue(all(item["action"] in {"power", "monitor", "storage", "updates", "recovery", "security", "gaming"} for item in report["insights"]))

    def test_report_uses_nested_allowlists_and_omits_personal_data(self):
        sentinel = "PRIVATE-DO-NOT-EXPORT"
        power = {"error": sentinel, "hostname": sentinel,
                 "hardware": {"vendor": "Example", "serial": sentinel, "devices": [{"category": "network", "mac": sentinel}]},
                 "status": {"battery": {"serial": sentinel, "percent": 80}, "username": sentinel,
                            "cpu": {"driver": "intel_pstate", "private": sentinel}}}
        system = {"storage": {"root_source": sentinel, "root_subvolume": sentinel, "available_gib": 100},
                  "updates": {"repository": {"url": sentinel, "channel": "preview", "credentials": sentinel}},
                  "history": {"items": [{"status": "failed", "error": sentinel, "output": sentinel, "boot_id": sentinel}]},
                  "preflight": {"blockers": [sentinel], "battery": {"percent": 30}},
                  "automation": {"mode": "off", "last_run": {"reason": sentinel}},
                  "recovery": {"reason": sentinel}, "unknown_future_field": sentinel}
        encoded = json.dumps(diagnostics.report_for(power, system, []))
        self.assertNotIn(sentinel, encoded)
        self.assertIn("intel_pstate", encoded)
        self.assertIn('"mode": "off"', encoded)
        self.assertEqual(system["updates"]["repository"]["url"], sentinel)

    def test_null_psi_unknown_security_and_nonfinite_numbers_stay_unknown(self):
        report = diagnostics.report_for({"status": {"pressure": {"memory": {"some": None}}}},
                                        {"storage": {"available_gib": float("nan")}, "security": {"secure_boot": None}}, [])
        by_id = {item["id"]: item for item in report["insights"]}
        self.assertEqual(by_id["storage-space"]["state"], "unknown")
        self.assertEqual(by_id["secure-boot"]["state"], "unknown")
        json.dumps(report, allow_nan=False)

    def test_successful_observations_do_not_claim_complete_recovery(self):
        report = diagnostics.report_for({"status": {"profile": "efficiency", "backend": {"available": True}}},
                                        {"recovery": {"available": True, "full_system_rollback": False},
                                         "security": {"secure_boot": True}, "storage": {"available_gib": 20},
                                         "updates": {"aether_release_repository": True}}, [])
        by_id = {item["id"]: item for item in report["insights"]}
        self.assertEqual(by_id["package-recovery"]["state"], "observed")
        self.assertIn("sei componenti", by_id["package-recovery"]["detail"])
        self.assertIn("non contatta", by_id["update-enrollment"]["detail"].lower())
        self.assertEqual(by_id["physical-validation"]["state"], "unknown")

    def test_helper_failures_and_output_limits_never_export_raw_logs(self):
        with mock.patch.object(diagnostics.subprocess, "run", return_value=subprocess.CompletedProcess([], 3, "private stdout", "private stderr")):
            self.assertEqual(diagnostics.command(["/fixed/helper"]), {"error": "component-failed", "exit_code": 3})
        with mock.patch.object(diagnostics.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 7, output="private")):
            self.assertEqual(diagnostics.command(["/fixed/helper"])["error"], "component-timeout")
        for output in ("[]", "not json", "x" * (diagnostics.MAX_OUTPUT + 1)):
            with mock.patch.object(diagnostics.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output, "")):
                self.assertIn("error", diagnostics.command(["/fixed/helper"]))

    def test_capability_probe_does_not_execute_games_or_hardware_tools(self):
        with mock.patch.object(diagnostics.subprocess, "run") as execute:
            inventory = diagnostics.capabilities()
            execute.assert_not_called()
        self.assertEqual(len(inventory), 10)
        self.assertTrue(all(isinstance(item["available"], bool) for item in inventory))

    def test_cli_export_is_private_exclusive_and_never_runs_benchmark_by_default(self):
        report = diagnostics.report_for({}, {}, [])
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(diagnostics, "build_report", return_value=report), \
             mock.patch.object(diagnostics.os, "geteuid", return_value=1000), mock.patch("sys.stdout", new_callable=io.StringIO), \
             mock.patch.object(diagnostics, "command") as execute:
            path = Path(temporary) / "report.json"
            self.assertEqual(diagnostics.main(["--output", str(path)]), 0)
            execute.assert_not_called()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            original = path.read_bytes()
            self.assertEqual(diagnostics.main(["--output", str(path)]), 1)
            self.assertEqual(path.read_bytes(), original)
            link = Path(temporary) / "linked.json"
            link.symlink_to(path)
            self.assertEqual(diagnostics.main(["--output", str(link)]), 1)
            self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
