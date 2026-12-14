"""Exercise the exact RC1 bootstrap residue observed during VM qualification."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / 'build-tools/release/postinst'
loader = importlib.machinery.SourceFileLoader('aether_release_migration', str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
migration = importlib.util.module_from_spec(spec)
loader.exec_module(migration)


class ReleaseMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.path = self.root / '99mmdebstrap'
        self.original_fstat = os.fstat
        self.account = mock.patch.object(migration.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=42))
        self.account.start()

    def tearDown(self):
        self.account.stop()
        self.temporary.cleanup()

    def as_root_owned(self, descriptor):
        info = self.original_fstat(descriptor)
        return SimpleNamespace(st_mode=info.st_mode, st_uid=0, st_nlink=info.st_nlink,
                               st_dev=info.st_dev, st_ino=info.st_ino)

    def test_exact_bootstrap_file_is_removed_and_repeat_is_harmless(self):
        self.path.write_bytes(migration.BOOTSTRAP_CONTENT)
        permanent = self.root / '10aether'
        permanent.write_text('APT::Install-Recommends "false";\n')
        with mock.patch.object(migration.os, 'fstat', side_effect=self.as_root_owned):
            self.assertTrue(migration.cleanup_bootstrap_apt(self.path))
            self.assertFalse(migration.cleanup_bootstrap_apt(self.path))
        self.assertFalse(self.path.exists())
        self.assertEqual(permanent.read_text(), 'APT::Install-Recommends "false";\n')

    def test_custom_content_symlinks_and_unsafe_permissions_are_preserved(self):
        self.path.write_bytes(migration.BOOTSTRAP_CONTENT + b'// administrator preference\n')
        with mock.patch.object(migration.os, 'fstat', side_effect=self.as_root_owned):
            self.assertFalse(migration.cleanup_bootstrap_apt(self.path))
        self.assertTrue(self.path.exists())
        self.path.write_bytes(migration.BOOTSTRAP_CONTENT)
        self.path.chmod(0o666)
        with mock.patch.object(migration.os, 'fstat', side_effect=self.as_root_owned):
            self.assertFalse(migration.cleanup_bootstrap_apt(self.path))
        self.assertTrue(self.path.exists())
        target = self.root / 'admin-config'
        self.path.rename(target)
        self.path.symlink_to(target)
        self.assertFalse(migration.cleanup_bootstrap_apt(self.path))
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(target.read_bytes(), migration.BOOTSTRAP_CONTENT)

    def test_foreign_root_migration_stops_before_changing_host(self):
        with mock.patch.object(migration.os, 'geteuid', return_value=0), \
             mock.patch.dict(migration.os.environ, {'DPKG_ROOT': '/another/root'}), \
             mock.patch.object(migration, 'cleanup_bootstrap_apt') as cleanup:
            with self.assertRaisesRegex(RuntimeError, 'refusing host modifications'):
                migration.refresh_identity()
            cleanup.assert_not_called()


if __name__ == '__main__':
    unittest.main()
