#!/usr/bin/env python3
"""Exercise the real login shell helper when the first theme apply fails.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]


class SessionStartTests(unittest.TestCase):
    def run_start(self, *, service_available: bool):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            log = root / 'calls'
            commands = {
                'aether-appearance': 'printf "appearance\\n" >> "$QA_CALLS"\nexit 1\n',
                'aether-desktop-migrate': 'printf "fallback-migration\\n" >> "$QA_CALLS"\n',
                'systemctl': ('printf "systemctl %s\\n" "$*" >> "$QA_CALLS"\n'
                              'case "$*" in *aether-desktop-migration.service*|*aether-appearance.service*) exit '
                              + ('0' if service_available else '1') + ';; esac\n'),
            }
            for name, body in commands.items():
                path = root / name
                path.write_text('#!/bin/sh\n' + body)
                path.chmod(0o755)
            # Only redirect fixed executable paths into the isolated harness;
            # execute the production shell flow with real subprocess failures.
            script = (BASE / 'bin/aether-session-start').read_text()
            for name in ('aether-appearance', 'aether-desktop-migrate'):
                script = script.replace('/usr/bin/' + name, str(root / name))
            result = subprocess.run(['/bin/sh', '-c', script], text=True,
                                    capture_output=True, timeout=5,
                                    env={**os.environ, 'PATH': str(root) + ':/usr/bin:/bin',
                                         'QA_CALLS': str(log)})
            self.assertEqual(result.returncode, 0, result.stderr)
            if not service_available:
                self.assertIn('applicazione iniziale del tema rinviata', result.stderr)
            return log.read_text().splitlines()

    def test_theme_failure_still_starts_retried_migration_service(self):
        calls = self.run_start(service_available=True)
        self.assertIn('systemctl --user start aether-appearance.path', calls)
        self.assertIn('systemctl --user start --no-block aether-appearance.service', calls)
        self.assertNotIn('appearance', calls)
        self.assertIn('systemctl --user start --no-block aether-desktop-migration.service', calls)
        self.assertNotIn('fallback-migration', calls)

    def test_theme_failure_still_runs_fallback_when_user_manager_unavailable(self):
        calls = self.run_start(service_available=False)
        self.assertEqual(calls[-1], 'fallback-migration')


if __name__ == '__main__':
    unittest.main()
