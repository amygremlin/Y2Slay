import importlib.util, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from test_shell import BASE
import test_alignment_polish

SHARE = BASE/'overlay/usr/share/y2slay'
sys.path.insert(0,str(SHARE))
spec=importlib.util.spec_from_file_location('cpu_trial',SHARE/'cpu-trial.py')
trial=importlib.util.module_from_spec(spec);spec.loader.exec_module(trial)

class EvidenceTests(unittest.TestCase):
    def test_catalog_avoids_resume_and_json_imports(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'root';root.mkdir();out=Path(d)/'ipc';out.mkdir()
            code='import runpy,sys;sys.argv=sys.argv[1:];\ntry:runpy.run_path(sys.argv[0],run_name="__main__")\nexcept SystemExit as e:assert e.code==0\nassert "quickresume" not in sys.modules and "json" not in sys.modules and "subprocess" not in sys.modules'
            subprocess.run([sys.executable,'-S','-c',code,str(SHARE/'game-session.py'),'session-index',str(root),str(out)],check=True,capture_output=True)
            self.assertEqual(sorted(p.name for p in out.iterdir()),['games','playlists','tracks','wallpaper-cache-keys','wallpaper-selection','wallpapers'])
    def test_boot_analyser_strips_fbv_control_prefix(self):
        spec=importlib.util.spec_from_file_location('boot_analysis',BASE/'scripts/analyze-boot.py')
        m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        report=m.analyse('\x1b[H\x1b[J\x1b[?25hBEGIN 2.38 /etc/init.d/S01checkroot.sh\nEND 2.64 /etc/init.d/S01checkroot.sh\n','')
        self.assertEqual(report['services'],[{'service':'/etc/init.d/S01checkroot.sh','seconds':.26}])
    def test_no_automatic_cpu_trial(self):
        for f in (BASE/'overlay/usr/sbin/y2slay-session',SHARE/'shell.sh',BASE/'overlay/usr/sbin/y2slay-power',SHARE/'developer-link.py'):
            self.assertNotIn('cpu-trial.py',f.read_text())

class TrialTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.sys=Path(self.temp.name)
        self.p=self.sys/'devices/system/cpu/cpufreq/policy0';self.p.mkdir(parents=True)
        for k,v in dict(scaling_driver='cpufreq-dt',scaling_governor='userspace',scaling_available_governors='userspace',scaling_available_frequencies='444000 900000 996000 1200000',scaling_min_freq='444000',scaling_max_freq='1200000',scaling_cur_freq='996000',scaling_setspeed='996000').items(): (self.p/k).write_text(v+'\n')
        self.writes=[]
    def tearDown(self):self.temp.cleanup()
    def write(self,p,v):
        self.writes.append(v)
        for name in ['scaling_setspeed','scaling_cur_freq']:(p/name).write_text(str(v)+'\n')
    def test_preflight_and_rollback(self):
        self.assertEqual(trial.preflight(self.sys,b'ylm,rg280v\0'),self.p)
        result=trial.trial(self.p,sleep=lambda _:None,write=self.write)
        self.assertEqual(self.writes,[900000,996000]);self.assertEqual(result['restored_khz'],996000)
    def test_reject_unknown_board_and_permissions(self):
        with self.assertRaises(ValueError):trial.preflight(self.sys,b'other\0')
        with patch('cpu_policy.os.access',return_value=False):
            with self.assertRaises(ValueError):trial.preflight(self.sys,b'ylm,rg280v\0')
        self.assertEqual(self.writes,[])
    def test_readback_failure_restores(self):
        def mismatch(p,v):
            self.write(p,v)
            if v==900000:(p/'scaling_cur_freq').write_text('996000\n')
        with self.assertRaisesRegex(RuntimeError,'readback'):trial.trial(self.p,sleep=lambda _:None,write=mismatch)
        self.assertEqual(self.writes,[900000,996000])
    def test_interruption_restores(self):
        n=[0]
        def sleep(_):
            n[0]+=1
            if n[0]==2:raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):trial.trial(self.p,sleep=sleep,write=self.write)
        self.assertEqual(self.writes,[900000,996000])
    def test_refuse_changed_stock(self):
        (self.p/'scaling_setspeed').write_text('792000\n')
        with self.assertRaises(ValueError):trial.preflight(self.sys,b'ylm,rg280v\0')
        self.assertEqual(self.writes,[])

class VoltageTests(unittest.TestCase):
    def test_voltage_render_and_percent_precedence(self):
        t=test_alignment_polish.AlignmentPolishTests();t.setUp()
        try:
            source=(t.t.d/'software.lua').read_text();anchor="clockLabel='--:--';Q.clockSource='unset'"
            for stamp,percent,voltage,expected in [('990','unknown','4161000','4.16V'),('990','74','4161000','74%'),('990','unknown','4161','--'),('900','unknown','4161000','--')]:
                with self.subTest(expected=expected,voltage=voltage,stamp=stamp):
                    (t.t.d/'system-status').write_text(f'schema=1\nuptime={stamp} 0\nbattery_percent={percent}\nbattery_voltage_uv={voltage}\n')
                    (t.t.d/'software.lua').write_text(source.replace(anchor,f'assert(batteryLabel=="{expected}",batteryLabel);'+anchor))
                    t.runui('{{600,0,12}}',__import__('test_library').HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=1)'))
        finally:t.tearDown()
