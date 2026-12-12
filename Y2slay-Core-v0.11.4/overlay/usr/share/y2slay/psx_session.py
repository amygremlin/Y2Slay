"""Native PlayStation launch: no OPK menus; owned saves and checked disc paths."""
import hashlib,os,re
from pathlib import Path
EXTENSIONS={'.cue','.chd','.pbp','.iso','.img','.bin'}
def cue_tracks(path,root):
 if path.stat().st_size>65536:raise ValueError('PSX cue sheet is too large')
 tracks=[]
 for line in path.read_text(encoding='utf-8-sig').splitlines():
  if not re.match(r'^\s*FILE\s',line,re.I):continue
  m=re.match(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+\S+\s*$',line,re.I)
  if not m:raise ValueError('Invalid PSX cue FILE line')
  name=m.group(1) or m.group(2)
  if '\\' in name or Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe PSX track path')
  p=path.parent/name
  if p.resolve()!=p or not p.is_file() or not p.is_relative_to(root):raise ValueError('Missing or linked PSX cue track')
  tracks.append(p)
 if not tracks:raise ValueError('PSX cue has no FILE tracks')
 return tracks

def catalog(root):
 base=root/'roms/PSX'
 if not base.is_dir() or base.resolve()!=base:return []
 found=[];referenced=set()
 for directory,dirs,files in os.walk(base,followlinks=False):
  p=Path(directory);dirs[:]=[d for d in dirs if not (p/d).is_symlink()]
  for name in files:
   f=p/name
   if f.suffix.lower() not in EXTENSIONS or not f.is_file() or f.resolve()!=f:continue
   rel=f.relative_to(root).as_posix()
   if any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in rel):continue
   found.append(f)
   if f.suffix.lower()=='.cue':
    try:referenced.update(cue_tracks(f,root))
    except (OSError,ValueError,UnicodeError):pass
 return [p.relative_to(root).as_posix() for p in found if p not in referenced]

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(65536),b''):h.update(b)
 return h.hexdigest()

def directory(path,root):
 if not path.is_relative_to(root):raise ValueError('Unsafe PSX save directory')
 current=root
 for component in path.relative_to(root).parts:
  current=current/component
  if current.is_symlink():raise ValueError('Linked PSX save directory')
  current.mkdir(mode=0o700,exist_ok=True)
 return path

def launch(root,rel,binary,invoke,result):
 if not binary.is_file() or binary.is_symlink() or not os.access(binary,os.X_OK):raise ValueError('PlayStation engine not installed')
 if os.environ.get('Y2SLAY_MEDIA_COMMANDS'):raise ValueError('PlayStation requires exclusive audio')
 disc=root/rel;tracks=cue_tracks(disc,root) if disc.suffix.lower()=='.cue' else []
 # Disc content and binary/BIOS identity prevent loading states in a different engine.
 h=hashlib.sha256()
 for p in [disc]+tracks:h.update(digest(p).encode())
 bios=root/'BIOS/PSX/scph1001.bin';env=dict(os.environ)
 if bios.exists():
  if bios.resolve()!=bios or not bios.is_file() or bios.stat().st_size!=524288:raise ValueError('PSX BIOS must be a regular 512 KiB scph1001.bin')
  h.update(digest(bios).encode());env['Y2SLAY_PSX_BIOS']=str(bios)
 else:h.update(b'HLE');env.pop('Y2SLAY_PSX_BIOS',None)
 h.update(digest(binary).encode());state=directory(root/'QuickStates',root)/(h.hexdigest()+'.y2state')
 # All discs in a game subfolder share its memory cards. Flat files get a title bank.
 group=disc.parent.relative_to(root).as_posix() if disc.parent!=root/'roms/PSX' else rel.rsplit('.',1)[0]
 home=directory(root/'saves/PSX'/hashlib.sha256(group.encode()).hexdigest()[:24],root)
 for key in ('Y2SLAY_AUDIO_WORKER','Y2SLAY_IPC','SDL_VIDEODRIVER','Y2SLAY_PSX_TEST_FRAMES','Y2SLAY_PSX_SCREENSHOT'):env.pop(key,None)
 env.update(HOME=str(home),Y2SLAY_MANUAL_STATE=str(state),Y2SLAY_CONSOLE='PSX',Y2SLAY_ART=str(binary.parent.parent/'art'),Y2SLAY_SKIP_ANIMATION='1')
 temporary=root/'last-game.txt.tmp'
 if temporary.is_symlink() or (root/'last-game.txt').is_symlink():raise ValueError('Linked game record')
 temporary.write_text(rel+'\n');os.replace(temporary,root/'last-game.txt')
 result('PlayStation; manual states and memory cards')
 cp=invoke([str(binary),'-iso',str(disc)],cwd=str(disc.parent),env=env,check=False);os.sync()
 result('PlayStation returned' if cp.returncode==0 else 'PlayStation exit '+str(cp.returncode)+'; check game log')
 return 0 if cp.returncode==0 else 1
