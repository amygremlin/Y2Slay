"""Actual Lua worker tests: command stream, hidden playback and attention gates."""
import tempfile, unittest, json
from pathlib import Path
import test_music_session
from test_shell import BASE,run_lua

class QuietWorkerTests(unittest.TestCase):
    def worker(self, code):
        t=test_music_session.MusicSessionTests();t.setUp()
        try:t.lua(code)
        finally:t.tearDown()
    def test_command_handle_reused_and_appends_observed(self):
        self.worker('''local real=io.open;local reads=0;io.open=function(p,m,...) if p:match('/commands$') and m=='r' then reads=reads+1 end;return real(p,m,...) end
step(20);cmd('play Music/demo.mp3');step(8);assert(playing);cmd('volume -0.05');step(4);assert(math.abs(volume-.6)<.0001);cmd('toggle');step(4);assert(not playing);assert(reads==1,reads);love.quit()''')
    def test_missing_command_file_retries(self):
        self.worker('''os.remove('commands');step(5);cmd('play Music/demo.mp3');step(8);assert(playing);love.quit()''')
    def test_hidden_mp3_and_visible_control_cadence(self):
        self.worker('''local last;love.timer.sleep=function(s)last=s end;cmd('play Music/demo.mp3');step(8);assert(playing and last==.05);cmd('display_idle on');step(4);assert(last==.10);cmd('timer 1');step(20);assert(not playing and last==.25);cmd('toggle');step(4);assert(playing and last==.10);cmd('display_idle off');step(4);assert(last==.05);love.quit()''')
    def test_hidden_m4b_keeps_fast_cadence(self):
        self.worker('''require('m4b').is=function()return true end;require('m4bstream').new=function()return src end;local last;love.timer.sleep=function(s)last=s end;cmd('display_idle on');cmd('play Music/demo.mp3');step(8);assert(playing and last==.05);love.quit()''')
    def test_idle_and_consumed_attention_skip_clock_but_live_cry_checks(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);(d/'attention.txt').write_text('');(d/'clock.txt').write_text('bad anchor');p=d/'probe.lua'
            p.write_text('''local M=dofile(%s);local d=%s;local reads=0;local nowCalls=0;local real=io.open;io.open=function(p,...)if p==d..'/clock.txt' then reads=reads+1 end;return real(p,...)end
local a=M.new(d,d,{open=function()error('unexpected cry')end,restore=function()end});local function now()nowCalls=nowCalls+1;return 100 end;for i=1,20 do a:update(.25,now)end;assert(reads==0 and nowCalls==0)
local f=assert(real(d..'/attention.txt','w'));f:write('3 25 105\\n');f:close();a.last=3;for i=1,20 do a:update(.25,now)end;assert(reads==0 and nowCalls==0)
local stopped=false;a.cry={isPlaying=function()return true end,stop=function()stopped=true end,release=function()end};a:update(.25,now);assert(stopped and reads==1 and a.cry==nil)
'''%(json.dumps(str(BASE/'overlay/usr/share/y2slay/pet-audio.lua')),json.dumps(td)))
            run_lua(p)
