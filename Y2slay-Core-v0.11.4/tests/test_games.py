import importlib.util, tempfile, unittest, os, re, types
from pathlib import Path
from unittest.mock import patch
from test_shell import run_lua, HARNESS
BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('broker',BASE/'overlay/usr/share/y2slay/game-session.py'); broker=importlib.util.module_from_spec(spec);spec.loader.exec_module(broker)
class GameTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)/'Y2slay'; self.roms=self.root/'roms/GBA';self.roms.mkdir(parents=True)
        self.name="roms/GBA/Adventure's Quest (USA).gba"; (self.root/self.name).write_bytes(b'fixture only')
        self.req=Path(self.tmp.name)/'req'; self.req.write_text(self.name+'\n');self.opk=Path(self.tmp.name)/'regba.opk';self.opk.touch(); self.calls=[]
    def tearDown(self): self.tmp.cleanup()
    def invoke(self,argv,**kwargs):
        self.calls.append((argv,kwargs));return types.SimpleNamespace(returncode=0)
    def run_game(self,invoke=None):
        with patch.object(broker.os,'sync'):
            return broker.run_game(self.root,self.req,'/bin/true',self.opk,invoke or self.invoke)
    def test_launch_as_argv_preserves_spaces_and_quotes(self):
        self.assertEqual(self.run_game(),0);self.assertEqual(self.calls[0][0],['/bin/true','-m','default.gcw0.desktop',str(self.opk),str(self.root/self.name)])
        self.assertEqual((self.root/'last-game.txt').read_text(),self.name+'\n');self.assertIn('save status unknown',(self.root/'game-result.txt').read_text())
    def test_reject_traversal_and_multiple_lines(self):
        for request in ('roms/GBA/../../outside.gba\n',self.name+'\nextra\n',self.name):
            self.req.write_text(request);self.assertEqual(self.run_game(),1)
        self.assertFalse(self.calls);self.assertFalse((self.root/'last-game.txt').exists())
    def test_reject_symlink_and_non_gba(self):
        (self.roms/'link.gba').symlink_to(self.root/self.name);(self.roms/'not.zip').touch();(self.roms/'bad\nname.gba').touch();self.assertEqual(broker.catalog(self.root),[self.name]);self.req.write_text('roms/GBA/link.gba\n');self.assertEqual(self.run_game(),1);self.assertFalse(self.calls)
    def test_duplicate_save_basename_refused(self):
        (self.roms/'nested').mkdir();(self.roms/'nested'/Path(self.name).name.upper()).touch();self.assertEqual(self.run_game(),1);self.assertFalse(self.calls)
    def test_missing_emulator_preserves_history(self):
        self.opk.unlink();(self.root/'last-game.txt').write_text('old\n');self.assertEqual(self.run_game(),1);self.assertEqual((self.root/'last-game.txt').read_text(),'old\n')
    def test_nonzero_emulator_exit_not_a_save_ack(self):
        self.assertEqual(self.run_game(lambda *a,**k:types.SimpleNamespace(returncode=136)),1);self.assertIn('exit 136',(self.root/'game-result.txt').read_text())
    def test_save_files_untouched(self):
        save=self.root.parent/'.gpsp';save.mkdir();(save/'manual.sav').write_bytes(b'save');self.run_game();self.assertEqual((save/'manual.sav').read_bytes(),b'save')
    def test_game_library_and_last_tile_requests(self):
        shell=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
        for label,events in [('library','{{800,306},{1600,306}}'),('last','{{800,275},{1400,275},{2000,306}}')]:
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp);old=Path.cwd();env=os.environ.get('Y2SLAY_IPC');os.environ['Y2SLAY_IPC']=tmp
                try:
                    os.chdir(d)
                    for name,body in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',shell,re.S): (d/name).write_text(body+'\n')
                    (d/'games').write_text(self.name+'\n');(d/'tracks').touch();(d/'commands').touch()
                    if label=='last': (d/'last-game.txt').write_text(self.name+'\n')
                    harness=HARNESS.replace("assert(code==0 and flips>2)","assert(code==42 and flips>=2)")
                    (d/'test.lua').write_text('local scenario="unavailable"; local events='+events+'\n'+harness)
                    run_lua(d/'test.lua');self.assertEqual((d/'launch').read_text(),self.name+'\n');self.assertIn('quit\n',(d/'commands').read_text())
                finally:
                    os.chdir(old)
                    if env is None:os.environ.pop('Y2SLAY_IPC',None)
                    else:os.environ['Y2SLAY_IPC']=env
