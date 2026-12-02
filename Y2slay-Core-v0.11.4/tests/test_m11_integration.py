"""Host integration against the exact M11 source, no hardware claims.
Set Y2PET_TEST_PACKAGE to the extracted original M11 directory.
"""
import importlib.util, os, json, tempfile, unittest, time, subprocess, shutil
from pathlib import Path
from unittest import mock
from test_shell import run_lua, BASE
P=BASE/'overlay/usr/share/y2slay'
spec=importlib.util.spec_from_file_location('petservice',P/'pet-service.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PACKAGE=os.environ.get('Y2PET_TEST_PACKAGE')
os.environ.setdefault('Y2PET_LUA_LIBRARY','liblua5.4.so.0')
class FakeClock(m.Clock):
    def __init__(self,utc):super().__init__(True);self.utc=utc;self.mono=1000
    def sample(self,utc=None,mono=None):return super().sample(self.utc,self.mono)
    def step(self,seconds,wall=None):self.utc+=seconds if wall is None else wall;self.mono+=seconds
@unittest.skipUnless(PACKAGE,'set Y2PET_TEST_PACKAGE to original M11 source')
class M11Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.run=self.root/'run';self.run.mkdir();(self.root/'PokemonPet').symlink_to(Path(PACKAGE).resolve());(self.root/'PetData').mkdir();self.save=self.root/'PetData/journey.save';self.start=1796126400
        l=m.Lua(Path(PACKAGE).resolve());blob=l.eval('local J=require("pet.journey");local S=require("pet.store");local t='+str(self.start-600)+''';local s=assert(J.action(J.new(42,t),'start_journey','start',{region_id='johto'},t,true));for i=0,2 do s=assert(J.action(s,'warm_egg','w'..i,{},t+60*i,true)) end;s=J.tick(s,t+600,true);assert(s.team[1].stage=='juvenile');s.team[1].needs.hunger=20;return S.pack(s)''');self.save.write_bytes(blob);self.clock=FakeClock(self.start);self.o=m.Owner(self.root,self.run,self.clock)
    def tearDown(self):self.tmp.cleanup()
    def step(self,n):self.clock.step(n);self.o.advance()
    def test_closed_ui_call_reminders_expiry(self):
        self.step(60);s=self.o.handle('status',{});self.assertEqual(s['active_calls'][0]['need'],'hunger');alert=json.loads((self.run/'attention.json').read_text());self.assertEqual(alert['species'],s['species_id']);self.assertEqual((self.run/'status.txt').read_text(),'attention\n');tok=self.o.handle('ui_open',{})['token'];r=self.o.handle('ui_frame',{'token':tok,'operation_id':'p','key':''});self.assertTrue(r['commands']);self.o.handle('ui_close',{'token':tok});self.assertEqual(self.o.handle('status',{})['active_calls'][0]['call_id'],alert['call']);
        ids=[alert['seq']]
        for i in range(15):
            self.step(60)
            a=json.loads((self.run/'attention.json').read_text());
            if a:ids.append(a['seq'])
        self.assertEqual(len(set(ids)),3);v=self.o.handle('snapshot',{});self.assertEqual(v['active']['care_mistakes'],1);self.assertFalse(v['active_calls']);self.assertEqual((self.run/'attention.txt').read_text(),'')
        self.step(60);self.assertEqual(self.o.handle('snapshot',{})['active']['care_mistakes'],1)
    def test_rejected_action_and_idempotency(self):
        self.step(60);r=self.o.handle('action',{'action':'feed','operation_id':'feed1','args':{}});self.assertFalse(r.get('error'));v=self.o.handle('snapshot',{});self.assertEqual(v['inventory']['food'],4);self.assertFalse(v['active_calls']);r=self.o.handle('action',{'action':'feed','operation_id':'feed1','args':{}});self.assertTrue(r['duplicate']);self.assertEqual(self.o.handle('snapshot',{})['inventory']['food'],4)
        self.clock.step(15);r=self.o.handle('action',{'action':'evolve','operation_id':'bad','args':{'target':9999}});self.assertTrue(r.get('error'));self.assertEqual(self.o.handle('snapshot',{})['utc'],self.clock.utc)
    def test_clock_rollback_and_explicit_confirmation(self):
        self.step(60);age=self.o.handle('snapshot',{})['active']['age'];self.clock.step(1,wall=-100);self.o.advance();self.assertFalse(self.o.handle('status',{})['clock_valid']);self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age);self.assertEqual((self.run/'attention.txt').read_text(),'');self.o.handle('clock_sync',{'confirm':True});self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age);self.step(60);self.assertEqual(self.o.handle('snapshot',{})['active']['age'],age+60)
    def test_cold_boot_invalid_and_offline_suppresses_cries(self):
        self.step(60);age=self.o.handle('snapshot',{})['active']['age'];c=FakeClock(self.clock.utc+300);o=m.Owner(self.root,self.run,c);self.assertEqual(o.handle('snapshot',{})['active']['age'],age+300);self.assertTrue(o.handle('status',{})['active_calls']);self.assertFalse((self.run/'attention.txt').read_text());c=FakeClock(self.clock.utc+8*m.WEEK);o=m.Owner(self.root,self.run,c);self.assertFalse(o.handle('status',{})['clock_valid']);self.assertEqual(o.handle('snapshot',{})['active']['age'],age+300)
    def test_save_failure_keeps_old_and_backup(self):
        old=self.save.read_bytes();real=m.atomic
        def fail(path,blob):
            if path==self.save:raise OSError('injected rename failure')
            return real(path,blob)
        self.clock.step(60)
        with mock.patch.object(m,'atomic',fail),self.assertRaises(OSError):self.o.advance()
        self.assertEqual(self.save.read_bytes(),old);self.assertEqual(Path(str(self.save)+'.bak').read_bytes(),old);self.assertTrue(self.o.failed)
        with self.assertRaises(RuntimeError):self.o.handle('status',{})
        self.save.write_bytes(b'bad data');with_error=False
        try:m.Owner(self.root,self.run,FakeClock(self.clock.utc))
        except RuntimeError:with_error=True
        self.assertTrue(with_error);self.assertEqual(self.save.read_bytes(),b'bad data')
    def test_live_audio_policy_in_three_contexts(self):
        # Real Journey event + real OGG bytes; fake LOVE source, no real sound device.
        self.step(60);a=json.loads((self.run/'attention.json').read_text());now=self.clock.utc;sid=a['species'];cry=self.root/'PokemonPet/art/cries'/('%d.ogg'%sid);self.assertTrue(cry.read_bytes().startswith(b'OggS'))
        if shutil.which('ffmpeg'):subprocess.run(['ffmpeg','-v','error','-i',str(cry),'-f','null','-'],check=True)
        for mode in ('music','gba_media_worker','screen_off_idle'):
            (self.run/'played').unlink(missing_ok=True);script=self.root/'audio-test.lua';script.write_text('''local M=dofile(%s);local played=0;local gain=1;local v=.8;local h;local src={setVolume=function()end,play=function()played=played+1;return true end,isPlaying=function()return true end,stop=function()end,release=function()end};h=M.new(%s,%s,{open=function(b)assert(b:sub(1,4)=='OggS');return src end,restore=function()gain=h:gain(v)end});h:update(.05,%d);assert(played==1 and math.abs(gain-.28)<.001);v=.5;assert(math.abs(h:gain(v)-.175)<.001);h:update(.05,%d);assert(played==1);h:update(6,%d);assert(played==1 and gain==.5);'''%(json.dumps(str(P/'pet-audio.lua')),json.dumps(str(self.run)),json.dumps(str(self.root)),now,now,now));run_lua(script)
    def test_ui_preview_commands_and_hidden_egg(self):
        token=self.o.handle('ui_open',{})['token'];v=self.o.handle('ui_frame',{'token':token,'key':'','operation_id':'test'});self.assertTrue(any(x[0]=='S' for x in v['commands']));self.assertTrue(all(x[0] in ('R','I','S','T') for x in v['commands']));self.o.handle('ui_close',{'token':token})
