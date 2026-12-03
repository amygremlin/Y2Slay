"""Run the actual SDL UI: package selection is asynchronous and confirmed."""
import unittest
from test_shell import HARNESS,BASE
import test_library

class UpdateUITests(unittest.TestCase):
 def setUp(self):self.t=test_library.LibraryTests();self.t.setUp()
 def tearDown(self):self.t.tearDown()
 def test_confirmed_pet_selection_preserves_playback(self):
  (self.t.d/'firmware-catalog').write_text('version\t1.0.0\tcandidate\npet\tNew pet.zip\t0.13.12\tOwner supplied\n')
  h=HARNESS.replace("dofile('software.lua')", "local jobs={};os.execute=function(c) jobs[#jobs+1]=c;return true end;dofile('software.lua');assert(#jobs==2);assert(jobs[1]:match('update_client.py scan'));assert(jobs[2]:match('update_client.py pet'));assert(jobs[2]:match('New pet.zip'))")
  self.t.lua('local scenario="unavailable";local events={{100,276},{200,306},{350,276},{500,306},{600,274},{700,274},{800,306},{1500,306},{1700,306},{2200,0,12}}\n'+h)
  commands=(self.t.d/'commands').read_text();self.assertNotIn('pause',commands);self.assertNotIn('stop',commands)
 def test_back_cancels_confirmation(self):
  (self.t.d/'firmware-catalog').write_text('version\t1.0.0\tcandidate\ncore\tTest.y2u\t1.0.1\ttest\n')
  h=HARNESS.replace("dofile('software.lua')", "local jobs={};os.execute=function(c) jobs[#jobs+1]=c;return true end;dofile('software.lua');assert(#jobs==1);assert(jobs[1]:match('update_client.py scan'))")
  self.t.lua('local scenario="unavailable";local events={{100,276},{200,306},{350,276},{500,306},{600,274},{700,274},{800,306},{1500,306},{1700,308},{1800,308},{2200,0,12}}\n'+h)
 def test_immutable_recovery_and_boot_order(self):
  wrapper=(BASE/'overlay/usr/sbin/y2slay-recovery').read_text();self.assertIn('/usr/lib/y2slay/recovery.py',wrapper)
  session=(BASE/'overlay/usr/sbin/y2slay-session').read_text();self.assertLess(session.index('pet_install.py --apply'),session.index('/usr/share/y2slay/pet-service.py'))
  bootstrap=BASE/'overlay/etc/init.d/S96y2slay-update';self.assertTrue(bootstrap.stat().st_mode&0o111);self.assertIn('--boot',bootstrap.read_text())
