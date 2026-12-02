import importlib.util, os, subprocess, tempfile, unittest
from pathlib import Path
from test_shell import BASE, HARNESS
import test_library
SHELL=BASE/'overlay/usr/share/y2slay/shell.sh'
spec=importlib.util.spec_from_file_location('usb_status', BASE/'overlay/usr/share/y2slay/usb-status.py')
usb=importlib.util.module_from_spec(spec);spec.loader.exec_module(usb)

class USBTransferTests(unittest.TestCase):
    def test_status_distinguishes_unknown_non_mtp_and_mtp(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); self.assertEqual(usb.probe(root),'unknown')
            udc=root/'class/udc/UDC0';udc.mkdir(parents=True);(udc/'state').write_text('configured')
            self.assertEqual(usb.probe(root),'usb_configured')
            a=root/'class/android_usb/android0';a.mkdir(parents=True);(a/'functions').write_text('rndis');(a/'state').write_text('configured')
            self.assertEqual(usb.probe(root),'other_mode')
            (a/'functions').write_text('mtp');(a/'state').write_text('disconnected');self.assertEqual(usb.probe(root),'mtp_wait')
            (a/'state').write_text('configured');self.assertEqual(usb.probe(root),'mtp_configured')
    def test_configfs_mtp_binding(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);g=root/'kernel/config/usb_gadget/g1';c=g/'configs/c.1';c.mkdir(parents=True);(g/'UDC').write_text('UDC0');(c/'ffs.mtp').symlink_to('../../functions/ffs.mtp')
            u=root/'class/udc/UDC0';u.mkdir(parents=True);(u/'state').write_text('configured');self.assertEqual(usb.probe(root),'mtp_configured')
    def ui(self, events, code, probes):
        t=test_library.LibraryTests();t.setUp()
        try:
            h=HARNESS.replace('assert(code==0 and flips>2)',f'assert(code=={code} and flips>2)')
            h=h.replace("dofile('software.lua')", "local checks=0;io.popen=function(cmd) assert(cmd:match('usb%-status.py'));checks=checks+1;return {read=function()return 'mtp_configured' end,close=function()end} end;dofile('software.lua');assert(checks=="+str(probes)+")")
            t.lua('local scenario="unavailable";local events='+events+'\n'+h)
            self.assertFalse((t.d/'launch').exists());self.assertIn('quit\n',(t.d/'commands').read_text())
        finally:t.tearDown()
    def test_quick_access_and_refresh_confirmation(self):
        # Up opens quick settings, Up twice selects USB (Comfort remains last).
        self.ui('{{800,273},{1000,273},{1200,273},{1400,306},{2000,32},{2300,306},{2500,306}}',44,2)
    def test_cancel_and_block_global_shortcuts(self):
        self.ui('{{800,273},{1000,273},{1200,273},{1400,306},{2000,281},{2200,280},{2400,306},{2600,308},{2800,308},{3400,27,12}}',0,1)
    def test_settings_access(self):
        self.ui('{{800,276},{1000,306},{1600,274},{1800,274},{2200,306},{2600,306},{3200,308},{3800,27,12}}',0,1)
    def test_refresh_rebuilds_session_without_game_or_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);root=d/'root';root.mkdir()
            def script(name,body):
                p=d/name;p.write_text('#!/bin/sh\n'+body);p.chmod(0o755);return str(p)
            worker=script('worker','echo worker >> "$LOG"\nwhile ! grep -q quit "$Y2SLAY_IPC/commands"; do sleep .02; done\necho stopped >> "$LOG"\n')
            ui=script('ui','echo ui >> "$LOG"\nif [ ! -f "$MARK" ]; then touch "$MARK"; exit 44; fi\nexit 0\n')
            broker=script('broker','[ "$1" = session-index ] || exit 7\necho index >> "$LOG"\ntouch "$3/games" "$3/tracks" "$3/playlists"\n')
            s='cd "$ROOT" || exit 1\n# Each audio-worker'+SHELL.read_text().split('cd "$ROOT" || exit 1\n# Each audio-worker',1)[1]
            s=s.replace('/usr/bin/python3 "$BROKER"',broker).replace('/usr/bin/love',worker).replace('/usr/bin/luajit',ui).replace('/run/y2slay/power',str(d/'no-power')).replace('; sync','; :')
            r=subprocess.run(['sh','-c',s],env=dict(os.environ,ROOT=str(root),LOG=str(d/'log'),MARK=str(d/'mark')),capture_output=True,text=True,timeout=15)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('USB_LIBRARY_REFRESH',r.stdout);lines=(d/'log').read_text().splitlines();self.assertEqual(lines.count('index'),2);self.assertEqual(lines.count('ui'),2);self.assertEqual(lines.count('worker'),2);self.assertLess(lines.index('stopped'),lines.index('index',1))
