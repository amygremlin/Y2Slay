import importlib.util,os,subprocess,tempfile,unittest,json,time,threading,struct
from pathlib import Path
from unittest import mock
from test_core import BASE
import test_library as library
import test_m11_integration as pet

def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
art=load('art_import',BASE/'overlay/usr/share/y2slay/artwork_import.py')
relay=load('console_link',BASE/'tools/console-link.py')

class DevicePolishTests(unittest.TestCase):
 def test_flat_uppercase_icons_and_background_preserve_original(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'Icons').mkdir();(r/'out').mkdir();p=r/'Icons/Sonic.gba.PNG';png=b'\x89PNG\r\n\x1a\n'+b'\0'*8+struct.pack('>II',1,1)+b'\0'*8;p.write_bytes(png);bg=r/'Wallpaper.PNG';bg.write_bytes(png)
   art.index(r,['roms/GBA/Sonic.gba'],r/'out')
   self.assertEqual((r/'out/artwork.tsv').read_text(),'roms/GBA/Sonic.gba\tIcons/Sonic.gba.PNG\n');self.assertEqual(p.read_bytes(),png);self.assertEqual((r/'out/background-source').read_text().splitlines()[0],'Wallpaper.PNG')
   outside=r/'outside.png';outside.write_bytes(b'outside');(r/'Icons/linked.png').symlink_to(outside)
   self.assertFalse(art.safe_image(r/'Icons/linked.png',r))
 def test_dark_palette_and_persistent_toggle(self):
  t=library.LibraryTests();t.setUp()
  try:
   t.lua("local E=require('experience');assert(E.surface('FFFFFF',true)=='202430');assert(E.text('24364E',true)=='C2CBD5');assert(E.surface('FFFFFF',false)=='FFFFFF')")
   events='{{100,276},{300,306},{500,306},{700,274},{900,274},{1100,274},{1300,274},{1500,274},{1600,274},{1700,306},{2100,0,12}}'
   t.lua('local scenario="unavailable";local events='+events+'\n'+library.HARNESS)
   self.assertEqual(Path('appearance.txt').read_text(),'dark\n')
  finally:t.tearDown()
 def test_luajit_failed_export_does_not_report_saved(self):
  t=library.LibraryTests();t.setUp()
  try:
   p=Path('software.lua');body=p.read_text();anchor='local function draw()\n';assert anchor in body
   body=body.replace(anchor,"Q.powerRows={};Q.message='';page='powerdetails';os.execute=function()return 256 end;\n"+anchor,1)
   p.write_text(body)
   h=library.HARNESS.replace("assert(code==0 and flips>2)","assert(code==0 and flips>=1)")
   h=h.replace("dofile('software.lua')","local open=io.open;dofile('software.lua')")
   # Capture the actual UI text through a narrow assertion at the failure branch.
   p.write_text(p.read_text().replace("Q.message=(ok==0 or ok==true) and 'Saved Power-details.json' or 'Export failed'", "Q.message=(ok==0 or ok==true) and 'Saved Power-details.json' or 'Export failed';assert(Q.message=='Export failed')",1))
   t.lua('local scenario="unavailable";local events={{100,306},{300,0,12}}\n'+h)
  finally:t.tearDown()
 def test_l2_music_panel_controls_volume_timer_and_playback(self):
  t=library.LibraryTests();t.setUp()
  try:
   Path('status').write_text('true\n20\n200\n0.5\nMusic/Z.mp3\n')
   t.lua('local scenario="unavailable";local events={{100,280},{300,306},{500,274},{700,275},{900,274},{1100,306},{1300,274},{1500,306},{1700,274},{1900,275},{2200,0,12}}\n'+library.HARNESS)
   c=Path('commands').read_text();self.assertIn('toggle\n',c);self.assertIn('volume 0.05\n',c);self.assertIn('timer 900\n',c);self.assertIn('play Music/',c)
  finally:t.tearDown()
 def test_short_power_press_suppresses_long_and_combo_actions(self):
  code='''#define Y2_INPUT_TEST\n#include "power-input.c"\n#include <assert.h>\nint main(void){struct button s={0};unsigned char k[NKEY]={0};k[KEY_POWER/8]|=1<<(KEY_POWER%8);assert(!sample(&s,k,10));memset(k,0,sizeof k);assert(sample(&s,k,10.2));assert(!sample(&s,k,10.3));k[KEY_POWER/8]|=1<<(KEY_POWER%8);sample(&s,k,20);memset(k,0,sizeof k);assert(!sample(&s,k,23));k[KEY_POWER/8]|=1<<(KEY_POWER%8);sample(&s,k,30);k[KEY_UP/8]|=1<<(KEY_UP%8);sample(&s,k,30.1);memset(k,0,sizeof k);assert(!sample(&s,k,30.2));return 0;}'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'t.c').write_text(code);subprocess.run(['cc','-I',str(BASE/'tools'),str(p/'t.c'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
 def test_usb_relay_roundtrip_and_fixed_actions(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'relay.sock';p=subprocess.Popen([os.sys.executable,str(BASE/'tools/console-link.py'),'serve-stdio','--socket',str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
   try:
    for _ in range(100):
     if path.exists():break
     time.sleep(.01)
    output={}
    thread=threading.Thread(target=lambda:output.update(relay.request(path,'power')));thread.start()
    q=json.loads(p.stdout.readline());self.assertEqual(q['action'],'power');p.stdin.write(json.dumps({'id':q['id'],'result':{'ok':True}})+'\n');p.stdin.flush();thread.join(3);self.assertFalse(thread.is_alive());self.assertEqual(output['result'],{'ok':True})
    self.assertIn('display-test',relay.ACTIONS);self.assertNotIn('exec',relay.ACTIONS)
   finally:p.terminate();p.communicate(timeout=3)

 def test_background_conversion_is_cached_and_keeps_source(self):
  import test_audiobooks as books
  t=books.AudiobookTests();t.setUp()
  try:
   Path('.art-cache').mkdir();Path('wallpaper.png').write_bytes(b'original');key='a'*64;Path('background-source').write_text('wallpaper.png\n'+key+'\n')
   t.lua('''local released=0
