import unittest
import test_library
from test_shell import HARNESS

class CollectionPolishTests(unittest.TestCase):
    def setUp(self):
        self.t=test_library.LibraryTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def ui(self,events,launch=False,extra=''):
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)') if launch else HARNESS
        self.t.lua('local scenario="unavailable";local events='+events+'\n'+extra+'\n'+h)
    def test_order_title_favourites_roundtrip_and_stable_art(self):
        self.t.lua('''local L=require('library');local g=L.lines('games');local p=L.gamePrefs('game-collection.tsv');L.ensureGames(p,g);p.entries[g[2]].fav=true;p.entries[g[2]].title='My game';assert(L.swapGames(p,g[1],g[2]));assert(L.writeGamePrefs('game-collection.tsv',p));p=L.gamePrefs('game-collection.tsv');L.ensureGames(p,g);local a=L.games(g,1,p);assert(a[1].rom==g[2] and a[1].art==2 and a[1].title=='My game');assert(#L.games(g,6,p)==1);local b=L.games({g[1]},1,p);assert(#b==1 and b[1].rom==g[1]);assert(p.entries[g[2]].fav)''')
    def test_favourite_and_move_via_ui_launch_original_rom(self):
        # Enter games, start edit, favourite, move later, close, launch selected.
        self.ui('{{800,306},{1400,13},{1600,306},{1800,274},{2000,274},{2200,306},{2400,308},{2600,306}}',True)
        self.assertEqual((self.t.d/'launch').read_text(),'roms/GBA/Game 01.gba\n')
        self.assertEqual((self.t.d/'game-collection.tsv').read_text().splitlines()[:2],['roms/GBA/Game 02.gba\t0\t','roms/GBA/Game 01.gba\t1\t'])
    def test_rename_ui_and_original_launch(self):
        # Rename first game by appending A, then navigate to OK (last key).
        self.ui('{{800,306},{1400,13},{1600,274},{1800,274},{2000,274},{2200,306},{2400,306},{2600,276},{2800,306},{3000,308},{3200,306}}',True)
        self.assertIn('roms/GBA/Game 01.gba\t0\tGame 01A\n',(self.t.d/'game-collection.tsv').read_text())
        self.assertEqual((self.t.d/'launch').read_text(),'roms/GBA/Game 01.gba\n')
    def test_quick_settings_media_and_timer_no_toggle(self):
        self.ui('{{800,273},{1000,274},{1200,275},{1400,274},{1600,306},{1800,274},{2000,275},{2200,308},{2400,27,12}}')
        c=(self.t.d/'commands').read_text();self.assertIn('volume 0.05\n',c);self.assertIn('timer 900\n',c);self.assertNotIn('toggle\n',c)
        self.assertEqual((self.t.d/'shell-prefs.txt').read_text().splitlines()[1],'off')
    def test_failed_save_keeps_old_preferences(self):
        self.t.lua('''local L=require('library');local g=L.lines('games');local p=L.gamePrefs('game-collection.tsv');L.ensureGames(p,g);assert(L.writeGamePrefs('game-collection.tsv',p));p.entries[g[1]].title='new';local old=os.rename;os.rename=function()return nil end;assert(not L.writeGamePrefs('game-collection.tsv',p));os.rename=old;assert(L.gamePrefs('game-collection.tsv').entries[g[1]].title=='')''')
    def test_brightness_never_zero_and_missing_device_safe(self):
        d=self.t.d;backlight=d/'backlight';backlight.mkdir();(backlight/'max_brightness').write_text('10\n');(backlight/'brightness').write_text('1\n')
        p=d/'software.lua';p.write_text(p.read_text().replace("Q.backlight='/sys/class/backlight/backlight'", "Q.backlight='backlight'"))
        self.ui('{{800,273},{1000,276},{1200,275},{1400,308},{1600,27,12}}')
        self.assertEqual((backlight/'brightness').read_text(),'2\n')
        (backlight/'max_brightness').unlink()
        self.ui('{{800,273},{1000,275},{1200,308},{1400,27,12}}')
        self.assertEqual((backlight/'brightness').read_text(),'2\n')
