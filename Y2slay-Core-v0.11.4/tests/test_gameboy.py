import os, re, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
from test_games import broker, BASE
from test_shell import run_lua, HARNESS

class GameBoyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'Y2slay'
        for system in broker.SYSTEMS: (self.root/'roms'/system).mkdir(parents=True)
        self.gb='roms/GB/Adventure.gb'; self.gbc='roms/GBC/Color.GBC'; self.gba='roms/GBA/Advance.gba'
        for name in (self.gb,self.gbc,self.gba): (self.root/name).write_bytes(b'fixture')
        self.req=self.root/'request'; self.opk=self.root/'gb.opk';self.opk.touch();self.calls=[]
    def tearDown(self): self.tmp.cleanup()
    def invoke(self,argv,**kwargs): self.calls.append(argv);return types.SimpleNamespace(returncode=0)
    def run_rom(self,rom,invoke=None):
        self.req.write_text(rom+'\n')
        with patch.object(broker.os,'sync'):
            return broker.run_game(self.root,self.req,'/bin/true',self.opk,invoke or self.invoke,gambatte=self.opk)
    def test_only_three_systems(self):
        (self.root/'roms/PS').mkdir(); (self.root/'roms/PS/no.bin').touch(); (self.root/'roms/GB/wrong.gba').touch();(self.root/'roms/GBC/wrong.gb').touch()
        self.assertEqual(set(broker.catalog(self.root)),{self.gb,self.gbc,self.gba})
    def test_gb_gbc_launch(self):
        for path in (self.gb,self.gbc):
            self.assertEqual(self.run_rom(path),0)
            self.assertEqual(self.calls[-1],['/bin/true','-m','default.gcw0.desktop',str(self.opk),str(self.root/path)])
            self.assertEqual((self.root/'last-game.txt').read_text(),path+'\n')
            self.assertIn('Gambatte-DMS returned; save status unknown',(self.root/'game-result.txt').read_text())
    def test_shared_save_namespace(self):
        (self.root/'roms/GBC/Adventure.gbc').touch(); self.assertEqual(self.run_rom(self.gb),1); self.assertFalse(self.calls)
        (self.root/'roms/GBC/Adventure.gbc').unlink(); (self.root/'roms/GBA/Adventure.gba').touch();self.assertEqual(self.run_rom(self.gb),0)
    def test_seed_safe_palette_and_ghosting(self):
        broker.seed_lcd(self.root,self.root/'absent-ipu');c=self.root.parent/'.gambatte/settings/default.cfg';s=c.read_text()
        for line in ['SELECTEDSCALER Aspect 1.66x Fast','PALNAME DEFAULT','FILTERNAME DEFAULT','GHOSTING 3','STATEAUTOLOAD 0','STATEAUTOSAVE 0']:
            self.assertIn(line+'\n',s)
        c.write_text('existing settings\n');broker.seed_lcd(self.root,self.root/'absent-ipu');self.assertEqual(c.read_text(),'existing settings\n')
    def test_grid_seed_and_safe_marker(self):
        ipu=self.root/'fake-ipu';ipu.mkdir(); c=broker.seed_lcd(self.root,ipu);self.assertIn('SELECTEDSCALER Aspect DMG-2x\n',c.read_text()); (self.root/'GB-LCD-SAFE.txt').touch();broker.seed_lcd(self.root,ipu);self.assertEqual(c.read_text(),broker.lcd_config(False))
        c.write_text('user changed settings\n');broker.seed_lcd(self.root,ipu);self.assertEqual(c.read_text(),'user changed settings\n')
    def test_symlink_config_not_overwritten(self):
        d=self.root.parent/'.gambatte/settings';d.mkdir(parents=True); target=self.root/'outside';target.write_text('saved');(d/'default.cfg').symlink_to(target);self.assertIsNone(broker.seed_lcd(self.root));self.assertEqual(target.read_text(),'saved')
    def test_first_grid_failure_downgrades_only_seed(self):
        ipu=self.root/'fake-ipu';ipu.mkdir(); real=broker.seed_lcd
        with patch.object(broker,'seed_lcd',lambda r: real(r,ipu)):
            self.assertEqual(self.run_rom(self.gb,lambda *a,**k:types.SimpleNamespace(returncode=1)),1)
        self.assertEqual((self.root.parent/'.gambatte/settings/default.cfg').read_text(),broker.lcd_config(False))
        self.assertIn('safe LCD set',(self.root/'game-result.txt').read_text())
    def test_tabs_launch_correct_rom(self):
        shell=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
        # Home A, wait for iris, one/two/three Y presses, A.
        for number,rom in [(1,self.gb),(2,self.gbc),(3,self.gba)]:
            with self.subTest(rom=rom),tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp);old=Path.cwd();env=os.environ.get('Y2SLAY_IPC');os.environ['Y2SLAY_IPC']=tmp
                try:
                    os.chdir(d)
                    for name,body in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',shell,re.S): (d/name).write_text(body+'\n')
                    (d/'games').write_text('\n'.join([self.gb,self.gbc,self.gba])+'\n');(d/'tracks').touch();(d/'commands').touch()
                    events='{'+','.join(['{800,306}']+['{%d,304}'%(1600+200*i) for i in range(number)]+['{2600,306}'])+'}'
                    harness=HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)')
                    (d/'test.lua').write_text('local scenario="unavailable"; local events='+events+'\n'+harness)
                    run_lua(d/'test.lua');self.assertEqual((d/'launch').read_text(),rom+'\n')
                finally:
                    os.chdir(old)
                    if env is None:os.environ.pop('Y2SLAY_IPC',None)
                    else:os.environ['Y2SLAY_IPC']=env
