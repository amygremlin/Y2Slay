import importlib.util, os, subprocess, tempfile, unittest
from pathlib import Path
import test_library
from test_shell import HARNESS
BASE=Path(__file__).resolve().parents[1]
BROKER=BASE/'overlay/usr/share/y2slay/pet-session.py'
SHELL=BASE/'overlay/usr/share/y2slay/shell.sh'
spec=importlib.util.spec_from_file_location('pet_session',BROKER);pet=importlib.util.module_from_spec(spec);spec.loader.exec_module(pet)

class PetBridgeTests(unittest.TestCase):
    def test_missing_optin_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);app=root/'PokemonPet';app.mkdir();(app/'launch.sh').write_text('exit 0\n')
            self.assertEqual(pet.launch(root),2)
            (root/'ENABLE-POKEMON-PET.txt').touch()
            self.assertEqual(pet.launch(root),0)
            (app/'launch.sh').unlink();(app/'launch.sh').symlink_to('/bin/true')
            self.assertEqual(pet.launch(root),2)
    def test_native_adapter_cwd_env_and_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);app=root/'PokemonPet';app.mkdir();(root/'ENABLE-POKEMON-PET.txt').touch();(root/'tama-save.txt').write_text('original')
            (app/'launch.sh').write_text('test "$PWD" = "$Y2SLAY_PET_ROOT" || exit 6\ntest "$Y2SLAY_PET_DISPLAY" = 320x240 || exit 7\ntest -z "$Y2SLAY_IPC" || exit 8\nprintf "saved" > pet-save\nexit 0\n')
            c=subprocess.run(['python3',str(BROKER),tmp],env=dict(os.environ,Y2SLAY_IPC='/stale'),capture_output=True);self.assertEqual(c.returncode,0,c.stderr)
            self.assertEqual((app/'pet-save').read_text(),'saved');self.assertEqual((root/'tama-save.txt').read_text(),'original')
            (app/'launch.sh').write_text('exit 9\n');self.assertEqual(pet.main(['pet',tmp]),9);self.assertEqual((root/'pet-result.txt').read_text(),'failed\n')
    def test_exclusive_lock(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);app=root/'PokemonPet';app.mkdir();(root/'ENABLE-POKEMON-PET.txt').touch();(app/'launch.sh').write_text('touch ran\n')
            with (root/'.pokemon-pet.lock').open('w') as f:
                fcntl.flock(f,fcntl.LOCK_EX);self.assertEqual(pet.launch(root),3)
            self.assertFalse((app/'ran').exists())
    def test_ui_missing_does_not_touch_legacy(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'tama-save.txt').write_text('original bytes\n')
            t.lua('local scenario="unavailable";local events={{800,281},{1600,308},{2200,27,12}}\n'+HARNESS)
            self.assertEqual((t.d/'tama-save.txt').read_text(),'original bytes\n');self.assertFalse((t.d/'tama-save.txt.bak').exists())
        finally:t.tearDown()
    def test_r2_launches_installed_pet_and_quits_audio(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'ENABLE-POKEMON-PET.txt').touch();(t.d/'PokemonPet').mkdir();(t.d/'PokemonPet/launch.sh').touch()
            t.lua('local scenario="unavailable";local events={{800,281}}\n'+HARNESS.replace('assert(code==0 and flips>2)','assert(code==43 and flips>=2)'))
            self.assertIn('quit\n',(t.d/'commands').read_text());self.assertFalse((t.d/'tama-save.txt').exists());self.assertFalse((t.d/'launch').exists())
        finally:t.tearDown()
    def test_shell_exclusive_pet_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);root=d/'root';root.mkdir();[(root/n).mkdir() for n in ('Music','Audiobooks','Playlists')]
            def script(name,code):
                p=d/name;p.write_text('#!/bin/sh\n'+code);p.chmod(0o755);return str(p)
            worker=script('worker','echo worker >> "$LOG"\nwhile ! grep -q quit "$Y2SLAY_IPC/commands"; do sleep .02; done\necho worker-stopped >> "$LOG"\n')
            ui=script('ui','echo ui >> "$LOG"\nif [ ! -f "$MARK" ]; then touch "$MARK"; exit 43; fi\nexit 0\n')
            game=script('game','case "$1" in\n  session-index) touch "$3/games" "$3/tracks" "$3/playlists"; echo catalog >> "$LOG" ;;\n  index) touch "$3" ;;\n  run) echo game >> "$LOG" ;;\n  *) exit 2 ;;\nesac\n')
            adapter=script('adapter','echo pet >> "$LOG"\nexit 9\n')
            s=SHELL.read_text().split('cd "$ROOT" || exit 1\n# Each audio-worker',1)[1];s='cd "$ROOT" || exit 1\n# Each audio-worker'+s
            s=s.replace('/usr/bin/python3 "$BROKER"',game).replace('/usr/bin/python3 /usr/share/y2slay/pet-session.py',adapter).replace('/usr/bin/love',worker).replace('/usr/bin/luajit',ui).replace('/run/y2slay/power',str(d/'no-power')).replace('; sync','; :')
            c=subprocess.run(['sh','-c',s],env=dict(os.environ,ROOT=str(root),LOG=str(d/'log'),MARK=str(d/'mark'),Y2SLAY_PET_RUNTIME=""),capture_output=True,text=True,timeout=15)
            self.assertEqual(c.returncode,0,c.stdout+c.stderr);lines=(d/'log').read_text().splitlines();self.assertEqual(lines.count('pet'),1);self.assertEqual(lines.count('ui'),2);self.assertLess(lines.index('worker-stopped'),lines.index('pet'));self.assertNotIn('game',lines);self.assertEqual(lines.count('catalog'),2)
