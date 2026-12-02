import unittest, tempfile, subprocess
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
DAEMON=BASE/'overlay/usr/sbin/y2slay-power'
class PowerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.dir=Path(self.tmp.name); self.b=self.dir/'brightness'; self.u=self.dir/'uptime';self.b.write_text('6\n');self.u.write_text('100.25 0\n')
    def tearDown(self): self.tmp.cleanup()
    def step(self): subprocess.run(['sh',str(DAEMON),'--step',str(self.dir),str(self.b),str(self.u)],check=True,capture_output=True)
    def req(self,token='101',stamp=100): (self.dir/'request').write_text(f'lock {token} {stamp}\n')
    def state(self): return (self.dir/'state').read_text().split()
    def lock(self): self.req();self.step();self.assertEqual(self.b.read_text().strip(),'0');self.assertEqual(self.state(),['locked','101','ok']);self.assertEqual((self.dir/'saved').read_text().strip(),'6')
    def test_lock_wake(self):
        self.lock();(self.dir/'request').unlink();self.step();self.assertEqual(self.b.read_text().strip(),'6');self.assertEqual(self.state()[0],'awake');self.assertFalse((self.dir/'saved').exists())
    def test_crash_lease_expires(self):
        self.lock();self.u.write_text('109.00 0\n');self.step();self.assertEqual(self.b.read_text().strip(),'6');self.assertEqual(self.state()[0],'awake')
    def test_renew(self):
        self.lock();self.u.write_text('107.0 0\n');self.req(stamp=107);self.step();self.u.write_text('113.0 0\n');self.step();self.assertEqual(self.b.read_text().strip(),'0')
    def test_external_brightness_wakes(self):
        self.lock();self.b.write_text('9\n');self.step();self.assertEqual(self.state(),['awake','101','external_wake']);self.step();self.assertEqual(self.b.read_text().strip(),'9')
    def test_physical_button_lease_and_release(self):
        (self.dir/'button-locked').write_text('1000000001\n');self.step();self.assertEqual(self.b.read_text().strip(),'0')
        self.u.write_text('900.25 0\n');self.step();self.assertEqual(self.b.read_text().strip(),'0')
        (self.dir/'button-locked').unlink();self.step();self.assertEqual(self.b.read_text().strip(),'6');self.assertFalse((self.dir/'saved').exists())
    def test_bad_request_and_future_timestamp(self):
        for bad in ['lock 101 101\n','lock x 100\n','poweroff 101 100\n','lock 101 100 extra\n']:
            (self.dir/'request').write_text(bad);self.step();self.assertEqual(self.b.read_text().strip(),'6')
    def test_missing_brightness(self):
        self.b.unlink();self.req();self.step();self.assertEqual(self.state(),['error','101','brightness_unavailable'])
    def test_already_dark_refuses(self):
        self.b.write_text('0\n');self.req();self.step();self.assertEqual(self.state(),['error','101','already_dark']);self.assertFalse((self.dir/'saved').exists())
    def test_restore_snapshot_after_interruption(self):
        self.b.write_text('0\n');(self.dir/'saved').write_text('8\n');self.step();self.assertEqual(self.b.read_text().strip(),'8')
    def test_heartbeat(self):
        self.step();self.assertEqual((self.dir/'heartbeat').read_text().strip(),'100')
