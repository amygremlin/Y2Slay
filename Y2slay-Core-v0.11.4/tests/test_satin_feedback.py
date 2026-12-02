import os, unittest
from unittest.mock import patch
import test_library
from test_library import HARNESS, BASE

class SatinFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.t=test_library.LibraryTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def ui(self,events,h=HARNESS):self.t.lua('local scenario="unavailable";local events='+events+'\n'+h)
    def cover(self,track,value):
        return (f'Music/{track}.mp3\nTitle\nArtist\nAlbum\n6789AB\n').encode()+bytes([value])*19200
    def test_new_cover_fades_and_finishes_opaque(self):
        (self.t.d/'status').write_text('true\n0\n100\n0.65\nMusic/Z.mp3\n')
        (self.t.d/'cover').write_bytes(self.cover('Z',80))
        (self.t.d/'nextcover').write_bytes(self.cover('A',150))
        h=HARNESS.replace('function sd.SDL_SetAlpha() return 0 end', '''local faded,finished=false,false
function sd.SDL_SetAlpha(s,flags,a) if s.depth==24 then if flags==65536 and a>0 and a<255 then faded=true elseif faded and flags==0 and a==255 then finished=true end end;return 0 end''')
        h=h.replace('ticks=ticks+n', '''if ticks<700 and ticks+n>=700 then
 local f=assert(io.open('status','w'));f:write('true\\n0\\n100\\n0.65\\nMusic/A.mp3\\n');f:close();assert(os.rename('nextcover','cover'))
 end;ticks=ticks+n''')
        h=h.replace('assert(code==0 and flips>2);','assert(code==0 and flips>2 and faded and finished);')
        self.ui('{{2500,27,12}}',h)
    def test_motion_off_has_no_partial_alpha(self):
        (self.t.d/'shell-prefs.txt').write_text('1\noff\n')
        (self.t.d/'status').write_text('true\n0\n100\n0.65\nMusic/Z.mp3\n')
        (self.t.d/'cover').write_bytes(self.cover('Z',80))
        h=HARNESS.replace('function sd.SDL_SetAlpha() return 0 end','function sd.SDL_SetAlpha(s,flags,a) if s.depth==24 then assert(flags==0 and a==255) end;return 0 end')
        h=h.replace('function sd.SDL_Delay(n)','function sd.SDL_Delay(n) assert(n==35)')
        with patch.dict(os.environ,{'Y2SLAY_RETURN_HOME':'1'}):self.ui('{{800,306},{1200,308},{2000,27,12}}',h)
    def test_return_reveal_allows_first_accept_and_settles(self):
        with patch.dict(os.environ,{'Y2SLAY_RETURN_HOME':'1'}):
            h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)')
            # A during return iris enters games; A after the ordinary iris launches selection.
            self.ui('{{50,306},{600,306}}',h)
        self.assertEqual((self.t.d/'launch').read_text(),'roms/GBA/Game 01.gba\n')
    def test_media_press_feedback_settles_without_extra_idle_frames(self):
        (self.t.d/'status').write_text('true\n0\n100\n0.65\nMusic/Z.mp3\n')
        h=HARNESS.replace('function sd.SDL_Delay(n)','''function sd.SDL_Delay(n) if ticks>=1050 then assert(n==35) end''')
        self.ui('{{800,13},{1800,27,12}}',h)
        self.assertEqual((self.t.d/'commands').read_text().count('toggle\n'),1)
    def test_previous_launcher_migrates(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        for h in ('3764811b14a21863a3ab137b317a7c05927b790569ef9013881c344e79057dd1','c89a458b364b7f5029be879fba4d50a57865bdf45478448b8f0e484fdde0c48e'):
            self.assertIn('[ "$installed" = "'+h+'" ]',s)
        self.assertIn('launch.pre0114g-backup.sh',s)

class SatinSoundTests(unittest.TestCase):
    def test_chirps_have_clean_edges_and_no_overlap(self):
        import test_audiobooks
        t=test_audiobooks.AudiobookTests();t.setUp()
        try:
            t.lua(r'''local data,voices,starts={}, {},0
love={timer={sleep=function()end},sound={newSoundData=function(n,r,b,c)
 assert(r==16000 and b==16 and c==1);local samples={};data[#data+1]=samples
 return {setSample=function(_,i,v)assert(math.abs(v)<=1);samples[i+1]=v end,release=function()assert(#samples==n and samples[1]==0 and math.abs(samples[n])<1e-9)end}
end},audio={newSource=function(_,kind)
 assert(kind=='static');local v={active=false};voices[#voices+1]=v
 function v:stop()self.active=false end
 function v:setVolume(g)assert(g==.16 or g==.045)end
 function v:play()for _,a in ipairs(voices)do assert(not a.active)end;self.active=true;starts=starts+1 end
 return v end},filesystem={},event={quit=function()end}}
dofile('main.lua');love.load();local f=assert(io.open('commands','a'));f:write('ui_sound move 0.16\nui_sound accept 0.16\nui_sound back 0.045\nui_sound move 0.16\n');f:close();love.update(.1)
assert(#voices==3 and starts==4 and #data[1]==640 and #data[2]==1120 and #data[3]==1120)
assert(data[2][100]~=data[3][100]);assert(require('library').lines('status')[4]=='0.650')''')
        finally:t.tearDown()
