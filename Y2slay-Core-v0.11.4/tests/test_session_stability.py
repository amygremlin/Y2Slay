"""Session failure propagation, preserved evidence and accelerated idle coverage."""
import importlib.util
import subprocess
import tempfile
import unittest
import sys
from unittest import mock
from pathlib import Path

import test_library as library
import test_core as core
from test_core import BASE

SHARE = BASE / 'overlay/usr/share/y2slay'
spec = importlib.util.spec_from_file_location('session_report', SHARE / 'session-report.py')
report = importlib.util.module_from_spec(spec)
with mock.patch.object(sys, 'path', [str(SHARE)] + sys.path):
    spec.loader.exec_module(report)


class SessionStabilityTests(unittest.TestCase):
    def test_actual_dispatch_preserves_exit_status(self):
        fixture = core.CoreTests(); fixture.setUp()
        try:
            core.mod.patch(fixture.root)
            source = (fixture.root / 'usr/share/y2slay/shell.sh').read_text()
        finally:
            fixture.tearDown()
        dispatch = source[source.index('while :; do\nY2SLAY_RETURN_HOME='):]
        with tempfile.TemporaryDirectory() as tmp:
            for rc in (0, 1, 23, 45, 137, 139, 42):
                with self.subTest(rc=rc):
                    script = ('ROOT=%s\nY2SLAY_IPC=%s\nreturn_home=0\n'
                              'cleanup() { :; }\nwhile :; do\n' % (tmp, tmp)) + dispatch
                    script = script.replace('Y2SLAY_RETURN_HOME="$return_home" /usr/bin/luajit "$ROOT/software.lua"', '(exit %d)' % rc)
                    script = script.replace("printf 'DISPLAY_SESSION_FINISHED\\n'; sync",
                                            "printf 'DISPLAY_SESSION_FINISHED\\n'; :")
                    result = subprocess.run(['sh', '-s'], input=script, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 1 if rc == 42 else rc, result.stdout + result.stderr)

    def test_exit_report_is_bounded_and_survives_log_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp); (home / 'Y2slay').mkdir()
            (home / 'Y2slay-diagnostic.txt').write_bytes(b'x' * 300000 + b'Lua crash traceback\n')
            (home / 'y2slay-session.log').write_text('shell exit=139\n')
            proc = home / 'proc'; proc.mkdir()
            (proc / 'vmstat').write_text('oom_kill 2\npgmajfault 42\npgfault 900\n')
            dest = report.capture(home, 139, proc)
            before = dest.read_bytes()
            self.assertLess(len(before), 210000)
            self.assertIn(b'Lua crash traceback', before)
            self.assertIn(b'Shell exit status: 139', before)
            self.assertIn(b'oom_kill 2', before)
            self.assertNotIn(b'pgfault 900', before)
            (home / 'Y2slay-diagnostic.txt').write_text('next launch')
            self.assertEqual(dest.read_bytes(), before)

    def test_exit_report_rejects_unsafe_inputs_and_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp); root = home / 'Y2slay'; root.mkdir()
            save = root / 'save'; save.write_text('precious')
            (home / 'Y2slay-diagnostic.txt').symlink_to(save)
            dest = report.capture(home, 1)
            self.assertNotIn(b'precious', dest.read_bytes())
            dest.unlink(); dest.symlink_to(save)
            with self.assertRaises(ValueError): report.capture(home, 1)
            self.assertEqual(save.read_text(), 'precious')

    def test_24_simulated_hours_of_idle_clock_and_surface_lifetimes(self):
        # Runs real embedded Lua. SDL and elapsed time are simulated: this does
        # not qualify native drivers, target RAM use or a physical 24-hour soak.
        fixture = library.LibraryTests(); fixture.setUp()
        try:
            harness = library.HARNESS.replace("assert(ticks<18000,'test timed out')",
                                      "assert(ticks<86460000,'test timed out')")
            harness = harness.replace('ticks=ticks+n', 'ticks=ticks+60000')
            harness = harness.replace('local ticks=0;', '''local ticks=0;
local live,maxLive=0,0
os.time=function() return 1800000000+math.floor(ticks/1000) end
local date=os.date; os.date=function(fmt,t) return date(fmt,t or os.time()) end;''')
            harness = harness.replace('return {w=w,h=h,depth=depth}',
                                      'live=live+1;maxLive=math.max(live,maxLive);return {w=w,h=h,depth=depth}')
            harness = harness.replace('function sd.SDL_FreeSurface() end',
                                      'function sd.SDL_FreeSurface(s) assert(not s.freed);s.freed=true;live=live-1;assert(live>=0) end')
            harness = harness.replace('assert(code==0 and flips>2)',
                                      'assert(code==0 and ticks>=86400000 and flips>=1000 and live==0 and maxLive<900)')
            fixture.lua('local scenario="unavailable";local events={{86400000,0,12}}\n' + harness)
        finally:
            fixture.tearDown()
