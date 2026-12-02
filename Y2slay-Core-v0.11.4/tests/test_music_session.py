import os, tempfile, unittest
from pathlib import Path
from test_library import extract
from test_shell import run_lua

class MusicSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.d=Path(self.tmp.name); self.old=Path.cwd(); os.chdir(self.d); extract(self.d)
        self.env={k:os.environ.get(k) for k in ('Y2SLAY_IPC','Y2SLAY_AUDIO_WORKER')}; os.environ['Y2SLAY_IPC']=str(self.d); os.environ['Y2SLAY_AUDIO_WORKER']='1'
        (self.d/'Music').mkdir(); (self.d/'Music/demo.mp3').write_bytes(b''); (self.d/'tracks').write_text('Music/demo.mp3\n'); (self.d/'games').touch(); (self.d/'commands').touch()
    def tearDown(self):
        os.chdir(self.old)
        for k,v in self.env.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
        self.tmp.cleanup()
    def lua(self,tail):
        p=self.d/'test.lua';p.write_text('''local position=0; local playing=false; local opened=0; local volume=0
local src={stop=function() playing=false end,release=function() end,getDuration=function() return 200 end,setVolume=function(_,v) volume=v end,play=function() playing=true; return true end,pause=function() playing=false end,seek=function(_,t) position=t end,tell=function() return position end,isPlaying=function() return playing end}
love={timer={sleep=function()end},filesystem={getInfo=function(p) if p=='Music/demo.mp3' then return {} end end},audio={newSource=function() opened=opened+1;return src end},event={quit=function()end}}
local function cmd(s) local f=assert(io.open('commands','a'));f:write(s,'\\n');f:close() end
local function step(n) for i=1,n do love.update(.1) end end
local function snapshot() local f=assert(io.open('music-session.txt'));local t=f:read('*a');f:close();return t end
dofile('main.lua');love.load();
'''+tail);run_lua(p)
    def test_restore_paused(self):
        (self.d/'music-session.txt').write_text('Y2M1\nMusic/demo.mp3\n84.125\n0.400\nplaying\n')
        self.lua('step(8);assert(opened==1 and position==84.125 and volume==.4 and not playing);cmd("toggle");step(4);assert(playing);cmd("quit");step(1);love.quit();assert(snapshot():find("84.125",1,true) and snapshot():find("playing",1,true))')
    def test_missing_or_unindexed_song(self):
        (self.d/'music-session.txt').write_text('Y2M1\nMusic/absent.mp3\n84\n0.5\nplaying\n')
        self.lua('step(8);assert(opened==0 and not playing)')
    def test_timer_pauses_and_checkpoints(self):
        self.lua('cmd("play Music/demo.mp3");step(8);assert(playing);position=30;cmd("timer 1");step(20);assert(not playing);assert(snapshot():find("paused",1,true) and snapshot():find("30.000",1,true))')
    def test_periodic_checkpoint(self):
        self.lua('cmd("play Music/demo.mp3");step(8);position=47.5;step(110);assert(snapshot():find("47.500",1,true))')
