import os, subprocess, tempfile, unittest, zlib
from pathlib import Path
from test_games import broker,BASE
qr=broker.qr
# This compiles the identical native gate used by both frontends. Serialization
# callbacks are deliberately synthetic, not emulator cores.
PEER=r'''
#include "y2slay-resume.h"
#include <assert.h>
static Y2Resume state={0};
static int ticks=0, count=0, loaded=0, fail=0, wake=0, sent=0, exited=0;
static const char *rom;
static int save(void *unused,const char *p){
  if(fail)return 0; FILE *f=fopen(p,"wb"); if(!f)return 0;
  fprintf(f,"%d",count);return fclose(f)==0;
}
static int load(void *unused,const char *p){
 FILE *f=fopen(p,"rb");if(!f)return 0;int ok=fscanf(f,"%d",&count)==1;fclose(f);loaded=ok;
 char out[Y2_PATH];snprintf(out,sizeof out,"%s.loaded",rom);f=fopen(out,"w");if(f){fprintf(f,"%d",count);fclose(f);}return ok;
}
static int flush(void *unused){return 1;}
static int chord(void *unused,int paused){
 ++ticks;
 if(state.seq<2)return 0;
 if(loaded || (fail&&state.seq>=5)){
   if(!paused&&!exited){char out[120];snprintf(out,sizeof out,"%s %u exit\n",getenv("Y2SLAY_RESUME_SESSION"),++state.event);y2_rtext("native.event",out);exited=1;}return 0;
 }
 if(!paused&&state.seq==2&&!sent){sent=1;return 1;}
 if(wake&&paused&&state.seq==3&&ticks%5==0)return 1;
 if(wake&&!paused&&state.seq==4&&ticks%5==0)return 1;
 return 0;
}
static void audio(int p){}
static void delay(void){usleep(5000);}
int main(int argc,char **argv){
 assert(argc==2);rom=argv[1];FILE *f=fopen(rom,"r");char mode[32]={0};if(f){fgets(mode,sizeof mode,f);fclose(f);}fail=!strcmp(mode,"fail");wake=!strcmp(mode,"wake");
 const Y2ResumeOps ops={save,load,flush,chord,audio,delay};
 for(;;){int rc=y2_resume_gate(&state,&ops,NULL);if(rc)return rc==1?0:1;count++;usleep(5000);}
}
'''
class NativeResumeTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.d=Path(self.tmp.name);self.root=self.d/'Y2slay';self.rel='roms/GBA/Game.gba';self.rom=self.root/self.rel;self.rom.parent.mkdir(parents=True);self.rom.write_text('save');self.adapters=self.d/'emulators';self.binary=self.adapters/'pilot/regba/regba.elf';self.binary.parent.mkdir(parents=True);(self.root/'ENABLE-RESUME-PILOT.txt').touch()
 def tearDown(self): self.tmp.cleanup()
 def compile(self,compiler='cc',lang='c'):
    p=self.d/'peer.c';p.write_text(PEER);subprocess.run([compiler,'-x',lang,'-I',str(BASE/'emulators/shared'),str(p),'-lz','-o',str(self.binary)],check=True)
 def ctl(self):
    c=qr.Controller(self.root,self.rel,self.binary,standby=.18);c.timeout=2;c.lease=qr.ScreenLease(self.d/'nonexistent');return c
 def test_native_roundtrip_c(self):
    self.compile();self.assertEqual(qr.adapter_for(self.root,self.rel,self.adapters),self.binary)
    self.assertIn('boot resume armed',self.ctl().run());s=qr.Store(self.root);rec=s.current_record();data=s.validate(rec,qr.identity(self.root,self.rel,self.binary)).read_bytes();self.assertTrue(data.isdigit());self.assertEqual(rec['format'],'regba-native-v1');self.assertIn('Returned',self.ctl().run(s.consume()));self.assertEqual(Path(str(self.rom)+'.loaded').read_bytes(),data);self.assertIsNone(s.consume())
 def test_native_cpp_wake_then_save(self):
    self.compile('c++','c++');self.rom.write_text('wake');c=self.ctl();self.assertIn('boot resume armed',c.run());self.assertGreaterEqual(c.last_event,3)
 def test_failed_native_save_restores_live_game(self):
    self.compile();self.ctl().run();s=qr.Store(self.root);old=s.current_record();self.rom.write_text('fail');self.assertIn('Returned',self.ctl().run());self.assertEqual(s.current_record(),old);self.assertIsNone(s.consume())
 def test_crc_mismatch(self):
    c=self.ctl_unbuilt();c.ipc=self.d;c.seq=1;(self.d/'state.tmp').write_bytes(b'state');(self.d/'native.ack').write_text(f'{c.sid} 1 save 1 5 00000000\n');
    with self.assertRaises(qr.ResumeError):c.native_ack('save')
 def ctl_unbuilt(self):
    self.binary.write_bytes(b'fixture');return self.ctl()
 def test_screen_lease_ownership(self):
    d=self.d/'power';d.mkdir();u=self.d/'uptime';u.write_text('10.5 2.0');l=qr.ScreenLease(d,u);l.start();self.assertEqual((d/'request').read_text(),f'lock {l.token} 10\n');u.write_text('11.1 2.0');l.refresh();self.assertEqual((d/'request').read_text(),f'lock {l.token} 11\n');(d/'request').write_text('lock 123 11\n');l.release();self.assertTrue((d/'request').exists())
 def test_battery_atomic(self):
    source=self.d/'battery.c';source.write_text(r'''#include "y2slay-resume.h"
#include <assert.h>
int main(int argc,char**argv){assert(y2_battery_write(argv[1],"old",3));assert(y2_battery_write(argv[1],"new",3));return 0;}''');exe=self.d/'test';subprocess.run(['cc','-I',str(BASE/'emulators/shared'),str(source),'-lz','-o',str(exe)],check=True);p=self.d/'battery.sav';subprocess.run([str(exe),str(p)],check=True);self.assertEqual(p.read_bytes(),b'new');self.assertEqual(list(self.d.glob('battery.sav.tmp.*')),[])
