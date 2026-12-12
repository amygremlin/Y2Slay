import os, tempfile, unittest, types
from pathlib import Path
from unittest.mock import patch
from test_games import broker
import test_library
from test_shell import HARNESS

class RPGTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'Y2slay';self.rel="roms/RPG/Yume Nikki 0.10";self.game=self.root/self.rel;self.game.mkdir(parents=True)
        (self.game/'RPG_RT.ldb').write_bytes(b'fixture');(self.game/'rpg_rt.LMT').write_bytes(b'fixture');self.req=self.root/'request';self.req.write_text(self.rel+'\n');self.engine=self.root/'test-player';self.engine.write_text('fake');self.engine.chmod(0o755);self.calls=[]
    def tearDown(self):self.tmp.cleanup()
    def invoke(self,argv,**kwargs):self.calls.append((argv,kwargs));return types.SimpleNamespace(returncode=0)
    def launch(self,invoke=None):
        with patch.object(broker.os,'sync'):return broker.run_game(self.root,self.req,invoke=invoke or self.invoke,easyrpg=self.engine)
    def test_index_projects_not_resources(self):
        (self.game/'Map').mkdir();(self.game/'Map/RPG_RT.ldb').touch();(self.game/'Map/RPG_RT.lmt').touch();invalid=self.game.parent/'incomplete';invalid.mkdir();(invalid/'RPG_RT.ldb').touch();(self.game.parent/'alias').symlink_to(self.game,target_is_directory=True)
        self.assertEqual(broker.catalog(self.root),[self.rel]);(self.game/'rpg_rt.LMT').unlink();self.assertEqual(broker.catalog(self.root),[])
    def test_native_launch_and_history(self):
        (self.game/'Save01.lsd').write_bytes(b'original save');(self.root/'ENABLE-RESUME-PILOT.txt').touch();self.assertEqual(self.launch(),0);argv,kw=self.calls[0];self.assertEqual(argv,[str(self.engine),'--project-path',str(self.game)]);self.assertEqual(kw['cwd'],str(self.game));self.assertEqual((self.root/'last-game.txt').read_text(),self.rel+'\n');self.assertEqual((self.game/'Save01.lsd').read_bytes(),b'original save');self.assertIn('save status unknown',(self.root/'game-result.txt').read_text())
    def test_missing_engine_preserves_history_and_rejects_symlink(self):
        (self.root/'last-game.txt').write_text('previous\n');self.engine.unlink();self.assertEqual(self.launch(),1);self.engine.symlink_to('/bin/true');self.assertEqual(self.launch(),1);self.assertEqual((self.root/'last-game.txt').read_text(),'previous\n');self.assertFalse(self.calls)
    def test_rpg_and_rom_names_do_not_collide(self):
        base=self.root/'roms/GB';base.mkdir();(base/'Yume Nikki 0.10.gb').touch();self.assertEqual(self.launch(),0)
    def test_bad_request_and_exclusive_audio(self):
        with patch.dict(os.environ,{'Y2SLAY_MEDIA_COMMANDS':'/tmp/test'}):self.assertEqual(self.launch(),1)
        self.req.write_text('roms/RPG/../GB\n');self.assertEqual(self.launch(),1);self.assertFalse(self.calls)
    def test_failed_exit_is_not_save(self):
        self.assertEqual(self.launch(lambda *a,**k:types.SimpleNamespace(returncode=7)),1);self.assertIn('EasyRPG exit 7',(self.root/'game-result.txt').read_text())
    def test_rpg_grid_iris_and_last_played(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'games').write_text('roms/GBA/Game.gba\n'+self.rel+'\n')
            t.lua("local L=require('library');local g=L.games(L.lines('games'),6);assert(#g==1 and g[1].title=='Yume Nikki 0.10' and g[1].sub=='RPG Maker 2000 / 2003');assert(#L.games(L.lines('games'),1)==2)")
            harness=HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)')
            t.lua('local scenario="unavailable"; local events={{800,306},{1600,304},{1800,304},{2000,304},{2200,304},{2400,304},{2600,306}}\n'+harness)
            self.assertEqual((t.d/'launch').read_text(),self.rel+'\n');(t.d/'last-game.txt').write_text(self.rel+'\n')
            t.lua('local scenario="unavailable"; local events={{800,275},{1400,275},{2000,306}}\n'+harness);self.assertEqual((t.d/'launch').read_text(),self.rel+'\n')
        finally:t.tearDown()
    def test_rpg_artwork_filename_with_dot(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'games').write_text(self.rel+'\n');p=t.d/'icons/RPG';p.mkdir(parents=True);(p/'Yume Nikki 0.10.png').write_bytes(b'game art fixture');(t.d/'commands').write_text('thumb game 1\n')
            with patch.dict(os.environ,{'Y2SLAY_AUDIO_WORKER':'1'}):
                t.lua('''love={timer={sleep=function()end},filesystem={newFileData=function(b)return b end},image={newImageData=function(b)assert(b=='game art fixture');return {getDimensions=function()return 128,128 end,getPixel=function()return .2,.4,.6,1 end,release=function()end} end},event={quit=function()end}};dofile('main.lua');love.load();for i=1,12 do love.update(.05) end;love.quit();local f=assert(io.open('thumbs/game1','rb'));assert(#f:read('*a')==48*48*4);f:close()''')
        finally:t.tearDown()
