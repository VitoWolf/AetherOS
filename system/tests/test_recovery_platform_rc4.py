"""A downgrade retains a usable greeter and preserves customized branding."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('aether_recovery_platform', Path(__file__).parents[1] / 'aether_recovery.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class PlatformRecoveryTests(unittest.TestCase):
    def test_exact_rc4_settings_restore_after_theme_removed(self):
        original = (b'[Theme]\nCurrent=breeze\nCursorTheme=breeze_cursors\n'
                    b'[General]\nNumlock=none\n[Autologin]\nSession=plasma.desktop\nRelogin=false\n')
        issue = 'Aether OS 1.0.0-rc.4 — based on Debian 13\\n\\l\n'.encode()
        record = {'from_version': '1.0.0~rc3', 'to_version': '1.0.0~rc4'}
        with patch.object(guard.Path, 'is_file', return_value=False), \
                patch.object(guard, 'read_safe', side_effect=lambda path, limit: issue if str(path) == '/etc/issue' else original.replace(b'Current=breeze\n', b'Current=aether\n')), \
                patch.object(guard, 'atomic_bytes') as write:
            guard.finish_platform_rollback(record)
        self.assertEqual(write.call_count, 2)
        self.assertEqual(write.call_args_list[0].args[1], original)
        self.assertIn(b'rc.3', write.call_args_list[1].args[1])

    def test_custom_content_preserved(self):
        record = {'from_version': '1.0.0~rc3', 'to_version': '1.0.0~rc4'}
        with patch.object(guard.Path, 'is_file', return_value=False), \
                patch.object(guard, 'read_safe', return_value=b'Administrator settings'), \
                patch.object(guard, 'atomic_bytes') as write:
            guard.finish_platform_rollback(record)
        write.assert_not_called()

    def test_linked_or_unreadable_branding_preserved(self):
        record = {'from_version': '1.0.0~rc3', 'to_version': '1.0.0~rc4'}
        with patch.object(guard.Path, 'is_file', return_value=False), \
                patch.object(guard, 'read_safe', side_effect=guard.RecoveryError('Unsafe file')), \
                patch.object(guard, 'atomic_bytes') as write:
            guard.finish_platform_rollback(record)
        write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
