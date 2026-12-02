import unittest,tempfile,subprocess,shutil,os,types
from pathlib import Path
from unittest.mock import patch
from test_games import broker
BASE=Path(__file__).resolve().parents[1]
class NativePilotTests(unittest.TestCase):
    def test_native_chords_and_transaction_in_c_and_cpp(self):
        code=r'''
#include "y2slay-pilot.h"
#include <assert.h>
int main(int argc,char **argv){
 char p[Y2_PATH]; int held=0; FILE *f;
 assert(argc==2); assert(setenv("Y2SLAY_MANUAL_STATE",argv[1],1)==0);
 assert(y2_chord(&held,1,1,0,0)==Y2_SAVE);
 assert(y2_chord(&held,1,1,0,0)==Y2_NONE);
 assert(y2_chord(&held,0,1,0,0)==Y2_NONE);
 assert(y2_chord(&held,1,0,1,0)==Y2_LOAD);
 assert(y2_chord(&held,0,0,0,0)==Y2_NONE);
 assert(y2_chord(&held,1,1,1,0)==Y2_NONE);
 assert(y2_chord(&held,1,0,1,0)==Y2_NONE);
 assert(y2_chord(&held,0,0,0,0)==Y2_NONE);
 assert(y2_chord(&held,1,0,0,1)==Y2_EXIT);
 assert(!y2_extract(p));
 assert(y2_temp(p));f=fopen(p,"wb");assert(f);assert(fwrite("fixture",1,7,f)==7);assert(!fclose(f));assert(y2_commit(p,1));
 assert(y2_temp(p)); f=fopen(p,"wb");fputs("bad",f);fclose(f);assert(!y2_commit(p,0));
 assert(y2_extract(p));f=fopen(p,"rb");char buf[8]={0};assert(fread(buf,1,7,f)==7);assert(fgetc(f)==EOF);fclose(f);assert(!strcmp(buf,"fixture"));unlink(p);
 f=fopen(argv[1],"r+b");fputc('X',f);fclose(f);assert(!y2_extract(p));
 unlink(argv[1]); return 0;
}'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); c=p/'test.c';c.write_text(code)
            for tool,lang in [('cc','c'),('c++','c++')]:
                with self.subTest(lang=lang):
                    subprocess.run([tool,'-x',lang,'-I',str(BASE/'emulators/shared'),str(c),'-lz','-o',str(p/'test')],check=True)
                    subprocess.run([str(p/'test'),str(p/'manual.state')],check=True)
    def test_opt_in_broker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'Y2slay'; rom=root/'roms/GBA/Example.gba';rom.parent.mkdir(parents=True);rom.write_bytes(b'rom fixture');request=root/'req';request.write_text('roms/GBA/Example.gba\n'); (root/'ENABLE-EMULATOR-PILOT.txt').touch();pilot=Path(tmp)/'pilot';binary=pilot/'regba/regba.elf';binary.parent.mkdir(parents=True);binary.write_bytes(b'not a real emulator');binary.chmod(0o700);calls=[]
            def fake(cmd,**kw):calls.append((cmd,kw));return types.SimpleNamespace(returncode=0)
            with patch.object(broker.os,'sync'):
                self.assertEqual(broker.run_game(root,request,invoke=fake,pilot_directory=pilot),0)
                self.assertEqual(calls[0][0],[str(binary),str(rom)])
                e=calls[0][1]['env']; self.assertEqual(e['Y2SLAY_CONSOLE'],'GBA'); state=Path(e['Y2SLAY_MANUAL_STATE']);self.assertEqual(state.parent,root/'QuickStates');self.assertRegex(state.name,r'^[0-9a-f]{64}-[0-9a-f]{64}\.y2state$')
                (root/'MUTE-CARTRIDGE-ANIMATION.txt').touch(); (root/'SKIP-CARTRIDGE-ANIMATION.txt').touch(); rom.write_bytes(b'changed');self.assertEqual(broker.run_game(root,request,invoke=fake,pilot_directory=pilot),0);self.assertNotEqual(calls[-1][1]['env']['Y2SLAY_MANUAL_STATE'],str(state))
                self.assertEqual(calls[-1][1]['env']['Y2SLAY_MUTE_ANIMATION'],'1'); self.assertEqual(calls[-1][1]['env']['Y2SLAY_SKIP_ANIMATION'],'1')
                binary.unlink();self.assertEqual(broker.run_game(root,request,invoke=fake,pilot_directory=pilot),1);self.assertEqual(len(calls),2)
