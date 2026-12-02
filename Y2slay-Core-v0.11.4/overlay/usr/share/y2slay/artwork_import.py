"""Discover user artwork case-insensitively; source files are never rewritten."""
import hashlib,os,struct,re
from pathlib import Path
EXT={'.png','.jpg','.jpeg','.bmp','.tga'}
def dimensions(p):
    with p.open('rb') as f:
        h=f.read(32)
        if h.startswith(b'\x89PNG\r\n\x1a\n') and len(h)>=24:return struct.unpack('>II',h[16:24])
        if h[:2]==b'BM' and len(h)>=26:return tuple(abs(n) for n in struct.unpack('<ii',h[18:26]))
        if p.suffix.lower()=='.tga' and len(h)>=18:return struct.unpack('<HH',h[12:16])
        if h[:2]==b'\xff\xd8':
            f.seek(2)
            for _ in range(2048):
                lead=f.read(1)
                if lead!=b'\xff':return None
                marker=f.read(1)
                while marker==b'\xff':marker=f.read(1)
                if marker in (b'\xd8',b'\xd9'):continue
                n=f.read(2)
                if len(n)!=2:return None
                size=struct.unpack('>H',n)[0]
                if size<2:return None
                if marker and marker[0] in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf):
                    block=f.read(5)
                    if len(block)!=5:return None
                    height,width=struct.unpack('>HH',block[1:]);return width,height
                f.seek(size-2,1)
    return None

def safe_image(p,root):
    try:
        p.resolve().relative_to(root.resolve())
        if not (p.is_file() and not p.is_symlink() and p.suffix.lower() in EXT and 0<p.stat().st_size<=8*1024*1024 and not any(ord(c)<32 for c in str(p.relative_to(root)))):return False
        size=dimensions(p)
        return bool(size and 0<size[0]<=4096 and 0<size[1]<=4096 and size[0]*size[1]<=4194304)
    except (OSError,ValueError,struct.error):return False

def index(root,games,output):
    root=Path(root);output=Path(output);images={}
    for base in sorted(root.iterdir()):
        if base.name.casefold() not in ('icon','icons','artwork'):continue
        if base.is_symlink() or not base.is_dir():continue
        for directory,dirs,files in os.walk(base,followlinks=False):
            dirs[:]=sorted(d for d in dirs if not (Path(directory)/d).is_symlink())
            if len(Path(directory).relative_to(base).parts)>6:dirs[:]=[];continue
            for f in sorted(files):
                p=Path(directory)/f
                if len(images)>=4096:break
                rel=p.relative_to(root);normal=Path('icons',*rel.parts[1:])
                if safe_image(p,root):images.setdefault(str(normal).casefold(),str(rel))
    def title(value):
        value=re.sub(r'\[[^]]*\]|\([^)]*\)','',value)
        return ''.join(c for c in value.casefold() if c.isalnum())
    aliases={}
    for key,rel in images.items():
        p=Path(key);stem=p.stem
        if Path(stem).suffix.lower() in ('.gba','.gb','.gbc'):stem=Path(stem).stem
        aliases.setdefault((p.parent.name.casefold(),title(stem)),[]).append(rel)
    rows=[]
    for game in games:
        p=Path(game);stem=p.with_suffix('') if p.suffix else p
        found=None
        for base in (Path('icons')/Path(*stem.parts[1:]),Path('icons')/stem.name,Path('icons')/p.name,Path('Artwork')/Path(*stem.parts[1:]),Path('Artwork')/stem.name):
            for ext in sorted(EXT):
                found=images.get(str(base).casefold()+ext)
                if found:break
            if found:break
        if not found:
            for system in (p.parent.name.casefold(),'icons'):
                matches=aliases.get((system,title(stem.name)),[])
                if len(matches)==1:found=matches[0];break
        if found:rows.append(game+'\t'+found+'\n')
    if rows:(output/'artwork.tsv').write_text(''.join(rows))
    source=None
    folders=[root]+sorted(p for p in root.iterdir() if p.name.casefold() in ('background','backgrounds','wallpaper','wallpapers'))
    for folder in folders:
        if folder.is_symlink() or not folder.is_dir():continue
        choices=sorted((p for p in folder.iterdir() if safe_image(p,root) and (folder!=root or p.stem.casefold() in ('wallpaper','background','current'))),key=lambda p:(p.stem.casefold() not in ('current','wallpaper','background'),p.name.casefold()))
        if choices:source=choices[0];break
    print('ARTWORK_INDEX games=%d matched=%d background=%s' % (len(games),len(rows),'found' if source else 'missing'),flush=True)
    if source:
        raw=source.read_bytes();key=hashlib.sha256(raw).hexdigest();cache=root/'.art-cache'
        if cache.is_symlink():return
        cache.mkdir(exist_ok=True)
        generated=sorted((p for p in cache.glob('*.rgb') if p.is_file() and not p.is_symlink() and len(p.stem)==64 and all(c in '0123456789abcdef' for c in p.stem) and p.stem!=key),key=lambda p:p.stat().st_mtime)
        for old in generated[:-15]:old.unlink()
        (output/'background-source').write_text(str(source.relative_to(root))+'\n'+key+'\n')