class ClockTests(unittest.TestCase):
    def test_validator(self):
        c=m.Clock(True);self.assertTrue(c.sample(1796126400,10)[1]);self.assertTrue(c.sample(1796126460,70)[1]);self.assertFalse(c.sample(1796127000,71)[1]);self.assertFalse(c.sample(1796127001,72)[1]);c.confirm(1796127001);self.assertTrue(c.sample(1796127002,73)[1]);self.assertFalse(c.sample(100,74)[1]);self.assertRaises(ValueError,c.confirm,100)
import test_native_resume as native
class NativePetHandoffTests(unittest.TestCase):
    def test_obsolete_game_pet_handoff_cannot_open_or_write_checkpoint(self):
        t=native.NativeResumeTests();t.setUp()
        try:
            # New gate ignores chord value 2. Inject a legacy event as well to prove broker refusal.
            source=native.PEER.replace('sent=1;return 1;', 'sent=1; char out[120];snprintf(out,sizeof out,"%s %u pet\\n",getenv("Y2SLAY_RESUME_SESSION"),++state.event);y2_rtext("native.event",out); return 2;').replace('if(loaded || (fail&&state.seq>=5))','if(loaded || (sent && ticks>30) || (fail&&state.seq>=5))')
            s=t.d/'pet-peer.c';s.write_text(source);subprocess.run(['cc','-I',str(BASE/'emulators/shared'),str(s),'-lz','-o',str(t.binary)],check=True)
            (t.root/'ENABLE-PET-GAME-HANDOFF.txt').touch();runtime=t.d/'runtime';runtime.mkdir();(runtime/'service.sock').touch();c=t.ctl();qr=__import__('test_native_resume').qr
            with mock.patch.dict(os.environ,{'Y2SLAY_PET_RUNTIME':str(runtime),'Y2SLAY_PET_GAME':'1'}),mock.patch.object(qr.subprocess,'run',side_effect=AssertionError('unexpected pet launch')):
                self.assertIn('Returned',c.run())
            self.assertFalse((t.root/'PetGameResume').exists());self.assertIsNone(qr.Store(t.root).current_record())
        finally:t.tearDown()

