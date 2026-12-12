#!/usr/bin/env python3
"""Unprivileged GB/GBC/GBA and RPG Maker game handoff; no shell expansion or automatic saves."""
import os
import sys
import tempfile
from pathlib import Path

_ps=__import__('importlib.util',fromlist=['util'])
_psspec=_ps.spec_from_file_location('psx_session',str(Path(__file__).with_name('psx_session.py')))
psx=_ps.module_from_spec(_psspec);_psspec.loader.exec_module(psx)

SYSTEMS = {'GB': '.gb', 'GBC': '.gbc', 'GBA': '.gba'}

def is_rpg(rel):
    return rel.startswith('roms/RPG/')

def safe_rel(p, root):
    rel=p.relative_to(root).as_posix()
    return not any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in rel)

def rpg_catalog(root):
    base=root/'roms/RPG'
    if not base.is_dir() or base.resolve()!=base: return []
    found=[]
    for directory,dirs,files in os.walk(str(base),followlinks=False):
        p=Path(directory)
        dirs[:]=[n for n in dirs if not (p/n).is_symlink() and safe_rel(p/n,root)]
        if p==base: continue
        # The two RPG Maker database files identify a project, not its Windows EXE.
        names={n.casefold() for n in files if (p/n).is_file() and not (p/n).is_symlink()}
        if {'rpg_rt.ldb','rpg_rt.lmt'} <= names:
            if safe_rel(p,root): found.append(p.relative_to(root).as_posix())
        if {'rpg_rt.ldb','rpg_rt.lmt'} & names:
            dirs[:]=[]  # Never index resource directories inside a game or incomplete project.
    return found

def catalog(root):
    root = root.resolve()
    entries = []
    if (root/'roms').is_symlink(): return entries
    for system, suffix in SYSTEMS.items():
        base = root / 'roms' / system
        if not base.is_dir() or base.resolve() != base:
            continue
        for directory, dirs, files in os.walk(str(base), followlinks=False):
            dirs[:] = [d for d in dirs if not (Path(directory)/d).is_symlink()]
            for filename in files:
                p = Path(directory) / filename
                if p.suffix.lower() != suffix or p.is_symlink() or not p.is_file(): continue
                if p.resolve() != p: continue
                rel = p.relative_to(root).as_posix()
                if any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in rel): continue
                entries.append(rel)
    return sorted(entries+rpg_catalog(root)+psx.catalog(root), key=lambda s: (s.casefold(), s))

def media_catalog(root):
    """One walk per media root; regular, non-symlink paths only."""
    root = root.resolve()
    tracks, playlists = [], []
    for name, suffixes, dest in (
        ('Music', {'.mp3'}, tracks),
        ('Audiobooks', {'.mp3', '.m4b'}, tracks),
        ('Playlists', {'.m3u'}, playlists),
    ):
        base = root / name
        if not base.is_dir() or base.is_symlink(): continue
        for directory, dirs, files in os.walk(str(base), followlinks=False):
            p = Path(directory)
            dirs[:] = [d for d in dirs if not (p/d).is_symlink() and safe_rel(p/d, root)]
            for filename in files:
                f = p/filename
                if f.suffix.lower() in suffixes and safe_rel(f, root) and not f.is_symlink() and f.is_file():
                    dest.append(f.relative_to(root).as_posix())
    # Preserve the earlier C-locale filename ordering for playback/bookmarks.
    return sorted(tracks), sorted(playlists)


def session_catalog(root, output):
    """Publish disposable private IPC indices before starting either reader.
    No fsync needed: these are rebuilt on every new IPC session, never saves.
    """
    games = catalog(root)
    tracks, playlists = media_catalog(root)
    for name, entries in (('games', games), ('tracks', tracks), ('playlists', playlists)):
        fd, tmp = tempfile.mkstemp(prefix='.index-', dir=str(output))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.writelines(p+'\n' for p in entries)
            os.replace(tmp, str(output/name))
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    import importlib.util
    spec=importlib.util.spec_from_file_location('artwork_import',Path(__file__).with_name('artwork_import.py'));art=importlib.util.module_from_spec(spec);spec.loader.exec_module(art)
    art.index(root,games,output)
    print('CATALOG games=%d tracks=%d playlists=%d' % (len(games), len(tracks), len(playlists)), flush=True)


