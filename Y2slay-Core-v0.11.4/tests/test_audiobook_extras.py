"""Execute the real audiobook worker and embedded UI, with audio/SDL mocked."""
import os
import unittest
from pathlib import Path
import test_listening_polish as listening
from test_shell import HARNESS


class AudiobookExtrasTests(unittest.TestCase):
    def setUp(self):
        self.fixture = listening.ListeningPolishTests(); self.fixture.setUp()
    def tearDown(self): self.fixture.tearDown()
    def worker(self, script): self.fixture.worker(script)
    def lua(self, script): self.fixture.t.lua(script)

    def test_progress_shelf_and_finished_book(self):
        self.worker('''cmd('play Audiobooks/Book A/02.mp3');step(8);position=80;cmd('toggle');step(4);
local B=require('audiobooks');local L=require('library');local s=L.lines('tracks');local p=assert(B.progress(s));assert(p['Audiobooks/Book A'].pos==80 and p['Audiobooks/Book A'].duration==200);
local g=L.music(s,{},{});assert(#g[7]==1 and g[7][1].sub=='Part 2/2 - 40% of part');
cmd('toggle');step(4);position=199.9;step(4);playing=false;position=0;step(8);g=L.music(s,{},{});assert(#g[7]==0);assert(B.progress(s)['Audiobooks/Book A'].done)''')

    def test_legacy_resume_appears_without_new_progress_file(self):
        Path('audiobook-bookmarks.tsv').write_text('Audiobooks/Book A/02.mp3\t42.000\n')
        self.lua("local L=require('library');local g=L.music(L.lines('tracks'),{},{});assert(#g[7]==1 and g[7][1].sub=='Part 2/2 - 0:00:42')")

    def test_completion_after_pausing_at_final_position(self):
        self.worker('''cmd('play Audiobooks/Book A/02.mp3');step(8);position=199.9;cmd('toggle');step(4);
cmd('toggle');step(4);playing=false;position=0;step(4);
assert(require('audiobooks').progress(require('library').lines('tracks'))['Audiobooks/Book A'].done)''')

    def test_named_bookmarks_rename_jump_delete_and_pause(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);position=42;cmd('mark_add Audiobooks/Book A/01.mp3\\tA favourite scene');step(4);
local B=require('audiobooks');local songs=require('library').lines('tracks');local a=assert(B.marks(songs));assert(#a==1 and a[1].pos==42 and a[1].name=='A favourite scene');
cmd('mark_rename 1\\tThe waterfall');step(4);assert(B.marks(songs)[1].name=='The waterfall');
cmd('toggle');step(4);position=100;cmd('mark_jump 1');step(4);assert(position==42 and not playing);
cmd('part Audiobooks/Book A/02.mp3');step(8);assert(not playing);cmd('mark_jump 1');step(8);assert(opened=='Audiobooks/Book A/01.mp3' and position==42 and not playing);
cmd('mark_delete 1');step(4);assert(#B.marks(songs)==0);cmd('mark_add Audiobooks/Book A/01.mp3\\tNew scene');step(4);assert(B.marks(songs)[1].id==2)''')

    def test_stale_bookmark_request_and_music_cannot_add_marks(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);cmd('mark_add Audiobooks/Book B/01.mp3\\tWrong book');step(4);assert(not io.open('audiobook-marks.tsv'));
cmd('play Music/demo.mp3');step(8);cmd('mark_add Music/demo.mp3\\tMusic');step(4);assert(not io.open('audiobook-marks.tsv'))''')

    def test_bad_extra_data_preserved_while_legacy_resume_works(self):
        bad = 'Y2N1\n1\tAudiobooks/Book A/01.mp3\t42\ttruncated'
        Path('audiobook-marks.tsv').write_text(bad)
        Path('audiobook-bookmarks.tsv').write_text('Audiobooks/Book A/02.mp3\t83.250\n')
        self.worker("cmd('book Audiobooks/Book A/01.mp3');step(8);assert(position==83.25);cmd('mark_add Audiobooks/Book A/02.mp3\\tTest');step(4)")
        self.assertEqual(Path('audiobook-marks.tsv').read_text(), bad)

    def test_empty_metadata_and_oversize_write_do_not_destroy_data(self):
        Path('audiobook-progress.tsv').write_text('')
        Path('audiobook-marks.tsv').write_text('Y2N1\n')
        self.lua('''local B=require('audiobooks');local s=require('library').lines('tracks');local p,err=B.progress(s);assert(p==nil and err);
assert(not B.write('audiobook-marks.tsv',{{id=1,path='Audiobooks/'..string.rep('a',1048576),pos=0,name='Test'}},'marks'));
local f=assert(io.open('audiobook-marks.tsv'));assert(f:read('*a')=='Y2N1\\n');f:close()''')
        self.worker("cmd('book Audiobooks/Book A/01.mp3');step(8);assert(playing)")
        self.assertEqual(Path('audiobook-progress.tsv').read_text(), '')

    def test_failed_bookmark_rename_preserves_file_and_worker_state(self):
        self.worker('''cmd('play Audiobooks/Book A/01.mp3');step(8);position=10;cmd('mark_add Audiobooks/Book A/01.mp3\\tOriginal');step(4);
local rename=os.rename;os.rename=function(a,b)if b=='audiobook-marks.tsv' then return nil end;return rename(a,b)end;
cmd('mark_rename 1\\tLost rename');step(4);os.rename=rename;
assert(require('audiobooks').marks(require('library').lines('tracks'))[1].name=='Original');position=70;cmd('mark_jump 1');step(4);assert(position==10)''')

    def test_chapter_list_jump_extended_speed_and_short_timer(self):
        p=Path('Audiobooks/Book.m4b');p.touch();Path('tracks').write_text(Path('tracks').read_text()+str(p)+'\n')
        self.worker('''cmd('play Audiobooks/Book.m4b');step(8);local ch=require('library').lines('chapters');assert(ch[1]=='Audiobooks/Book.m4b' and ch[3]=='50.000\\tSecond');
cmd('chapter_at 2');step(4);assert(position==50);cmd('chapter_at 999');step(4);assert(position==50);
for i=1,5 do cmd('speed 1');step(4) end;assert(pitch==2.5);cmd('timer 300');step(4);assert(tonumber(status()[6])<=300);step(3001);assert(not playing)''')

    def test_tools_ui_name_editor_and_timer_commands(self):
        os.environ.pop('Y2SLAY_AUDIO_WORKER',None)
        Path('status').write_text('true\n20\n200\n0.65\nAudiobooks/Book A/01.mp3\n0\n\n\n1\n\n\n')
        events='{{100,280},{300,280},{500,306},{700,273},{900,306},{1100,274},{1300,274},{1500,274},{1700,275},{1900,274},{2100,275},{2300,308},{2500,0,12}}'
        self.lua('local scenario="unavailable";local events='+events+'\n'+HARNESS)
        cmds=Path('commands').read_text();self.assertIn('mark_add Audiobooks/Book A/01.mp3\tCookmark',cmds);self.assertIn('speed 1\n',cmds);self.assertIn('timer 300\n',cmds)
