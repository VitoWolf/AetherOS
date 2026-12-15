"""Passive hardware capability reports, without GPU/disk wake-up probes."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("power_hw_rc4", Path(__file__).resolve().parents[1] / "aether_power.py")
power = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(power)


class HardwareTests(unittest.TestCase):
    def test_driver_binding_vm_identity_and_unknown_physical_compatibility(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, value in {"class/dmi/id/sys_vendor": "VMware, Inc.", "class/dmi/id/product_name": "VMware Virtual Platform",
                                "bus/pci/devices/0000:00:02.0/class": "0x030000", "bus/pci/devices/0000:00:02.0/vendor": "0x15ad",
                                "bus/pci/devices/0000:00:02.0/device": "0x0405", "bus/pci/devices/0000:00:02.0/power/runtime_status": "suspended",
                                "bus/pci/devices/0000:00:03.0/class": "0x020000", "devices/system/cpu/cpuidle/current_driver": "acpi_idle"}.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
            driver = root / "bus/pci/drivers/vmwgfx"
            driver.mkdir(parents=True)
            (root / "bus/pci/devices/0000:00:02.0/driver").symlink_to(driver)
            telemetry = power.Telemetry(sys_root=root)
            with mock.patch.object(power, "run") as execute:
                report = telemetry.hardware()
                execute.assert_not_called()
            self.assertEqual(report["virtualization"], "vmware")
            self.assertFalse(report["driver_binding_verified"])
            self.assertFalse(report["physical_compatibility_verified"])
            self.assertEqual(report["devices"][0]["driver"], "vmwgfx")
            self.assertEqual(report["devices"][0]["runtime_status"], "suspended")
            self.assertEqual(report["checks"][0]["state"], "attention")
            self.assertEqual(report["cpu_idle_driver"], "acpi_idle")

    def test_empty_sysfs_does_not_invent_devices_or_working_suspend(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = power.Telemetry(sys_root=Path(temporary)).hardware()
            self.assertEqual(report["devices"], [])
            self.assertEqual(report["virtualization"], "unknown")
            self.assertFalse(report["driver_binding_verified"])
            self.assertIsNone(report["cpu_idle_driver"])
            self.assertEqual(report["checks"][0]["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