# Startup path: no explicit emulator/resume, subprocess or JSON imports.
# Keep one authoritative scanner and identical CLI/IPC behavior.
if __name__ == '__main__' and len(sys.argv) == 4 and sys.argv[1] == 'session-index':
    session_catalog(Path(sys.argv[2]), Path(sys.argv[3]))
    sys.exit(0)

import hashlib
import subprocess
import importlib.util
# Loaded by absolute sibling path (also works in source-tree tests).
_qspec=importlib.util.spec_from_file_location("quickresume",str(Path(__file__).with_name("quickresume.py")))
qr=importlib.util.module_from_spec(_qspec); _qspec.loader.exec_module(qr)

OPK = Path('/media/data/apps/regba_rg350_odbeta.opk')
RUNNER = '/usr/bin/opkrun'
GAMBATTE = Path('/usr/share/y2slay/emulators/gambatte-dms.opk')
PILOT_DIR = Path('/usr/share/y2slay/emulators/pilot')
EASYRPG = Path('/usr/share/y2slay/emulators/easyrpg/easyrpg-player')

def launch_rpg(root, rel, binary, invoke, result):
    if not binary.is_file() or binary.is_symlink() or not os.access(str(binary),os.X_OK):
        raise ValueError('EasyRPG engine not installed')
    if os.environ.get('Y2SLAY_MEDIA_COMMANDS'):
        raise ValueError('RPG requires exclusive audio for now')
    if (root/'QuickResume').is_dir() and not (root/'QuickResume').is_symlink():
        qr.Store(root).disarm()
    project=root/rel
    env=os.environ.copy()
    for k in ('Y2SLAY_AUDIO_WORKER','Y2SLAY_IPC','SDL_VIDEODRIVER','Y2SLAY_MEDIA_COMMANDS','Y2SLAY_KEEP_MEDIA'): env.pop(k,None)
    env['HOME']=str(root.parent)
    atomic(root/'last-game.txt',rel+'\n')
    result('EasyRPG launched; use in-game saves')
    cmd=[str(binary),'--project-path',str(project)]
    print('RPG_LAUNCH '+repr(cmd),flush=True)
    cp=invoke(cmd,cwd=str(project),env=env,check=False)
    os.sync()
    result('EasyRPG returned; save status unknown' if cp.returncode==0 else 'EasyRPG exit '+str(cp.returncode)+'; check log')
    return 0 if cp.returncode==0 else 1

# These keys and scaler names are documented by the pinned 20231203 source.
# Never overwrite a user's existing default or per-game settings.
def lcd_config(grid=False):
    return ('SHOWFPS 0\nSELECTEDSCALER '+('Aspect DMG-2x' if grid else 'Aspect 1.66x Fast')+
            '\nPALNAME DEFAULT\nFILTERNAME DEFAULT\nDMGBORDERNAME NONE\nGBCBORDERNAME NONE\n'
            'PREFERCGB 1\nSTATEAUTOLOAD 0\nSTATEAUTOSAVE 0\nBIOSENABLED 0\n'
            'GHOSTING 3\nBUTTONLAYOUT 0\nFFWHOTKEY 0\nSTEREOSOUND 1\n')

def seed_lcd(root, ipu=Path('/sys/devices/platform/13080000.ipu')):
    config = root.parent / '.gambatte/settings/default.cfg'
    grid = ipu.is_dir() and not (root/'GB-LCD-SAFE.txt').exists()
    # Skip symlinked config directories. Existing configs remain emulator-owned.
    for p in (config.parent.parent, config.parent, config):
        if p.is_symlink(): return None
    if config.exists():
        if (root/'GB-LCD-SAFE.txt').exists() and config.read_bytes() == lcd_config(True).encode():
            atomic(config, lcd_config(False))
            print('LCD_PROFILE safe recovery', flush=True)
        return None
    config.parent.mkdir(parents=True, exist_ok=True)
    atomic(config, lcd_config(grid))
    print('LCD_PROFILE '+('grid candidate' if grid else 'safe palette + persistence'), flush=True)
    return config if grid else None


