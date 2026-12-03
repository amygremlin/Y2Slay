"""Screen-off cadence and fail-open behavior using the real SDL launcher."""
import os, unittest
from pathlib import Path
from unittest import mock
from test_shell import HARNESS, BASE
import test_library

class QuietStandbyTests(unittest.TestCase):
    def run_case(self, events, extra='', assertions='', expect=0):
        t=test_library.LibraryTests();t.setUp()
        try:
            (t.d/'power').mkdir(); run=t.d/'runtime';run.mkdir()
            (t.d/'ENABLE-POKEMON-PET.txt').touch();(t.d/'PokemonPet').mkdir();(t.d/'PokemonPet/launch.sh').touch()
            up=int(float(Path('/proc/uptime').read_text().split()[0]))
            for name,value in [('status.txt','ready'),('heartbeat.txt',str(up)),('audio-heartbeat.txt',str(up))]: (run/name).write_text(value+'\n')
            (t.d/'status').write_text('false\n0\n0\n0.65\n\n')
            harness=HARNESS.replace('local ticks=0;', 'local slow,fast,normal=0,0,0; local ticks=0;')
            harness=harness.replace(' ticks=ticks+n',' if n==250 then slow=slow+1 elseif n==50 then fast=fast+1 elseif n==150 then normal=normal+1 end\n ticks=ticks+n\n '+extra)
            harness=harness.replace('assert(code==0 and flips>2)',f'assert(code=={expect} and flips>=2);'+assertions)
            with mock.patch.dict(os.environ,{'Y2SLAY_POWER_DIR':str(t.d/'power'),'Y2SLAY_PET_RUNTIME':str(run)}):
                t.lua('local scenario="normal";local events='+events+'\n'+harness)
            self.assertFalse((t.d/'power/request').exists())
            return (t.d/'commands').read_text()
        finally:t.tearDown()
    def test_watch_stable_cadence_and_r2(self):
        cmd=self.run_case('{{800,32},{1400,304},{6000,281}}',assertions='assert(slow>=15 and slow<=21);assert(fast==0);',expect=43)
        self.assertIn('display_idle on\n',cmd);self.assertIn('display_idle off\n',cmd)
    def test_watch_hold_start_switches_to_fast_checks(self):
        self.run_case('{{800,32},{1400,304},{2800,13},{5200,13,3},{6000,0,12}}',assertions='assert(slow>=3 and fast>=20);')
    def test_regular_pocket_cadence_unchanged(self):
        self.run_case('{{800,32},{1400,306},{4300,13},{5800,13,3},{6500,0,12}}',assertions='assert(slow==0 and normal>=15 and fast>=20);')
    def test_lost_lease_wakes_without_renewal(self):
        # The harness normally writes a valid ack on each sleep; override it after
        # lock, as if another owner or restarted daemon has invalidated the lease.
        extra='if ticks>=3000 and lockedFlips then local f=assert(io.open(pd.."/state","w"));f:write("locked 999999999 ok\\n");f:close() end'
        cmd=self.run_case('{{800,32},{1400,304},{5000,0,12}}',extra, 'assert(slow>=4 and slow<=10);')
        self.assertIn('display_idle off\n',cmd)
    def test_malformed_ack_wakes(self):
        extra='if ticks>=3000 and lockedFlips then local f=assert(io.open(pd.."/state","w"));f:write("broken\\n");f:close() end'
        self.run_case('{{800,32},{1400,304},{5000,0,12}}',extra,'assert(slow>=4 and slow<=10);')
    def test_stale_audio_heartbeat_wakes(self):
        extra='if ticks>=3000 and lockedFlips then local f=assert(io.open(os.getenv("Y2SLAY_PET_RUNTIME").."/audio-heartbeat.txt","w"));f:write("0\\n");f:close() end'
        self.run_case('{{800,32},{1400,304},{6500,0,12}}',extra,'assert(slow>=4 and slow<=16);')
    def test_stale_power_heartbeat_wakes(self):
        extra='if ticks>=3000 and lockedFlips then local f=assert(io.open(pd.."/heartbeat","w"));f:write("0\\n");f:close() end'
        self.run_case('{{800,32},{1400,304},{5000,0,12}}',extra,'assert(slow>=4 and slow<=10);')
    def test_migration_raw_and_patched(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        for digest in ('76d91dd3578f639966d82b959b600b15f6a53ef20b5e80b3f017fed5f70791e0','79b239f60b8edfa2cbdc0da7e150dd1957503715671ac65b2a54813c505391cc'):
            self.assertIn('[ "$installed" = "'+digest+'" ]',s)
        self.assertIn('!= "$code_id" ]',(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()[:1500])
