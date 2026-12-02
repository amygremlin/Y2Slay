"""Host decode/reference benchmark, not an RG280V performance claim."""
import importlib.util,json,tempfile,time
from pathlib import Path
from PIL import Image

base=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('art',base/'overlay/usr/share/y2slay/artwork_import.py');art=importlib.util.module_from_spec(spec);spec.loader.exec_module(art)
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);(root/'icons/GBA').mkdir(parents=True);(root/'cold').mkdir();(root/'warm').mkdir();games=[]
 image=Image.frombytes('RGB',(512,512),bytes(c for y in range(512) for x in range(512) for c in (x%256,y%256,(x+y)%256)))
 for i in range(64):
  im=image.copy();im.putpixel((0,0),(i,127,63));im.save(root/'icons/GBA'/('Game %02d.png'%i));games.append('roms/GBA/Game %02d.gba'%i)
 started=time.perf_counter();art.index(root,games,root/'cold');keys=dict(row.split('\t') for row in (root/'cold/artwork-cache.tsv').read_text().splitlines())
 for i,game in enumerate(games):
  with Image.open(root/'icons/GBA'/('Game %02d.png'%i)) as im:raw=im.convert('RGBA').resize((48,48),Image.Resampling.LANCZOS).tobytes()
  (root/'.art-cache/thumbs'/(keys[game]+'.rgba')).write_bytes(raw)
 cold=time.perf_counter()-started;started=time.perf_counter();art.index(root,games,root/'warm');warm=time.perf_counter()-started
 assert len(list((root/'warm/thumbs').iterdir()))==64
 print(json.dumps({'environment':'host Python/Pillow reference decode; not target timing','icons':64,'dimensions':'512x512 -> 48x48','cold_decode_ms':round(cold*1000,3),'warm_cached_ms':round(warm*1000,3),'warm_decodes':0,'speedup':round(cold/max(warm,1e-9),2),'disk_thumb_limit':1024,'gui_surface_limit':48},indent=2))
