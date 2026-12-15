"""Preserve local console customization when refreshing the release identity."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).parents[1] / 'release/postinst'
loader = importlib.machinery.SourceFileLoader('aether_release_postinst', str(source))
spec = importlib.util.spec_from_loader(loader.name, loader)
release = importlib.util.module_from_spec(spec)
loader.exec_module(release)


class BannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.issue = Path(self.temp.name) / 'issue'
        self.issue.write_text('Aether OS 1.0.0-rc.1 — based on Debian 13\\n\\l\n')
        self.real_fstat = os.fstat

    def tearDown(self):
        self.temp.cleanup()

    def owned(self, descriptor):
        value = list(self.real_fstat(descriptor))
        value[4] = 0
        return os.stat_result(value)

    def test_exact_generated_old_banner_is_refreshed(self):
        with patch.object(release.os, 'fstat', side_effect=self.owned):
            self.assertTrue(release.refresh_console_banner('1.0.0-rc.4', self.issue))
        self.assertEqual(self.issue.read_text(), 'Aether OS 1.0.0-rc.4 — based on Debian 13\\n\\l\n')

    def test_custom_banner_is_preserved(self):
        self.issue.write_text('Company restricted system\n')
        with patch.object(release.os, 'fstat', side_effect=self.owned):
            self.assertFalse(release.refresh_console_banner('1.0.0-rc.4', self.issue))
        self.assertEqual(self.issue.read_text(), 'Company restricted system\n')

    def test_symlink_is_preserved(self):
        original = self.issue.with_name('original')
        self.issue.rename(original)
        self.issue.symlink_to(original)
        self.assertFalse(release.refresh_console_banner('1.0.0-rc.4', self.issue))
        self.assertIn('rc.1', original.read_text())

    def test_invalid_version_is_rejected(self):
        with self.assertRaises(ValueError):
            release.refresh_console_banner('1.0\nInjected text', self.issue)


if __name__ == '__main__':
    unittest.main()
