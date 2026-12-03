#!/usr/bin/env python3
"""Independent SDL recovery. No launcher, audio worker, pet, or network imports."""
import ctypes as C
import os
from pathlib import Path
import stat
import sys
import tempfile

SHARE = Path(__file__).resolve().parent
ART = SHARE / 'recovery-art'
HOME = Path('/media/data/local/home')
MODULES = ('experience.lua','audiobooks.lua','conf.lua','m4b.lua','m4bstream.lua','main.lua','glyphs.lua','tama.lua','cover.lua','polish.lua','wallpaper.lua','library.lua','software.lua')
LIMIT = 8 * 1024 * 1024
LOGS = ('Y2slay-boot-report.txt','Y2slay-diagnostic.txt','y2slay-session.log','y2slay-pet.log','Y2slay/Power-clock-report.txt','Y2slay/game-result.txt','Y2slay/Last-session-report.txt')


def regular_bytes(path, limit, tail=False):
    """Never follow symlinks or read pipes/devices; bounded memory."""
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('not a regular file')
        if tail:
            f.seek(max(0, info.st_size - limit))
        elif info.st_size > limit:
            raise ValueError('file too large')
        b = f.read(limit + 1)
        if len(b) > limit and not tail:
            raise ValueError('file grew')
        return b[:limit]


