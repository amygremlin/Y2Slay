#!/usr/bin/env python3
"""Prepare user-supplied photos for SDL1.2. No runtime source photo decoding."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import math
import numpy as np
from scipy.ndimage import binary_propagation
B=Path(__file__).resolve().parents[1]; SRC=B/'assets/cartridge-originals'; OUT=B/'emulators/art'
N=20; MS=40; W,H=320,240; S=3
# Crop boundaries and measured silhouette outlines from supplied images (not AI redraws).
# Polygon coordinates are in original source pixels. The near-white studio backdrop stays outside.
shapes={
 'GB-console':[(67,115),(75,85),(110,55),(161,37),(201,37),(226,45),(241,55),(784,55),(801,37),(856,38),(906,45),(940,75),(956,112),(956,1382),(948,1434),(920,1464),(872,1484),(170,1484),(111,1466),(81,1428),(67,1370)],
 'GBC-console':[(421,84),(435,47),(463,23),(503,15),(551,22),(996,22),(1021,15),(1065,22),(1095,49),(1113,84),(1112,899),(1102,942),(1077,970),(1030,990),(943,1004),(768,1011),(592,1005),(507,990),(461,972),(434,945),(421,900)],
 'GBA-console':[(30,553),(41,415),(70,233),(90,169),(95,143),(91,132),(114,99),(150,75),(200,60),(330,40),(403,18),(1129,17),(1206,40),(1335,60),(1387,81),(1431,118),(1440,139),(1432,159),(1457,226),(1483,390),(1499,540),(1491,592),(1470,633),(1429,661),(1320,702),(1192,731),(1070,750),(465,750),(343,736),(226,709),(120,674),(72,643),(43,609)],
 'GB-cartridge':[(322,65),(329,43),(350,28),(1128,26),(1147,39),(1156,79),(1197,79),(1214,92),(1214,402),(1206,418),(1206,972),(1198,986),(1184,997),(352,997),(331,982),(328,967),(328,420),(321,408)],
 'GBC-cartridge':[(307,78),(315,57),(333,44),(356,38),(1170,38),(1192,45),(1210,66),(1215,88),(1215,444),(1206,463),(1206,947),(1195,968),(1175,978),(345,978),(325,966),(316,947),(316,459),(308,446)],
 'GBA-cartridge':[(68,202),(78,177),(100,158),(129,153),(248,153),(438,128),(612,113),(768,106),(927,113),(1100,128),(1290,152),(1401,152),(1435,161),(1455,179),(1462,204),(1462,312),(1435,332),(1428,354),(1428,881),(1416,902),(1390,916),(151,916),(125,908),(107,889),(102,865),(102,350),(93,333),(67,315)],
}
def photo(name,width):
 im=Image.open(SRC/(name+'.jpg')).convert('RGBA'); mask=Image.new('L',im.size); ImageDraw.Draw(mask).polygon(shapes[name],fill=255)
 # Feather only the silhouette at subpixel scale, not the internal translucent plastic.
 rgb=np.asarray(im.convert('RGB')); region=np.asarray(mask)>0
 # Remove only bright neutral backdrop connected to the outside of the traced shape.
 bright=(rgb.min(axis=2)>235)&((rgb.max(axis=2).astype(int)-rgb.min(axis=2))<18)
 spill=binary_propagation(~region,mask=(~region)|bright)&region
 mask=Image.fromarray(((region&~spill)*255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2)); im.putalpha(mask); im=im.crop(mask.getbbox()); return im.resize((width*S,round(im.height*width*S/im.width)),Image.Resampling.LANCZOS)
def backdrop():
 im=Image.new('RGBA',(W*S,H*S)); d=ImageDraw.Draw(im)
 for y in range(H*S):
  t=y/(H*S-1); d.line((0,y,W*S,y),fill=tuple(round(a+(b-a)*t) for a,b in zip((251,250,255),(215,215,233)))+(255,))
 for y in range(8,H,32):
  for x in range(8,W,32):d.rounded_rectangle((x*S,y*S,(x+24)*S,(y+24)*S),5*S,fill=(244,243,250,255))
 return im
# width, y of body, width of cart, y of lip relative to body, final cart y relative to body.
layout={'GB':(103,68,64,26,-1),'GBC':(116,70,76,22,-3),'GBA':(250,99,102,19,-2)}
def frames(sys):
 bw,by,cw,lip,final=layout[sys]; body=photo(sys+'-console',bw); cart=photo(sys+'-cartridge',cw)
 bx=(W*S-body.width)//2; cx=(W*S-cart.width)//2; bg=backdrop()
 shadow=Image.new('RGBA',bg.size); sm=Image.new('L',bg.size); sm.paste(body.getchannel('A'),(bx+2*S,by*S+4*S)); shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(4*S)).point(lambda a:a*70//255)); bg.alpha_composite(shadow); bg.alpha_composite(body,(bx,by*S))
 start=by-cart.height/S+4; end=by+final
 for i in range(N):
  im=bg.copy(); t=min(i/12,1); ease=t*t*(3-2*t); cy=round((start+(end-start)*ease)*S)
  # Preserve the console's actual front lip: only the part above it remains visible.
  visible=max(0,min(cart.height,(by+lip)*S-cy));
  if visible: im.alpha_composite(cart.crop((0,0,cart.width,visible)),(cx,cy))
  if i>=15:
   r=math.ceil(math.hypot(W,H)/2*S*(19-i)/4); iris=Image.new('L',im.size); d=ImageDraw.Draw(iris)
   if r>0:d.ellipse((W*S//2-r,H*S//2-r,W*S//2+r,H*S//2+r),fill=255)
   im=Image.composite(im,Image.new('RGBA',im.size,(0,0,0,255)),iris)
  yield im.convert('RGB').resize((W,H),Image.Resampling.LANCZOS).quantize(colors=256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
def main():
 OUT.mkdir(exist_ok=True); previews=[]
 for sys in layout:
  for p in OUT.glob(sys+'-launch-*.bmp'):p.unlink()
  fs=list(frames(sys));
  for i,f in enumerate(fs):f.save(OUT/f'{sys}-launch-{i:02d}.bmp')
  fs[0].save(B/f'preview-cartridge-{sys}.gif',save_all=True,append_images=fs[1:],duration=MS,loop=0,optimize=False,disposal=2)
  previews.append(fs[7].convert('RGB'))
  if sys=='GBA':fs[0].save(B/'preview-cartridge.gif',save_all=True,append_images=fs[1:],duration=MS,loop=0,optimize=False,disposal=2)
 preview=Image.new('RGB',(W*3,H))
 for i,p in enumerate(previews):preview.paste(p,(W*i,0))
 preview.save(B/'preview-cartridges.png',optimize=True)
if __name__=='__main__':main()
