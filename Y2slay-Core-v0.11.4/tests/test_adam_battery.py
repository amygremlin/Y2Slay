"""Adam/SimpleMenu voltage-range estimate, independently implemented for Y2slay."""
import os,subprocess,tempfile,unittest
from pathlib import Path
from test_core import BASE
SCRIPT=BASE/'overlay/usr/sbin/y2slay-status'
class AdamBatteryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.p=self.root/'supplies/jz-battery';self.p.mkdir(parents=True)
  for k,v in {'voltage_now':'3900000','voltage_min_design':'3300000','voltage_max_design':'4200000'}.items():(self.p/k).write_text(v+'\n')
  self.env=dict(os.environ,Y2SLAY_POWER_SUPPLY_ROOT=str(self.root/'supplies'))
 def tearDown(self):self.t.cleanup()
 def sample(self):return dict(x.split('=',1) for x in subprocess.check_output(['sh',str(SCRIPT),'--battery-sample'],env=self.env,text=True).splitlines())
 def test_design_range_estimate_and_endpoint_clamping(self):
  for uv,n in [(3300000,0),(3750000,50),(3900000,66),(4200000,100),(3000000,0),(4400000,100)]:
   (self.p/'voltage_now').write_text(str(uv));s=self.sample();self.assertEqual(s['battery_percent'],str(n));self.assertEqual(s['battery_percent_estimated'],'1')
 def test_usb_external_power_and_unplugged(self):
  p=self.root/'supplies/usb-charger';p.mkdir();(p/'type').write_text('USB');(p/'online').write_text('1')
  self.assertEqual(self.sample()['battery_status'],'External power');(p/'online').write_text('0');self.assertEqual(self.sample()['battery_status'],'Discharging');(p/'online').write_text('nonsense');self.assertEqual(self.sample()['battery_status'],'unknown')
 def test_real_capacity_and_counters_take_priority(self):
  (self.p/'capacity').write_text('21');s=self.sample();self.assertEqual(s['battery_percent'],'21');self.assertEqual(s['battery_percent_estimated'],'0');(self.p/'capacity').unlink();(self.p/'charge_full').write_text('1000');(self.p/'charge_now').write_text('700');self.assertEqual(self.sample()['battery_percent'],'70')
  q=self.root/'supplies/zz-real';q.mkdir();(q/'type').write_text('Battery');(q/'capacity').write_text('42');(self.p/'charge_full').unlink();s=self.sample();self.assertEqual(s['battery_percent'],'42');self.assertEqual(s['battery_percent_estimated'],'0')
 def test_missing_malformed_and_wrong_unit_ranges_keep_voltage(self):
  for lo,hi in [('4200000','3300000'),('4200000','4200000'),('3300','4200'),('bad','4200000'),('','4200000'),('1000000','4200000')]:
   (self.p/'voltage_min_design').write_text(lo);(self.p/'voltage_max_design').write_text(hi);s=self.sample();self.assertEqual(s['battery_percent'],'unknown');self.assertEqual(s['battery_voltage_uv'],'3900000');self.assertEqual(s['battery_percent_estimated'],'0')
 def test_runtime_smoothing_and_low_level_response(self):
  runtime=self.root/'run';runtime.mkdir();(self.p/'voltage_now').write_text('4161000')
  source=SCRIPT.read_text().replace('D=/run/y2slay','D='+str(runtime))
  prefix='''i=0
sleep() {
 printf '%s\\n' "$battery" >> "$D/trace"
 i=$((i+1))
 case "$i" in 1) printf 4162000 > "$Y2SLAY_POWER_SUPPLY_ROOT/jz-battery/voltage_now";; 2) printf 4158000 > "$Y2SLAY_POWER_SUPPLY_ROOT/jz-battery/voltage_now";; 3) printf 3900000 > "$Y2SLAY_POWER_SUPPLY_ROOT/jz-battery/voltage_now";; 4) printf 3310000 > "$Y2SLAY_POWER_SUPPLY_ROOT/jz-battery/voltage_now";; *) exit 0;; esac
}
'''
  subprocess.run(['sh','-s'],input=prefix+source,env=self.env,text=True,check=True,timeout=5)
  self.assertEqual((runtime/'trace').read_text().splitlines(),['95','95','95','88','1'])
