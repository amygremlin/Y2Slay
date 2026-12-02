#!/usr/bin/env python3
"""Precompute the exact sprite-row unions used by the pinned native pet renderer."""
import hashlib,json,sys,zipfile,io
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
PIN='e0130f3db38238ba20df1362f6be22d05a11533f921ce8f08525d15d663851d2'
def build(archive):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=PIN:raise ValueError('Wrong pet package')
    result={'assets':{},'bounds':{}}
    with zipfile.ZipFile(archive) as z:
        names=set(z.namelist())
        for path in sorted(names):
            if not path.startswith('PokemonPet/starter_assets/') or not path.endswith('/AnimData.xml'):continue
            folder=path.rsplit('/',1)[0]
            for a in ET.fromstring(z.read(path)).findall('./Anims/Anim'):
                name=a.findtext('Name');png=folder+'/'+str(name)+'-Anim.png'
                if png not in names:continue
                w,h=int(a.findtext('FrameWidth')),int(a.findtext('FrameHeight'))
                raw=z.read(png);im=Image.open(io.BytesIO(raw)).convert('RGBA')
                if not 0<w<=2048 or not 0<h<=2048 or im.width%w or im.height%h:raise ValueError('Invalid sprite sheet')
                relative=png[len('PokemonPet/'):];result['assets'][relative]=hashlib.sha256(raw).hexdigest()
                alpha=im.getchannel('A')
                for y in range(0,im.height,h):
                    boxes=[alpha.crop((x,y,x+w,y+h)).getbbox() for x in range(0,im.width,w)]
                    boxes=[b for b in boxes if b]
                    bounds=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)] if boxes else [0,0,w,h]
                    result['bounds'][f'{relative}|{y}|{w}|{h}']=bounds
    return result
if __name__=='__main__':Path(sys.argv[2]).write_text(json.dumps(build(sys.argv[1]),separators=(',',':'))+'\n')
