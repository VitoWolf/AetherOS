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
    def test_appearance_has_its_own_bounded_execution_budget(self):
        with mock.patch.object(migration.subprocess, 'run') as command:
            command.return_value.returncode = 0
            command.return_value.stdout = ''
            migration.run(['aether-appearance', 'apply'])
            self.assertEqual(command.call_args.kwargs['timeout'], 150)
            migration.run(['qdbus6', 'org.kde.KWin'])
            self.assertEqual(command.call_args.kwargs['timeout'], 20)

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
        self.after = {'recognized': [{'id': 2, 'role': 'menu', 'layoutVersion': 7, 'hasQuickCenter': True, 'hasLaunchpad': True, 'hasActiveApp': True}], 'changed': [2], 'otherPanels': 2}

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

    def test_rc5_marker_does_not_skip_rc6_migration(self):
        migration.write_json(self.state / 'desktop-v5.json', {'version': '1.0.0-rc.5'})
        self.assertTrue(self.migrate(login=True)['changed'])
        self.assertEqual(migration.read_state(self.state)['version'], migration.VERSION)

    def test_rc6_installation_must_upgrade_to_rc7_with_backup(self):
        old = {'recognized': [{'id': 2, 'role': 'menu', 'layoutVersion': 6,
                              'hasLaunchpad': True, 'hasQuickCenter': True,
                              'hasActiveApp': True}], 'changed': [], 'otherPanels': 2}
        migration.write_json(self.state / 'desktop-v6.json', {'version': '1.0.0-rc.6'})
        commands = []
        result = self.migrate(layouts=[old, self.after, self.after],
                              command=lambda args: commands.append(args) or '', login=True)
        self.assertTrue(result['ok'])
        self.assertTrue(result['changed'])
        self.assertIsNotNone(result['backup'])
        self.assertTrue((self.state / 'desktop-v7.json').exists())
        self.assertTrue((self.state / 'desktop-v6.json').exists())
        self.assertEqual((self.config / 'aether/appearance.json').read_bytes(), self.preferences)

    def test_missing_stock_dock_is_pending_even_with_current_marker(self):
        menu = dict(self.after['recognized'][0], screen=0)
        damaged = {'recognized': [menu], 'changed': [], 'otherPanels': 0}
        migration.write_json(self.state / 'desktop-v7.json', {'version': migration.VERSION})
        self.assertTrue(migration.missing_managed_dock(damaged))
        self.assertTrue(migration.pending(damaged, self.state))
        self.assertFalse(migration.missing_managed_dock({**damaged, 'otherPanels': 1}))

    def test_missing_dock_repair_requires_live_dock_verification(self):
        menu = dict(self.after['recognized'][0], screen=0)
        damaged = {'recognized': [menu], 'changed': [], 'otherPanels': 0}
        repaired = {'recognized': [menu, {
            'id': 3, 'screen': 0, 'role': 'dock', 'layoutVersion': 7,
            'hasLaunchpad': True, 'hasDock': True
        }], 'changed': [3], 'otherPanels': 0}
        migration.write_json(self.state / 'desktop-v7.json', {'version': migration.VERSION})
        result = self.migrate(layouts=[damaged, repaired, repaired])
        self.assertTrue(result['ok'])
        self.assertTrue(result['changed'])
        self.assertEqual(len(migration.read_state(self.state)['panels']), 2)
        self.assertIsNotNone(result['backup'])

    def test_dock_repair_rejects_false_success_when_dock_still_missing(self):
        menu = dict(self.after['recognized'][0], screen=0)
        damaged = {'recognized': [menu], 'changed': [], 'otherPanels': 0}
        migration.write_json(self.state / 'desktop-v7.json', {'version': migration.VERSION})
        result = self.migrate(layouts=[damaged, damaged, damaged])
        self.assertFalse(result['ok'])
        self.assertIsNotNone(result['backup'])
        self.assertNotIn('backup', migration.read_state(self.state))

    def test_repeat_apply_is_a_noop(self):
        migration.write_json(self.state / 'desktop-v7.json', {'version': migration.VERSION})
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
        self.assertFalse((self.state / 'desktop-v7.json').exists())

    def test_success_requires_live_widget_verification(self):
        result = self.migrate(layouts=[self.before, self.after, self.before])
        self.assertFalse(result['ok'])
        self.assertTrue(Path(result['backup']).is_dir())
        self.assertFalse((self.state / 'desktop-v7.json').exists())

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

    def test_completed_login_rechecks_live_layout_without_writing(self):
        migration.write_json(self.state / 'aether/desktop-v7.json', {'version': migration.VERSION})
        current = {'recognized': [self.after['recognized'][0]], 'changed': [], 'otherPanels': 2}
        with mock.patch.object(migration, 'xdg_path', return_value=self.state), \
             mock.patch.object(migration.os, 'geteuid', return_value=1000), \
             mock.patch.object(migration, 'dbus_tool', return_value='/usr/bin/qdbus6'), \
             mock.patch.object(migration, 'inspect_layout', return_value=current), \
             mock.patch.object(migration, 'refresh_native_activation'), \
             mock.patch('sys.stdout', new_callable=io.StringIO) as output:
            self.assertEqual(migration.main(['--login']), 0)
        self.assertTrue(json.loads(output.getvalue())['ok'])
        self.assertFalse((self.state / 'aether/desktop-backups').exists())

    def test_native_defaults_use_priority_service_and_preserve_custom_handlers(self):
        source = self.root / 'share'
        (source / 'dbus-1/services').mkdir(parents=True)
        (source / 'applications').mkdir()
        (source / 'dbus-1/services/org.freedesktop.FileManager1.service').write_text('[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/usr/bin/aether-control --app files\n')
        for name in ('org.kde.dolphin.desktop', 'org.kde.konsole.desktop'):
            (source / 'applications' / name).write_text('[Desktop Entry]\nName=Upstream\nExec=upstream %U\n')
        data = self.root / 'data'
        calls = []
        with mock.patch.object(migration, 'run', side_effect=lambda argv: calls.append(argv) or ('org.kde.dolphin.desktop' if 'query' in argv else '')):
            migration.configure_native_apps(data, source)
        service = data / 'dbus-1/services/org.freedesktop.FileManager1.service'
        self.assertIn('Exec=/usr/bin/aether-control --app files', service.read_text())
        self.assertIn(['xdg-mime', 'default', 'org.aetheros.Files.desktop', 'inode/directory'], calls)
        self.assertIn(['xdg-mime', 'default', 'org.aetheros.Files.desktop', 'x-scheme-handler/smb'], calls)
        self.assertIn(['xdg-mime', 'default', 'org.aetheros.Files.desktop', 'x-scheme-handler/sftp'], calls)
        calls.clear()
        def mime_run(argv):
            calls.append(argv)
            return ('personal-sftp.desktop' if argv[-1] == 'x-scheme-handler/sftp' else 'org.kde.dolphin.desktop') if 'query' in argv else ''
        with mock.patch.object(migration, 'run', side_effect=mime_run):
            migration.configure_native_apps(data, source)
        self.assertIn(['xdg-mime', 'default', 'org.aetheros.Files.desktop', 'x-scheme-handler/smb'], calls)
        self.assertNotIn(['xdg-mime', 'default', 'org.aetheros.Files.desktop', 'x-scheme-handler/sftp'], calls)
        self.assertIn('NoDisplay=true', (data / 'applications/org.kde.dolphin.desktop').read_text())
        service.write_text('[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/home/user/own-manager\n')
        preserved = service.read_bytes()
        with mock.patch.object(migration, 'run', return_value='org.aetheros.Files.desktop'):
            migration.configure_native_apps(data, source)
        self.assertEqual(service.read_bytes(), preserved)
        with mock.patch.object(migration, 'run', return_value='personal-manager.desktop'):
            migration.configure_native_apps(data, source)
        self.assertEqual(service.read_bytes(), preserved)

    def test_user_data_overrides_are_backed_up_before_mutation(self):
        data = self.root / 'data'
        file = data / migration.DATA_FILES[0]
        file.parent.mkdir(parents=True)
        file.write_text('private override')
        backup = migration.backup_config(self.config, self.state, self.before, data)
        manifest = json.loads((backup / 'manifest.json').read_text())
        self.assertEqual((backup / 'data' / migration.DATA_FILES[0]).read_text(), 'private override')
        self.assertEqual(manifest['dataFiles'][migration.DATA_FILES[0]]['sha256'], hashlib.sha256(b'private override').hexdigest())

    def test_native_activation_refresh_precedes_success_and_failure_is_retryable(self):
        data = self.root / 'data'
        service = data / migration.DATA_FILES[0]
        attempts = []
        def configure(directory):
            self.assertEqual(directory, data)
            migration.atomic_text(service, migration.PRESENTATION_MARKER +
                                  '[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/usr/bin/aether-control --app files\n')
        def command(argv):
            if argv[-1] == 'org.freedesktop.DBus.ReloadConfig':
                self.assertIn('Exec=/usr/bin/aether-control --app files', service.read_text())
                self.assertFalse((self.state / 'desktop-v7.json').exists())
                attempts.append(argv)
                if len(attempts) == 1:
                    raise RuntimeError('fixture: session reload failed')
            return ''
        with mock.patch.object(migration.os, 'geteuid', return_value=1000), \
             mock.patch.object(migration, 'configure_native_apps', side_effect=configure), \
             mock.patch.object(migration, 'run', side_effect=command):
            with mock.patch.object(migration, 'inspect_layout', return_value=self.before):
                failed = migration.migrate(self.config, self.state, '/usr/bin/qdbus6', data_dir=data)
            self.assertFalse(failed['ok'])
            self.assertTrue(Path(failed['backup']).is_dir())
            self.assertFalse((self.state / 'desktop-v7.json').exists())
            with mock.patch.object(migration, 'inspect_layout', side_effect=[self.before, self.after, self.after]):
                retried = migration.migrate(self.config, self.state, '/usr/bin/qdbus6', data_dir=data)
        self.assertTrue(retried['ok'])
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[-1], ['/usr/bin/qdbus6', 'org.freedesktop.DBus',
                                      '/org/freedesktop/DBus', 'org.freedesktop.DBus.ReloadConfig'])

    def test_completed_login_refreshes_owned_activation_without_rewriting_plasma(self):
        migration.write_json(self.state / 'aether/desktop-v7.json', {'version': migration.VERSION})
        service = self.state / migration.DATA_FILES[0]
        migration.atomic_text(service, migration.PRESENTATION_MARKER + '[D-BUS Service]\n')
        before = service.read_bytes()
        with mock.patch.object(migration, 'xdg_path', return_value=self.state), \
             mock.patch.object(migration, 'dbus_tool', return_value='/usr/bin/qdbus6'), \
             mock.patch.object(migration.os, 'geteuid', return_value=1000), \
             mock.patch.object(migration, 'inspect_layout', return_value={'recognized': [self.after['recognized'][0]], 'otherPanels': 2}), \
             mock.patch.object(migration, 'run', return_value='') as command, \
             mock.patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(migration.main(['--login']), 0)
        command.assert_called_once_with(['/usr/bin/qdbus6', 'org.freedesktop.DBus',
                                         '/org/freedesktop/DBus', 'org.freedesktop.DBus.ReloadConfig'])
        self.assertEqual(service.read_bytes(), before)
        self.assertFalse((self.state / 'desktop-backups').exists())

    def test_activation_refresh_leaves_custom_service_and_unavailable_bus_untouched(self):
        data = self.root / 'data'
        service = data / migration.DATA_FILES[0]
        custom = '[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec=/home/user/own-manager\n'
        migration.atomic_text(service, custom)
        with mock.patch.object(migration, 'dbus_tool', side_effect=AssertionError('custom service needs no bus operation')):
            migration.refresh_native_activation(data)
            self.assertEqual(service.read_text(), custom)
            service.unlink()
            migration.refresh_native_activation(data)
        self.assertFalse(service.exists())

    @unittest.skipUnless(shutil.which('node'), 'Node is only needed for the isolated Plasma script model')
    def test_stage_group_workflows_preserve_user_state_and_monitor_scope(self):
        subprocess.run(['node', str(BASE / 'tests/stage-groups-test.js'),
                        str(BASE / 'share/kwin/scripts/aether-stage/contents/code/main.js')], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    @unittest.skipUnless(shutil.which('node'), 'Node is only needed for the isolated Plasma script model')
    def test_actual_migration_script_preserves_custom_panels_and_is_idempotent(self):
        subprocess.run(['node', str(BASE / 'tests/layout-migration-rc5-test.js'),
                        str(BASE / 'share/aether/desktop/rc7-layout.js')], check=True,
                       stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    unittest.main(verbosity=2)
