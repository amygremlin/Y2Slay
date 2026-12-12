"""Discover user artwork case-insensitively; source files are never rewritten."""
import hashlib,os,struct,re,tempfile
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

class ThumbnailCache:
    """Change-addressed 48px RGBA thumbnails; never touch user originals."""
    LIMIT=1024
    def __init__(self,root):
        self.root=Path(root);self.base=self.root/'.art-cache';self.directory=self.base/'thumbs';self.saved={};self.current={};self.reserved=set();self.hits=0;self.misses=0
        self.enabled=not self.base.is_symlink() and not self.directory.is_symlink()
        if not self.enabled:return
        self.directory.mkdir(parents=True,exist_ok=True)
        manifest=self.base/'icon-index.json'
        if manifest.is_file() and not manifest.is_symlink() and manifest.stat().st_size<=2*1024*1024:
            import json
            try:
                value=json.loads(manifest.read_text())
                if isinstance(value,dict):self.saved=value
            except (OSError,ValueError):pass
    def key(self,relative):
        source=self.root/relative;st=source.stat();stamp=[1,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino]
        prior=self.saved.get(relative)
        if isinstance(prior,dict) and prior.get('stamp')==stamp and re.fullmatch('[a-f0-9]{64}',str(prior.get('key',''))):key=prior['key']
        else:
            # Nanosecond ctime/inode detect replacement even if mtime/size match.
            # Do not read every image payload on the menu startup path.
            key=hashlib.sha256(('y2slay-game-rgba48-stat-v1\0'+relative+'\0'+repr(stamp)).encode()).hexdigest()
        self.current[relative]={'stamp':stamp,'key':key}
        if key not in self.reserved and len(self.reserved)>=self.LIMIT:return None
        self.reserved.add(key);return key
    def restore(self,key,target):
        if not self.enabled:return False
        source=self.directory/(key+'.rgba')
        try:
            if source.is_symlink() or source.stat().st_size!=48*48*4:self.misses+=1;return False
            with source.open('rb') as f:raw=f.read(48*48*4+1)
            if len(raw)!=48*48*4:self.misses+=1;return False
            target.parent.mkdir(exist_ok=True);target.write_bytes(raw);os.utime(source,None);self.hits+=1;return True
        except OSError:self.misses+=1;return False
    def finish(self):
        if not self.enabled:return
        entries=sorted((p for p in self.directory.glob('*.rgba') if not p.is_symlink() and p.is_file() and re.fullmatch('[a-f0-9]{64}',p.stem)),key=lambda p:p.stat().st_mtime_ns,reverse=True)
        keep=set(self.reserved)
        for old in entries:
            if len(keep)<self.LIMIT:keep.add(old.stem)
            if old.stem not in keep:old.unlink()
        if not self.current:return
        import json
        manifest=self.base/'icon-index.json'
        if manifest.is_symlink():return
        fd,tmp=tempfile.mkstemp(prefix='.icon-index-',dir=self.base)
        try:
            with os.fdopen(fd,'w') as f:json.dump(dict(list(self.current.items())[:4096]),f,separators=(',',':'))
            os.replace(tmp,manifest)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        print('ART_CACHE hits=%d misses=%d disk_limit=%d' % (self.hits,self.misses,self.LIMIT),flush=True)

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
        if Path(stem).suffix.lower() in ('.gba','.gb','.gbc','.chd','.cue','.pbp','.iso','.img','.bin'):stem=Path(stem).stem
        aliases.setdefault((p.parent.name.casefold(),title(stem)),[]).append(rel)
    rows=[];cache=ThumbnailCache(root);cache_rows=[]
    for game_index,game in enumerate(games,1):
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
        if found:
            rows.append(game+'\t'+found+'\n')
            if cache.enabled:
                key=cache.key(found)
                if key:
                    cache.restore(key,output/'thumbs'/('game'+str(game_index)))
                    cache_rows.append(game+'\t'+key+'\n')
    if rows:(output/'artwork.tsv').write_text(''.join(rows))
    else:(output/'artwork.tsv').unlink(missing_ok=True)
    if cache_rows:(output/'artwork-cache.tsv').write_text(''.join(cache_rows))
    else:(output/'artwork-cache.tsv').unlink(missing_ok=True)
    cache.finish()
    source=None
    dedicated=root/'wallpapers'
    if not dedicated.exists() and not dedicated.is_symlink():dedicated.mkdir()
    folders=[root]+sorted(p for p in root.iterdir() if p.name.casefold() in ('background','backgrounds','wallpaper','wallpapers'))
    available=[]
    for folder in folders:
        if folder.is_symlink() or not folder.is_dir():continue
        available.extend(sorted((p for p in folder.iterdir() if safe_image(p,root) and (folder!=root or p.stem.casefold() in ('wallpaper','background','current'))),key=lambda p:(p.stem.casefold() not in ('current','wallpaper','background'),p.name.casefold())))
    available=available[:512]
    (output/'wallpapers').write_text(''.join(str(p.relative_to(root))+'\n' for p in available))
    preference=None;pref=root/'wallpaper.txt'
    if pref.is_file() and not pref.is_symlink() and pref.stat().st_size<=4096:
        preference=pref.read_text(errors='replace').strip()
    if preference is None:source=available[0] if available else None
    elif preference!='default':source=next((p for p in available if str(p.relative_to(root))==preference),None)
    (output/'wallpaper-selection').write_text((str(source.relative_to(root)) if source else 'default')+'\n')
    if cache.enabled:
        generated=sorted((p for p in cache.base.glob('*.rgb') if p.is_file() and not p.is_symlink() and re.fullmatch('[a-f0-9]{64}',p.stem)),key=lambda p:p.stat().st_mtime_ns,reverse=True)
        for old in generated[15:]:old.unlink()
        (output/'wallpaper-cache-keys').write_text(''.join(p.stem+'\n' for p in generated[:15]))
    if source is None:
        for name in ('background-source','background.rgb','background-ready'):(output/name).unlink(missing_ok=True)
    print('ARTWORK_INDEX games=%d matched=%d background=%s' % (len(games),len(rows),'found' if source else 'missing'),flush=True)
    if source:
        raw=source.read_bytes();key=hashlib.sha256(raw).hexdigest();cache=root/'.art-cache'
        if cache.is_symlink():return
        cache.mkdir(exist_ok=True)
        generated=sorted((p for p in cache.glob('*.rgb') if p.is_file() and not p.is_symlink() and len(p.stem)==64 and all(c in '0123456789abcdef' for c in p.stem) and p.stem!=key),key=lambda p:p.stat().st_mtime)
        for old in generated[:-15]:old.unlink()
        (output/'background-source').write_text(str(source.relative_to(root))+'\n'+key+'\n')
