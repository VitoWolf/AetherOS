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
