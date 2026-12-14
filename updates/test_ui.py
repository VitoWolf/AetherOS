#!/usr/bin/env python3
"""Exercise the actual Qt event loop and real QProcess completion/error paths."""
import importlib.machinery,importlib.util,json,os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from PyQt6.QtWidgets import QApplication,QMessageBox
from PyQt6.QtCore import QEventLoop,QTimer

loader=importlib.machinery.SourceFileLoader('update_ui',str(Path(__file__).with_name('aether-update-ui')))
spec=importlib.util.spec_from_loader(loader.name,loader)
ui=importlib.util.module_from_spec(spec);loader.exec_module(ui)
app=QApplication.instance() or QApplication([])

class UiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.helper=Path(self.temp.name)/'helper.py'
        self.helper.write_text('''#!/usr/bin/python3
import json,sys
mode=sys.argv[1]
if mode=='status':
 print(json.dumps({'version':'1.0.0~rc3','remote':None,'release':{'os':{'version_id':'1.0.0-rc.3'},'components':[]},'preflight':{'allowed':True,'available_gib':10,'blockers':[],'warnings':[]},'restart':{'level':'session','reasons':[]},'history':{'items':[]}}))
elif mode=='refresh':
 print('AETHER_PROGRESS '+json.dumps({'schema_version':1,'type':'phase','phase':'refresh','percent':None,'source':'aether','message':'Refreshing'}),file=sys.stderr)
 print(json.dumps({'ok':True}))
elif mode=='check-updates':
 print(json.dumps({'packages':[{'name':'aether-control','installed':'1.0.0~rc1','candidate':'1.0.0~rc3','download_bytes':1024}],'download_bytes':1024}))
elif mode=='bad-json':print('not JSON')
elif mode=='failure':print('Actual package failure',file=sys.stderr);sys.exit(23)
else:print(json.dumps({'ok':True}))
''')
        self.helper.chmod(0o755)
        self.pkexec=Path(self.temp.name)/'pkexec'
        self.pkexec.write_text('#!/bin/sh\nexec "$@"\n');self.pkexec.chmod(0o755)
        self.patchers=[patch.object(ui,'SYSTEM',str(self.helper)),patch.object(ui,'ADMIN',str(self.helper)),patch.object(ui,'PKEXEC',str(self.pkexec))]
        for p in self.patchers:p.start()
        self.window=ui.Center()
        self.drain(lambda:self.window.system_state.get('preflight',{}).get('allowed') is True)
    def tearDown(self):
        self.window.close()
        self.drain(lambda:all(r.done for r in self.window.requests))
        self.window.deleteLater();app.processEvents()
        for p in self.patchers:p.stop()
        self.temp.cleanup()
    def drain(self,condition,seconds=5):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            app.processEvents()
            if condition():return
            time.sleep(.005)
        self.fail('Qt request did not complete')
    def test_refresh_chains_to_packages(self):
        self.assertFalse(self.window.install_button.isEnabled())
        self.window.start('refresh',True)
        self.assertTrue(self.window.busy)
        self.drain(lambda:not self.window.busy)
        self.assertEqual(self.window.package_table.rowCount(),1)
        self.assertTrue(self.window.install_button.isEnabled())
        self.assertEqual(self.window.action,'check-updates')
        self.assertEqual(self.window.progress.value(),100)
    def test_nonzero_never_reports_success(self):
        self.window.start('failure',True)
        self.drain(lambda:not self.window.busy)
        self.assertIn('23',self.window.summary.text())
        self.assertIn('Actual package failure',self.window.log.toPlainText())
        self.assertEqual(self.window.progress.value(),0)
    def test_invalid_json_never_reports_success(self):
        self.window.start('bad-json',True)
        self.drain(lambda:not self.window.busy)
        self.assertIn('non verificabile',self.window.summary.text())
        self.assertEqual(self.window.progress.value(),0)
    def test_failed_to_start_releases_busy(self):
        ui.PKEXEC=str(Path(self.temp.name)/'missing')
        self.window.start('upgrade',True)
        self.drain(lambda:not self.window.busy)
        self.assertIn('Impossibile avviare',self.window.summary.text())
    def test_close_guard_includes_queued_transition(self):
        class Event:
            ignored=False
            def ignore(self):self.ignored=True
            def accept(self):self.ignored=False
        e=Event();self.window.busy=True
        with patch.object(QMessageBox,'information'):self.window.closeEvent(e)
        self.assertTrue(e.ignored)
        self.window.busy=False
    def test_preflight_block_disables_install(self):
        self.window.packages=[{'name':'test'}]
        self.window.system_state={'preflight':{'allowed':False}}
        self.window.sync_buttons()
        self.assertFalse(self.window.install_button.isEnabled())

if __name__=='__main__':unittest.main(verbosity=2)
