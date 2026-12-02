import os, tempfile, unittest, subprocess, textwrap
from pathlib import Path
import test_music_session as music
BASE=Path(__file__).resolve().parents[1]
SHELL=BASE/'overlay/usr/share/y2slay/shell.sh'
class BackgroundTests(unittest.TestCase):
    def test_native_media_chord_and_command_c_cpp(self):
        source=r'''
#include "y2slay-pilot.h"
#include <assert.h>
int main(int argc,char **argv) {
 int held=0; assert(argc==2); setenv("Y2SLAY_MEDIA_COMMANDS",argv[1],1);
 assert(y2_media_enabled()); assert(y2_media_chord(&held,0,1,0,0)==0);
 assert(y2_media_chord(&held,1,1,0,0)==1); assert(y2_media_volume(1));
 assert(y2_media_chord(&held,1,1,0,0)==0); assert(y2_media_chord(&held,1,0,0,0)==0);
 assert(y2_media_chord(&held,1,1,1,0)==0); assert(y2_media_chord(&held,1,0,0,0)==0);
 assert(y2_media_chord(&held,1,0,1,1)==0); assert(y2_media_chord(&held,0,0,0,0)==0);
 assert(y2_media_chord(&held,1,0,1,0)==-1); assert(y2_media_volume(-1));
 assert(!y2_media_volume(2)); unsetenv("Y2SLAY_MEDIA_COMMANDS"); assert(!y2_media_volume(1));return 0;
}'''
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'test.c').write_text(source)
            for cc,lang in [('cc','c'),('c++','c++')]:
                commands=d/'commands';commands.write_text('')
                subprocess.run([cc,'-x',lang,'-I',str(BASE/'emulators/shared'),str(d/'test.c'),'-lz','-o',str(d/'test')],check=True)
                subprocess.run([str(d/'test'),str(commands)],check=True)
                self.assertEqual(commands.read_text(),'volume 0.05\nvolume -0.05\n')
    def test_worker_media_gain_clamps_and_persists(self):
        t=music.MusicSessionTests();t.setUp()
        try:
            t.lua('cmd("play Music/demo.mp3");step(8);position=12;cmd("volume -0.05");step(4);assert(playing and math.abs(volume-.6)<.00001 and opened==1);cmd("volume -1");step(4);assert(volume==0 and playing);cmd("volume 1");step(4);assert(volume==1 and playing);cmd("volume nan");step(4);assert(volume==1 and snapshot():find("1.000",1,true))')
        finally:t.tearDown()
    def test_shell_handoff_worker_lifetime(self):
        for enabled in (False,True):
            with self.subTest(enabled=enabled),tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp);root=d/'root';root.mkdir()
                for folder in ('Music','Audiobooks','Playlists'):(root/folder).mkdir()
                if enabled:
                    (root/'ENABLE-BACKGROUND-AUDIO.txt').touch();(root/'ENABLE-EMULATOR-PILOT.txt').touch()
                def executable(name,body):
                    p=d/name;p.write_text('#!/usr/bin/env python3\n'+textwrap.dedent(body));p.chmod(0o755);return str(p)
                worker=executable('worker', '''
                    import os,time,pathlib
                    ipc=pathlib.Path(os.environ['Y2SLAY_IPC']); log=pathlib.Path(os.environ['TEST_LOG'])
                    with log.open('a') as f:f.write('worker '+str(ipc)+'\\n')
                    while 'quit\\n' not in (ipc/'commands').read_text():time.sleep(.02)
                ''')
                ui=executable('ui', '''
                    import os,pathlib,time,sys
                    ipc=pathlib.Path(os.environ['Y2SLAY_IPC']); log=pathlib.Path(os.environ['TEST_LOG']); mark=pathlib.Path(os.environ['TEST_MARK'])
                    time.sleep(.15)
                    with log.open('a') as f:f.write('ui '+str(ipc)+'\\n')
                    if not mark.exists():mark.touch();(ipc/'launch').write_text('roms/GBA/game.gba\\n');sys.exit(42)
                ''')
                broker=executable('broker', '''
                    import os,pathlib,sys
                    if sys.argv[1]=='session-index':
                        for name in ('games','tracks','playlists'):(pathlib.Path(sys.argv[3])/name).touch()
                    elif sys.argv[1]=='index':pathlib.Path(sys.argv[3]).touch()
                    elif sys.argv[1]=='run':
                        with pathlib.Path(os.environ['TEST_LOG']).open('a') as f:f.write('game '+os.environ.get('Y2SLAY_MEDIA_COMMANDS','none')+'\\n')
                ''')
                # Exercise the actual shell lifecycle with fake subprocesses instead of device binaries.
                s=SHELL.read_text().split('cd "$ROOT" || exit 1\n# Each audio-worker',1)[1];s='cd "$ROOT" || exit 1\n# Each audio-worker'+s
                s=s.replace('/usr/bin/python3 "$BROKER"',broker).replace('/usr/bin/love',worker).replace('/usr/bin/luajit',ui).replace('/run/y2slay/power',str(d/'no-power')).replace('; sync','; :')
                env=dict(os.environ,ROOT=str(root),TEST_LOG=str(d/'log'),TEST_MARK=str(d/'mark'))
                cp=subprocess.run(['sh','-c',s],env=env,capture_output=True,text=True,timeout=15)
                self.assertEqual(cp.returncode,0,cp.stdout+cp.stderr)
                lines=(d/'log').read_text().splitlines();workers=[l.split(' ',1)[1] for l in lines if l.startswith('worker ')];uis=[l.split(' ',1)[1] for l in lines if l.startswith('ui ')];game=[l.split(' ',1)[1] for l in lines if l.startswith('game ')]
                self.assertEqual(len(uis),2);self.assertEqual(len(workers),1 if enabled else 2)
                self.assertEqual(game,[workers[0]+'/commands' if enabled else 'none']);self.assertEqual(uis[0]==uis[1],enabled)
                self.assertTrue(all(not Path(p).exists() for p in workers))
