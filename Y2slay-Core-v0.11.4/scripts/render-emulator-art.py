from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
B=Path(__file__).resolve().parents[1]; A=B/'emulators/art'; A.mkdir(exist_ok=True)
S=4
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def canvas(w,h,bg):
 im=Image.new('RGB',(w*S,h*S),bg); d=ImageDraw.Draw(im)
 def rr(x,y,w,h,r,fill,outline=None,stroke=1): d.rounded_rectangle((x*S,y*S,(x+w)*S-1,(y+h)*S-1),r*S,fill,outline,width=stroke*S)
 def rect(x,y,w,h,c): d.rectangle((x*S,y*S,(x+w)*S-1,(y+h)*S-1),fill=c)
 def text(x,y,t,size,c,anchor='mm'): d.text((x*S,y*S),t,font=ImageFont.truetype(FONT,size*S),fill=c,anchor=anchor)
 return im,d,rr,rect,text
pal={'PSX':('#a3b9cb','#5a6e87','#e2ebf4'),'GB':('#8f9e70','#52634d','#d9dfce'),'GBC':('#9a80c6','#6c569e','#e1d8f4'),'GBA':('#83afd5','#537da5','#d9e8f4')}
previews=[]
for sys,(acc,dark,light) in pal.items():
 for kind,title in [('saved','State saved'),('loaded','State loaded'),('failed','State unavailable')]:
  im,d,rr,rect,text=canvas(144,28,(255,0,255)); rr(1,3,142,25,8,'#718091');rr(1,0,142,25,8,'#f7f9fc','#c9d2e0');rr(5,4,18,17,5,acc if kind!='failed' else '#bf8296');
  if kind=='failed':text(14,12,'!',11,'white')
  else:
   d.line([(9*S,12*S),(13*S,16*S),(19*S,8*S)],fill='white',width=2*S,joint='curve')
  text(83,12,title,11,'#47586c'); alpha=Image.new('L',im.size);alpha.putdata([0 if c==(255,0,255) else 255 for c in im.getdata()]);im.putalpha(alpha);im=im.resize((144,28),Image.Resampling.LANCZOS);out=Image.new('RGB',im.size,(255,0,255));out.paste(im.convert('RGB'),mask=im.getchannel('A').point(lambda a:255 if a>=128 else 0));out.save(A/f'{sys}-{kind}.bmp')

# Cartridge photo frames are generated separately by render-cartridge.py.
# Composite an actual saved banner over an explicitly fictional game image.
im=Image.new('RGB',(320,240),'#849b77');d=ImageDraw.Draw(im)
for y in range(0,240,16):
 for x in range(0,320,16):d.rectangle((x,y,x+15,y+15),fill=('#8b9f79' if (x+y)//16%2 else '#94aa82'))
d.rectangle((0,165,320,240),fill='#9bb3c9');d.rectangle((105,72,210,145),fill='#d8d3aa');d.rectangle((110,79,205,100),fill='#ae8275');d.rectangle((151,116,168,145),fill='#615d57');d.rectangle((154,155,165,170),fill='#675080');d.rectangle((156,151,163,156),fill='#f3d6b8');
banner=Image.open(A/'GBA-saved.bmp').convert('RGB');mask=banner.point(lambda _:0).convert('L');mask.putdata([0 if c==(255,0,255) else 255 for c in banner.getdata()]);im.paste(banner,((320-banner.width)//2,5),mask);im.save(B/'preview-state-saved.png')
