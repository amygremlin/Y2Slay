import unittest
from test_shell import BASE, HARNESS
import test_library

class PearlPolishTests(unittest.TestCase):
    def test_idle_home_and_quick_without_usb_probe(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'status').write_text('false\n0\n0\n0.65\n\n')
            h=HARNESS.replace("dofile('software.lua')", "io.popen=function()error('unexpected subprocess')end;dofile('software.lua')")
            t.lua('local scenario="unavailable";local events={{800,273},{1000,274},{1200,308},{1800,27,12}}\n'+h)
            self.assertFalse((t.d/'launch').exists())
        finally:t.tearDown()
    def test_previous_shell_migration_and_version(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        # The two hashes describe the previous raw and rootfs-patched launcher.
        for digest in PREVIOUS:
            self.assertIn('[ "$installed" = "'+digest+'" ]',s)
        self.assertIn('launch.pre0114g-backup.sh',s)
        self.assertIn("printf '%s\\n' \"$code_id\"",(BASE/'overlay/usr/share/y2slay/shell.sh').read_text())

PREVIOUS=['836a469a8eaa01569999d835fe867711adf5a11827c63ba7b1679d4e251b89a2', '7f866c95637bb7b166174c0e1e7cc131b3190b9602b63398d0cca996d35a2cd8']