def check_root(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('writable Y2slay folder unavailable')


def check_regular_or_missing(p):
    try:
        info = p.lstat();m=info.st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISREG(m) or info.st_nlink != 1:
        raise ValueError('unsafe launcher file: ' + p.name)


def atomic_write(p, b):
    fd, name = tempfile.mkstemp(prefix='.recovery-', dir=str(p.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(b); f.flush(); os.fsync(f.fileno())
        os.replace(name, str(p))
        d = os.open(str(p.parent), os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(name): os.unlink(name)


def repair(root, stock=SHARE/'shell.sh'):
    """Backup only generated launcher code, then request the existing reseed path."""
    check_root(root)
    names = ('launch.sh', '.launcher-code-version') + MODULES
    for n in names + ('RESEED-LAUNCHER.txt','DISABLE-FIRMWARE-UPDATES.txt'):
        check_regular_or_missing(root/n)
        check_regular_or_missing(root/(n+'.tmp'))
    code = regular_bytes(stock, LIMIT)
    if not code.startswith(b'#!/bin/sh\n'):
        raise ValueError('invalid immutable launcher')
    old = {}
    for n in names:
        try: old[n] = regular_bytes(root/n, LIMIT)
        except FileNotFoundError: pass
    backup = Path(tempfile.mkdtemp(prefix='Launcher-backup-', dir=str(root)))
    for n,b in old.items(): atomic_write(backup/n,b)
    atomic_write(backup/'README.txt', b'Launcher files before recovery repair. No saves or media were changed by the repair.\n')
    atomic_write(root/'RESEED-LAUNCHER.txt', b'Explicit recovery repair\n')
    atomic_write(root/'DISABLE-FIRMWARE-UPDATES.txt', b'Explicit recovery repair; built-in Core selected on next boot\n')
    atomic_write(root/'launch.sh', code)
    return backup


def export_logs(home):
    root=home/'Y2slay';check_root(root)
    out=Path(tempfile.mkdtemp(prefix='Recovery-report-',dir=str(root)))
    count=0
    for n in LOGS:
        try: data=regular_bytes(home/n, 256*1024, tail=True)
        except (OSError,ValueError): continue
        atomic_write(out/Path(n).name,data);count+=1
    atomic_write(out/'README.txt',('Local diagnostic export. May contain media names. No saves copied.\nLogs copied: %d\n'%count).encode())
    return out,count


class Menu:
    def __init__(self, home=HOME):
        self.home=home;self.index=0;self.page='menu'
    @property
    def frame(self):
        return 'menu-%d'%self.index if self.page=='menu' else self.page
    def key(self,k):
        if self.page=='menu':
            if k=='up':self.index=(self.index-1)%5
            elif k=='down':self.index=(self.index+1)%5
            elif k=='a':
                if self.index==0:return 10
                if self.index==1:self.page='usb'
                if self.index==2:
                    try:
                        _,count=export_logs(self.home);self.page='export-ok' if count else 'export-empty'
                    except (OSError,ValueError):self.page='error'
                if self.index==3:self.page='repair-confirm'
                if self.index==4:self.page='fallback-confirm'
        elif k=='b':self.page='menu'
        elif k=='a' and self.page=='repair-confirm':
            try:repair(self.home/'Y2slay');self.page='repair-ok'
            except (OSError,ValueError):self.page='error'
        elif k=='a' and self.page=='repair-ok':return 10
        elif k=='a' and self.page=='fallback-confirm':return 12
        return None


class Surface(C.Structure):
    _fields_=[('flags',C.c_uint32),('format',C.c_void_p),('w',C.c_int),('h',C.c_int)]
S=C.POINTER(Surface)


def bind(lib,name,args,result):
    f=getattr(lib,name);f.argtypes=args;f.restype=result;return f


class Display:
    def __init__(self):
        self.sdl=C.CDLL('libSDL-1.2.so.0');self.img=C.CDLL('libSDL_image-1.2.so.0');l=self.sdl
        for n,a,r in [('SDL_Init',[C.c_uint32],C.c_int),('SDL_SetVideoMode',[C.c_int,C.c_int,C.c_int,C.c_uint32],S),('SDL_Quit',[],None),('SDL_ShowCursor',[C.c_int],C.c_int),('SDL_EnableKeyRepeat',[C.c_int,C.c_int],C.c_int),('SDL_FreeSurface',[S],None),('SDL_UpperBlit',[S,C.c_void_p,S,C.c_void_p],C.c_int),('SDL_Flip',[S],C.c_int),('SDL_WaitEvent',[C.c_void_p],C.c_int)]:bind(l,n,a,r)
        self.load=bind(self.img,'IMG_Load',[C.c_char_p],S)
        if l.SDL_Init(0x20):raise RuntimeError('SDL recovery init failed')
        try:
            self.screen=l.SDL_SetVideoMode(320,240,16,0)
            if not self.screen:self.screen=l.SDL_SetVideoMode(320,480,16,0)
            if not self.screen or self.screen.contents.w!=320 or self.screen.contents.h not in (240,480):raise RuntimeError('unsupported recovery display')
            self.height=self.screen.contents.h;l.SDL_ShowCursor(0);l.SDL_EnableKeyRepeat(0,0)
        except BaseException:l.SDL_Quit();raise
        self.down=set()
    def draw(self,frame):
        p=self.load(os.fsencode(str(ART/('%s-%d.png'%(frame,self.height)))))
        if not p:raise RuntimeError('recovery art missing')
        try:
            if (p.contents.w,p.contents.h)!=(320,self.height):raise RuntimeError('invalid recovery art')
            if self.sdl.SDL_UpperBlit(p,None,self.screen,None) or self.sdl.SDL_Flip(self.screen):raise RuntimeError('recovery draw failed')
        finally:self.sdl.SDL_FreeSurface(p)
    def key(self):
        event=C.create_string_buffer(64)
        while self.sdl.SDL_WaitEvent(event):
            kind=event.raw[0]
            if kind==12:raise RuntimeError('recovery display closed')
            if kind not in (2,3):continue
            sym=C.c_int.from_buffer(event,8).value
            if kind==3:self.down.discard(sym);continue
            if sym in self.down:continue
            self.down.add(sym)
            k={273:'up',274:'down',306:'a',308:'b'}.get(sym)
            if k:return k
        raise RuntimeError('recovery input failed')
    def close(self):self.sdl.SDL_Quit()


def run():
    display=Display()
    try:
        menu=Menu();display.draw(menu.frame)
        while True:
            before=menu.frame;result=menu.key(display.key())
            if result is not None:return result
            if menu.frame!=before:display.draw(menu.frame)
    finally:display.close()


if __name__=='__main__':
    try:sys.exit(run())
    except Exception as e:
        print('Y2SLAY_RECOVERY_FAILED',str(e),file=sys.stderr);sys.exit(1)
