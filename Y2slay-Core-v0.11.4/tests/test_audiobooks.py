import os, tempfile, unittest
from pathlib import Path
from test_library import extract
from test_shell import run_lua, HARNESS

class AudiobookTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.d=Path(self.tmp.name); self.old=Path.cwd(); os.chdir(self.d); extract(self.d)
        self.env={k:os.environ.get(k) for k in ('Y2SLAY_IPC','Y2SLAY_AUDIO_WORKER')}; os.environ['Y2SLAY_IPC']=str(self.d); os.environ['Y2SLAY_AUDIO_WORKER']='1'
        self.paths=['Audiobooks/Book A/01.mp3','Audiobooks/Book A/02.mp3','Audiobooks/Book B/01.mp3','Music/demo.mp3']
        for p in self.paths: Path(p).parent.mkdir(parents=True,exist_ok=True); Path(p).touch()
        Path('tracks').write_text('\n'.join(self.paths)+'\n'); Path('games').touch(); Path('commands').touch(); Path('thumbs').mkdir()
    def tearDown(self):
        os.chdir(self.old)
        for k,v in self.env.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
        self.tmp.cleanup()
    def lua(self,src):
        p=self.d/'test.lua';p.write_text(src);run_lua(p)
    def worker(self,tail):
        self.lua('''local position,playing,opened=0,false,''
local src={stop=function() playing=false end,release=function() end,getDuration=function() return 200 end,setVolume=function() end,play=function() playing=true; return true end,pause=function() playing=false end,seek=function(_,t) position=t end,tell=function() return position end,isPlaying=function() return playing end}
love={timer={sleep=function()end},filesystem={getInfo=function(p) local f=io.open(p);if f then f:close();return {} end end},audio={newSource=function(p) opened=p;position=0;playing=false;return src end},event={quit=function()end}}
local function cmd(s) local f=assert(io.open('commands','a'));f:write(s,'\\n');f:close() end
local function step(n) for i=1,n do love.update(.1) end end
local function marks() return require('library').bookmarks('audiobook-bookmarks.tsv',require('library').lines('tracks')) end
dofile('main.lua');love.load();
'''+tail)
    def test_book_groups_and_navigation(self):
        self.lua('''local L=require('library');local s=L.lines('tracks');local g=L.music(s,{},{});assert(#g[3]==1 and #g[6]==2);assert(g[6][1].title=='Book A' and #g[6][1].tracks==2);assert(L.adjacent(s,s[2],1)==nil and L.adjacent(s,s[1],1)==s[2]);assert(L.adjacent(s,s[4],1)==s[4]);assert(L.bookKey('Audiobooks/Standalone.mp3')=='Audiobooks/Standalone.mp3')''')
    def test_independent_bookmarks(self):
        self.worker('''cmd('play Audiobooks/Book A/02.mp3');step(8);position=42;cmd('play Music/demo.mp3');step(8);assert(marks()['Audiobooks/Book A'].pos==42);cmd('play Audiobooks/Book B/01.mp3');step(8);position=73;cmd('book Audiobooks/Book A/01.mp3');step(8);assert(opened=='Audiobooks/Book A/02.mp3' and position==42 and playing);assert(marks()['Audiobooks/Book B'].pos==73)''')
    def test_bookmark_reopen_after_restart(self):
        Path('audiobook-bookmarks.tsv').write_text('Audiobooks/Book A/02.mp3\t83.250\nAudiobooks/deleted.mp3\t10\n')
        self.worker('''cmd('book Audiobooks/Book A/01.mp3');step(8);assert(opened=='Audiobooks/Book A/02.mp3' and position==83.25);assert(marks()['Audiobooks/deleted.mp3']==nil)''')
    def test_chapter_autoadvance_and_timer(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);position=199.8;step(4);playing=false;position=0;step(10);assert(opened=='Audiobooks/Book A/02.mp3' and playing);position=198.9;cmd('timer 1');step(20);assert(not playing and opened=='Audiobooks/Book A/02.mp3')''')
    def test_book_grid_resume_action(self):
        os.environ.pop('Y2SLAY_AUDIO_WORKER',None)
        self.lua('local scenario="unavailable";local events={{800,275},{1400,306},{2000,304},{2200,304},{2400,304},{2600,304},{2800,304},{3400,306},{4000,32},{4600,27,12}}\n'+HARNESS)
        self.assertIn('book Audiobooks/Book A/01.mp3\n',Path('commands').read_text())
