"""Shell-wide Pokémon and workload reductions; no physical power claims."""
import os, subprocess, tempfile, unittest
from pathlib import Path
import test_library
from test_shell import HARNESS, BASE
import test_music_session

class EfficiencyTests(unittest.TestCase):
    def test_r2_opens_pet_from_each_shell_surface(self):
        for events in ('{{100,306},{300,281}}','{{100,280},{300,281}}','{{100,273},{300,281}}'):
            with self.subTest(events=events):
                t=test_library.LibraryTests();t.setUp()
                try:
                    (t.d/'ENABLE-POKEMON-PET.txt').touch();(t.d/'PokemonPet').mkdir();(t.d/'PokemonPet/launch.sh').touch()
                    t.lua('local scenario="unavailable";local events='+events+'\n'+HARNESS.replace('assert(code==0 and flips>2)','assert(code==43 and flips>=1 and ticks<500)'))
                finally:t.tearDown()
    def test_seed_once_and_repair(self):
        shell=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text().split('cd "$ROOT" || exit 1\n# Each audio-worker',1)[0]
        with tempfile.TemporaryDirectory() as td:
            home=Path(td);shell=shell.replace('HOME_DIR=/media/data/local/home','HOME_DIR='+td)
            script=home/'seed.sh';script.write_text(shell)
            def seed():subprocess.run(['sh',str(script)],check=True)
            seed();root=home/'Y2slay';p=root/'software.lua';before=p.stat().st_mtime_ns;seed();self.assertEqual(before,p.stat().st_mtime_ns);p.unlink();seed();self.assertTrue(p.is_file());(root/'RESEED-LAUNCHER.txt').touch();seed();self.assertFalse((root/'RESEED-LAUNCHER.txt').exists())
    def test_idle_cadence_checkpoint_and_defer_index(self):
        t=test_music_session.MusicSessionTests();t.setUp()
        try:
            t.lua('''local sleeps={};love.timer.sleep=function(s)sleeps[#sleeps+1]=s end;step(5);assert(sleeps[#sleeps]==.25);cmd("display_idle on");cmd("play Music/demo.mp3");step(8);assert(sleeps[#sleeps]==.10 and playing);cmd("toggle");step(5);assert(sleeps[#sleeps]==.25 and not playing);os.remove("music-session.txt");step(120);assert(not io.open("music-session.txt"));cmd("volume -0.05");step(4);assert(io.open("music-session.txt"));''')
        finally:t.tearDown()
