import importlib.util
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
import sys
BASE=Path(__file__).resolve().parents[1]
SHARE=BASE/'overlay/usr/share/y2slay'
sys.path.insert(0,str(SHARE))
import rtc_setup as rtc
spec=importlib.util.spec_from_file_location('rtc_check',BASE/'tools/rtc-check.py'); host=importlib.util.module_from_spec(spec);spec.loader.exec_module(host)

class RTCSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'Y2slay';self.root.mkdir();self.req=self.root/rtc.REQUEST
        self.raw=b'SET-RTC 2026-12-01T20:00:00Z\n';self.value=rtc.parse_request(self.raw)
    def tearDown(self):self.tmp.cleanup()
    def test_parse_and_consume_once(self):
        self.req.write_bytes(self.raw);self.assertEqual(rtc.consume(self.root),self.value);self.assertFalse(self.req.exists())
        with self.assertRaises(FileNotFoundError):rtc.consume(self.root)
    def test_malformed_requests(self):
        for raw in [b'SET-RTC 2026-02-30T20:00:00Z\n',self.raw+b'anything',b'SET-RTC 1970-01-01T00:00:00Z\n',b'SET-RTC 2039-01-01T00:00:00Z\n',b'$(id)',self.raw[:-1]]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):rtc.parse_request(raw)
    def test_symlink_hardlink_fifo_rejected(self):
        outside=Path(self.tmp.name)/'outside';outside.write_bytes(self.raw)
        self.req.symlink_to(outside)
        with self.assertRaises(OSError):rtc.consume(self.root)
        self.req.unlink();os.link(outside,self.req)
        with self.assertRaises(ValueError):rtc.consume(self.root)
        self.req.unlink();os.mkfifo(self.req)
        with self.assertRaises(ValueError):rtc.consume(self.root)
        self.assertEqual(outside.read_bytes(),self.raw)
    def test_reject_symlink_directory_and_trusted_pet(self):
        self.req.write_bytes(self.raw);marker=self.root/'RTC-VERIFIED.txt';marker.touch()
        with self.assertRaisesRegex(ValueError,'trust'):rtc.consume(self.root)
        marker.unlink();(self.root/'RECOVERY.txt').touch()
        with self.assertRaisesRegex(ValueError,'Recovery'):rtc.consume(self.root)
        (self.root/'RECOVERY.txt').unlink();alias=self.root.parent/'alias';alias.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(OSError):rtc.consume(alias)
        self.assertTrue(self.req.exists())
    def test_preflight_refuses_unverified_board_alarm_and_plausible_clock(self):
        s={'rtc_name':'jz4740-rtc 10003000.rtc','wakealarm':'','rtc_epoch':76730,'system_epoch':76730}
        args=(b'ylm,rg280v\0','hwclock\n',True);rtc.preflight(s,*args)
        for update in [{'wakealarm':'1234'},{'wakealarm':None},{'rtc_epoch':self.value},{'system_epoch':self.value},{'rtc_epoch':None}]:
            with self.subTest(update=update), self.assertRaises(ValueError):rtc.preflight(dict(s,**update),*args)
        for a in [(b'other\0','hwclock\n',True),(args[0],'date\n',True),(args[0],args[1],False)]:
            with self.assertRaises(ValueError):rtc.preflight(s,*a)
    def test_initialize_readback_and_wall_restore(self):
        state={'system_epoch':76730,'rtc_epoch':76730};writes=[]
        def set_wall(v):writes.append(v);state['system_epoch']=int(v)
        def write():state['rtc_epoch']=state['system_epoch']
        result=rtc.initialize(self.value,lambda:dict(state),set_wall,write,lambda:0)
        self.assertEqual(result['status'],'initialized-not-verified');self.assertEqual(writes,[self.value])
        state.update(system_epoch=76730,rtc_epoch=76730);writes.clear()
        with self.assertRaisesRegex(RuntimeError,'readback'):rtc.initialize(self.value,lambda:dict(state),set_wall,lambda:None,lambda:0)
        self.assertEqual(writes,[self.value,76730])
    def test_snapshot_missing_sensors_and_real_fields(self):
        sysfs=self.root/'sys';proc=self.root/'proc';r=sysfs/'class/rtc/rtc0';r.mkdir(parents=True);proc.mkdir()
        self.assertIsNone(rtc.snapshot(sysfs,proc)['rtc_epoch']);(r/'since_epoch').write_text('76730\n');(proc/'uptime').write_text('8.86 1.36\n')
        s=rtc.snapshot(sysfs,proc);self.assertEqual(s['rtc_epoch'],76730);self.assertEqual(s['uptime_seconds'],8.86)
    def test_boot_guard_and_no_suspend_or_pet_trust_changes(self):
        init=(BASE/'overlay/etc/init.d/S98y2slay-status').read_text();self.assertIn('SET-RTC-ONCE.txt',init);self.assertIn('python3 -I',init);self.assertLess(init.index('rtc_setup.py'),init.index('start-stop-daemon'))
        self.assertNotIn('rtc_setup', (SHARE/'pet-service.py').read_text());self.assertNotIn('rtc_setup', (SHARE/'shell.sh').read_text())
        self.assertNotIn('write_text', (SHARE/'rtc_setup.py').read_text())

class RetentionTests(unittest.TestCase):
    def report(self,start,boot,uptime,rtc_epoch=None,setup=None):
        ep=start+2 if rtc_epoch is None else rtc_epoch
        return {'ok':True,'action':'power','host_capture':{'start_epoch':start,'end_epoch':start+4},'data':{'rtc':{'boot_id':boot,'rtc_name':'jz4740-rtc','rtc_epoch':ep,'system_epoch':ep,'uptime_seconds':uptime,'hctosys':'1'},'rtc_setup':setup}}
    def test_prepared_marker_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/rtc.REQUEST;host.create_request(p,60,1796155200);self.assertEqual(rtc.parse_request(p.read_bytes()),1796155260)
            with self.assertRaises(FileExistsError):host.create_request(p,60,1796155200)
    def test_retention_requires_distinct_boot_and_elapsed_time(self):
        a=self.report(1796155200,'a'*8+'-aaaa-aaaa-aaaa-'+'a'*12,90,setup='initialized');b=self.report(1796155400,'b'*8+'-bbbb-bbbb-bbbb-'+'b'*12,20)
        self.assertEqual(host.compare(a,b,True)['status'],'retention-evidence-pass')
        with self.assertRaises(ValueError):host.compare(a,b,False)
        with self.assertRaises(ValueError):host.compare(a,a,True)
        b['data']['rtc_setup']='initialized'
        with self.assertRaises(ValueError):host.compare(a,b,True)
        b['data']['rtc_setup']=None;b['data']['rtc']['rtc_epoch']-=60;b['data']['rtc']['system_epoch']-=60
        with self.assertRaises(ValueError):host.compare(a,b,True)
    def test_capture_uncertainty_and_no_reboot_interval(self):
        a=self.report(1796155200,'a'*8+'-aaaa-aaaa-aaaa-'+'a'*12,90);b=self.report(1796155250,'b'*8+'-bbbb-bbbb-bbbb-'+'b'*12,20)
        with self.assertRaises(ValueError):host.compare(a,b,True)
        a['host_capture']['end_epoch']+=30
        with self.assertRaises(ValueError):host.extract(a)
