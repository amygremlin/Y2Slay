import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
import sys
BASE=Path(__file__).resolve().parents[1]
SHARE=BASE/'overlay/usr/share/y2slay'
sys.path.insert(0,str(SHARE))
import rtc_alarm as alarm


class Fake:
    def __init__(self, event=0x1a0, elapsed=8, cleanup_fail=False):
        self.t=0; self.value=''; self.writes=[]; self.irq=event; self.elapsed=elapsed;self.cleanup_fail=cleanup_fail
        self.boot='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
    def sample(self):
        return {'rtc_epoch':1796155200+int(self.t),'system_epoch':1796155200+int(self.t),'boot_id':self.boot}
    def alarm(self): return self.value
    def set_alarm(self,n):
        self.writes.append(n)
        if n==0 and self.cleanup_fail: raise OSError('clear failed')
        self.value=str(n) if n else ''
    def event(self,timeout):
        if timeout==0:return None
        self.t+=self.elapsed if self.irq is not None else timeout
        return self.irq
    def mono(self):return self.t


class AlarmTests(unittest.TestCase):
    def test_success_and_cleanup(self):
        d=Fake(); r=alarm.run_trial(d,d.mono)
        self.assertEqual(r['status'],'awake-alarm-evidence-pass');self.assertEqual(r['cleanup'],'confirmed-empty')
        self.assertEqual(d.writes,[1796155208,0]);self.assertFalse(r['suspend_tested']);self.assertFalse(r['pet_trust_changed'])
    def test_timeout_and_non_alarm_event(self):
        for e in (None,0x190,0xa0):
            d=Fake(e);r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.writes[-1],0)
    def test_early_irq(self):
        d=Fake(elapsed=1);r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.value,'')
    def test_cleanup_failure_blocks_pass(self):
        d=Fake(cleanup_fail=True);r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(r['cleanup'],'unverified')
    def test_existing_alarm_not_changed(self):
        d=Fake();d.value='123';r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.writes,[])
    def test_stale_event_blocks_arm(self):
        d=Fake();d.event=lambda _:0x1a0;r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.writes,[])
    def test_interrupted_after_arm(self):
        d=Fake()
        def event(s):
            if s:raise KeyboardInterrupt()
        d.event=event;r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.value,'')
    def test_external_alarm_not_cleared(self):
        d=Fake()
        def event(s):
            if s:d.value='1796159999';d.t+=s
        d.event=event;r=alarm.run_trial(d,d.mono);self.assertEqual(r['status'],'failed');self.assertEqual(d.value,'1796159999');self.assertEqual(r['cleanup'],'unverified')
    def test_preflight(self):
        s=dict(Fake().sample(),rtc_name='jz4740-rtc 10003000.rtc',wakealarm='',wakeup='enabled');args=(b'ylm,rg280v\0',False,True)
        alarm.preflight(s,*args)
        for update in ({'rtc_epoch':76730},{'system_epoch':0},{'wakealarm':None},{'wakealarm':'123'},{'wakeup':'disabled'},{'boot_id':None}):
            with self.subTest(update=update),self.assertRaises(ValueError):alarm.preflight(dict(s,**update),*args)
        for a in ((args[0],True,True),(b'other',False,True),(args[0],False,False)):
            with self.assertRaises(ValueError):alarm.preflight(s,*a)
    def test_marker_consumed_and_blockers(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'Y2slay';p.mkdir();req=p/alarm.REQUEST;req.write_bytes(alarm.PAYLOAD)
            for name in alarm.BLOCKERS:
                block=p/name;block.touch()
                with self.assertRaises(ValueError):alarm.consume(p)
                block.unlink();self.assertTrue(req.exists())
            alarm.consume(p);self.assertFalse(req.exists())
    def test_bad_marker_and_link(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);req=p/alarm.REQUEST;req.write_bytes(b'wrong')
            with self.assertRaises(ValueError):alarm.consume(p)
            req.unlink();other=p/'other';other.write_bytes(alarm.PAYLOAD);req.symlink_to(other)
            with self.assertRaises(OSError):alarm.consume(p)
            req.unlink();os.link(other,req)
            with self.assertRaises(ValueError):alarm.consume(p)
    def test_integration_is_opt_in(self):
        init=(BASE/'overlay/etc/init.d/S98y2slay-status').read_text();self.assertIn('TEST-RTC-ALARM-ONCE.txt',init);self.assertIn('python3 -I /usr/share/y2slay/rtc_alarm.py',init)
        self.assertNotIn('rtc_alarm', (SHARE/'shell.sh').read_text());self.assertNotIn('rtc_alarm', (SHARE/'pet-service.py').read_text())
        self.assertIn('rtc_alarm.py',(BASE/'scripts/build-rootfs.sh').read_text())
        self.assertIn('y2slay-rtc-alarm.json',(SHARE/'developer-link.py').read_text())

class HostEvidenceTests(unittest.TestCase):
    def test_prepare_requires_retention(self):
        from test_rtc_foundation import host, RetentionTests
        a=RetentionTests().report(1796155200,'a'*8+'-aaaa-aaaa-aaaa-'+'a'*12,90)
        b=RetentionTests().report(1796155400,'b'*8+'-bbbb-bbbb-bbbb-'+'b'*12,20)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/alarm.REQUEST
            with self.assertRaises(ValueError):host.prepare_alarm(p,a,b,False)
            self.assertFalse(p.exists());host.prepare_alarm(p,a,b,True);self.assertEqual(p.read_bytes(),alarm.PAYLOAD)
    def test_inspect_requires_same_boot_and_empty_alarm(self):
        import json
        from test_rtc_foundation import host, RetentionTests
        d=Fake();r=alarm.run_trial(d,d.mono)
        live=RetentionTests().report(1796155220,d.boot,90)
        live['data']['rtc']['wakealarm']='';live['data']['rtc_alarm']=json.dumps(r)
        self.assertEqual(host.inspect_alarm(live)['status'],'awake-alarm-evidence-pass')
        live['data']['rtc']['wakealarm']='123'
        with self.assertRaises(ValueError):host.inspect_alarm(live)
        live['data']['rtc']['wakealarm']='';r['after']['boot_id']='wrong';live['data']['rtc_alarm']=json.dumps(r)
        with self.assertRaises(ValueError):host.inspect_alarm(live)
