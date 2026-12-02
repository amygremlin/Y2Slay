"""Regression paths from the console's December 2 feedback."""
import importlib.util,os,shutil,struct,subprocess,tempfile,time,unittest
from pathlib import Path
from test_core import BASE
from test_device_polish import art
from test_capacity_battery import battery
import test_m4b as m4b

class DeviceRegressionTests(unittest.TestCase):
 def test_system_icon_alias_and_arbitrary_wallpaper_name(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'iCoN/gba').mkdir(parents=True);(root/'wallpapers').mkdir();(root/'out').mkdir()
   png=b'\x89PNG\r\n\x1a\n'+b'\0'*8+struct.pack('>II',48,48)+b'\0'*8
   (root/'iCoN/gba/Sonic Advance 3.png').write_bytes(png);(root/'wallpapers/My pink wallpaper.PNG').write_bytes(png)
   game='roms/GBA/Sonic Advance 3 (SP v1.03)[Undub].gba';art.index(root,[game],root/'out')
   self.assertEqual((root/'out/artwork.tsv').read_text(),game+'\tiCoN/gba/Sonic Advance 3.png\n')
   self.assertEqual((root/'out/background-source').read_text().splitlines()[0],'wallpapers/My pink wallpaper.PNG')
 def test_ambiguous_normalized_icons_are_not_guessed(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'icons/GBA').mkdir(parents=True);(root/'out').mkdir()
   png=b'\x89PNG\r\n\x1a\n'+b'\0'*8+struct.pack('>II',48,48)+b'\0'*8
   for name in ('Sonic (EU).png','Sonic (US).png'):(root/'icons/GBA'/name).write_bytes(png)
   art.index(root,['roms/GBA/Sonic (JP).gba'],root/'out');self.assertFalse((root/'out/artwork.tsv').exists())
 def test_dark_mode_keeps_builtin_wallpaper_visible(self):
  import test_library as library
  t=library.LibraryTests();t.setUp()
  try:
   Path('appearance.txt').write_text('dark\n')
   h=library.HARNESS.replace('function sd.SDL_SetAlpha() return 0 end','local dim=false;function sd.SDL_SetAlpha(s,_,a) if s.w==352 then assert(a==82);dim=true end;return 0 end').replace('assert(code==0 and flips>2)','assert(code==0 and flips>2 and dim)')
   t.lua('local scenario="unavailable";local events={{100,275},{300,276},{900,0,12}}\n'+h)
  finally:t.tearDown()
 def test_voltage_supply_does_not_hide_real_capacity(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);base=root/'sys/class/power_supply'
   for name,values in [('BAT0',{'type':'Battery','voltage_now':'4100000'}),('BAT1',{'type':'Battery','capacity':'67'})]:
    d=base/name;d.mkdir(parents=True)
    for k,v in values.items():(d/k).write_text(v+'\n')
   self.assertEqual(battery.sample(root/'sys',root/'proc')['capacity_percent'],67)
   env=dict(os.environ,Y2SLAY_POWER_SUPPLY_ROOT=str(base))
   result=subprocess.check_output(['sh',str(BASE/'overlay/usr/sbin/y2slay-status'),'--battery-sample'],env=env,text=True)
   self.assertIn('battery_percent=67',result);self.assertIn('battery_voltage_uv=4100000',result)
 @unittest.skipUnless(shutil.which('luajit'),'Actual LuaJIT FFI process test requires luajit')
 def test_cancel_decoder_that_never_writes_does_not_wait(self):
  t=m4b.M4BTests();t.setUp()
  try:
   code=Path('m4bstream.lua').read_text().replace("local exe='/usr/share/y2slay/media/ffmpeg'", "local exe='/bin/sh'")
   Path('m4bstream.lua').write_text(code)
   Path('cancel.lua').write_text('''local M=require('m4bstream');M.command=function()return "exec sleep 30"end
love={audio={newQueueableSource=function()return {stop=function()end,release=function()end,setVolume=function()end,getFreeBufferCount=function()return 6 end}end}}
local s=M.new('test',{duration=36000});s:play();s:pump();s:seek(100);s:play();s:pump();s:stop();s:release();for i=1,1000 do M.reap() end
''')
   started=time.monotonic();subprocess.run(['luajit','cancel.lua'],check=True,timeout=3);self.assertLess(time.monotonic()-started,3)
  finally:t.tearDown()
 def test_metadata_seeks_over_large_media_atom(self):
  t=m4b.M4BTests();t.setUp()
  try:
   duration=struct.pack('>I4s',28,b'mvhd')+b'\0'*12+struct.pack('>II',1000,36000000)
   end=700*1024*1024
   with Path('large.m4b').open('wb') as f:f.write(struct.pack('>I4s',end,b'mdat'));f.seek(end);f.write(struct.pack('>I4s',8+len(duration),b'moov')+duration)
   t.lua("local f=io.open;local bytes=0;io.open=function(...)local real=f(...);return {seek=function(_,...)return real:seek(...)end,read=function(_,n)bytes=bytes+n;return real:read(n)end,close=function()return real:close()end}end;local m=require('m4b').read('large.m4b');assert(m.duration==36000 and bytes<1024)")
  finally:t.tearDown()
