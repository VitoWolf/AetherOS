"""Exercise the real systemd transaction builder, including TLP's target order.

No unit is started. The isolated root contains inert executable placeholders.
The saved TLP unit is copied verbatim from Debian 13's tlp 1.8.0-1 package.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
ANALYZE = shutil.which("systemd-analyze")


@unittest.skipUnless(ANALYZE, "systemd-analyze is required for the ordering regression")
class PowerBootOrdering(unittest.TestCase):
    def test_recovery_releases_multi_user_before_maintainer_script_restarts_power(self):
        unit = (BASE / "config/aether-update-recover.service").read_text()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            units = root / "usr/lib/systemd/system"
            units.mkdir(parents=True)
            for binary in ("usr/bin/systemd-inhibit", "usr/bin/aether-system", "usr/bin/true"):
                path = root / binary
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("#!/bin/sh\nexit 0\n")
                path.chmod(0o755)
            for target in ("sysinit", "basic", "shutdown", "local-fs", "timers", "network-online"):
                (units / (target + ".target")).write_text("[Unit]\nDescription=Fixture " + target + "\n")
            (units / "multi-user.target").write_text("[Unit]\nDescription=Fixture multi-user\nWants=aether-update-recover.service\n")
            (units / "graphical.target").write_text("[Unit]\nDescription=Fixture graphical\nRequires=multi-user.target\nWants=display-manager.service\nAfter=multi-user.target display-manager.service\n")
            (units / "systemd-logind.service").write_text("[Unit]\nDescription=Fixture logind\n[Service]\nType=oneshot\nExecStart=/usr/bin/true\n")
            # A postinst restart waiting for multi-user is represented explicitly
            # to ensure that recovery is not keeping that target from starting.
            (units / "fixture-maintainer.service").write_text("[Unit]\nDescription=Fixture postinst\nAfter=multi-user.target\nBefore=aether-update-recover.service\n[Service]\nType=oneshot\nExecStart=/usr/bin/true\n")
            (units / "display-manager.service").write_text("[Unit]\nDescription=Fixture display\n[Service]\nType=oneshot\nExecStart=/usr/bin/true\n")
            path = units / "aether-update-recover.service"
            fixed_unit = unit.replace("Before=display-manager.service aether-auto-update.service", "Requires=fixture-maintainer.service\nBefore=display-manager.service aether-auto-update.service")
            (units / "aether-auto-update.service").write_text((BASE / "config/aether-auto-update.service").read_text())
            (units / "aether-auto-update.timer").write_text((BASE / "config/aether-auto-update.timer").read_text())
            arguments = [ANALYZE, "--root", name, "--generators=no", "verify", "graphical.target",
                         "aether-update-recover.service", "aether-auto-update.timer", "aether-auto-update.service"]
            path.write_text(fixed_unit.replace("After=local-fs.target multi-user.target systemd-logind.service", "After=local-fs.target systemd-logind.service"))
            broken = subprocess.run(arguments, text=True, capture_output=True, timeout=20,
                                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            self.assertNotEqual(broken.returncode, 0, broken.stdout + broken.stderr)
            self.assertIn("ordering cycle", broken.stderr.lower())
            path.write_text(fixed_unit)
            fixed = subprocess.run(arguments, text=True, capture_output=True, timeout=20,
                                   env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            self.assertEqual(fixed.returncode, 0, fixed.stdout + fixed.stderr)

    def test_tlp_startup_order_has_no_cycle_and_negative_control_reproduces_it(self):
        unit = (BASE / "config/aether-power.service").read_text()
        installed_tlp = Path("/usr/lib/systemd/system/tlp.service")
        tlp = (installed_tlp if installed_tlp.is_file() else
               BASE / "tests/fixtures/tlp-1.8.0-1.service").read_text()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            units = root / "usr/lib/systemd/system"
            units.mkdir(parents=True)
            for binary in ("usr/sbin/tlp", "usr/bin/aether-power", "usr/bin/true"):
                path = root / binary
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("#!/bin/sh\nexit 0\n")
                path.chmod(0o755)
            (units / "tlp.service").write_text(tlp)
            (units / "NetworkManager.service").write_text(
                "[Unit]\nDescription=Fixture network\n"
                "[Service]\nType=oneshot\nExecStart=/usr/bin/true\n")
            for target in ("sysinit", "basic", "shutdown", "local-fs"):
                (units / (target + ".target")).write_text(
                    "[Unit]\nDescription=Fixture " + target + "\n")
            (units / "multi-user.target").write_text(
                "[Unit]\nDescription=Fixture multi-user\n"
                "Wants=tlp.service aether-power.service\n")
            arguments = [ANALYZE, "--root", name, "--generators=no", "verify",
                         "multi-user.target", "aether-power.service", "tlp.service"]
            path = units / "aether-power.service"
            # This is the exact previously shipped order. A successful negative
            # control would mean the test no longer exercises the observed bug.
            path.write_text(unit.replace(
                "After=local-fs.target multi-user.target tlp.service",
                "After=local-fs.target tlp.service"))
            broken = subprocess.run(arguments, text=True, capture_output=True,
                                    timeout=20, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            self.assertNotEqual(broken.returncode, 0, broken.stdout + broken.stderr)
            self.assertIn("ordering cycle", broken.stderr.lower())
            path.write_text(unit)
            fixed = subprocess.run(arguments, text=True, capture_output=True,
                                   timeout=20, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            self.assertEqual(fixed.returncode, 0, fixed.stdout + fixed.stderr)
            self.assertNotIn("ordering cycle", fixed.stderr.lower())


if __name__ == "__main__":
    unittest.main()
