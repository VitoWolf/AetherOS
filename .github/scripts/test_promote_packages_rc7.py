#!/usr/bin/env python3
"""Fail-closed regression tests for RC7 signed OTA promotion."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SOURCE = Path(__file__).with_name("promote_packages_rc7.py")
spec = importlib.util.spec_from_file_location("aether_promote_rc7", SOURCE)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class RC7PromotionGuards(unittest.TestCase):
    def test_exact_pins(self):
        self.assertEqual(guard.VERSION, "1.0.0-rc.7")
        self.assertEqual(guard.DEB_VERSION, "1.0.0~rc7")
        self.assertEqual(len(guard.PACKAGES), 6)
        self.assertEqual(guard.MANIFEST, "docs/releases/rc7-packages.json")
        self.assertEqual(guard.guards.QA_REPORT, "docs/releases/RC7-QUALIFICATION.it.md")

    def test_missing_qualification_must_not_sign_current_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_text("1.0.0-rc.7\n")
            with self.assertRaisesRegex(guard.Rejected, "committed exact VM qualification manifest"):
                guard.promote(root, "0" * 40, api_factory=lambda _: self.fail("Unexpected API call"))

    def test_invalid_manifest_is_rejected_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_text("1.0.0-rc.7\n")
            manifest = root / guard.MANIFEST
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps({"version": "1.0.0-rc.7"}))
            with self.assertRaises(guard.Rejected):
                guard.promote(root, "0" * 40, api_factory=lambda _: self.fail("Unexpected API call"))

    def test_wrong_version_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_text("1.0.0-rc.6\n")
            with self.assertRaisesRegex(guard.Rejected, "non-RC7"):
                guard.promote(root, "0" * 40)

if __name__ == "__main__":
    unittest.main()
