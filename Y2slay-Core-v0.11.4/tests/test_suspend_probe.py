import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from test_rtc_foundation import BASE, SHARE
import test_rtc_foundation
from test_rtc_alarm import Fake
import rtc_alarm
import suspend_probe

spec=importlib.util.spec_from_file_location('suspend_check',BASE/'tools/suspend-check.py')
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)


class ProbeTests(unittest.TestCase):
    def test_inventory_reads_only_fixed_fields(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);sys=root/'sys';proc=root/'proc';dev=root/'dev'
            def put(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(v)
            put(sys/'power/state','freeze mem\n');put(sys/'power/wakeup_count','9');put(sys/'power/suspend_stats/success','2')
            put(sys/'class/watchdog/watchdog0/state','active');put(sys/'class/wakeup/wakeup0/name','rtc0')
            put(proc/'device-tree/compatible','ylm,rg280v\0');put(proc/'sys/kernel/random/boot_id',Fake().boot)
            put(dev/'watchdog0','fake device')
            original=suspend_probe.read
            def read(p,*a):
                if p==sys/'power/wakeup_count':raise AssertionError('potentially blocking read')
                return original(p,*a)
            with patch.object(suspend_probe,'read',side_effect=read):
                p=suspend_probe.inventory(sys,proc,dev,lambda c:15 if c==time.CLOCK_BOOTTIME else 10)
            self.assertEqual(p['watchdogs']['watchdog0']['state'],'active');self.assertEqual(p['wake_sources']['wakeup0']['name'],'rtc0')
            self.assertEqual(p['clocks']['boottime'],15);self.assertTrue(p['wakeup_count_present']);self.assertFalse(p['writes_performed'])
            self.assertEqual((sys/'power/wakeup_count').read_text(),'9')
            self.assertIsNone(p['suspend_stats']['fail'])
    def test_missing_clocks(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            def fail(_):raise OSError('unavailable')
            r=suspend_probe.inventory(p,p,p,fail)
            self.assertIsNone(r['clocks']);self.assertIsNone(r['state']);self.assertFalse(r['wakeup_count_present'])
    def test_no_boot_or_power_integration(self):
        for p in [BASE/'overlay/etc/init.d/S98y2slay-status',BASE/'overlay/usr/sbin/y2slay-session',SHARE/'shell.sh',SHARE/'pet-service.py']:
            self.assertNotIn('suspend_probe',p.read_text())
        self.assertIn('suspend_probe.py',(BASE/'scripts/build-rootfs.sh').read_text())
        self.assertIn("groups['suspend_probe']",(SHARE/'developer-link.py').read_text())


class EvidenceTests(unittest.TestCase):
    def report(self,start,bid,up,offset=0,success=0,fail=0):
        r=test_rtc_foundation.RetentionTests().report(start,bid,up);r['data']['rtc'].update(wakealarm='',wakeup='enabled')
        r['data']['suspend_probe']={'schema':1,'boot_id':bid,'board':'ylm,rg280v\0','writes_performed':False,'state':'freeze mem','pm_test':'[none] freezer','wakeup_count_present':True,'watchdogs':{},'watchdog_nodes':[],'wake_sources':{'wakeup0':{'name':'rtc0'}},'clocks':{'monotonic_before':up-offset,'monotonic_after':up-offset+0.01,'boottime':up},'suspend_stats':{'success':str(success),'fail':str(fail)}}
        return r
    def evidence(self):
        d=Fake();r=rtc_alarm.run_trial(d,d.mono)
        a=self.report(1796154800,'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',90)
        b=self.report(1796155000,'cccccccc-cccc-cccc-cccc-cccccccccccc',20)
        c=self.report(1796155220,d.boot,90);c['data']['rtc_alarm']=json.dumps(r)
        return a,b,c
    def test_readiness_is_never_authorization(self):
        a,b,c=self.evidence();r=check.readiness(a,b,c,True)
        self.assertEqual(r['status'],'candidate-for-engineering-review');self.assertFalse(r['suspend_authorized']);self.assertFalse(r['deep_sleep_authorized'])
        with self.assertRaises(ValueError):check.readiness(a,b,c,False)
    def test_watchdog_and_missing_interfaces_block(self):
        a,b,c=self.evidence();p=c['data']['suspend_probe'];p.update(watchdogs={'watchdog0':{'state':'active'}},state='mem',wakeup_count_present=False,pm_test='none [freezer]',wake_sources={})
        r=check.readiness(a,b,c,True);self.assertEqual(r['status'],'blocked');self.assertEqual(len(r['blockers']),5)
    def test_unknown_watchdog_blocks(self):
        a,b,c=self.evidence();c['data']['suspend_probe']['watchdog_nodes']=['watchdog0'];self.assertEqual(check.readiness(a,b,c,True)['status'],'blocked')
    def test_missing_stats_block(self):
        a,b,c=self.evidence();c['data']['suspend_probe']['suspend_stats']['success']=None;self.assertEqual(check.readiness(a,b,c,True)['status'],'blocked')
    def test_same_boot_sleep_observed_not_wake_proof(self):
        a=self.report(1796155200,Fake().boot,100);b=self.report(1796155220,Fake().boot,120,8,1)
        r=check.compare_suspend(a,b);self.assertEqual(r['status'],'one-suspend-observed');self.assertAlmostEqual(r['sleep_seconds_bounds'][0],7.99);self.assertFalse(r['rtc_wake_verified'])
    def test_inconclusive_or_bad_counters(self):
        a=self.report(1796155200,Fake().boot,100);b=self.report(1796155220,Fake().boot,120,0,1)
        self.assertEqual(check.compare_suspend(a,b)['status'],'inconclusive')
        b=self.report(1796155220,Fake().boot,120,8,1,1);self.assertEqual(check.compare_suspend(a,b)['status'],'inconclusive')
        b['data']['suspend_probe']['suspend_stats']['success']='-1'
        with self.assertRaises(ValueError):check.compare_suspend(a,b)
    def test_mismatched_board_boot_or_clock(self):
        a=self.report(1796155200,Fake().boot,100);b=self.report(1796155220,Fake().boot,120,8,1)
        for key,val in [('board','other'),('boot_id','wrong'),('clocks',{'monotonic_before':0,'monotonic_after':2,'boottime':8})]:
            c=copy.deepcopy(b);c['data']['suspend_probe'][key]=val
            with self.assertRaises(ValueError):check.compare_suspend(a,c)
    def test_rejects_implausible_delta_and_overlapping_captures(self):
        a=self.report(1796155200,Fake().boot,100);b=self.report(1796155220,Fake().boot,120,30,1)
        with self.assertRaises(ValueError):check.compare_suspend(a,b)
        b=self.report(1796155202,Fake().boot,102,1,1)
        with self.assertRaises(ValueError):check.compare_suspend(a,b)
