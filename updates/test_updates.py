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
if __name__=="__main__":unittest.main(verbosity=2)
