import unittest
import test_library
from test_library import HARNESS

class HardwarePolishTests(unittest.TestCase):
    def setUp(self):
        self.t=test_library.LibraryTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def ui(self,events,h=HARNESS):self.t.lua('local scenario="unavailable";local events='+events+'\n'+h)
    def test_select_start_back_do_not_exit(self):
        (self.t.d/'status').write_text('false\n0\n100\n0.65\nMusic/Z.mp3\n')
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and ticks>=2500 and flips>=2)')
        self.ui('{{300,27},{300,13},{600,308},{900,306},{920,27},{950,278},{1500,275},{2500,0,12}}',h)
        self.assertEqual((self.t.d/'commands').read_text().count('toggle\n'),1)
        self.assertFalse((self.t.d/'launch').exists())
    def test_accept_immediately_after_open(self):
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==42 and ticks<300 and flips>=1)')
        self.ui('{{100,306},{135,306}}',h)
        self.assertEqual((self.t.d/'launch').read_text(),'roms/GBA/Game 01.gba\n')
    def test_static_home_does_not_redraw_periodically(self):
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips<=2 and ticks>=4000)')
        self.ui('{{4000,0,12}}',h)
    def test_no_full_screen_mask_on_navigation(self):
        h=HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=2)')
        h=h.replace('return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom','assert(not (v.w==320 and v.h==240 and (c==0xEEF3F9 or c==0xF4DFEB))); return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom',1)
        self.ui('{{200,306},{500,308},{800,281},{1100,308},{1600,0,12}}',h)
