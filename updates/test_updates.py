#!/usr/bin/env python3
import importlib.machinery,importlib.util,pathlib,unittest,py_compile,tempfile,subprocess
here=pathlib.Path(__file__).parent
loader=importlib.machinery.SourceFileLoader("admin",str(here/"aether-update-admin"))
spec=importlib.util.spec_from_loader(loader.name,loader);m=importlib.util.module_from_spec(spec);loader.exec_module(m)
class Tests(unittest.TestCase):
    def test_https(self):self.assertEqual(m.validate_url("https://vitowolf.github.io/AetherOS/"),"https://vitowolf.github.io/AetherOS")
    def test_reject_injection(self):
        for url in ["http://x","https://x/a\nSuites: evil","https://user:pass@x","https://x/?x=1","file:///tmp/x","https://x/ a"]:
            with self.subTest(url=url),self.assertRaises(ValueError):m.validate_url(url)
    def test_source(self):
        s=m.source_text({"url":"https://example.org/repo","channel":"preview"})
        self.assertIn("Signed-By: /usr/share/keyrings/aether-release.gpg\n",s)
        self.assertIn("Architectures: amd64\n",s);self.assertNotIn("Trusted: yes",s)
    def test_syntax(self):
        for name in ["aether-update-ui","aether-update-admin","make-repository.py"]:
            with tempfile.TemporaryDirectory() as d:py_compile.compile(str(here/name),cfile=d+"/code.pyc",doraise=True)
    def test_channel(self):
        with self.assertRaises(ValueError):m.switch_channel("bad\n")
    def test_apt_security(self):
        self.assertIn("APT::Get::AllowUnauthenticated=false",m.APT);self.assertIn("Acquire::AllowInsecureRepositories=false",m.APT)

# Additional administration regressions (also discovered by unittest).
from unittest import mock
import contextlib

class AdminRegressionTests(unittest.TestCase):
    def test_package_install_blocks_sleep_and_keeps_environment_fixed(self):
        with mock.patch.object(m.subprocess,'run') as command:
            m.run(m.APT+['--assume-yes','--no-remove','install','ffmpeg'])
        argv=command.call_args.args[0]
        self.assertEqual(argv[0],'/usr/bin/systemd-inhibit')
        self.assertIn('--what=sleep:shutdown',argv)
        self.assertEqual(command.call_args.kwargs['env']['NEEDRESTART_MODE'],'l')
        self.assertNotIn('APT_CONFIG',command.call_args.kwargs['env'])
    def test_channel_failure_restores_source_and_keeps_state(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            with mock.patch.object(m,'SOURCE',root/'source'), mock.patch.object(m,'STATE',root/'state'), \
                 mock.patch.object(m,'maintenance_lock',contextlib.nullcontext), \
                 mock.patch.object(m,'remote',return_value={'url':'https://example.org','channel':'preview','fingerprint':'A'*40}), \
                 mock.patch.object(m,'run',side_effect=subprocess.CalledProcessError(100,['apt-get'])):
                m.STATE.write_text('original-state')
                with self.assertRaises(subprocess.CalledProcessError):m.switch_channel('stable')
                self.assertIn('Suites: preview',m.SOURCE.read_text())
                self.assertEqual(m.STATE.read_text(),'original-state')
    def test_mesa_does_not_require_steam_candidate(self):
        with mock.patch.object(m,'run') as command:
            m.prepare(require_steam=False)
        self.assertEqual(len(command.call_args_list),2)
        self.assertFalse(any('apt-cache' in str(x) for x in command.call_args_list))
    def test_preflight_blocks_package_mutation(self):
        response=mock.Mock(stdout='{"allowed":false,"blockers":["Low battery"]}')
        with mock.patch.object(m,'run',return_value=response) as command:
            with self.assertRaisesRegex(ValueError,'Low battery'):m.install_pkgs(['ffmpeg'])
        self.assertEqual(len(command.call_args_list),1)
    def test_foreign_reboot_is_not_cancelled(self):
        with mock.patch.object(m,'scheduled_reboot',return_value=None),mock.patch.object(m,'run') as command:
            with self.assertRaises(ValueError):m.cancel_reboot()
            command.assert_not_called()
    def test_reboot_delay_allowlist(self):
        for value in ('0','-1','1','360','15;reboot','15\n'):
            with self.subTest(value=value), self.assertRaises(ValueError):m.schedule_reboot(value)
    def test_remote_requires_matching_source(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            with mock.patch.object(m,'SOURCE',root/'source'),mock.patch.object(m,'STATE',root/'state'),mock.patch.object(m,'KEY',root/'key'):
                data={'url':'https://example.org','channel':'preview','fingerprint':'A'*40}
                m.STATE.write_text(__import__('json').dumps(data));m.KEY.write_bytes(b'public-key')
                self.assertIsNone(m.remote())
                m.SOURCE.write_text('Trusted: yes\n')
                with self.assertRaises(ValueError):m.remote()
                m.SOURCE.write_text(m.source_text(data))
                self.assertEqual(m.remote()['channel'],'preview')

if __name__=="__main__":unittest.main(verbosity=2)
