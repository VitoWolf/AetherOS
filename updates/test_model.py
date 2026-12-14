#!/usr/bin/env python3
import json, unittest
import update_model as m

class ModelTests(unittest.TestCase):
    def event(self, **kw):
        d={'schema_version':1,'type':'progress','phase':'install','percent':42.5,'source':'APT::Status-Fd','message':'Installing','package':'aether-control'}
        d.update(kw)
        return d
    def test_fragmented_real_progress(self):
        decoder=m.ProgressDecoder()
        packet=('APT notice\n'+m.PROGRESS_PREFIX+json.dumps(self.event())+'\n').encode()
        events, logs=decoder.feed(packet[:29])
        self.assertEqual(logs,['APT notice']);self.assertEqual(events,[])
        events, logs=decoder.feed(packet[29:])
        self.assertEqual(events[0]['percent'],42.5);self.assertEqual(logs,[])
    def test_no_invented_percentage(self):
        for invalid in [self.event(percent=True),self.event(percent=float('nan')),self.event(percent=float('inf')),
                        self.event(percent=-1),self.event(percent=101),self.event(percent=10**1000),
                        self.event(source='aether'),self.event(phase='preflight')]:
            with self.subTest(invalid=invalid):self.assertIsNone(m.validate_progress(invalid))
        self.assertIsNone(m.validate_progress([]))
        self.assertIsNone(m.validate_progress({'phase':'install'}))
    def test_indeterminate_phase(self):
        self.assertIsNone(m.validate_progress(self.event(type='phase',phase='verify',percent=None,source='aether'))['percent'])
    def test_logs_not_lost_and_bounded(self):
        d=m.ProgressDecoder()
        events,logs=d.feed(b'partial error',final=True)
        self.assertEqual(logs,['partial error']);self.assertFalse(d.pending)
        events,logs=d.feed(b'x'*100000)
        self.assertLessEqual(len(logs[0]),8192);self.assertFalse(d.pending)
    def test_package_payload(self):
        rows=m.package_rows({'packages':[{'name':'libglx-mesa0:i386','installed':'1.0','candidate':'1.1','download_bytes':1024}]})
        self.assertEqual(rows[0]['download_bytes'],1024)
        for data in ({}, {'packages':'bad'}, {'packages':[{}]}, {'packages':[{'name':'foo; rm -rf /'}]},
                     {'packages':[{'name':'foo','candidate':'x\n'}]}):
            with self.assertRaises(ValueError):m.package_rows(data)
    def test_sizes_and_unknown_restart(self):
        self.assertEqual(m.format_bytes(1024),'1.0 KiB')
        for size in (True,-1,None,float('nan'),10**1000):self.assertEqual(m.format_bytes(size),'—')
        self.assertEqual(m.restart_info(None)['level'],'unknown')
        self.assertEqual(m.restart_info({'level':'safe'})['level'],'unknown')
        self.assertIsNone(m.restart_info({'level':'unknown','required':None})['required'])
    def test_json_requires_object_and_size_limit(self):
        for data in (b'null',b'[]',b'error',b'{',b'x'*(m.MAX_OUTPUT+1)):
            with self.assertRaises(ValueError):m.json_object(data)

if __name__=='__main__':unittest.main(verbosity=2)