def atomic(path, text):
    fd, tmp = tempfile.mkstemp(prefix='.y2slay-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, str(path))
        fd = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def run_game(root, request, runner=RUNNER, opk=OPK, invoke=subprocess.run, gambatte=GAMBATTE, adapter_directory=qr.ADAPTER_DIR, pilot_directory=PILOT_DIR, easyrpg=EASYRPG):
    root = root.resolve()
    def result(s):
        print('GAME_RESULT '+s, flush=True)
        atomic(root/'game-result.txt', s+'\n')
    try:
        with request.open('rb') as f: raw=f.read(8193)
        if len(raw)>8192 or raw.count(b'\n')!=1 or not raw.endswith(b'\n'):
            raise ValueError('Invalid game request')
        rel=raw[:-1].decode('utf-8')
        entries=catalog(root)
        if rel not in entries: raise ValueError('Game missing or invalid path')
        if is_rpg(rel): return launch_rpg(root,rel,easyrpg,invoke,result)
        if rel.startswith('roms/PSX/'):
            if (root/'QuickResume').is_dir() and not (root/'QuickResume').is_symlink(): qr.Store(root).disarm()
            return psx.launch(root,rel,pilot_directory/'psx/pcsx4all',invoke,result)
        # ReGBA stores saves by ROM basename, not full path. Refuse ambiguous names.
        stem=Path(rel).stem.casefold()
        is_gba=Path(rel).suffix.lower()=='.gba'
        if sum(Path(p).stem.casefold()==stem and (Path(p).suffix.lower()=='.gba')==is_gba for p in entries if not is_rpg(p) and not p.startswith('roms/PSX/'))>1:
            raise ValueError('Duplicate ROM name: rename one first')
        emulator='ReGBA' if is_gba else 'Gambatte-DMS'
        opk=opk if is_gba else gambatte
        adapter=qr.adapter_for(root,rel,adapter_directory)
        if adapter is not None:
            if not is_gba: seed_lcd(root)
            atomic(root/'last-game.txt',rel+'\n')
            controller=qr.Controller(root,rel,adapter)
            restore=controller.store.current_record()
            # Last Played can load a matching checkpoint from the pilot.
            if restore and restore.get('rom')==rel:
                try: controller.store.validate(restore,controller.ident)
                except (OSError,qr.ResumeError): restore=None
            else: restore=None
            # Native fresh launch must not silently load an older automatic checkpoint.
            result(controller.run(None if controller.native else restore)); return 0
        if (root/'ENABLE-RESUME-PILOT.txt').is_file():
            raise ValueError('Resume pilot not built; remove ENABLE-RESUME-PILOT.txt to use stock emulators')
        # Selecting a stock game invalidates any pending pilot boot intent.
        if (root/'QuickResume').is_dir() and not (root/'QuickResume').is_symlink():
            qr.Store(root).disarm()
        pilot = (pilot_directory/'native-default').is_file() or (root/'ENABLE-EMULATOR-PILOT.txt').is_file()
        if os.environ.get('Y2SLAY_MEDIA_COMMANDS') and not pilot:
            raise ValueError('Background audio requires the native emulator pilot')
        binary = pilot_directory / ('regba/regba.elf' if is_gba else 'gambatte/gambatte-dms')
        if pilot:
            if not binary.is_file() or not os.access(binary,os.X_OK): raise ValueError('Pilot not built; remove ENABLE-EMULATOR-PILOT.txt')
        else:
            if not opk.is_file(): raise ValueError(emulator+' not installed')
            if not os.access(runner,os.X_OK): raise ValueError('OPK runner unavailable')
        seeded = None if is_gba else seed_lcd(root)
        # Record selected game, not a claim that an emulator save succeeded.
        atomic(root/'last-game.txt',rel+'\n')
        result('Last game selected; manual save required')
        env=os.environ.copy()
        for k in ('Y2SLAY_AUDIO_WORKER','Y2SLAY_IPC','SDL_VIDEODRIVER'): env.pop(k,None)
        env['HOME']=str(root.parent)
        # ReGBA OPK contains GCW0 and RS90 metadata; select the correct one explicitly.
        cmd=[runner,'-m','default.gcw0.desktop',str(opk),str(root/rel)]
        cwd = str(root.parent)
        if pilot:
            directory = root/'QuickStates'
            if directory.is_symlink(): raise ValueError('Unsafe quick-state directory')
            directory.mkdir(mode=0o700,exist_ok=True)
            def digest(p):
                h=hashlib.sha256()
                with p.open('rb') as f:
                    for chunk in iter(lambda:f.read(65536),b''): h.update(chunk)
                return h.hexdigest()
            # Bind states to the exact ROM bytes and emulator executable.
            name = digest(root/rel)+'-'+digest(binary)+'.y2state'
            env['Y2SLAY_MANUAL_STATE']=str(directory/name)
            env['Y2SLAY_ART']=str(pilot_directory/'art')
            env['Y2SLAY_CONSOLE']=Path(rel).suffix[1:].upper()
            env['Y2SLAY_SKIP_ANIMATION']='1'
            if (root/'MUTE-CARTRIDGE-ANIMATION.txt').exists() or env.get('Y2SLAY_MEDIA_COMMANDS'): env['Y2SLAY_MUTE_ANIMATION']='1'
            else: env.pop('Y2SLAY_MUTE_ANIMATION',None)
            cmd=[str(binary),str(root/rel)]; cwd=str(binary.parent)
            result('Y2slay emulator pilot; manual quick state available')
        print('GAME_LAUNCH '+repr(cmd),flush=True)
        cp=invoke(cmd,cwd=cwd,env=env,check=False)
        os.sync()
        if cp.returncode==0: result(emulator+' returned; save status unknown')
        else:
            if seeded is not None and seeded.read_bytes()==lcd_config(True).encode():
                atomic(seeded,lcd_config(False))
                result(emulator+' exit '+str(cp.returncode)+'; safe LCD set, retry manually')
            else: result(emulator+' exit '+str(cp.returncode)+'; check log')
        return 0 if cp.returncode==0 else 1
    except (OSError, ValueError, UnicodeError, qr.ResumeError) as e:
        result(str(e)); return 1

def boot_resume(root, adapter_directory=qr.ADAPTER_DIR):
    root=root.resolve()
    if not (root/'QuickResume').is_dir(): return 0
    try:
        store=qr.Store(root)
        record=store.consume()
        if record is None: return 0
        if (root/'SKIP-RESUME.txt').exists(): return 0
        rel=record.get('rom')
        entries=catalog(root)
        if rel not in entries or is_rpg(rel): raise qr.ResumeError('Resume ROM missing or not a Game Boy ROM')
        stem=Path(rel).stem.casefold(); gba=Path(rel).suffix.lower()=='.gba'
        if sum(Path(p).stem.casefold()==stem and (Path(p).suffix.lower()=='.gba')==gba for p in entries if not is_rpg(p) and not p.startswith('roms/PSX/'))>1:
            raise qr.ResumeError('Duplicate ROM name: rename one first')
        adapter=qr.adapter_for(root,rel,adapter_directory)
        if not adapter: raise qr.ResumeError('Compatible pilot adapter unavailable')
        controller=qr.Controller(root,rel,adapter)
        store.validate(record,controller.ident)
        print('BOOT_RESUME '+rel,flush=True)
        atomic(root/'game-result.txt',controller.run(record)+'\n')
        return 0
    except (OSError,ValueError,qr.ResumeError) as e:
        print('BOOT_RESUME_SKIPPED '+str(e),flush=True)
        atomic(root/'game-result.txt','Resume skipped: '+str(e)+'\n')
        return 1

def main():
    if len(sys.argv)==3 and sys.argv[1]=='boot': return boot_resume(Path(sys.argv[2]))
    if len(sys.argv)!=4: return 2
    action,root,output=sys.argv[1:];root=Path(root); output=Path(output)
    if action=='index':
        atomic(output,''.join(p+'\n' for p in catalog(root)));return 0
    if action=='session-index':
        session_catalog(root,output);return 0
    if action=='run': return run_game(root,output)
    return 2
if __name__=='__main__': sys.exit(main())
