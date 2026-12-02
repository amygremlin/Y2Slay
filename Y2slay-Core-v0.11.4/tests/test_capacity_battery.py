import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from test_shell import BASE
import test_system_settings


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

share=BASE/'overlay/usr/share/y2slay'
storage=load('storage_status',share/'storage-status.py')
battery=load('battery_sample',share/'battery_sample.py')
collector=load('battery_samples',BASE/'tools/battery-samples.py')

class CapacityBatteryTests(unittest.TestCase):
    def test_capacity_uses_unprivileged_available_blocks(self):
        with patch.object(storage.os,'statvfs',return_value=SimpleNamespace(f_blocks=1000,f_bavail=300,f_bfree=400,f_frsize=4096)):
            self.assertEqual(storage.capacity('.'),(4096000,1228800))
    def test_capacity_invalid_and_zero_free(self):
        for total,free in [(0,0),(5,6),(5,-1)]:
            with patch.object(storage.os,'statvfs',return_value=SimpleNamespace(f_blocks=total,f_bavail=free,f_frsize=4096)), self.assertRaises(ValueError):storage.capacity('.')
        with patch.object(storage.os,'statvfs',return_value=SimpleNamespace(f_blocks=5,f_bavail=0,f_frsize=4096)):
            self.assertEqual(storage.capacity('.'),(20480,0))
    def test_voltage_only_hardware_does_not_invent_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp);d=r/'sys/class/power_supply/jz-battery';d.mkdir(parents=True);(d/'voltage_now').write_text('4161000\n')
            p=r/'proc';p.mkdir();(p/'uptime').write_text('8.86 1.36\n')
            sample=battery.sample(r/'sys',p);self.assertEqual(sample['voltage_uv'],4161000);self.assertEqual(sample['uptime_s'],8.86)
            for k in ('capacity_percent','status','current_ua','charge_now_uah','charge_full_uah'):self.assertIsNone(sample[k])
            (d/'type').write_text('Battery');(d/'capacity').write_text('0');(d/'status').write_text('Discharging')
            sample=battery.sample(r/'sys',p);self.assertEqual(sample['capacity_percent'],0);self.assertEqual(sample['status'],'Discharging')
            (d/'voltage_now').write_text('4161');self.assertIsNone(battery.sample(r/'sys',p)['voltage_uv'])
    def test_report_collector_preserves_unknowns_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp);boot='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
            def report(name,t,v):
                p=r/name;p.write_text(json.dumps({'ok':True,'action':'power','data':{'battery_sample':{'schema':1,'boot_id':boot,'uptime_s':t,'voltage_uv':v}}}));return p
            a=report('a',10,4161000);b=report('b',20,4100000)
            rows=collector.collect([b,a,a]);self.assertEqual([s['uptime_s'] for s in rows],[10,20]);self.assertIsNone(rows[0]['capacity_percent'])
            with self.assertRaises(ValueError):collector.collect([a,report('c',10,4000000)])
            with self.assertRaises(ValueError):collector.collect([report('d',float('nan'),4161000)])
            with self.assertRaises(ValueError):collector.collect([report('e',30,4161)])
    def test_no_background_storage_probe(self):
        for p in (BASE/'overlay/usr/sbin/y2slay-status',BASE/'overlay/usr/sbin/y2slay-session'):
            self.assertNotIn('storage-status.py',p.read_text())

class StorageUI(unittest.TestCase):
    def test_storage_success_and_failure(self):
        for line,closed,free,total in [('17179869184 8589934592','true','8.0 GiB','16.0 GiB'),('17179869184 0','true','0 MiB','16.0 GiB'),('1 2','true','Unavailable','Unknown'),('17179869184 8589934592','nil','Unavailable','Unknown')]:
            with self.subTest(line=line,closed=closed):
                t=test_system_settings.SystemSettingsTests();t.setUp()
                try:
                    p=t.t.d/'software.lua';s=p.read_text();s=s.replace("local rows=Q.settingsItems();local cat=Q.settingsCategories[Q.settingsGroup]",f"local rows=Q.settingsItems();local cat=Q.settingsCategories[Q.settingsGroup];if Q.settingsGroup==4 and Q.storageFree~='Check' then assert(rows[4][2]=='{free}' and rows[5][2]=='{total}') end")
                    p.write_text(s)
                    t.ui('{{100,276},{250,306},{400,274},{600,275},{800,306},{1000,274},{1200,274},{1400,274},{1600,306},{2100,0,12}}',extra=f"local calls=0;io.popen=function(cmd) calls=calls+1;assert(cmd:match('storage%-status.py'));return {{read=function()return '{line}' end,close=function()return {closed} end}} end",checks='assert(calls==1)')
                finally:t.tearDown()
