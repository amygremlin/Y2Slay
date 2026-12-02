import os, unittest
from pathlib import Path
import test_audiobooks
from test_shell import HARNESS

class ListeningPolishTests(unittest.TestCase):
    def setUp(self):
        self.t=test_audiobooks.AudiobookTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def worker(self,tail):
        self.t.lua('''local position,playing,opened,pitch=0,false,'',1
local function source(p)
 opened=p;position=0;playing=false;pitch=1
 return {stop=function() playing=false end,release=function() end,getDuration=function() return 200 end,setVolume=function() end,setPitch=function(_,v)pitch=v end,play=function() playing=true;return true end,pause=function() playing=false end,seek=function(_,t)position=t end,tell=function()return position end,isPlaying=function()return playing end,chapters=p:match('m4b$') and {{start=0,title='First'},{start=50,title='Second'}} or nil}
end
package.loaded.m4bstream={reap=function()end,new=function(p)return source(p)end}
love={timer={sleep=function()end},filesystem={getInfo=function(p)local f=io.open(p);if f then f:close();return {} end end},audio={newSource=source},event={quit=function()end}}
local function cmd(s)local f=assert(io.open('commands','a'));f:write(s,'\\n');f:close()end
local function step(n)for i=1,n do love.update(.1) end end
local function status()return require('library').lines('status')end
local function marks()return require('library').bookmarks('audiobook-bookmarks.tsv',require('library').lines('tracks'))end
dofile('main.lua');love.load();
'''+tail)
    def test_speed_book_only_and_saved(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);position=42;cmd('speed 1');step(4);assert(pitch==1.25 and position==42 and tonumber(status()[9])==1.25);cmd('speed 1');step(4);assert(pitch==1.5);cmd('play Music/demo.mp3');step(8);assert(pitch==1 and marks()['Audiobooks/Book A'].pos==42);cmd('speed 1');step(4);assert(pitch==1);cmd('book Audiobooks/Book A/01.mp3');step(8);assert(pitch==1.5 and position==42)''')
        self.assertEqual(Path('audiobook-speed.txt').read_text(),'1.5\n')
    def test_restore_speed_paused(self):
        Path('audiobook-speed.txt').write_text('1.75\n');Path('music-session.txt').write_text('Y2M1\nAudiobooks/Book A/01.mp3\n84.125\n0.4\nplaying\n')
        self.worker('step(8);assert(pitch==1.75 and position==84.125 and not playing)')
    def test_mp3_chapter_timer_stops_at_next_chapter(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);position=100;cmd('timer chapter');step(4);assert(status()[10]=='chapter');position=199.8;step(4);playing=false;position=0;step(10);assert(opened=='Audiobooks/Book A/02.mp3' and not playing and position==0);assert(marks()['Audiobooks/Book A'].path==opened);cmd('toggle');step(4);assert(playing)''')
    def test_m4b_chapter_timer_boundary(self):
        Path('Audiobooks/Book.m4b').touch();with_tracks=Path('tracks');with_tracks.write_text(with_tracks.read_text()+'Audiobooks/Book.m4b\n')
        self.worker('''cmd('play Audiobooks/Book.m4b');step(8);position=20;cmd('timer chapter');step(4);assert(status()[10]=='chapter');position=50.4;step(4);assert(not playing and position==50 and marks()['Audiobooks/Book.m4b'].pos==50);cmd('toggle');step(4);assert(playing);cmd('timer chapter');step(4);cmd('seek -30');step(4);assert(status()[10]~='chapter')''')
    def test_timer_cancel_on_switch_and_wall_timer(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);cmd('timer chapter');step(4);cmd('play Music/demo.mp3');step(8);assert(status()[10]~='chapter' and playing);cmd('timer 1');step(20);assert(not playing)''')
    def test_player_speed_timer_ui(self):
        os.environ.pop('Y2SLAY_AUDIO_WORKER',None)
        Path('status').write_text('true\n20\n200\n0.65\nAudiobooks/Book A/01.mp3\n0\n\n\n1\n\n')
        self.t.lua('local scenario="unavailable";local events={{800,304},{1400,273},{1600,274},{1800,304},{2000,308},{2400,27,12}}\n'+HARNESS)
        commands=Path('commands').read_text();self.assertIn('speed 1\n',commands);self.assertIn('speed -1\n',commands);self.assertIn('timer chapter\n',commands)
    def test_m4b_pitch_preserved_across_seek(self):
        self.t.lua('''local pitch=1;love={audio={newQueueableSource=function()pitch=1;return {setVolume=function()end,setPitch=function(_,p)pitch=p end,stop=function()end,release=function()end}end}};local s=require('m4bstream').new('Audiobooks/Book.m4b',{duration=100},function()error('unexpected pipe')end);s:setPitch(1.5);s:seek(42);assert(pitch==1.5 and s:tell()==42)''')
