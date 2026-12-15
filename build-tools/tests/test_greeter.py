"""Only the exact historical Aether greeter defaults may be migrated."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader('aether_greeter_postinst', str(Path(__file__).parents[1] / 'desktop/postinst'))
spec = importlib.util.spec_from_loader(loader.name, loader)
greeter = importlib.util.module_from_spec(spec)
loader.exec_module(greeter)


class GreeterMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / '10-aether.conf'
        self.path.write_bytes(greeter.ORIGINAL)
        self.real_fstat = os.fstat

    def tearDown(self):
        self.temp.cleanup()

    def owned(self, descriptor):
        value = list(self.real_fstat(descriptor))
        value[4] = 0
        return os.stat_result(value)

    def test_exact_defaults_migrated(self):
        with patch.object(greeter.os, 'fstat', side_effect=self.owned):
            self.assertTrue(greeter.migrate(self.path))
            self.assertFalse(greeter.migrate(self.path))
        self.assertEqual(self.path.read_bytes(), greeter.UPDATED)

    def test_custom_settings_preserved(self):
        custom = greeter.ORIGINAL + b'# administrator customization\n'
        self.path.write_bytes(custom)
        with patch.object(greeter.os, 'fstat', side_effect=self.owned):
            self.assertFalse(greeter.migrate(self.path))
        self.assertEqual(self.path.read_bytes(), custom)

    def test_symlink_preserved(self):
        other = self.path.with_name('other')
        self.path.rename(other)
        self.path.symlink_to(other)
        self.assertFalse(greeter.migrate(self.path))
        self.assertEqual(other.read_bytes(), greeter.ORIGINAL)


if __name__ == '__main__':
    unittest.main()
