import sys,os,re,tempfile,math
from pathlib import Path
from PIL import Image,ImageDraw
base=Path(__file__).resolve().parents[1];sys.path.insert(0,str(base/'tests'))
from test_library import extract
from test_shell import run_lua,HARNESS
with tempfile.TemporaryDirectory() as td:
 d=Path(td);os.chdir(d);os.environ['Y2SLAY_IPC']=td;extract(d);(d/'thumbs').mkdir();(d/'commands').touch();(d/'games').write_text('\n'.join(['roms/RPG/Yume Nikki','roms/RPG/Yume 2kki','roms/RPG/Ib','roms/RPG/OFF','roms/RPG/Vampires Dawn','roms/GBC/Island Story.gbc','roms/GBA/Golden Sunlight.gba','roms/GBA/Moon Garden.gba','roms/GB/Pocket Racer.gb','roms/GBC/Forest Walk.gbc','roms/GBA/Extra.gba','roms/GBA/Extra 2.gba'])+'\n')
 titles=['Midnight Radio','Pearl Days','Violet Hour','Cherry Soda','Blue Moon','Sunset Avenue','Night Garden','Silver Static','Lavender Haze','Sea Glass']
 (d/'tracks').write_text(''.join('Music/%02d.mp3\n'%i for i in range(1,12)));(d/'metadata').write_text(''.join(f'{i}\t{["Moonlit Road","Night Drive"][i-1] if i<=2 else "Track "+str(i)}\tDemo Artist\t{titles[max(0,i-2)]}\tDemo Artist\t{2 if i==2 else 1}\t1\n' for i in range(1,12)))
 (d/'status').write_text('false\n0\n0\n0.65\n\n' if '--idle' in sys.argv else 'true\n77\n192\n0.65\nMusic/01.mp3\n')
 cols=['#6b4b59','#37364d','#9b586b','#646a6b','#573044','#d79ab6','#8199bb','#8d7397','#b3a9a0','#75b6be','#b09bcb','#c1ce8e']
 for kind,n in [('game',12),('music',11)]:
  for i in range(1,n+1):
   im=Image.new('RGBA',(192,192),cols[i-1]);g=ImageDraw.Draw(im); c='#f5f1e4'
   if kind=='game':
    if i==1:
     g.rounded_rectangle((35,20,156,165),radius=26,fill='#52362f');g.rectangle((65,48,128,104),fill='#e6bca1');g.rectangle((50,43,140,62),fill='#52362f');g.line((75,81,86,81),fill='#52362f',width=5);g.line((106,81,117,81),fill='#52362f',width=5);g.rectangle((65,105,128,164),fill='#d5a6a8');g.rectangle((82,120,111,149),fill='#925f75');g.rectangle((82,120,96,134),fill='#e8cdd1');g.rectangle((96,134,111,149),fill='#e8cdd1')
    elif i==2:
     g.ellipse((34,24,163,153),fill='#d7c4e5');g.ellipse((75,3,170,111),fill=cols[i-1]);g.ellipse((135,130,143,138),fill='#fff')
    elif i%4==1: g.polygon([(96,15),(166,70),(140,163),(52,163),(26,70)],fill=c);g.line([(96,15),(96,163)],fill=cols[i-1],width=6);g.line([(26,70),(166,70)],fill=cols[i-1],width=6)
    elif i%4==2:g.ellipse((28,28,164,164),fill=c);g.rectangle((28,88,164,104),fill=cols[i-1]);g.ellipse((75,75,117,117),fill=cols[i-1]);g.ellipse((84,84,108,108),fill=c)
    elif i%4==3:
     for x,y in [(30,30),(80,30),(80,80),(130,80),(80,130)]:g.rounded_rectangle((x,y,x+38,y+38),5,fill=c)
    else:g.polygon([(96,12),(119,71),(181,96),(119,121),(96,180),(73,121),(11,96),(73,71)],fill=c)
   else:
    g.ellipse((45,22,135,112),fill='#eee2ce');g.polygon([(0,170),(61,80),(109,151),(158,95),(192,145),(192,192),(0,192)],fill='#39465d');g.polygon([(0,192),(80,140),(133,168),(192,128),(192,192)],fill='#1c3445');g.line([(0,17*i%192),(192,192-17*i%192)],fill='#d9bfd6',width=2)
   im=im.resize((48,48),Image.Resampling.LANCZOS);(d/'thumbs'/f'{kind}{i}').write_bytes(im.tobytes())
   if kind=='music' and i==1:(d/'cover').write_bytes(b'Music/01.mp3\nMoonlit Road\nDemo Artist\nMidnight Radio\n6CBAA3\n'+im.convert('RGB').resize((80,80),Image.Resampling.LANCZOS).tobytes())
 # Events: open games, select next col, scroll; back; music, select album; tracks; back to grid, density toggle.
 events='{{800,276},{1000,306},{1600,306},{2300,308},{2600,275},{2900,306},{3600,308},{3900,276},{4100,274},{4400,306},{4700,274},{4900,274},{5500,308},{5800,275},{6100,306},{6200,274},{6300,274},{6400,274},{6500,306},{6800,308},{7100,275},{7400,306},{8100,308},{8400,275},{8700,306},{9500,0,12}}' 
 h=HARNESS.replace('local flips=0','local flips=0;local f=assert(io.open("draw","w"));local count=0')
 h=h.replace('return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom',"f:write(string.format('%d %d %d %d %d\\n',v.x,v.y,v.w,v.h,c));return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom",1)
 h=h.replace('return {w=w,h=h,depth=depth} end',"count=count+1;local p=assert(io.open('sprite'..count,'wb'));p:write(b.raw);p:close();return {id=count,w=w,h=h,depth=depth} end")
 h=h.replace('function sd.SDL_UpperBlit() return 0 end',"function sd.SDL_UpperBlit(s,_,_,r) f:write('ART '..r[0].x..' '..r[0].y..' '..s.id..' '..s.w..' '..s.h..' '..s.depth..'\\n');return 0 end\nfunction sd.SDL_SetClipRect(_,r) if r then local a=r[0];f:write('CLIP '..a.x..' '..a.y..' '..a.w..' '..a.h..'\\n')else f:write('CLIP 0 0 320 240\\n') end end")
 h=h.replace('flips=flips+1; return 0 end',"flips=flips+1; f:write('FRAME '..ticks..'\\n');return 0 end")
 h=h.replace("assert(code==0 and flips>2);", "assert(code==0 and flips>2);f:close();")
 h=h.replace('package.preload.ffi=function() return {','package.preload.ffi=function() return {C={getpid=function()return 123 end},')
 h=h.replace("dofile('software.lua')","os.execute=function()return true end;local probeCount=0;io.popen=function(cmd) if cmd:match('storage%-status.py') then return {read=function()return '17179869184 8589934592' end,close=function()return true end} end;probeCount=probeCount+1;return {read=function()return probeCount==1 and 'mtp_wait' or 'mtp_configured' end,close=function()end} end;dofile('software.lua')")
 (d/'system-status').write_text('schema=1\nuptime=990 0\nbattery_voltage_uv=4161000\n');(d/'uptime-fixture').write_text('1000.00 50.0\n');(d/'display-clock').write_text('638 1000.000\n');(d/'backlight').mkdir();(d/'backlight/max_brightness').write_text('10\n');(d/'backlight/brightness').write_text('8\n');h=h.replace("dofile('software.lua')", "local op=io.open;io.open=function(p,...) if p=='/run/y2slay/status' then p='system-status' elseif p=='/proc/uptime' then p='uptime-fixture' elseif p=='/run/y2slay/display-clock' then p='display-clock' elseif p:match('^/sys/class/backlight/backlight/') then p=p:gsub('^/sys/class/backlight/','') end;return op(p,...) end;dofile('software.lua')")
 (d/'test.lua').write_text('local scenario="unavailable";local events='+events+'\n'+h);run_lua(d/'test.lua')
 screen=Image.new('RGB',(320,240));clip=(0,0,320,240);targets={1400:'settings-home',2100:'settings-display',3400:'settings-sound',5300:'settings-power',6600:'settings-storage',7900:'settings-usb',9300:'settings-maintenance'};done=set();sprites={}
 def paste(im,x,y):
  a=max(x,clip[0],0);b=max(y,clip[1],0);c=min(x+im.width,clip[2],320);e=min(y+im.height,clip[3],240)
  if a>=c or b>=e:return
  crop=im.crop((a-x,b-y,c-x,e-y));screen.paste(crop,(a,b),crop if crop.mode=='RGBA' else None)
 for row in (d/'draw').read_text().splitlines():
  if row.startswith('FRAME'):
   t=int(row.split()[1]);
   for when,name in targets.items():
    if t<=when:screen.resize((640,480),Image.Resampling.NEAREST).save(base/f'preview-{name}.png');done.add(name)
  elif row.startswith('CLIP'):
   x,y,w,h=map(int,row.split()[1:]);clip=(x,y,x+w,y+h)
  elif row.startswith('ART'):
   _,x,y,k,w,h,depth=row.split();
   if k not in sprites:sprites[k]=Image.frombytes('RGBA' if depth=='32' else 'RGB',(int(w),int(h)),(d/('sprite'+k)).read_bytes())
   paste(sprites[k],int(x),int(y))
  else:
   x,y,w,h,c=map(int,row.split());paste(Image.new('RGB',(w,h),((c>>16)&255,(c>>8)&255,c&255)),x,y)
 assert len(done)==len(targets),done
