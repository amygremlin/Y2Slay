import unittest, tempfile, shutil, importlib.util, subprocess
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('patch_rootfs',BASE/'scripts/patch-rootfs.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'root';shutil.copytree(BASE/'tests/fixture',self.root)
    def tearDown(self):self.tmp.cleanup()
    def test_exact_rootfs_patch(self):
        mod.patch(self.root)
        for n in ['rcS','rcK']:
            s=(self.root/'etc/init.d'/n).read_text();self.assertIn('show_splash',s);self.assertNotIn('/usr/bin/psplash-write',s);self.assertIn('. $i',s);self.assertIn('"$ended"',s)
        for n in ['usr/sbin/frontend_start','usr/sbin/y2slay-session','usr/sbin/y2slay-status','etc/init.d/rcS','etc/init.d/rcK','etc/init.d/S49dropbear-keys.sh','etc/init.d/S98y2slay-status','usr/share/y2slay/shell.sh']:
            subprocess.run(['sh','-n',str(self.root/n)],check=True)
        self.assertIn('exec /usr/sbin/y2slay-session',(self.root/'usr/sbin/frontend_start').read_text())
        self.assertIn('RECOVERY.txt',(self.root/'usr/sbin/y2slay-session').read_text())
        self.assertIn('exec /usr/bin/gmenu2x',(self.root/'usr/sbin/y2slay-session').read_text())
        self.assertEqual((self.root/'etc/init.d/S49dropbear-keys.sh').read_text().splitlines()[-1],'exit 0')
        self.assertNotIn('dropbearkey',(self.root/'etc/init.d/S49dropbear-keys.sh').read_text())
        self.assertEqual((self.root/'usr/share/opendingux/loading.png').read_bytes(),(BASE/'assets/boot.png').read_bytes())
    def test_mismatch_refuses_before_edit(self):
        p=self.root/'etc/init.d/rcS';p.write_text('unexpected');old=(self.root/'etc/init.d/rcK').read_bytes()
        with self.assertRaises(ValueError):mod.patch(self.root)
        self.assertEqual((self.root/'etc/init.d/rcK').read_bytes(),old)
    def test_boot_and_shutdown_keep_order(self):
        mod.patch(self.root)
        self.assertIn('for i in /etc/init.d/S??*',(self.root/'etc/init.d/rcS').read_text())
        self.assertIn('for i in $(ls -r /etc/init.d/S??*)',(self.root/'etc/init.d/rcK').read_text())
    def test_shell_retains_media_paths(self):
        mod.patch(self.root); s=(self.root/'usr/share/y2slay/shell.sh').read_text()
        self.assertIn('mkdir -p "$ROOT/Music" "$ROOT/roms/GBA"',s);self.assertIn('SDL_SetVideoMode(320,240,16,0)',s)
        self.assertTrue(s.rstrip().endswith('exit "$rc"'))
if __name__=='__main__': unittest.main()
