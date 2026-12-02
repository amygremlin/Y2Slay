import os,re,shutil,subprocess,tempfile,unittest,struct
from pathlib import Path
from test_shell import run_lua,BASE

class M4BTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=Path.cwd();os.chdir(self.tmp.name)
        s=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
        for name,body in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',s,re.S): Path(name).write_text(body+'\n')
    def tearDown(self): os.chdir(self.old);self.tmp.cleanup()
    def lua(self,s): Path('test.lua').write_text(s);run_lua(Path('test.lua'))
    def test_library_separate_m4b_books(self):
        self.lua("local L=require('library'); local s={'Audiobooks/One/01.mp3','Audiobooks/One/02.mp3','Audiobooks/One/A.M4B','Audiobooks/One/B.m4b','Music/demo.mp3'};local g=L.music(s,{[3]={title='Novel A'},[4]={title='Novel B'}},{});assert(#g[6]==3 and #g[3]==1);assert(L.bookKey(s[3])~=L.bookKey(s[4]));assert(L.adjacent(s,s[1],1)==s[2] and L.adjacent(s,s[3],1)==nil);L.writeBookmarks('marks',{[s[3]]={path=s[3],pos=1234}});assert(L.bookmarks('marks',s)[s[3]].pos==1234)")
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg host fixture generator unavailable')
    def test_real_aac_metadata_chapters_and_decode(self):
        Path('Audiobooks').mkdir(); shutil.copyfile(BASE/'assets/cartridge-originals/GBA-cartridge.jpg','cover.jpg'); Path('chapters.txt').write_text(';FFMETADATA1\ntitle=Dream Book\nartist=Reader\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle=Opening\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=1000\nEND=2000\ntitle=Ending\n')
        path="Audiobooks/Reader's book.m4b"
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=2','-i','cover.jpg','-f','ffmetadata','-i','chapters.txt','-map','0:a','-map','1:v','-map_metadata','2','-map_chapters','2','-c:a','aac','-c:v','copy','-disposition:v','attached_pic','-f','mp4',path],check=True)
        self.lua('''local M=require('m4b');local p="Audiobooks/Reader's book.m4b";local m=M.read(p);assert(m.title=='Dream Book' and m.artist=='Reader' and m.duration>1.9 and m.duration<2.2);assert(m.image and m.image:sub(1,2)=='\\255\\216');assert(#m.chapters==2 and m.chapters[2].title=='Ending' and M.chapterTarget(m.chapters,0,1)==1);local f=assert(io.open('command','w'));f:write(require('m4bstream').command(p,0.5,'ffmpeg'));f:close()''')
        raw=subprocess.check_output(['sh','-c',Path('command').read_text()]);self.assertGreater(len(raw),150000);self.assertLess(len(raw),205000);self.assertTrue(any(raw));self.assertEqual(len(raw)%4,0)
    def test_corrupt_and_extended_atoms(self):
        Path('broken.m4b').write_bytes(struct.pack('>I4s',1,b'moov')+b'\xff'*8);self.lua("local M=require('m4b');local m=M.read('broken.m4b');assert(m.duration==0 and #m.chapters==0);assert(not M.is('file.mp3'))")
    def test_queue_stream_seek_pause_eof(self):
        self.lua('''local opened,closed,vol=0,0,0;local output; package.preload.ffi=function() return {copy=function(_,s,n) assert(#s>=n) end} end
love={audio={newQueueableSource=function(r,b,c,n) assert(r==32000 and b==16 and c==2 and n==6);local o={q=0,playing=false};function o:queue(d) assert(d.frames>0);self.q=self.q+1;return true end;function o:getFreeBufferCount() return 6-self.q end;function o:play() self.playing=true;return true end;function o:isPlaying()return self.playing end;function o:pause()self.playing=false end;function o:stop()self.playing=false;self.q=0 end;function o:release()end;function o:setVolume(v)vol=v end;output=o;return o end},sound={newSoundData=function(n) return {frames=n,getPointer=function()return 0 end,release=function()end} end}}
local starts={};local function pipe(p,t) opened=opened+1;starts[#starts+1]=t;local n=64000;return {read=function(_,k) if n==0 then return '',true end;local z=math.min(n,k);n=n-z;return string.rep('a',z) end,close=function()closed=closed+1;return true end} end
local s=require('m4bstream').new('Audiobooks/Test.m4b',{duration=10.5,chapters={}},pipe);assert(s:getDuration()==10.5);s:setVolume(.4);s:seek(10);assert(s:tell()==10 and opened==0);s:play();s:pump();assert(opened==1 and starts[1]==10 and output.q==2 and output.playing and vol==.4);s:pause();s:pump();assert(not s:isPlaying());s:play();s:pump();assert(output.playing);output.q=0;output.playing=false;s:pump();assert(not s:isPlaying() and s:tell()==10.5 and closed==1);s:seek(4);s:play();s:pump();assert(starts[2]==4);s:stop();s:release();assert(closed==2)''')