love={timer={sleep=function()end},filesystem={newFileData=function(raw)assert(raw=='original');return raw end},image={newImageData=function()return {getDimensions=function()return 2,1 end,getPixel=function(_,x,y)assert(y==0);return x==0 and 1 or 0,0,x==1 and 1 or 0,1 end,release=function()released=released+1 end}end},event={quit=function()end}}
dofile('main.lua');love.load();for i=1,80 do love.update(.1)end;love.quit();assert(released==1)
local f=assert(io.open('background.rgb','rb'));local raw=f:read('*a');f:close();assert(#raw==320*240*3 and raw:sub(1,3)==string.char(255,0,0) and raw:sub(-3)==string.char(0,0,255));love.image.newImageData=function()error('cache must avoid decoding again')end;dofile('main.lua');love.load();love.quit()''')
   self.assertEqual(Path('wallpaper.png').read_bytes(),b'original')
  finally:t.tearDown()

@unittest.skipUnless(pet.PACKAGE,'Pinned pet package required')
class PetManualProgressTests(unittest.TestCase):
 def test_real_manual_clock_advances_unwarmed_egg_without_action(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'PokemonPet').symlink_to(Path(pet.PACKAGE).resolve());(root/'PetData').mkdir();run=root/'run';run.mkdir();utc=1796126400
   lua=pet.m.Lua(root/'PokemonPet');blob=lua.eval("local J=require('pet.journey');local S=require('pet.store');return S.pack(assert(J.action(J.new(42,"+str(utc)+"),'start_journey','start',{region_id='johto'},"+str(utc)+",true)))")
   (root/'PetData/journey.save').write_bytes(blob)
   with mock.patch.object(pet.m.time,'time',return_value=0),mock.patch.object(pet.m.time,'clock_gettime',return_value=1000) as mono:
    owner=pet.m.Owner(root,run,pet.m.Clock(False));token=owner.handle('ui_open',{})['token'];owner.handle('clock_set',{'token':token,'confirm':True,'utc':utc})
    for elapsed in (60,120,180):
     mono.return_value=1000+elapsed;owner.advance();view=owner.query('snapshot');self.assertEqual(view['utc'],utc+elapsed);self.assertEqual(view['active']['age'],elapsed);self.assertEqual(view['active']['warmth'],0)
