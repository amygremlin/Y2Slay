import ctypes as C
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
from test_core import BASE,mod
import test_hardware_polish
from test_library import HARNESS

SHARE=BASE/'overlay/usr/share/y2slay'
SPEC=importlib.util.spec_from_file_location('y2_recovery',SHARE/'recovery.py')
r=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(r)

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name);self.root=self.home/'Y2slay';self.root.mkdir()
    def tearDown(self):self.temp.cleanup()
    def test_menu_explicit_actions(self):
        m=r.Menu(self.home);self.assertEqual(m.frame,'menu-0');self.assertIsNone(m.key('b'));self.assertEqual(m.key('a'),10)
        m.key('up');self.assertEqual(m.frame,'menu-4');self.assertIsNone(m.key('a'));self.assertEqual(m.frame,'fallback-confirm');m.key('b');self.assertEqual(m.frame,'menu-4');m.key('a');self.assertEqual(m.key('a'),12)
    def test_usb_only_instructions(self):
        m=r.Menu(self.home);m.key('down');m.key('a');self.assertEqual(m.frame,'usb');m.key('a');self.assertEqual(m.frame,'usb');m.key('b');self.assertEqual(m.frame,'menu-1');self.assertFalse(list(self.root.iterdir()))
    def test_repair_preserves_data_and_backups(self):
        data={'launch.sh':b'user launcher','software.lua':b'bad lua','.launcher-code-version':b'old','shell-prefs.txt':b'2\non\n','Music/demo.mp3':b'audio','PetData/journey.save':b'precious','QuickResume/boot.json':b'intent','roms/GBA/test.sav':b'game'}
        for n,b in data.items():p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        m=r.Menu(self.home);m.key('up');m.key('up');m.key('a');self.assertEqual(m.frame,'repair-confirm');self.assertEqual((self.root/'launch.sh').read_bytes(),b'user launcher');m.key('b');self.assertEqual((self.root/'software.lua').read_bytes(),b'bad lua');m.key('a');m.key('a');self.assertEqual(m.frame,'repair-ok');self.assertEqual(m.key('a'),10)
        backups=list(self.root.glob('Launcher-backup-*'));self.assertEqual(len(backups),1)
        for n in ('launch.sh','software.lua','.launcher-code-version'):self.assertEqual((backups[0]/n).read_bytes(),data[n])
        self.assertEqual((self.root/'launch.sh').read_bytes(),(SHARE/'shell.sh').read_bytes());self.assertTrue((self.root/'RESEED-LAUNCHER.txt').is_file())
        for n,b in data.items():
            if n!='launch.sh':self.assertEqual((self.root/n).read_bytes(),b)
    def test_repair_refuses_link_directory_and_fifo(self):
        outside=self.home/'save';outside.write_bytes(b'preserve');p=self.root/'software.lua.tmp';p.symlink_to(outside)
        with self.assertRaises(ValueError):r.repair(self.root)
        self.assertEqual(outside.read_bytes(),b'preserve');p.unlink();p.mkdir()
        with self.assertRaises(ValueError):r.repair(self.root)
        p.rmdir();os.mkfifo(p)
        with self.assertRaises(ValueError):r.repair(self.root)
        self.assertFalse((self.root/'RESEED-LAUNCHER.txt').exists())
    def test_failed_backup_does_not_change_launcher(self):
        (self.root/'launch.sh').write_bytes(b'old')
        with mock.patch.object(r,'atomic_write',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):r.repair(self.root)
        self.assertEqual((self.root/'launch.sh').read_bytes(),b'old');self.assertFalse((self.root/'RESEED-LAUNCHER.txt').exists())
    def test_export_is_allowlisted_and_bounded(self):
        (self.home/'Y2slay-diagnostic.txt').write_bytes(b'x'*300000+b'end');(self.root/'Power-clock-report.txt').write_bytes(b'clock');(self.root/'PetData').mkdir();(self.root/'PetData/journey.save').write_bytes(b'secret')
        (self.home/'y2slay-session.log').symlink_to(self.root/'PetData/journey.save');os.mkfifo(self.home/'y2slay-pet.log')
        out,n=r.export_logs(self.home);self.assertEqual(n,2);self.assertEqual(len((out/'Y2slay-diagnostic.txt').read_bytes()),256*1024);self.assertTrue((out/'Y2slay-diagnostic.txt').read_bytes().endswith(b'end'));self.assertEqual(sorted(p.name for p in out.iterdir()),['Power-clock-report.txt','README.txt','Y2slay-diagnostic.txt'])
    def test_key_repeat_cannot_confirm(self):
        d=r.Display.__new__(r.Display);d.down=set();d.sdl=mock.Mock();events=iter([(2,306),(2,306),(3,306),(2,306)])
        def emit(b):
            k,s=next(events);b[0]=bytes([k]);C.c_int.from_buffer(b,8).value=s;return 1
        d.sdl.SDL_WaitEvent.side_effect=emit
        self.assertEqual(d.key(),'a');self.assertEqual(d.key(),'a');self.assertEqual(d.sdl.SDL_WaitEvent.call_count,4)
    def test_art_has_exact_dimensions(self):
        import struct
        frames=['menu-%d'%i for i in range(5)]+['usb','export-ok','export-empty','error','repair-confirm','repair-ok','fallback-confirm']
        for f in frames:
            for h in (240,480):
                b=(r.ART/('%s-%d.png'%(f,h))).read_bytes();self.assertEqual(b[:8],b'\x89PNG\r\n\x1a\n');self.assertEqual(struct.unpack('>II',b[16:24]),(320,h))
    def test_packed_session_routes_after_cleanup(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text();self.assertIn('SAFE-MODE.txt',s);self.assertIn('[ "$1" != --recovery-retry ] && [ -f "$ROOT/QuickResume/boot.json" ]',s)
        self.assertIn('exec /usr/bin/gmenu2x',s[:s.index('SAFE-MODE.txt')]);self.assertTrue(s.rstrip().endswith('exec /usr/sbin/y2slay-recovery'));self.assertLess(s.rindex('wait "$pet_owner"'),s.rindex('exec /usr/sbin/y2slay-recovery'))
        self.assertLess(s.rindex('rm -f /run/y2slay/power/request'),s.rindex('exec /usr/sbin/y2slay-recovery'))
        for name in ('y2slay-recovery','y2slay-session'):subprocess.run(['sh','-n',str(BASE/'overlay/usr/sbin'/name)],check=True)
    def test_wrapper_routes_fixed_codes(self):
        s=(BASE/'overlay/usr/sbin/y2slay-recovery').read_text()
        for code,expected in [(10,'retry:--recovery-retry'),(12,'stock'),(1,'stock'),(0,'stock')]:
            cmd=s.replace('/usr/bin/python3 /usr/share/y2slay/recovery.py','(exit %d)'%code).replace('exec /usr/sbin/y2slay-session --recovery-retry','echo retry:--recovery-retry').replace('exec /usr/bin/gmenu2x','echo stock')
            p=subprocess.run(['sh','-s'],input=cmd,text=True,capture_output=True,check=True);self.assertEqual(p.stdout.strip(),expected)
    def test_failed_renderer_closes_on_exception(self):
        d=mock.Mock();d.key.side_effect=RuntimeError('bad input')
        with mock.patch.object(r,'Display',return_value=d):
            with self.assertRaises(RuntimeError):r.run()
        d.close.assert_called_once()

class RecoveryLauncherTests(unittest.TestCase):
    def test_settings_x_enters_recovery_only(self):
        t=test_hardware_polish.HardwarePolishTests();t.setUp()
        try:
            h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==45 and flips>=1)')
            t.ui('{{100,276},{200,306},{300,32}}',h)
        finally:t.tearDown()
    def test_home_x_still_pocket(self):
        t=test_hardware_polish.HardwarePolishTests();t.setUp()
        try:
            t.ui('{{100,32},{300,308},{1000,0,12}}',HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=1)'))
        finally:t.tearDown()
