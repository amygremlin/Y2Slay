import unittest, re, hashlib
from test_library import BASE, HARNESS
import test_library

class SilkMotionTests(unittest.TestCase):
    def setUp(self):
        self.fixture=test_library.LibraryTests();self.fixture.setUp()
    def tearDown(self):self.fixture.tearDown()
    def test_tween_elapsed_retarget_and_off(self):
        s=(self.fixture.d/'software.lua').read_text()
        b=s[s.index('Q.anim={'):s.index('\n',s.index(' return a.to\nend',s.index('Q.anim={'))+len(' return a.to\nend'))]
        self.fixture.lua('local Q={};local motion=true;local now=0\n'+b+'''
        assert(Q.tween('x',0,140)==0)
        assert(Q.tween('x',75,140)==0 and Q.anim.busy)
        now=70;assert(Q.tween('x',75,140)==37.5)
        assert(Q.tween('x',150,140)==37.5)
        now=140;assert(Q.tween('x',150,140)==93.75)
        now=210;Q.anim.busy=false;assert(Q.tween('x',150,140)==150 and not Q.anim.busy)
        motion=false;assert(Q.tween('x',0,140)==0)
        ''')
    def test_fast_navigation_during_reveal_targets_correct_rom(self):
        e='{{800,306},{850,275},{950,274},{1050,306}}'
        self.fixture.lua('local scenario="unavailable";local events='+e+'\n'+HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and flips>=2)'))
        self.assertEqual((self.fixture.d/'launch').read_text(),'roms/GBA/Game 04.gba\n')
    def test_motion_disabled_no_animated_frame_delay(self):
        (self.fixture.d/'shell-prefs.txt').write_text('1\noff\n')
        e='{{800,275},{1000,306},{1200,308},{1600,27,12}}'
        h=HARNESS.replace('function sd.SDL_Delay(n)','function sd.SDL_Delay(n) assert(n==35,"unexpected animation delay")')
        self.fixture.lua('local scenario="unavailable";local events='+e+'\n'+h)
    def test_idle_after_selection_settles(self):
        e='{{800,275},{3000,27,12}}'
        h=HARNESS.replace('function sd.SDL_Delay(n)','function sd.SDL_Delay(n) if ticks>1100 then assert(n==35,"motion did not settle") end')
        self.fixture.lua('local scenario="unavailable";local events='+e+'\n'+h)
    def test_migration(self):
        s=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        for h in ('e8ec501984c06e09d620b59d24f54e2ee590a99d558884dad028f58512ba0307','69172320e0d6b7714e349163fe288e74eff5a94c826de574064d3a8a9c25b7de'):
            self.assertIn('[ "$installed" = "'+h+'" ]',s)
