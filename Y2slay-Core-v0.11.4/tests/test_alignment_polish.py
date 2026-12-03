import unittest
from pathlib import Path
import test_library
from test_library import HARNESS
from test_shell import BASE

class AlignmentPolishTests(unittest.TestCase):
    def setUp(self):
        self.t=test_library.LibraryTests(); self.t.setUp()
    def tearDown(self): self.t.tearDown()
    def runui(self,events,h=HARNESS,setup=''):
        # Route only the new read-only system telemetry and display anchor to a fixture.
        prefix=r'''local actualOpen=io.open;local actualRename=os.rename;local actualRemove=os.remove
io.open=function(p,...) if p=='/run/y2slay/status' then p='system-status' elseif p=='/run/y2slay/display-clock' then p='display-clock' elseif p=='/run/y2slay/display-clock.tmp' then p='display-clock.tmp' elseif p=='/proc/uptime' then p='uptime-fixture' end;return actualOpen(p,...) end
os.rename=function(a,b) if a=='/run/y2slay/display-clock.tmp' then a='display-clock.tmp';b='display-clock' end;return actualRename(a,b) end
os.remove=function(a) if a=='/run/y2slay/display-clock.tmp' then a='display-clock.tmp' end;return actualRemove(a) end
'''
        (self.t.d/'uptime-fixture').write_text('1000.00 50.0\n')
        self.t.lua('local scenario="unavailable";local events='+events+'\n'+prefix+setup+'\n'+h)
    def test_symmetric_home_cover_and_footer(self):
        (self.t.d/'status').write_text('true\n77\n192\n0.65\nMusic/Z.mp3\n')
        (self.t.d/'cover').write_bytes(b'Music/Z.mp3\nTitle\nArtist\nAlbum\n6789AB\n'+bytes([80])*19200)
        h=HARNESS.replace('function sd.SDL_UpperBlit() return 0 end',r'''local seenCover,seenLeft,seenRight=false,false,false
function sd.SDL_UpperBlit(s,_,_,r)
 local x,y=r[0].x,r[0].y
 if s.depth==24 and s.w==80 and s.h==80 then assert(x==23 and y==39);seenCover=true end
 if s.w==23 and s.h==15 then if x==12 and y==222 then seenLeft=true elseif x==266 and y==222 then seenRight=true end end
 return 0
end''').replace('assert(code==0 and flips>2)','assert(code==0 and flips>=1 and seenCover and seenLeft and seenRight)')
        self.runui('{{900,0,12}}',h)
    def test_battery_report_fresh_and_stale_and_zero(self):
        # 0% is a real reading; unknown/stale is not rendered as 0%.
        for stamp,percent,expected,estimated in [('990','74','74%',0),('900','74','--',0),('990','0','0%',0),('990','101','--',0),('990','74','~74%',1)]:
            with self.subTest(stamp=stamp,percent=percent):
                (self.t.d/'system-status').write_text(f'schema=1\nuptime={stamp} 0\nbattery_percent={percent}\nbattery_percent_estimated={estimated}\n')
                source=(self.t.d/'software.lua').read_text();anchor="batteryLabel=n~=nil and ((Q.batterySample[3] and '~' or '')..n..'%') or '--'"
                self.assertIn(anchor,source)
                (self.t.d/'software.lua').write_text(source.replace(anchor,anchor+f';assert(batteryLabel=="{expected}",batteryLabel)'))
                try:
                    h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=1)')
                    self.runui('{{600,0,12}}',h)
                finally:(self.t.d/'software.lua').write_text(source)
    def test_display_clock_editor_and_elapsed_minutes(self):
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=2)')
        # Settings, Clock & power, clock. Initial unset: 12:00. Set 13:01.
        self.runui('{{100,276},{250,306},{400,274},{600,306},{950,306},{1100,273},{1250,275},{1400,273},{1550,306},{1800,0,12}}',h,'os.time=function()return 0 end')
        self.assertEqual((self.t.d/'display-clock').read_text(),'781 1000.000\n')
        self.assertFalse((self.t.d/'PetClockSet.txt').exists())
        source=(self.t.d/'software.lua').read_text();anchor="Q.clockSource='manual' end"
        (self.t.d/'display-clock').write_text('1439 940.000\n')
        (self.t.d/'software.lua').write_text(source.replace(anchor,"Q.clockSource='manual';assert(clockLabel=='00:00') end"))
        self.runui('{{600,0,12}}',h.replace('flips>=2','flips>=1'),'os.time=function()return 0 end')
    def test_music_back_on_right(self):
        h=HARNESS.replace('function sd.SDL_UpperBlit() return 0 end',r'''local seen=false
function sd.SDL_UpperBlit(s,_,_,r) if s.w==15 and s.h==15 and r[0].x==274 and r[0].y==222 then seen=true end;return 0 end''').replace('assert(code==0 and flips>2)','assert(code==0 and flips>=2 and seen)')
        self.runui('{{100,275},{300,306},{900,0,12}}',h)

