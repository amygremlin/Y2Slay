"""Host checks for lean catalog and watchdog."""
import unittest, tempfile, subprocess, sys
from pathlib import Path
from unittest.mock import patch
from test_games import broker
from test_shell import BASE
class LeanCoreTests(unittest.TestCase):
    def test_combined_catalog(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'Y2slay'; ipc=Path(td)/'ipc';ipc.mkdir()
            files=['Music/z.mp3','Music/A.MP3','Audiobooks/book/02.mp3','Audiobooks/book/01.MP3','Audiobooks/Novel.M4B','Music/ignored.m4b','Playlists/One.M3U','roms/GBA/One.gba','roms/RPG/Yume/RPG_RT.ldb','roms/RPG/Yume/RPG_RT.lmt','Music/bad\nname.mp3']
            for f in files:
                p=root/f;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            (root/'Music/link.mp3').symlink_to(root/'Music/z.mp3')
            (root/'Audiobooks/link').symlink_to(root/'Music',target_is_directory=True)
            with patch.object(broker.os,'fsync',side_effect=AssertionError('runtime index should not fsync')):
                broker.session_catalog(root,ipc)
            self.assertEqual((ipc/'games').read_text().splitlines(),['roms/GBA/One.gba','roms/RPG/Yume'])
            self.assertEqual((ipc/'tracks').read_text().splitlines(),['Audiobooks/Novel.M4B','Audiobooks/book/01.MP3','Audiobooks/book/02.mp3','Music/A.MP3','Music/z.mp3'])
            self.assertEqual((ipc/'playlists').read_text().splitlines(),['Playlists/One.M3U'])
            (root/'Music/z.mp3').unlink();broker.session_catalog(root,ipc);self.assertNotIn('Music/z.mp3',(ipc/'tracks').read_text());self.assertFalse(list(ipc.glob('.index-*')))
    def test_cli_empty_catalog(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';root.mkdir();out=Path(td)/'ipc';out.mkdir()
            subprocess.run([sys.executable,str(BASE/'overlay/usr/share/y2slay/game-session.py'),'session-index',str(root),str(out)],check=True,capture_output=True)
            self.assertEqual({p.name:p.read_bytes() for p in out.iterdir()},{'games':b'','tracks':b'','playlists':b'','wallpapers':b'','wallpaper-selection':b'default\n','wallpaper-cache-keys':b''})
    def test_watchdog_no_duplicate_heartbeat(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);(d/'brightness').write_text('6\n');(d/'uptime').write_text('100.0 0\n');(d/'state').write_text('awake none released\n')
            script=(BASE/'overlay/usr/sbin/y2slay-power').read_text().split('case "$1" in\n --step)')[0]
            self.assertNotIn('$(readval',script)
            script+='\nstep\nold=$(stat -c %i "$D/heartbeat")\nstep\n[ "$old" = "$(stat -c %i "$D/heartbeat")" ] || exit 9\n'
            subprocess.run(['sh','-s','--','--step',td,str(d/'brightness'),str(d/'uptime')],input=script,text=True,check=True,capture_output=True)
    def test_no_clock_reads_for_empty_attention(self):
        from test_shell import run_lua
        import json
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);(d/'attention.txt').write_text('');(d/'clock.txt').write_text('bad anchor');f=d/'probe.lua'
            f.write_text('''local M=dofile(%s);local opens=0;local real=io.open;io.open=function(p,...) if p:match('/clock.txt$') then opens=opens+1 end;return real(p,...) end;local a=M.new(%s,%s,{open=function()error('unexpected cry')end,restore=function()end});for i=1,20 do a:update(.25,0) end;assert(opens==0);'''%(json.dumps(str(BASE/'overlay/usr/share/y2slay/pet-audio.lua')),json.dumps(td),json.dumps(td)))
            run_lua(f)
