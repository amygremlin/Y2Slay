#!/usr/bin/env python3
"""Offline raster artwork for the immutable SDL recovery UI. Pillow is build-only."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'overlay/usr/share/y2slay/recovery-art';OUT.mkdir(exist_ok=True)
S=3
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
INK='#34445B';MUTED='#5E6C83';TEAL='#579C91'
LABELS=[('Return to Home','Retry the launcher'),('USB file transfer','Connect to your Mac'),('Export diagnostics','Save logs for troubleshooting'),('Repair launcher','Back up and restore system code'),('Emergency fallback','Advanced OpenDingux recovery')]
PAGES={
 'usb':('USB file transfer',['Connect your data cable.','Open OpenMTP on your Mac.','Copy files into Y2slay.','Finish copying before returning.'],'Stock MTP must already be active.','B','Back'),
 'export-ok':('Diagnostics exported',['Open the Y2slay folder via USB.','Find the new Recovery-report folder.','Logs may contain media titles.'],'No save files were copied.','B','Back'),
 'export-empty':('No logs available',['No readable diagnostic logs found.','A local report folder was created.','Check your data partition.'],'No save files were copied.','B','Back'),
 'error':('Action could not finish',['Check that storage is writable.','Backups, if created, are retained.','You can retry or use USB transfer.'],'No factory reset was attempted.','B','Back'),
 'repair-confirm':('Repair launcher?',['Back up existing launcher code.','Restore code from the firmware.','The next launch regenerates modules.'],'Games, music and pet saves stay.','A','Confirm'),
 'repair-ok':('Launcher repair prepared',['Existing code was backed up.','The next launch restores modules.','Press A to retry Home.'],'Backup: Launcher-backup folder.','A','Retry Home'),
 'fallback-confirm':('Emergency fallback?',['This opens the original system menu.','Use only if Y2slay cannot recover.','It does not reset or erase saves.'],'You can return by rebooting.','A','Confirm')}

def render(name):
 im=Image.new('RGB',(320*S,240*S));d=ImageDraw.Draw(im)
 def rect(b,fill):d.rectangle(tuple(round(x*S) for x in b),fill=fill)
 def roundbox(b,r,fill,outline=None,w=1):d.rounded_rectangle(tuple(round(x*S) for x in b),radius=r*S,fill=fill,outline=outline,width=w*S)
 def text(x,y,t,size=11,color=INK,bold=False,anchor='lt'):
  d.text((round(x*S),round(y*S)),t,font=ImageFont.truetype(BOLD if bold else FONT,size*S),fill=color,anchor=anchor)
 def grad(b,a,z):
  from PIL import ImageColor
  aa=ImageColor.getrgb(a);zz=ImageColor.getrgb(z);x,y,x2,y2=b
  for i in range(round((y2-y)*S)):
   f=i/max(1,(y2-y)*S-1);d.line((x*S,y*S+i,x2*S,y*S+i),fill=tuple(round(u+(v-u)*f) for u,v in zip(aa,zz)))
 def pill(x,y,k,label):
  roundbox((x,y,x+14,y+14),6,'#FFFFFF','#A8B7C9');text(x+7,y+7,k,10,INK,True,'mm');text(x+20,y+2,label,10,MUTED)
 grad((0,0,320,240),'#F9FAFE','#DDE2EE')
 for y in range(24,216,16):
  for x in range(8,320,16):
   d.ellipse((x*S,y*S,(x+1.2)*S,(y+1.2)*S),fill='#D9DFEB')
 grad((0,0,320,26),'#FFFFFF','#E9EDF6');rect((0,25,320,26),'#BDC8D8')
 text(12,7,'Y2slay',13,INK,True);text(308,8,'RECOVERY',10,MUTED,True,'rt')
 grad((0,219,320,240),'#FFFFFF','#E6EBF4');rect((0,219,320,220),'#BDC8D8')
 if name.startswith('menu-'):
  ix=int(name[-1]);text(160,32,'System recovery',15,INK,True,'mt')
  for i,(label,sub) in enumerate(LABELS):
   y=53+i*32;sel=i==ix
   roundbox((22,y+2,298,y+31),7,'#C6CEDD')
   roundbox((22,y,298,y+29),7,'#E4F4EF' if sel else '#F9FBFE','#85BFB4' if sel else '#B6C3D5',1)
   roundbox((23,y+1,297,y+13),6,'#F7FFFC' if sel else '#FFFFFF')
   roundbox((31,y+7,46,y+22),5,['#A8CDE3','#B3D8DC','#D0C4E9','#F0D0DE','#D8D1E2'][i],'#A1B1C5')
   text(38.5,y+14.5,['>','U','D','+','!'][i],10,INK,True,'mm')
   text(53,y+3,label,11,INK,True);text(53,y+16,sub,9,MUTED)
   if sel:text(287,y+14,'>',12,TEAL,True,'mm')
  pill(14,223,'A','Select');text(306,226,'Up / Down',10,MUTED,False,'rt')
 else:
  title,lines,note,key,action=PAGES[name]
  roundbox((14,37,306,207),10,'#C4CEDD');roundbox((14,34,306,204),10,'#F9FBFF','#BCC8D9')
  text(160,49,title,16,INK,True,'mt')
  roundbox((33,76,287,79),1,'#A4C8C6')
  for i,line in enumerate(lines):text(160,91+i*18,line,11,MUTED,False,'mt')
  text(160,177,note,10,TEAL,True,'mt')
  if key=='A':pill(14,223,key,action);pill(250,223,'B','Back')
  else:pill(250,223,'B','Back')
 im=im.resize((320,240),Image.Resampling.LANCZOS)
 im.save(OUT/(name+'-240.png'),optimize=True)
 im.resize((320,480),Image.Resampling.NEAREST).save(OUT/(name+'-480.png'),optimize=True)

if __name__=='__main__':
 for name in ['menu-%d'%i for i in range(5)]+list(PAGES):render(name)
