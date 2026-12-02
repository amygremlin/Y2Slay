import unittest
from test_shell import BASE,HARNESS
import test_library

class SystemSettingsTests(unittest.TestCase):
    def setUp(self):self.t=test_library.LibraryTests();self.t.setUp()
    def tearDown(self):self.t.tearDown()
    def ui(self,events,checks='',code=0,extra=''):
        p=self.t.d/'software.lua';s=p.read_text()
        # Capture actual drawn categories and rows, not just button handlers.
        s=s.replace('function Q.drawSettings()','function Q.drawSettings()\n local f=assert(io.open("settings-trace","a"));f:write(Q.settingsGroup,":",Q.settingsCategory,":",settingsSel,"\\n");f:close()')
        p.write_text(s)
        h=HARNESS.replace('assert(code==0 and flips>2)',f'assert(code=={code} and flips>=1)')
        self.t.lua('local scenario="unavailable";local events='+events+'\n'+extra+'\n'+h+'\n'+checks)
        return (self.t.d/'settings-trace').read_text().splitlines()
    def test_all_categories_and_back_stack(self):
        # Navigate right across all six cards, enter and back out each time.
        e=[(100,276),(200,306)];t=400
        for i in range(6):
            e.extend([(t,306),(t+250,308),(t+500,275)]);t+=750
        e.extend([(t,308),(t+200,276),(t+400,306),(t+650,0,12)])
        events='{'+','.join('{'+','.join(map(str,x))+'}' for x in e)+'}'
        trace=self.ui(events,extra="io.popen=function() error('unexpected subprocess') end")
        for i in range(1,7):self.assertIn(f'{i}:{i}:1',trace)
        self.assertFalse((self.t.d/'launch').exists())
    def test_display_adjustment_uses_validated_backlight(self):
        b=self.t.d/'backlight';b.mkdir();(b/'max_brightness').write_text('10\n');(b/'brightness').write_text('8\n')
        p=self.t.d/'software.lua';p.write_text(p.read_text().replace("Q.backlight='/sys/class/backlight/backlight'","Q.backlight='backlight'"))
        self.ui('{{100,276},{250,306},{400,306},{600,276},{800,308},{1100,0,12}}')
        self.assertEqual((b/'brightness').read_text(),'7\n')
    def test_sound_volume_and_timer(self):
        self.ui('{{100,276},{250,306},{400,275},{600,306},{800,275},{1000,273},{1200,306},{1500,0,12}}')
        cmds=(self.t.d/'commands').read_text();self.assertIn('volume 0.05\n',cmds);self.assertIn('timer 900\n',cmds)
    def test_read_only_battery_and_storage(self):
        trace=self.ui('{{100,276},{250,306},{400,274},{600,306},{800,274},{1000,274},{1200,306},{1400,308},{1600,275},{1800,306},{2000,274},{2200,306},{2400,274},{2600,306},{2900,0,12}}',extra="io.popen=function() error('unexpected subprocess') end")
        self.assertIn('3:3:3',trace);self.assertIn('4:4:2',trace);self.assertIn('4:4:3',trace)
        cmds=(self.t.d/'commands').read_text().splitlines();self.assertFalse(any(x.startswith(('volume ','timer ','play ','display_idle ')) for x in cmds))
    def test_recovery_from_maintenance(self):
        self.ui('{{100,276},{250,306},{400,276},{600,306},{800,306}}',code=45)
    def test_category_idle_does_not_redraw_forever(self):
        p=self.t.d/'software.lua';s=p.read_text().replace('if gridMoving or Q.anim.busy or Library.coverMoving() or state~=lastFrame then','if gridMoving or Q.anim.busy or Library.coverMoving() or state~=lastFrame then if now>2000 and page=="settings" then error("idle redraw") end;')
        p.write_text(s);self.ui('{{100,276},{250,306},{400,306},{4500,0,12}}')
    def test_flashable_workflow_retained(self):
        w=(BASE/'core-build.yml').read_text();self.assertIn('Y2slay-RG280V-v1.0.0-rc1.img.gz',w);self.assertIn('Y2slay-RG280V-v1.0.0-rc1-flashable',w);self.assertIn('scripts/build-image.py --base',w)
