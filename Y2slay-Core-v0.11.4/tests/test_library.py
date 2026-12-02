import os,re,tempfile,unittest,struct
from pathlib import Path
from test_shell import run_lua,HARNESS,BASE

def extract(d):
    s=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
    for n,b in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',s,re.S): (d/n).write_text(b+'\n')

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.d=Path(self.tmp.name); self.old=Path.cwd(); os.chdir(self.d); extract(self.d)
        self.env=os.environ.get('Y2SLAY_IPC');os.environ['Y2SLAY_IPC']=str(self.d)
        (self.d/'thumbs').mkdir();(self.d/'commands').touch();(self.d/'games').write_text('\n'.join('roms/GBA/Game %02d.gba'%i for i in range(1,17))+'\n')
        (self.d/'tracks').write_text('Music/Z.mp3\nMusic/A.mp3\nMusic/B.mp3\n')
        (self.d/'metadata').write_text('1\tSecond\tSinger A\tAlbum A\tVarious\t2\t0\n2\tFirst\tSinger B\tAlbum A\tVarious\t1\t1\n3\tOther\tSinger A\tAlbum B\t\t1\t1\n')
    def tearDown(self):
        os.chdir(self.old)
        if self.env is None:os.environ.pop('Y2SLAY_IPC',None)
        else:os.environ['Y2SLAY_IPC']=self.env
        self.tmp.cleanup()
    def lua(self,src):
        p=self.d/'test.lua';p.write_text(src);run_lua(p)
    def test_albumartist_grouping_and_track_sort(self):
        self.lua('''local L=require('library');local songs=L.lines('tracks');local m=L.metadata('metadata',songs);local g=L.music(songs,m,{});assert(#g[1]==2 and #g[2]==2 and #g[3]==3);assert(g[1][1].title=='Album A' and g[1][1].art==2);assert(g[1][1].tracks[1]==2 and g[1][1].tracks[2]==1)''')
    def test_playlists_favourites_and_unknown_album(self):
        (self.d/'Mix.m3u').write_text('#EXTM3U\nMusic/B.mp3\nMusic/A.mp3\nMusic/B.mp3\n../../bad.mp3\n');(self.d/'Favourites.m3u').write_text('Music/Z.mp3\n')
        self.lua('''local L=require('library');local s=L.lines('tracks');local g=L.music(s,L.metadata('metadata',s),{'Mix.m3u'});assert(#g[4]==1 and #g[4][1].tracks==2 and g[4][1].tracks[1]==3);assert(g[5][1].art==1);local u=L.music({'Music/Foo/a.mp3','Music/Bar/b.mp3'},{},{});assert(#u[1]==2)''')
    def test_grid_edges_scroll_and_density(self):
        self.lua('''local L=require('library');assert(L.move(1,16,2,'down')==2);assert(L.move(2,16,2,'right')==4);assert(L.move(16,16,2,'right')==16);assert(L.move(4,5,2,'right')==5);assert(L.move(1,0,2,'right')==1);assert(L.scroll(11,2,5,0)==1);assert(L.scroll(1,2,5,3)==0);assert(L.scroll(7,1,4,0)==3)''')
    def test_grid_scroll_launch_exact_rom(self):
        e='{{800,306},{1400,275},{1600,275},{1800,275},{2000,275},{2200,275},{2600,274},{3000,306}}'
        self.lua('local scenario="unavailable";local events='+e+'\n'+HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)'))
        self.assertEqual((self.d/'launch').read_text(),'roms/GBA/Game 12.gba\n')
    def test_album_track_order_and_favourite_ui(self):
        e='{{800,275},{1400,306},{2000,306},{2600,32},{2800,306},{3400,308},{4000,308},{4600,27,12}}'
        self.lua('local scenario="unavailable";local events='+e+'\n'+HARNESS)
        self.assertIn('play Music/A.mp3\n',(self.d/'commands').read_text());self.assertEqual((self.d/'Favourites.m3u').read_text(),'Music/A.mp3\n');self.assertIn('thumb music 2\n',(self.d/'commands').read_text())
    def test_worker_metadata_and_game_icon(self):
        # Execute the real audio-worker Lua with a headless image stub and ID3 fixture.
        (self.d/'Music').mkdir();(self.d/'icons/GBA').mkdir(parents=True)
        def frame(k,v):return k.encode()+struct.pack('>I',len(v))+b'\0\0'+v
        data=frame('TIT2',b'\x03Example')+frame('TALB',b'\x03Album')+frame('TPE2',b'\x03Artist')+frame('TRCK',b'\x033/8')+frame('APIC',b'\x00image/png\x00\x03\x00fixture')
        n=len(data);(self.d/'Music/Z.mp3').write_bytes(b'ID3\x03\0\0'+bytes([n>>21&127,n>>14&127,n>>7&127,n&127])+data)
        (self.d/'icons/GBA/Game 01.png').write_bytes(b'game art fixture')
        (self.d/'commands').write_text('thumb game 1\nthumb music 1\n')
        old=os.environ.get('Y2SLAY_AUDIO_WORKER');os.environ['Y2SLAY_AUDIO_WORKER']='1'
        try:
            self.lua('''love={timer={sleep=function()end},filesystem={newFileData=function(b)return b end},image={newImageData=function(b) assert(b=='game art fixture' or b=='fixture');return {getDimensions=function()return 128,128 end,getPixel=function()return .2,.4,.6,1 end,release=function()end} end},event={quit=function()end}};dofile('main.lua');love.load();for i=1,12 do love.update(.05) end;love.quit();local f=assert(io.open('metadata'));local a=f:read('*l');f:close();assert(a:find('Example',1,true) and a:find('Album',1,true));for _,n in ipairs({'game1','music1'}) do local f=assert(io.open('thumbs/'..n,'rb'));assert(#f:read('*a')==48*48*4);f:close() end''')
        finally:
            if old is None:os.environ.pop('Y2SLAY_AUDIO_WORKER',None)
            else:os.environ['Y2SLAY_AUDIO_WORKER']=old
