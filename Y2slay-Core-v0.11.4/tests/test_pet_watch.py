import os, json, tempfile, unittest, importlib.util, time
from pathlib import Path
from unittest import mock
from test_m11_integration import m, PACKAGE, P
import test_m11_integration as m11
from test_shell import HARNESS, run_lua
import test_library as library

class ManualClockTests(unittest.TestCase):
    def test_manual_ignores_broken_wall_but_detects_mono_rollback(self):
        c=m.Clock();self.assertFalse(c.sample(100,1000)[1])
        with mock.patch.object(m.time,'clock_gettime',return_value=1000):c.set_manual(1796126400)
        self.assertEqual(c.sample(100,1000),(1796126400,True,False))
        self.assertEqual(c.sample(500000,1060),(1796126460,True,False))
        self.assertFalse(c.sample(0,1059)[1])
    def test_editor_confirmation_and_day_clamp(self):
        spec=importlib.util.spec_from_file_location('front',P/'pet-frontend.py');f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
        e=f.ClockEditor(0);e.values=[2026,1,31,8,55];e.index=1;e.key('up');self.assertEqual(e.values[:3],[2026,2,28]);self.assertIsNone(e.key('a'));self.assertIsInstance(e.key('a'),int);self.assertEqual(e.key('b'),'cancel');self.assertTrue(e.draw())

@unittest.skipUnless(PACKAGE,'M11 required')
class WatchSimulationTests(unittest.TestCase):
    def setUp(self):
        self.fixture=m11.M11Tests();self.fixture.setUp();self.o=self.fixture.o;self.root=self.fixture.root;self.run=self.fixture.run;self.mono=[1000];self.o.clock=m.Clock()
        self.clockpatch=mock.patch.object(m.time,'clock_gettime',side_effect=lambda _:self.mono[0]);self.wallpatch=mock.patch.object(m.time,'time',return_value=100);self.clockpatch.start();self.wallpatch.start()
    def tearDown(self):self.wallpatch.stop();self.clockpatch.stop();self.fixture.tearDown()
    def test_1970_clock_closed_ui_live_cry_and_restart(self):
        self.o.advance(force=True);age=self.o.handle('snapshot',{})['active']['age'];self.assertFalse(self.o.handle('status',{})['clock_valid'])
        token=self.o.handle('ui_open',{})['token'];self.assertRaises(ValueError,self.o.handle,'clock_set',{'token':token,'utc':1796126400});self.o.handle('clock_set',{'token':token,'utc':1796126400,'confirm':True});self.o.handle('ui_close',{'token':token});self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age)
        self.mono[0]+=60;self.o.advance();v=self.o.handle('snapshot',{});self.assertEqual(v['active']['age'],age+60);self.assertTrue(v['active_calls']);self.assertTrue((self.run/'attention.txt').read_text());self.assertTrue((self.run/'clock.txt').exists())
        # Real cry, mocked audio device; raw system time deliberately invalid.
        script=self.root/'audio.lua';script.write_text('''local M=dofile(%s);local n=0;local src={setVolume=function()end,play=function()n=n+1;return true end,isPlaying=function()return true end,stop=function()end,release=function()end};local h;h=M.new(%s,%s,{open=function(b)assert(b:sub(1,4)=='OggS');return src end,restore=function()end});h:update(.05,100);assert(n==1 and h:gain(1)==.35);h:close();assert(h:gain(1)==1)'''%(json.dumps(str(P/'pet-audio.lua')),json.dumps(str(self.run)),json.dumps(str(self.root))));run_lua(script)
        # Without RTC verification or a fresh confirmation, restart does not age the pet.
        o=m.Owner(self.root,self.run);self.assertFalse(o.handle('status',{})['clock_valid']);self.assertEqual(o.handle('snapshot',{})['active']['age'],age+60);self.assertFalse((self.run/'clock.txt').exists());self.assertEqual((self.run/'attention.txt').read_text(),'')
    def test_one_shot_clock_file_rebase(self):
        age=self.o.handle('snapshot',{})['active']['age'];p=self.root/'PetClockSet.txt';p.write_text('CONFIRM 2026-12-01T08:00:00Z\n');self.o.advance();self.assertFalse(p.exists());self.assertTrue((self.root/'PetClockSet.used.txt').exists());self.assertTrue(self.o.handle('status',{})['clock_valid']);self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age);self.mono[0]+=60;self.o.advance();self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age+60)

class WatchShellTests(unittest.TestCase):
    def case(self,stale=False,fail=False):
        t=library.LibraryTests();t.setUp()
        try:
            (t.d/'power').mkdir();(t.d/'runtime').mkdir();run=t.d/'runtime';(t.d/'ENABLE-POKEMON-PET.txt').touch();(t.d/'PokemonPet').mkdir();(t.d/'PokemonPet/launch.sh').touch();(run/'status.txt').write_text('ready\n');up=int(float(Path('/proc/uptime').read_text().split()[0]));(run/'heartbeat.txt').write_text(str(up-100 if stale else up)+'\n');(run/'audio-heartbeat.txt').write_text(str(up)+'\n');(t.d/'status').write_text('false\n0\n0\n0.65\n\n')
            h=HARNESS.replace('assert(code==0 and flips>2)','assert(code=='+('0' if stale or fail else '43')+' and flips>2)').replace("if scenario=='normal' then assert(sawLock and sawWake)","if scenario=='normal' then assert(sawLock and sawWake)")
            if fail:h=h.replace('ticks=ticks+n','if ticks>=2500 then local f=assert(io.open(os.getenv("Y2SLAY_PET_RUNTIME").."/status.txt","w"));f:write("clock\\n");f:close() end;ticks=ticks+n')
            events='{{800,32},{1400,304},{5000,27,12}}' if stale or fail else '{{800,32},{1400,304},{2900,281}}'
            with mock.patch.dict(os.environ,{'Y2SLAY_POWER_DIR':str(t.d/'power'),'Y2SLAY_PET_RUNTIME':str(run)}):
                t.lua('local scenario="'+('unavailable' if stale else 'normal')+'";local events='+events+'\n'+h.replace("scenario~='unavailable'", "true"))
            self.assertFalse((t.d/'power/request').exists())
            if not stale and not fail:self.assertTrue((t.d/'pet-return').exists());self.assertNotIn('quit\n',(t.d/'commands').read_text())
        finally:t.tearDown()
    def test_watch_r2_wakes_to_pet(self):self.case()
    def test_stale_service_prevents_lock(self):self.case(stale=True)
    def test_clock_failure_wakes_display(self):self.case(fail=True)
