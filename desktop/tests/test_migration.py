#!/usr/bin/env python3
"""Protect real user settings when applying the selective RC5 shell update.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('migration', str(BASE / 'bin/aether-desktop-migrate'))
spec = importlib.util.spec_from_loader(loader.name, loader)
migration = importlib.util.module_from_spec(spec)
loader.exec_module(migration)


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.config = self.root / 'config'
        self.state = self.root / 'state'
        (self.config / 'aether').mkdir(parents=True)
        self.preferences = b'{"scheme":"oled","effects":"off","wallpaper":"/home/user/My photo.jpg"}\n'
        (self.config / 'aether/appearance.json').write_bytes(self.preferences)
        (self.config / 'kdeglobals').write_text('[General]\nColorScheme=AetherOLED\n[Icons]\nTheme=breeze\n')
        self.layout = b'[Containments][9][Applets][12][Configuration][General]\nlaunchers=personal.desktop\n'
        (self.config / 'plasma-org.kde.plasma.desktop-appletsrc').write_bytes(self.layout)
        self.before = {'recognized': [{'id': 2, 'role': 'menu', 'layoutVersion': 3, 'hasQuickCenter': False, 'hasLaunchpad': False}], 'changed': [], 'otherPanels': 2}
        self.after = {'recognized': [{'id': 2, 'role': 'menu', 'layoutVersion': 5, 'hasQuickCenter': True, 'hasLaunchpad': True, 'hasActiveApp': True}], 'changed': [2], 'otherPanels': 2}

    def migrate(self, layouts=None, command=None, login=False):
        with mock.patch.object(migration.os, 'geteuid', return_value=1000), \
             mock.patch.object(migration, 'inspect_layout', side_effect=layouts or [self.before, self.after, self.after]), \
             mock.patch.object(migration, 'run', side_effect=command or (lambda args: '')):
            return migration.migrate(self.config, self.state, '/usr/bin/qdbus6', login=login)

    def test_backup_is_complete_and_private_before_first_mutation(self):
        commands = []
        def verify_before_mutation(arguments):
            backups = list((self.state / 'desktop-backups').iterdir())
            self.assertEqual(len(backups), 1)
            manifest = json.loads((backups[0] / 'manifest.json').read_text())
            for relative, record in manifest['files'].items():
                if record['present']:
                    path = backups[0] / 'config' / relative
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), record['sha256'])
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(backups[0].stat().st_mode & 0o777, 0o700)
            commands.append(arguments)
            return ''
        result = self.migrate(command=verify_before_mutation)
        self.assertTrue(result['ok'])
        self.assertTrue(result['changed'])
        self.assertEqual((self.config / 'aether/appearance.json').read_bytes(), self.preferences)
        self.assertEqual((self.config / 'plasma-org.kde.plasma.desktop-appletsrc').read_bytes(), self.layout)
        self.assertIn(['plasma-apply-colorscheme', 'AetherOLED'], commands)
        self.assertEqual(commands[0][-2:], ['AnimationDurationFactor', '0'])
        self.assertEqual(migration.read_state(self.state)['version'], migration.VERSION)

    def test_custom_palette_and_icon_theme_are_not_replaced(self):
        (self.config / 'kdeglobals').write_text('[General]\nColorScheme=MyCustomColors\n[Icons]\nTheme=Papirus\n')
        commands = []
        result = self.migrate(command=lambda args: commands.append(args) or '')
        self.assertTrue(result['ok'])
        self.assertFalse(any(args[0] == 'plasma-apply-colorscheme' for args in commands))
        self.assertFalse(any('Icons' in args for args in commands))

    def test_unknown_layout_is_preserved_without_configuration_writes(self):
        commands = []
        result = self.migrate(layouts=[{'recognized': [], 'changed': [], 'otherPanels': 2}],
                              command=lambda args: commands.append(args) or '')
        self.assertFalse(result['ok'])
        self.assertFalse(result['changed'])
        self.assertIsNone(result['backup'])
        self.assertEqual(commands, [])
        self.assertFalse((self.state / 'desktop-backups').exists())

    def test_repeat_apply_is_a_noop(self):
        migration.write_json(self.state / 'desktop-v5.json', {'version': migration.VERSION})
        commands = []
        result = self.migrate(layouts=[self.after], command=lambda args: commands.append(args) or '')
        self.assertTrue(result['ok'])
        self.assertFalse(result['changed'])
        self.assertEqual(commands, [])
        self.assertFalse((self.state / 'desktop-backups').exists())

    def test_symlinked_config_is_not_followed_or_modified(self):
        original = self.root / 'outside.conf'
        original.write_text('private')
        (self.config / 'kdeglobals').unlink()
        (self.config / 'kdeglobals').symlink_to(original)
        commands = []
        with self.assertRaises(OSError):
            self.migrate(command=lambda args: commands.append(args) or '')
        self.assertEqual(original.read_text(), 'private')
        self.assertEqual(commands, [])
        self.assertEqual(list((self.state / 'desktop-backups').iterdir()), [])

    def test_failed_apply_keeps_backup_and_does_not_record_success(self):
        def fail(arguments):
            raise RuntimeError('test: session disconnected')
        result = self.migrate(command=fail)
        self.assertFalse(result['ok'])
        self.assertTrue(Path(result['backup']).is_dir())
        self.assertFalse((self.state / 'desktop-v5.json').exists())

    def test_success_requires_live_widget_verification(self):
        result = self.migrate(layouts=[self.before, self.after, self.before])
        self.assertFalse(result['ok'])
        self.assertTrue(Path(result['backup']).is_dir())
        self.assertFalse((self.state / 'desktop-v5.json').exists())

    def test_root_cannot_modify_a_desktop_profile(self):
        with mock.patch.object(migration.os, 'geteuid', return_value=0):
            with self.assertRaisesRegex(RuntimeError, 'senza sudo'):
                migration.migrate(self.config, self.state, '/usr/bin/qdbus6')
        self.assertFalse(self.state.exists())

    def test_login_recognizes_new_rc5_layout_without_rewriting_preferences(self):
        commands = []
        result = self.migrate(layouts=[self.after], login=True,
                              command=lambda args: commands.append(args) or '')
        self.assertTrue(result['ok'])
        self.assertFalse(result['changed'])
        self.assertEqual(commands, [])
        self.assertFalse((self.state / 'desktop-backups').exists())
        self.assertEqual(migration.read_state(self.state)['version'], migration.VERSION)
        self.assertEqual((self.config / 'aether/appearance.json').read_bytes(), self.preferences)

    def test_login_preserves_and_marks_a_custom_layout_once(self):
        result = self.migrate(layouts=[{'recognized': [], 'changed': [], 'otherPanels': 2}], login=True)
        self.assertTrue(result['ok'])
        self.assertFalse(result['changed'])
        self.assertTrue(migration.read_state(self.state)['preservedCustomLayout'])
        self.assertFalse((self.state / 'desktop-backups').exists())

    def test_completed_login_does_not_contact_plasma_again(self):
        migration.write_json(self.state / 'aether/desktop-v5.json', {'version': migration.VERSION})
        with mock.patch.object(migration, 'xdg_path', return_value=self.state), \
             mock.patch.object(migration, 'dbus_tool', side_effect=AssertionError('unexpected D-Bus work')), \
             mock.patch('sys.stdout', new_callable=io.StringIO) as output:
            self.assertEqual(migration.main(['--login']), 0)
        self.assertTrue(json.loads(output.getvalue())['ok'])

    @unittest.skipUnless(shutil.which('node'), 'Node is only needed for the isolated Plasma script model')
    def test_actual_migration_script_preserves_custom_panels_and_is_idempotent(self):
        subprocess.run(['node', str(BASE / 'tests/layout-migration-rc5-test.js'),
                        str(BASE / 'share/aether/desktop/rc5-layout.js')], check=True,
                       stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    unittest.main(verbosity=2)
