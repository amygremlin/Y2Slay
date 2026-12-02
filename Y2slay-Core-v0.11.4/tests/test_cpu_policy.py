import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'overlay/usr/share/y2slay'))
import cpu_policy as cpu


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sys = Path(self.tmp.name)
        self.policy = self.sys/'devices/system/cpu/cpufreq/policy0'
        self.policy.mkdir(parents=True)
        values = dict(scaling_driver='fixture',scaling_governor='performance',
                      scaling_available_governors='performance schedutil ondemand',
                      scaling_available_frequencies='600000 300000 600000 invalid',
                      scaling_min_freq='300000', scaling_max_freq='600000',
                      cpuinfo_min_freq='300000', cpuinfo_max_freq='600000',
                      scaling_cur_freq='600000', related_cpus='0')
        for k,v in values.items(): (self.policy/k).write_text(v+'\n')
        self.meta=dict(label='watch', interval_seconds=60, capabilities={'cpu_policy':cpu.inventory(self.sys)})
        self.rows=[dict(uptime_s=str(100+60*i),cpu_busy_pct='20',cpu_freq_raw='600000',cpu_governor='performance',battery_status='Discharging',watchdog_state='locked',brightness_raw='0') for i in range(14)]
        self.finished=dict(reason='completed',samples=len(self.rows))
    def tearDown(self): self.tmp.cleanup()
    def plan(self): return cpu.advice(self.meta,self.rows,self.finished)
    def test_inventory_deduplicates_and_preserves_bytes(self):
        before={p.name:p.read_bytes() for p in self.policy.iterdir()}
        alias=self.sys/'devices/system/cpu/cpu0';alias.mkdir();(alias/'cpufreq').symlink_to(self.policy)
        p=cpu.inventory(self.sys)['policies']; self.assertEqual(len(p),1)
        self.assertEqual(p[0]['frequencies_khz'],[300000,600000]); self.assertEqual(p[0]['max_khz'],600000)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.policy.iterdir()})
        self.assertEqual(cpu.inventory(self.sys/'absent')['status'],'unavailable')
    def test_legacy_policy_fallback_and_no_write_permission(self):
        legacy=self.sys/'devices/system/cpu/cpu0';legacy.mkdir(); self.policy.rename(legacy/'cpufreq')
        with patch.object(cpu.os,'access',return_value=False): p=cpu.inventory(self.sys)['policies'][0]
        self.assertEqual(p['driver'],'fixture'); self.assertFalse(p['governor_write_access_reported'])
        self.meta['capabilities']['cpu_policy']['policies']=[p]; self.assertEqual(self.plan()['action'],'retain-stock')
    def test_low_load_only_suggests_review(self):
        self.meta['capabilities']['cpu_policy']['policies'][0]['governor_write_access_reported']=True
        p=self.plan(); self.assertEqual(p['candidate_governor'],'schedutil');self.assertEqual(p['action'],'review-governor-trial');self.assertEqual(p['accepted_intervals'],11)
        self.assertEqual(p['peak_interval_busy_pct'],20)
        self.assertNotIn('target_frequency',p)
    def test_protected_workloads(self):
        for label in ('gba','gb','gbc','rpg','mixed','pocket-m4b'):
            self.meta['label']=label;self.assertEqual(self.plan()['action'],'retain-stock')
    def test_already_adaptive(self):
        self.meta['capabilities']['cpu_policy']['policies'][0]['governor']='ondemand'
        for row in self.rows:row['cpu_governor']='ondemand'
        self.assertIn('already active',self.plan()['reason'])
    def test_bad_or_incomplete_measurements(self):
        original=copy.deepcopy(self.rows)
        for key,val in [('cpu_busy_pct','NaN'),('cpu_busy_pct','41'),('cpu_freq_raw','999999'),('battery_status','Charging'),('brightness_raw','1'),('watchdog_state','awake'),('cpu_governor','ondemand'),('uptime_s','0')]:
            self.rows=copy.deepcopy(original);self.rows[5][key]=val;self.assertEqual(self.plan()['action'],'retain-stock',key)
        self.rows=original;self.finished['reason']='stopped';self.assertEqual(self.plan()['action'],'retain-stock')
        self.finished['reason']='completed';self.rows=self.rows[:8];self.finished['samples']=8;self.assertEqual(self.plan()['action'],'retain-stock')
    def test_missing_multiple_and_bad_bounds(self):
        p=self.meta['capabilities']['cpu_policy']['policies'][0]
        for policies in ([],[p,p],[dict(p,max_khz=900000)],[dict(p,min_khz=600000)]):
            self.meta['capabilities']['cpu_policy']['policies']=policies;self.assertEqual(self.plan()['action'],'retain-stock')
    def test_normal_runtime_no_new_service(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text();self.assertNotIn('cpu_policy',s)
        self.assertFalse(any('cpu' in p.name for p in (BASE/'overlay/etc/init.d').iterdir()))

if __name__=='__main__':unittest.main()
