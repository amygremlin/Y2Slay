import os, unittest
import test_library, test_audiobooks
from test_shell import HARNESS

class ComfortTests(unittest.TestCase):
    def setUp(self):
        self.t=test_library.LibraryTests();self.t.setUp()
        self.b=self.t.d/'backlight';self.b.mkdir();(self.b/'max_brightness').write_text('10\n');(self.b/'brightness').write_text('8\n')
        p=self.t.d/'software.lua';p.write_text(p.read_text().replace("Q.backlight='/sys/class/backlight/backlight'", "Q.backlight='backlight'"))
    def tearDown(self):self.t.tearDown()
    def ui(self,events,extra=''):
        self.t.lua('local scenario="unavailable";local events='+events+'\n'+extra+'\n'+HARNESS)
    def test_comfort_restores_on_toggle(self):
        self.ui('{{800,273},{1000,273},{1200,306},{1400,306},{1600,308},{1800,27,12}}')
        self.assertEqual((self.b/'brightness').read_text(),'8\n')
        self.assertIn('ui_sound accept 0.045\n',(self.t.d/'commands').read_text())
        self.assertIn('ui_sound accept 0.16\n',(self.t.d/'commands').read_text())
        self.assertEqual((self.t.d/'shell-prefs.txt').read_text().splitlines()[1],'on')
    def test_comfort_exit_restore_and_actual_dim(self):
        self.ui('{{800,273},{1000,273},{1200,306},{1800,27,12}}', '')
        self.assertEqual((self.b/'brightness').read_text(),'8\n')
        self.assertIn('ui_sound accept 0.045\n',(self.t.d/'commands').read_text())
        # Observe actual dim during playback of mocked event loop.
        self.t.lua('local scenario="unavailable";local events={{800,273},{1000,273},{1200,306},{1800,27,12}}\n'+HARNESS.replace('ticks=ticks+n','if ticks>=1400 and ticks<1750 then local f=assert(io.open("backlight/brightness"));assert(f:read("*l")=="2");f:close() end;ticks=ticks+n'))
    def test_missing_brightness_and_preexisting_dim(self):
        (self.b/'brightness').write_text('1\n');self.ui('{{800,273},{1000,273},{1200,306},{1800,27,12}}');self.assertEqual((self.b/'brightness').read_text(),'1\n')
        (self.b/'max_brightness').unlink();self.ui('{{800,273},{1000,273},{1200,306},{1800,27,12}}');self.assertEqual((self.b/'brightness').read_text(),'1\n')
    def test_sounds_toggle_persists(self):
        # Home right wraps to Settings; open Sound, then select interface sounds.
        self.ui('{{800,276},{1000,306},{1300,275},{1450,306},{1600,274},{1800,306},{2000,308},{2600,27,12}}')
        self.assertEqual((self.t.d/'interface-sounds.txt').read_text(),'off\n')
        (self.t.d/'commands').write_text('');self.ui('{{800,275},{1000,276},{1200,27,12}}')
        self.assertNotIn('ui_sound',(self.t.d/'commands').read_text())

class SoundWorkerTests(unittest.TestCase):
    def setUp(self):self.t=test_audiobooks.AudiobookTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def test_synth_cached_and_independent(self):
        self.t.lua('''local created,played,gains=0,0,{};local sample=0
love={timer={sleep=function()end},sound={newSoundData=function(n,r,b,c)assert(n<=1120 and r==16000 and b==16 and c==1);return {setSample=function(_,i,v)assert(i<n and math.abs(v)<=1);sample=sample+1 end,release=function()end}end},audio={newSource=function(_,kind)assert(kind=='static');created=created+1;return {stop=function()end,setVolume=function(_,v)gains[#gains+1]=v end,play=function()played=played+1 end}end},filesystem={},event={quit=function()end}}
local function cmd(s)local f=assert(io.open('commands','a'));f:write(s,'\\n');f:close()end
dofile('main.lua');love.load();cmd('ui_sound move 0.16');cmd('ui_sound move 0.045');cmd('ui_sound accept 0.16');cmd('ui_sound nope 0.16');cmd('ui_sound move 1');love.update(.1);assert(created==2 and played==3 and sample==1760 and gains[1]==.16 and gains[2]==.045);assert(require('library').lines('status')[4]=='0.650')
''')