class ArtworkAspectTests(unittest.TestCase):
    def test_landscape_and_portrait_fit_in_both_art_sizes(self):
        import os
        from unittest.mock import patch
        t=test_library.LibraryTests();t.setUp()
        try:
            with patch.dict(os.environ,{'Y2SLAY_AUDIO_WORKER':'1'}):
                t.lua(r'''local src={stop=function()end,release=function()end,getDuration=function()return 120 end,setVolume=function()end,play=function()return true end,pause=function()end,seek=function()end,tell=function()return 0 end,isPlaying=function()return true end}
local Cover=require('cover');Cover.read=function(p)return {title='Test',artist='Artist',album='Album',image=p} end
love={timer={sleep=function()end},filesystem={getInfo=function()return {}end,newFileData=function(b)return b end},audio={newSource=function()return src end},image={newImageData=function(b)
 local w,h=160,80;if b=='Music/A.mp3' then w,h=80,160 end
 return {getDimensions=function()return w,h end,getPixel=function(_,x,y)assert(x>=0 and x<w and y>=0 and y<h);return 1,0,0,1 end,release=function()end}
end},event={quit=function()end}}
local function cmd(s)local f=assert(io.open('commands','a'));f:write(s,'\n');f:close()end
local function step(n)for i=1,n do love.update(.1)end end
local function cover()local f=assert(io.open('cover','rb'));for i=1,5 do f:read('*l')end;local raw=f:read('*a');f:close();assert(#raw==80*80*3);return raw end
local function thumb(n)local f=assert(io.open('thumbs/music'..n,'rb'));local raw=f:read('*a');f:close();assert(#raw==48*48*4);return raw end
local function pix(raw,n,bpp,x,y)return raw:byte((y*n+x)*bpp+1,(y*n+x)*bpp+bpp)end
dofile('main.lua');love.load();cmd('play Music/Z.mp3');cmd('thumb music 1');step(12)
local a=cover();assert(pix(a,80,3,40,19)==26 and pix(a,80,3,0,20)==255 and pix(a,80,3,79,59)==255 and pix(a,80,3,40,60)==26)
local b=thumb(1);local _,_,_,alpha=pix(b,48,4,24,11);assert(alpha==0);local r,g,bl,al=pix(b,48,4,47,35);assert(r==255 and g==0 and bl==0 and al==255)
cmd('play Music/A.mp3');cmd('thumb music 2');step(12)
a=cover();assert(pix(a,80,3,19,40)==26 and pix(a,80,3,20,0)==255 and pix(a,80,3,59,79)==255 and pix(a,80,3,60,40)==26)
b=thumb(2);_,_,_,alpha=pix(b,48,4,11,24);assert(alpha==0);r,g,bl,al=pix(b,48,4,35,47);assert(r==255 and g==0 and bl==0 and al==255)
''')
        finally:t.tearDown()
