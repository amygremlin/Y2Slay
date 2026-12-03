import csv, importlib.util, json, os, tempfile, unittest
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,BASE/path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
import sys
sys.path.insert(0, str(BASE/'overlay/usr/share/y2slay'))
b=load('bench','overlay/usr/share/y2slay/benchmark.py')
a=load('boot','scripts/analyze-boot.py')
class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def put(self,name,value):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value);return p
    def test_request_validation(self):
        p=self.put('BENCHMARK.txt','watch 120\n');self.assertEqual(b.config(p),('watch',120))
        for text in ['watch 0','watch 241','watch 20 extra','../../bad 20','home 2e2','x'*129]:
            p.write_text(text)
            with self.assertRaises(ValueError):b.config(p)
        p.unlink();p.symlink_to(self.put('other','watch 60'))
        with self.assertRaises(OSError):b.config(p)
        p.unlink();os.mkfifo(p)
        with self.assertRaises(ValueError):b.config(p)
    def test_realistic_sysfs_and_counter_deltas(self):
        self.put('proc/uptime','100.05 70.0\n');self.put('proc/stat','cpu 10 0 10 80 0 0 0 0 1 0\nintr 42 1\nctxt 120\n');self.put('proc/meminfo','MemFree: 1234 kB\nMemAvailable: 4567 kB\n')
        self.put('sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq','600000\n');self.put('sys/devices/system/cpu/cpufreq/policy0/scaling_governor','ondemand\n')
        self.put('sys/class/power_supply/usb/type','USB\n');self.put('sys/class/power_supply/bat/type','Battery\n');self.put('sys/class/power_supply/bat/current_now','-123456\n');self.put('sys/class/power_supply/bat/status','Discharging\n');self.put('sys/class/backlight/backlight/brightness','0\n');self.put('run/power/state','locked 123 ok\n')
        def take(previous=None):return b.sample(self.root/'proc',self.root/'sys',self.root/'run',self.root/'pet',previous)
        old=take();self.assertEqual(old['cpu_busy_pct'],'');self.assertEqual(old['current_now_raw'],'-123456');self.assertEqual(old['capacity_raw'],'');self.assertEqual(old['watchdog_state'],'locked');self.assertEqual(old['cpu_freq_raw'],'600000');self.assertEqual(old['mem_available_kib'],'4567');self.assertEqual(old['pet_status_available'],0)
        self.put('proc/stat','cpu 30 0 20 150 0 0 0 0\n');new=take(old);self.assertEqual(new['cpu_busy_pct'],30.0)
        self.put('proc/stat','cpu 1 0 1 1\n');self.assertEqual(take(new)['cpu_busy_pct'],'')
    def test_missing_hardware_is_not_zero(self):
        s=b.sample(self.root/'proc',self.root/'sys',self.root/'run');self.assertEqual(s['capacity_raw'],'');self.assertEqual(s['cpu_busy_pct'],'');self.assertEqual(s['cpu_freq_raw'],'');self.assertEqual(s['brightness_raw'],'')
    def test_bounded_recording_and_stop(self):
        marker=self.put('BENCHMARK.txt','home 5');clock=[0.0]
        def sleep(t):clock[0]+=t
        def sample(previous=None):return dict.fromkeys(b.FIELDS,'')
        run=b.record(self.root,'home',5,sleeper=sleep,monotonic=lambda:clock[0],sampler=sample)
        self.assertEqual(json.loads((run/'finished.json').read_text()),{'reason':'completed','samples':6});self.assertEqual(json.loads((run/'cpu-advice.json').read_text())['action'],'retain-stock');self.assertEqual(len(list(csv.DictReader((run/'samples.csv').read_text().splitlines()))),6)
        def remove(t):clock[0]+=t;marker.unlink()
        run2=b.record(self.root,'home',5,sleeper=remove,monotonic=lambda:clock[0],sampler=sample)
        self.assertNotEqual(run,run2);self.assertEqual(json.loads((run2/'finished.json').read_text()),{'reason':'stopped','samples':1})
    def test_interruption_and_no_catchup_burst(self):
        self.put('BENCHMARK.txt','watch 5');clock=[0.0]
        def sample(previous=None):return dict.fromkeys(b.FIELDS,'')
        def interrupted(t):raise InterruptedError()
        run=b.record(self.root,'watch',5,sleeper=interrupted,monotonic=lambda:clock[0],sampler=sample)
        self.assertEqual(json.loads((run/'finished.json').read_text()),{'reason':'stopped','samples':1})
        def oversleep(t):clock[0]+=180
        run=b.record(self.root,'watch',5,sleeper=oversleep,monotonic=lambda:clock[0],sampler=sample)
        self.assertEqual(json.loads((run/'finished.json').read_text())['samples'],3)
    def test_boot_analysis_only_valid_markers(self):
        boot='BEGIN 1.00 /etc/init.d/S01\nEND 2.50 /etc/init.d/S01\nBEGIN 3 /etc/init.d/S02\nEND 2 /etc/init.d/S02\n'
        shell='SEED_START 3.0 SEED_END 3.1 CACHE_HIT 1\nINDEX_START 3.1 INDEX_END 4.0\nSDL1 FIRST_FLIP 1 uptime=4.1 1\nSDL1 FIRST_FLIP 0 uptime=4.2 1\n'
        r=a.analyse(boot,shell);self.assertEqual(r['first_successful_flip_uptime_s'],4.2);self.assertEqual(r['services'],[{'service':'/etc/init.d/S01','seconds':1.5}]);self.assertTrue(r['launcher_cache_hit']);self.assertEqual(r['launcher_phases'],[{'phase':'seed','seconds':.1},{'phase':'index','seconds':.9}]);self.assertIsNone(a.analyse('','')['first_successful_flip_uptime_s'])
    def test_no_normal_recorder_start_and_release_marker(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text();self.assertIn('if [ -f "$ROOT/BENCHMARK.txt" ] && [ ! -L "$ROOT/BENCHMARK.txt" ]; then',s);self.assertIn('mktemp -d /tmp/y2slay-benchmark.XXXXXX',s)
        self.assertIn('rmdir "$benchmark_control"',s);self.assertNotIn('kill "$benchmark_owner"',s)
        self.assertIn('!= "$code_id" ]', (BASE/'overlay/usr/share/y2slay/shell.sh').read_text()[:1500])
