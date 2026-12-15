"""Exercise the local installer with real tiny DEBs, without installing on the host."""
import contextlib
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[2] / 'updates/install-upgrade.py'
LOADER = importlib.machinery.SourceFileLoader('rc3_installer', str(SOURCE))
SPEC = importlib.util.spec_from_loader('rc3_installer', LOADER)
installer = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(installer)


class InstallerGuards(unittest.TestCase):
    def test_rc1_battery_schema_blocks_low_and_unknown_charge_off_ac(self):
        for value in (0, 29.9, None, float('nan'), True):
            with self.assertRaises(ValueError):
                installer.check_battery({'power_source': 'battery', 'battery': {'present': True, 'percent': value}})
        installer.check_battery({'power_source': 'battery', 'battery': {'present': True, 'percent': 30}})
        installer.check_battery({'power_source': 'ac', 'battery': {'present': True, 'percent': 2}})
        installer.check_battery({'power_source': 'unknown', 'battery': {'present': False, 'percent': None}})

    def test_real_dpkg_version_order_allows_previous_releases_but_refuses_rc5(self):
        for version in ('1.0.0~rc1', '1.0.0~rc2.1', '1.0.0~rc3', installer.VERSION):
            with mock.patch.object(installer, 'installed_version', return_value=version):
                installer.check_downgrades()
        with mock.patch.object(installer, 'installed_version', return_value='1.0.0~rc5'):
            with self.assertRaisesRegex(ValueError, 'downgrade'):
                installer.check_downgrades()

    def test_missing_required_previous_component_is_not_a_valid_installation(self):
        with mock.patch.object(installer, 'installed_version', return_value=None):
            with self.assertRaisesRegex(ValueError, 'non è completa'):
                installer.check_downgrades()

    def test_child_does_not_inherit_apt_config_or_loader_environment(self):
        with mock.patch.dict(os.environ, {'APT_CONFIG': '/tmp/untrusted', 'PYTHONPATH': '/tmp/untrusted'}):
            result = installer.run([sys.executable, '-I', '-c',
                                    'import json,os; print(json.dumps({k:os.environ.get(k) for k in ("APT_CONFIG","PYTHONPATH","NEEDRESTART_MODE")}))'], True)
        self.assertEqual(json.loads(result.stdout), {'APT_CONFIG': None, 'PYTHONPATH': None, 'NEEDRESTART_MODE': 'l'})

    def test_post_install_verification_rejects_partially_configured_bundle(self):
        with mock.patch.object(installer, 'installed_version', side_effect=lambda name: None if name == 'aether-power' else installer.VERSION):
            with self.assertRaisesRegex(ValueError, 'aether-power'):
                installer.verify_installed()
        with mock.patch.object(installer, 'installed_version', return_value=installer.VERSION), \
             mock.patch.object(installer, 'run', return_value=subprocess.CompletedProcess([], 0, 'unconfigured package', '')):
            with self.assertRaisesRegex(ValueError, 'configurazione incompleta'):
                installer.verify_installed()

    def test_rc1_preflight_uses_only_existing_status_commands(self):
        calls = []
        def execute(args, *positional, **kwargs):
            calls.append(args)
            if args[0] == '/usr/bin/aether-power':
                output = json.dumps({'power_source': 'ac', 'battery': {'present': True, 'percent': 10}})
            elif args[0] == '/usr/bin/aether-system':
                output = json.dumps({'storage': {'is_live': False}, 'snapshots': {'supported': False}})
            else:
                output = ''
            return subprocess.CompletedProcess(args, 0, output, '')
        usage = mock.Mock(f_bavail=10 * 1024**3, f_frsize=1)
        with mock.patch.object(installer, 'check_downgrades'), mock.patch.object(installer.os, 'statvfs', return_value=usage), \
             mock.patch.object(installer, 'run', side_effect=execute):
            self.assertFalse(installer.preflight()['storage']['is_live'])
        self.assertNotIn(['/usr/bin/aether-system', 'preflight'], calls)

    def test_main_snapshots_outside_shared_lock_then_verifies_after_install(self):
        order = []
        locked = [False]
        @contextlib.contextmanager
        def lock():
            locked[0] = True
            order.append('lock')
            yield
            locked[0] = False
        def execute(args, *positional, **kwargs):
            if args == ['/usr/bin/dpkg', '--print-architecture']:
                return subprocess.CompletedProcess(args, 0, 'amd64', '')
            if args == ['/usr/bin/aether-system', 'snapshot']:
                self.assertFalse(locked[0])
                order.append('snapshot')
            if args[0] == '/usr/bin/apt-get':
                self.assertTrue(locked[0])
                order.append('install' if 'install' in args else 'refresh')
            output = json.dumps({'power_source': 'ac', 'battery': {'present': False}})
            return subprocess.CompletedProcess(args, 0, output, '')
        with mock.patch.object(sys, 'argv', ['install-upgrade.py']), \
             mock.patch.object(installer, 'read_checksums', return_value={}), \
             mock.patch.object(installer, 'verify_packages', return_value=[]), \
             mock.patch.object(installer.os, 'geteuid', return_value=0), \
             mock.patch.object(installer, 'preflight', return_value={'snapshots': {'supported': True}}), \
             mock.patch.object(installer, 'update_inhibitor', return_value=contextlib.nullcontext()), \
             mock.patch.object(installer, 'maintenance_lock', side_effect=lock), \
             mock.patch.object(installer, 'staged_packages', return_value=contextlib.nullcontext([Path('/root/verified.deb')])), \
             mock.patch.object(installer, 'verify_installed', side_effect=lambda: order.append('verify')), \
             mock.patch.object(installer, 'run', side_effect=execute), contextlib.redirect_stdout(io.StringIO()):
            installer.main()
        self.assertEqual(order, ['snapshot', 'lock', 'refresh', 'install', 'verify'])


class RealDebFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        cls.bundle = cls.root / 'bundle'
        cls.bundle.mkdir()
        for name in sorted(installer.PACKAGES):
            directory = cls.root / name
            (directory / 'DEBIAN').mkdir(parents=True)
            architecture = 'amd64' if name == 'aether-control' else 'all'
            (directory / 'DEBIAN/control').write_text(
                f'Package: {name}\nVersion: {installer.VERSION}\nArchitecture: {architecture}\n'
                'Maintainer: Test <test@localhost>\nDescription: Aether installer test fixture\n')
            subprocess.run(['/usr/bin/dpkg-deb', '--build', '--root-owner-group', str(directory), str(cls.bundle)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        cls.expected = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in cls.bundle.glob('*.deb')}
        (cls.bundle / 'SHA256SUMS').write_text(''.join(f'{digest}  ./{name}\n' for name, digest in cls.expected.items()))

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def copied_bundle(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        shutil.copytree(self.bundle, root / 'bundle')
        return root, root / 'bundle'

    def test_verifies_six_real_deb_identities_architectures_and_hashes(self):
        self.assertEqual(len(installer.verify_packages(self.bundle)), 6)

    def test_modified_archive_is_refused(self):
        _, bundle = self.copied_bundle()
        package = next(bundle.glob('*.deb'))
        with package.open('ab') as handle:
            handle.write(b'tampered')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            installer.verify_packages(bundle)

    def test_manifest_traversal_and_invalid_digest_are_refused(self):
        _, bundle = self.copied_bundle()
        for value in ('0' * 64 + '  ../outside.deb\n', 'invalid  local.deb\n'):
            (bundle / 'SHA256SUMS').write_text(value)
            with self.assertRaises(ValueError):
                installer.read_checksums(bundle)

    def test_package_symlink_is_refused(self):
        root, bundle = self.copied_bundle()
        package = next(bundle.glob('*.deb'))
        outside = root / 'outside.deb'
        package.rename(outside)
        package.symlink_to(outside)
        with self.assertRaises(OSError):
            installer.verify_packages(bundle)

    def test_staged_archives_are_independent_of_later_source_changes(self):
        root, bundle = self.copied_bundle()
        cache = root / 'cache'
        cache.mkdir()
        files = installer.verify_packages(bundle)
        with mock.patch.object(installer, 'STAGING_PARENT', cache), mock.patch.object(installer, 'checked_directory'):
            with installer.staged_packages(files, self.expected) as copies:
                files[0].write_bytes(b'changed after staging')
                self.assertTrue(all(path.parent.parent == cache for path in copies))
                self.assertEqual(installer.file_hash(copies[0]), self.expected[copies[0].name])
                self.assertEqual(copies[0].parent.stat().st_mode & 0o777, 0o755)
                self.assertEqual(copies[0].stat().st_mode & 0o777, 0o644)
            self.assertEqual(list(cache.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