@unittest.skipUnless(PACKAGE,'set Y2PET_TEST_PACKAGE to M11 package')
class IPCProcessTests(unittest.TestCase):
    def test_process_socket_and_durable_restart(self):
        import socket,sys
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);app=root/'PokemonPet';app.mkdir();run=root/'run'
            for name in ('pet','data','catalog','art','starter_assets'):(app/name).symlink_to(Path(PACKAGE).resolve()/name)
            manifest=Path(PACKAGE)/'core-package.json';(app/'core-package.json').write_text(manifest.read_text() if manifest.is_file() else '{"integration_api":1,"milestone":11}');(root/'RTC-VERIFIED.txt').touch()
            code='import runpy,sys; m=runpy.run_path(sys.argv[1]); m["serve"](m["Path"](sys.argv[2]),m["Path"](sys.argv[3]))'
            def start():
                p=subprocess.Popen([sys.executable,'-c',code,str(P/'pet-service.py'),str(root),str(run)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                for _ in range(100):
                    if (run/'service.sock').exists():return p
                    if p.poll() is not None:raise AssertionError(p.communicate())
                    time.sleep(.02)
                p.kill();raise AssertionError('socket not ready')
            def request(method,params=None):
                with socket.socket(socket.AF_UNIX) as s:
                    s.settimeout(2);s.connect(str(run/'service.sock'));s.sendall((json.dumps({'version':1,'id':'test','method':method,'params':params or {}})+'\n').encode());f=s.makefile('rb');r=json.loads(f.readline(65537));f.close();return r
            p=start()
            try:
                r=request('action',{'action':'start_journey','operation_id':'start','args':{'region_id':'johto'}});self.assertTrue(r['ok']);self.assertEqual(request('status')['result']['stage'],'egg')
                self.assertFalse(request('action',{'action':'admit_companion','operation_id':'bad'})['ok']);self.assertFalse(request('clock_sync',{'utc':123})['ok'])
                self.assertTrue(request('flush')['ok'])
                token=request('ui_open')['result']['token'];self.assertTrue(request('ui_frame',{'token':token,'key':'','operation_id':'1'})['result']['commands']);self.assertFalse(request('ui_frame',{'token':'wrong'})['ok']);self.assertTrue(request('ui_close',{'token':token})['ok'])
            finally:p.terminate();out,err=p.communicate(timeout=5);self.assertEqual(p.returncode,0,err)
            p=start()
            try:self.assertEqual(request('status')['result']['stage'],'egg');self.assertTrue(request('action',{'action':'start_journey','operation_id':'start','args':{'region_id':'johto'}})['result']['duplicate'])
            finally:p.terminate();out,err=p.communicate(timeout=5);self.assertEqual(p.returncode,0,err)
