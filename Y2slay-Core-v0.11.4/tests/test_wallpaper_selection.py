import tempfile,struct,unittest,os
from pathlib import Path
from test_device_polish import art
import test_library as library
import test_audiobooks as books

class WallpaperSelectionTests(unittest.TestCase):
 def test_persistent_choice_default_and_deleted_file(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'one').mkdir();art.index(root,[],root/'one');self.assertTrue((root/'wallpapers').is_dir())
   png=b'\x89PNG\r\n\x1a\n'+b'\0'*8+struct.pack('>II',320,240)+b'\0'*8
   (root/'wallpapers/a.png').write_bytes(png);(root/'wallpapers/b.jpg').write_bytes(png)
   (root/'wallpaper.txt').write_text('wallpapers/b.jpg\n');art.index(root,[],root/'one');self.assertEqual((root/'one/background-source').read_text().splitlines()[0],'wallpapers/b.jpg')
   (root/'wallpaper.txt').write_text('default\n');(root/'two').mkdir();art.index(root,[],root/'two');self.assertFalse((root/'two/background-source').exists())
   (root/'wallpaper.txt').write_text('wallpapers/deleted.png\n');art.index(root,[],root/'two');self.assertEqual((root/'two/wallpaper-selection').read_text(),'default\n');self.assertEqual((root/'wallpaper.txt').read_text(),'wallpapers/deleted.png\n')
 def test_physical_controls_select_wallpaper_below_theme(self):
  t=library.LibraryTests();t.setUp()
  try:
   Path('status').write_text('false\n0\n200\n.5\nMusic/Z.mp3\n');Path('wallpapers').write_text('wallpapers/Pink.png\n');Path('wallpaper-selection').write_text('default\n')
   t.lua('local scenario="unavailable";local events={{100,275},{200,275},{300,275},{400,306},{500,306},{600,274},{700,274},{800,274},{900,306},{1000,274},{1100,306},{1500,0,12}}\n'+library.HARNESS)
   self.assertIn('wallpaper 1\n',Path('commands').read_text())
  finally:t.tearDown()
 def test_worker_converts_saves_and_restores_default(self):
  t=books.AudiobookTests();t.setUp()
  try:
   Path('.art-cache').mkdir();Path('wallpapers').write_text('pink.png\n');Path('pink.png').write_bytes(b'original')
   t.lua('''local decoded=0
love={timer={sleep=function()end},data={hash=function()return 'hash'end,encode=function()return string.rep('b',64)end},filesystem={newFileData=function(b)return b end},image={newImageData=function()decoded=decoded+1;return {getDimensions=function()return 2,1 end,getPixel=function()return 1,.5,.6,1 end,release=function()end}end},event={quit=function()end}}
dofile('main.lua');love.load();local function cmd(s)local f=assert(io.open('commands','a'));f:write(s,'\\n');f:close()end
cmd('wallpaper 1');for i=1,80 do love.update(.1)end;local f=assert(io.open('wallpaper.txt'));assert(f:read('*l')=='pink.png');f:close();f=assert(io.open('background.rgb','rb'));assert(#f:read('*a')==320*240*3);f:close();assert(decoded==1)
cmd('wallpaper 0');love.update(.1);assert(not io.open('background.rgb'));f=assert(io.open('wallpaper.txt'));assert(f:read('*l')=='default');f:close();cmd('wallpaper 1');love.update(.1);assert(decoded==1);love.quit()
''')
   self.assertEqual(Path('pink.png').read_bytes(),b'original')
  finally:t.tearDown()
