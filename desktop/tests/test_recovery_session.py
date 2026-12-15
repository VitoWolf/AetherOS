#!/usr/bin/env python3
"""Verify downgrade compatibility and rejection of untrusted recovery state.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('recovery_session', str(BASE / 'bin/aether-desktop-recovery-session'))
spec = importlib.util.spec_from_loader(loader.name, loader)
recovery = importlib.util.module_from_spec(spec)
loader.exec_module(recovery)


class RecoverySessionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.own = (BASE / 'bin/aether-desktop-recovery-session').read_bytes()
        self.receipt = {'schema_version': 1, 'id': 'ota-20261215T120000Z-1234abcd',
                        'state': 'restored', 'from_version': '1.0.0~rc3', 'to_version': '1.0.0~rc4',
                        'desktop_recovery_sha256': hashlib.sha256(self.own).hexdigest()}

    def invoke(self, *, installed='1.0.0~rc3', result=None):
        commands = []
        def command(args, **kwargs):
            commands.append(args)
            if args[0] == '/usr/bin/dpkg-query': return installed
            return json.dumps(result or {'changed': [2, 4], 'remaining': 0})
        with mock.patch.object(recovery.os, 'geteuid', return_value=1000), \
             mock.patch.object(recovery, 'trusted_bytes', side_effect=[json.dumps(self.receipt).encode(), self.own]), \
             mock.patch.object(recovery, 'command', side_effect=command), \
             mock.patch.object(recovery, 'state_directory', return_value=self.root / 'state'), \
             mock.patch.object(recovery, 'config_directory', return_value=self.root / 'config'), \
             mock.patch.dict(recovery.os.environ, {'DBUS_SESSION_BUS_ADDRESS': 'fixture'}), \
             mock.patch.object(Path, 'is_file', return_value=True), \
             mock.patch.object(recovery.os, 'access', return_value=True), \
             mock.patch.object(recovery.time, 'sleep'), \
             mock.patch('sys.stdout', new_callable=io.StringIO) as stdout:
            status = recovery.main()
        return status, commands, stdout.getvalue()

    def test_only_restored_receipts_can_change_the_desktop(self):
        for state in ('prepared', 'installing', 'succeeded', 'restoring', 'failed'):
            self.receipt['state'] = state
            status, commands, _ = self.invoke()
            self.assertEqual(status, 0)
            self.assertEqual(commands, [])

    def test_bad_helper_hash_cannot_invoke_any_command(self):
        self.receipt['desktop_recovery_sha256'] = '0' * 64
        status, commands, _ = self.invoke()
        self.assertEqual(status, 1)
        self.assertEqual(commands, [])

    def test_installed_version_must_match_restored_target(self):
        status, commands, _ = self.invoke(installed='1.0.0~rc4')
        self.assertEqual(status, 0)
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0][0], '/usr/bin/dpkg-query')
        self.assertFalse((self.root / 'state/recovered-desktop.json').exists())

    def test_validated_restoration_runs_as_user_and_records_exact_transaction_once(self):
        status, commands, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(len(commands), 3)
        marker = json.loads((self.root / 'state/recovered-desktop.json').read_text())
        self.assertEqual(marker['transaction'], self.receipt['id'])
        self.assertEqual(marker['version'], self.receipt['from_version'])
        self.assertEqual(marker['panels'], [2, 4])
        desktop_marker = json.loads((self.root / 'state/desktop-v4.json').read_text())
        self.assertEqual(desktop_marker['version'], '1.0.0-rc.3',
                         'a later RC4 login must migrate the recovered launcher again')
        status, commands, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(len(commands), 1)

    def test_failed_live_handoff_does_not_record_success(self):
        status, commands, _ = self.invoke(result={'changed': [], 'remaining': 1})
        self.assertEqual(status, 1)
        self.assertFalse((self.root / 'state/recovered-desktop.json').exists())
        self.assertEqual(len(commands), 13)  # one version query, six mutation/verification pairs.

    def test_deferred_widget_removal_is_verified_after_script_returns(self):
        results = iter([json.dumps({'changed': [2], 'remaining': 1}),
                        json.dumps({'remaining': 0})])
        with mock.patch.object(recovery, 'command', side_effect=lambda *a, **k: next(results)), \
             mock.patch.object(recovery, 'config_directory', return_value=self.root / 'config'):
            result = recovery.complete(self.receipt, '/usr/bin/qdbus6')
        self.assertTrue(result['ok'])
        self.assertEqual(result['panels'], [2])

    def test_unsupported_target_leaves_its_shell_unchanged(self):
        self.receipt['from_version'] = '1.0.0~rc6'
        self.receipt['to_version'] = '1.0.0~rc7'
        status, commands, _ = self.invoke(installed='1.0.0~rc6')
        self.assertEqual(status, 0)
        self.assertEqual(len(commands), 1)

    def test_rc5_to_rc4_replaces_missing_widgets_and_resets_rc5_marker(self):
        self.receipt['from_version'] = '1.0.0~rc4'
        self.receipt['to_version'] = '1.0.0~rc5'
        status, commands, _ = self.invoke(installed='1.0.0~rc4')
        self.assertEqual(status, 0)
        self.assertEqual(len(commands), 6)
        self.assertEqual(commands[1][-4:], ['active', '--type', 'bool', 'false'])
        self.assertEqual(json.loads((self.root / 'state/desktop-v5.json').read_text())['version'], '1.0.0~rc4')

    def test_rc5_recovery_refreshes_activation_after_removal_and_retries_reload(self):
        self.receipt.update(from_version='1.0.0~rc4', to_version='1.0.0~rc5')
        data = self.root / 'data'
        service = data / 'dbus-1/services/org.freedesktop.FileManager1.service'
        service.parent.mkdir(parents=True)
        service.write_text('# Aether RC5 user presentation\n[D-BUS Service]\nExec=/usr/bin/aether-control --app files\n')
        attempts = []
        def command(argv, **kwargs):
            if argv[-1] == 'org.freedesktop.DBus.ReloadConfig':
                self.assertFalse(service.exists(), 'reload must follow removal')
                attempts.append(argv)
                if len(attempts) == 1:
                    raise RuntimeError('fixture: reload unavailable')
            return json.dumps({'changed': [2], 'remaining': 0})
        with mock.patch.dict(recovery.os.environ, {'XDG_DATA_HOME': str(data)}), \
             mock.patch.object(recovery, 'config_directory', return_value=self.root / 'config'), \
             mock.patch.object(recovery, 'command', side_effect=command):
            with self.assertRaisesRegex(RuntimeError, 'reload unavailable'):
                recovery.complete(self.receipt, '/usr/bin/qdbus6')
            result = recovery.complete(self.receipt, '/usr/bin/qdbus6')
        self.assertTrue(result['ok'])
        self.assertEqual(len(attempts), 2, 'retry must refresh even though the override is already gone')

    @unittest.skipUnless(shutil.which('node'), 'Node is required for the isolated Plasma script model')
    def test_rc5_inverse_keeps_launchers_and_personal_panels(self):
        script = self.root / 'inverse-rc5.js'
        script.write_text(recovery.INVERSE_LAYOUT_RC5)
        subprocess.run(['node', str(BASE / 'tests/layout-migration-rc5-test.js'),
                        str(BASE / 'share/aether/desktop/rc5-layout.js'), str(script)], check=True, stdout=subprocess.DEVNULL)

    def test_root_cannot_write_into_user_configuration(self):
        with mock.patch.object(recovery.os, 'geteuid', return_value=0), \
             mock.patch.object(recovery, 'trusted_bytes', side_effect=AssertionError('must not read state')), \
             mock.patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(recovery.main(), 2)

    def test_writable_or_nonroot_ancestor_is_rejected(self):
        for uid, mode in ((1000, stat.S_IFDIR | 0o755), (0, stat.S_IFDIR | 0o777)):
            with mock.patch.object(Path, 'lstat', return_value=mock.Mock(st_mode=mode, st_uid=uid)):
                with self.assertRaisesRegex(RuntimeError, 'non protetto'):
                    recovery.trusted_bytes(self.root / 'receipt.json')

    @unittest.skipUnless(shutil.which('node'), 'Node is required for the isolated Plasma script model')
    def test_actual_inverse_script_keeps_personal_panels_and_pins_and_is_idempotent(self):
        script = self.root / 'inverse.js'
        script.write_text(recovery.INVERSE_LAYOUT)
        subprocess.run(['node', str(BASE / 'tests/layout-migration-rc4-test.js'),
                        str(BASE / 'share/aether/desktop/rc4-layout.js'), str(script)],
                       check=True, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    unittest.main(verbosity=2)
