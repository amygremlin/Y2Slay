#!/usr/bin/env python3
"""SDL 1.2 software client. Never opens or writes a pet save."""
import hashlib
import ctypes as C, json, os, secrets, socket, sys, time
from pathlib import Path
from collections import OrderedDict
MAX=65536
class Client:
    def __init__(self,run=None):self.path=str((run or Path('/tmp/y2slay-pet-'+str(os.getuid())))/'service.sock')
    def request(self,method,**params):
        ident=secrets.token_hex(8);b=json.dumps({'version':1,'id':ident,'method':method,'params':params}).encode()+b'\n'
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(3);s.connect(self.path);s.sendall(b)
            with s.makefile('rb') as f:raw=f.readline(MAX+1)
        if len(raw)>MAX:raise RuntimeError('oversized reply')
        q=json.loads(raw)
        if not q.get('ok') or q.get('id')!=ident:raise RuntimeError(q.get('error','invalid reply'))
        return q['result']
class Rect(C.Structure):_fields_=[('x',C.c_int16),('y',C.c_int16),('w',C.c_uint16),('h',C.c_uint16)]
class Surface(C.Structure):_fields_=[('flags',C.c_uint32),('format',C.c_void_p),('w',C.c_int),('h',C.c_int),('pitch',C.c_uint16),('pixels',C.c_void_p)]
S=C.POINTER(Surface)
def bind(lib,name,args,result):
    f=getattr(lib,name);f.argtypes=args;f.restype=result;return f
def clip_image(x,y,w,h,cw=320,ch=240):
    """Intersection in signed coordinates, before conversion to SDL 1.2 Rect."""
    dx,dy=max(0,x),max(0,y);sx,sy=dx-x,dy-y
    w,h=min(w-sx,cw-dx),min(h-sy,ch-dy)
    return (sx,sy,w,h,dx,dy) if w>0 and h>0 else None

def frame_period(result,editor=False):
    # 20 fps ceiling on target, previous cadence elsewhere. Never a headless timer.
    return .05 if not editor and result and result.get('fast_redraw') is True else .075

class Renderer:
    def __init__(self,package):
        self.package=Path(package).resolve();self.glyphs=json.loads(Path(__file__).with_name('pet-glyphs.json').read_text());self.sdl=C.CDLL('libSDL-1.2.so.0');self.img=C.CDLL('libSDL_image-1.2.so.0');self.gfx=C.CDLL('libSDL_gfx.so.13');l=self.sdl
        for n,a,r in [('SDL_Init',[C.c_uint32],C.c_int),('SDL_SetVideoMode',[C.c_int,C.c_int,C.c_int,C.c_uint32],S),('SDL_Quit',[],None),('SDL_FreeSurface',[S],None),('SDL_ShowCursor',[C.c_int],C.c_int),('SDL_MapRGB',[C.c_void_p,C.c_uint8,C.c_uint8,C.c_uint8],C.c_uint32),('SDL_FillRect',[S,C.POINTER(Rect),C.c_uint32],C.c_int),('SDL_UpperBlit',[S,C.POINTER(Rect),S,C.POINTER(Rect)],C.c_int),('SDL_Flip',[S],C.c_int),('SDL_PollEvent',[C.c_void_p],C.c_int),('SDL_CreateRGBSurface',[C.c_uint32,C.c_int,C.c_int,C.c_int,C.c_uint32,C.c_uint32,C.c_uint32,C.c_uint32],S),('SDL_SetAlpha',[S,C.c_uint32,C.c_uint8],C.c_int),('SDL_LockSurface',[S],C.c_int),('SDL_UnlockSurface',[S],None)]:bind(l,n,a,r)
        self.load=bind(self.img,'IMG_Load',[C.c_char_p],S);self.zoom=bind(self.gfx,'zoomSurface',[S,C.c_double,C.c_double,C.c_int],S);self.string=bind(self.gfx,'stringColor',[S,C.c_int16,C.c_int16,C.c_char_p,C.c_uint32],C.c_int)
        if l.SDL_Init(0x21):raise RuntimeError('SDL init failed')
        self.screen=l.SDL_SetVideoMode(320,240,16,0)
        if not self.screen:self.screen=l.SDL_SetVideoMode(320,480,16,0)
        if not self.screen:l.SDL_Quit();raise RuntimeError('SDL display unavailable')
        self.canvas=l.SDL_CreateRGBSurface(0,320,240,32,0xff,0xff00,0xff0000,0xff000000)
        if not self.canvas:l.SDL_Quit();raise RuntimeError('SDL canvas unavailable')
        l.SDL_ShowCursor(0);self.cache=OrderedDict();self.strips=OrderedDict();self.sprites=OrderedDict();self.bounds={};self.verified_assets=set()
        try:self.precomputed=json.loads(Path(__file__).with_name('pet-sprite-bounds.json').read_text())
        except (OSError,ValueError):self.precomputed={}
    def _rgba(self,w,h):
        p=self.sdl.SDL_CreateRGBSurface(0,w,h,32,0xff,0xff00,0xff0000,0xff000000)
        if not p:raise RuntimeError('SDL surface allocation failed')
        return p
    def _cached(self,cache,key,f,limit):
        if key not in cache:
            cache[key]=f()
            while len(cache)>limit:self.sdl.SDL_FreeSurface(cache.popitem(last=False)[1])
        cache.move_to_end(key);return cache[key]
    def asset(self,path):
        def create():
            f=(self.package/path).resolve();f.relative_to(self.package)
            expected=self.precomputed.get('assets',{}).get(path)
            if expected and hashlib.sha256(f.read_bytes()).hexdigest()==expected:self.verified_assets.add(path)
            p=self.load(os.fsencode(str(f)))
            if not p:raise RuntimeError('Missing asset: '+path)
            q=self._rgba(p.contents.w,p.contents.h);self.sdl.SDL_SetAlpha(p,0,255)
            rc=self.sdl.SDL_UpperBlit(p,None,q,None);self.sdl.SDL_FreeSurface(p)
            if rc:self.sdl.SDL_FreeSurface(q);raise RuntimeError('asset conversion failed')
            self.sdl.SDL_SetAlpha(q,0x10000,255);return q
        # Large opaque expedition strips have a separate small LRU; no per-frame PNG decoding.
        if path.startswith('art/runtime/expedition_') and path.endswith('.png'):
            def opaque():
                q=create()
                if (q.contents.w,q.contents.h)==(1072,134):self.sdl.SDL_SetAlpha(q,0,255)
                return q
            return self._cached(self.strips,path,opaque,2)
        return self._cached(self.cache,path,create,24)
    def blit(self,p,x,y):
        area=clip_image(x,y,p.contents.w,p.contents.h,self.canvas.contents.w,self.canvas.contents.h)
        if area is None:return
        sx,sy,w,h,dx,dy=area
        if self.sdl.SDL_UpperBlit(p,C.byref(Rect(sx,sy,w,h)),self.canvas,C.byref(Rect(dx,dy,0,0))):raise RuntimeError('blit failed')
    def sprite(self,path,x,y,w,h,cx,ground,limit):
        key=(path,x,y,w,h,limit)
        def create():
            sheet=self.asset(path);s=sheet.contents;bk=(path,y,w,h)
            key=str(path)+'|'+str(y)+'|'+str(w)+'|'+str(h)
            pre=getattr(self,'precomputed',{}).get('bounds',{}).get(key)
            if bk not in self.bounds and path in getattr(self,'verified_assets',set()) and pre and len(pre)==4 and 0<=pre[0]<pre[2]<=w and 0<=pre[1]<pre[3]<=h:self.bounds[bk]=tuple(pre)
            if bk not in self.bounds:
                # Union bounds for all frames in this row: stable registration.
                left,top,right,bottom=w,h,0,0
                if self.sdl.SDL_LockSurface(sheet):raise RuntimeError('sprite lock failed')
                try:
                    data=C.string_at(s.pixels,s.pitch*s.h)
                    for yy in range(h):
                        for xx in range(s.w):
                            if y+yy<s.h and data[(y+yy)*s.pitch+xx*4+3]:
                                pos=xx%w;left=min(left,pos);right=max(right,pos+1);top=min(top,yy);bottom=max(bottom,yy+1)
                finally:self.sdl.SDL_UnlockSurface(sheet)
                if right<=left or bottom<=top:left,top,right,bottom=0,0,w,h
                if len(self.bounds)>=128:self.bounds.clear()
                self.bounds[bk]=(left,top,right,bottom)
            a,b,c,d=self.bounds[bk];ww,hh=c-a,d-b;q=self._rgba(ww,hh)
            self.sdl.SDL_SetAlpha(sheet,0,255)
            try:
                if self.sdl.SDL_UpperBlit(sheet,C.byref(Rect(x+a,y+b,ww,hh)),q,None):raise RuntimeError('sprite crop failed')
            finally:self.sdl.SDL_SetAlpha(sheet,0x10000,255)
            dim=max(ww,hh);k=min(2,max(1,limit//dim)) if dim<=limit else limit/dim
            z=self.zoom(q,k,k,0);self.sdl.SDL_FreeSurface(q)
            if not z:raise RuntimeError('sprite scale failed')
            self.sdl.SDL_SetAlpha(z,0x10000,255);return z
        p=self._cached(self.sprites,key,create,32);self.blit(p,cx-p.contents.w//2,ground-p.contents.h)
    def draw(self,commands):
        l=self.sdl
        for op,*a in commands:
            if op=='R':
                x,y,w,h=map(int,a[:4]);c=int(a[4],16);l.SDL_FillRect(self.canvas,C.byref(Rect(x,y,w,h)),l.SDL_MapRGB(self.canvas.contents.format,c>>16,(c>>8)&255,c&255))
            elif op=='I':self.blit(self.asset('art/runtime/'+a[0]+'.png'),int(a[1]),int(a[2]))
            elif op=='S':self.sprite(a[0],*map(int,a[1:]))
            elif op=='T':
                x,y=int(a[0]),int(a[1]);txt=str(a[4]).encode('ascii','replace');gs=[self.glyphs.get(str(v),self.glyphs['63']) for v in txt];width=sum(g[0] for g in gs);x=x-width//2 if a[3]=='c' else x-width if a[3]=='r' else x;c=int(a[2],16);color=l.SDL_MapRGB(self.canvas.contents.format,c>>16,(c>>8)&255,c&255)
                for g in gs:
                    for i in range(1,len(g),3):l.SDL_FillRect(self.canvas,C.byref(Rect(x+g[i],y+g[i+1]-2,g[i+2],1)),color)
                    x+=g[0]
        if self.screen.contents.h==240:l.SDL_UpperBlit(self.canvas,None,self.screen,None)
        else:
            p=self.zoom(self.canvas,1,2,0)
            if not p:raise RuntimeError('display scaling failed')
            l.SDL_SetAlpha(p,0,255);l.SDL_UpperBlit(p,None,self.screen,None);l.SDL_FreeSurface(p)
        if l.SDL_Flip(self.screen):raise RuntimeError('SDL flip failed')
    def close(self):
        for c in (self.cache,self.strips,self.sprites):
            for p in c.values():self.sdl.SDL_FreeSurface(p)
        self.sdl.SDL_FreeSurface(self.canvas);self.sdl.SDL_Quit()
    def keys(self):
        b=C.create_string_buffer(64);out=[];mapping={273:'up',274:'down',275:'right',276:'left',306:'a',308:'b',304:'y',32:'x',9:'l',8:'r',13:'a',27:'select',281:'exit',278:'exit'}
        while self.sdl.SDL_PollEvent(b):
            if b.raw[0]==12:out.append('exit')
            elif b.raw[0]==2:
                sym=C.c_int.from_buffer(b,8).value
                if sym in mapping:out.append(mapping[sym])
        return out

# Core-only clock editor, not part of the gameplay module. All fields are UTC.
class ClockEditor:
    def __init__(self,utc):
        import datetime
        # The seed is only a suggestion; never applied without explicit confirmation.
        if not 1577836800<=utc<=2145916800:utc=1767225600
        d=datetime.datetime.fromtimestamp(utc,datetime.timezone.utc)
        self.values=[d.year,d.month,d.day,d.hour,d.minute];self.index=0;self.confirm=False;self.error=''
    def key(self,k):
        import calendar,datetime
        if k=='b':return 'cancel'
        if k in ('left','right'):
            self.index=(self.index+(-1 if k=='left' else 1))%5;self.confirm=False
        if k in ('up','down'):
            low=[2020,1,1,0,0][self.index];high=[2037,12,calendar.monthrange(self.values[0],self.values[1])[1],23,59][self.index]
            self.values[self.index]=low+(self.values[self.index]-low+(1 if k=='up' else -1))%(high-low+1)
            self.values[2]=min(self.values[2],calendar.monthrange(self.values[0],self.values[1])[1]);self.confirm=False
        if k=='a':
            if self.confirm:return int(datetime.datetime(*self.values,tzinfo=datetime.timezone.utc).timestamp())
            self.confirm=True
    def draw(self):
        c=[['R',0,0,320,240,'E5E9F2'],['R',10,15,300,210,'FFFFFF'],['T',160,30,'344563','c','Set companion clock (UTC)'],['T',160,52,'526580','c','No hardware clock required.'],['T',160,65,'526580','c','Unknown offline time is discarded.']]
        for i,(name,x,w) in enumerate(zip(('Year','Month','Day','Hour','Min'),(22,85,140,195,250),(58,50,50,50,48))):
            c.extend([['R',x,96,w,40,'C2E8DC' if i==self.index else 'E5E9F2'],['T',x+w//2,100,'344563','c',name],['T',x+w//2,117,'344563','c',str(self.values[i]).zfill(2)]])
        c.extend([['T',160,155,'526580','c','Left/right field, up/down value'],['T',160,172,'344563','c','A again to confirm' if self.confirm else 'A: review / B: cancel'],['T',160,190,'A03570','c',self.error[:35] or 'Set again after a full restart.']]);return c

def main():
    launch_start=time.monotonic();first_frame=True
    client=Client();token=client.request('ui_open')['token'];renderer=None
    try:
        renderer=Renderer(Path(os.environ['Y2SLAY_PET_ROOT']));start=time.monotonic();ignore_until=start+.35;editor=None;last=None
        while True:
            frame_start=time.monotonic()
            keys=renderer.keys() or ['']
            for key in keys:
                if key=='exit':
                    if time.monotonic()>=ignore_until:return 0
                    continue
                if editor is None and last and last.get('clock_valid') is False and key==('x' if last.get('modern_clock') else 'y'):
                    editor=ClockEditor(last.get('saved_utc',0))
                    key=''
                if editor is not None:
                    # Keep the owner UI session alive, but never send editor keys to gameplay.
                    last=client.request('ui_frame',token=token,key='',operation_id=secrets.token_hex(12))
                    answer=editor.key(key)
                    if answer=='cancel':editor=None
                    elif type(answer) is int:
                        try:client.request('clock_set',token=token,confirm=True,utc=answer);editor=None
                        except RuntimeError as ex:editor.error=str(ex);editor.confirm=False
                    if editor is not None:renderer.draw(editor.draw());continue
                    key=''
                result=client.request('ui_frame',token=token,key=key,operation_id=secrets.token_hex(12));last=result
                if result.get('clock_valid') is False:
                    shortcut='X' if result.get('modern_clock') else 'Y'
                    result['commands'].extend([['R',8,195,304,16,'E7EFF9'],['T',160,198,'344563','c',shortcut+': set UTC clock manually']])
                renderer.draw(result['commands'])
                if first_frame:print('PET_FIRST_FRAME seconds=%.3f'%(time.monotonic()-launch_start),flush=True);first_frame=False
            period=frame_period(last,editor is not None)
            time.sleep(max(0,period-(time.monotonic()-frame_start)) if period==.05 else period)
    finally:
        if renderer:renderer.close()
        try:client.request('ui_close',token=token)
        except Exception:pass
if __name__=='__main__':sys.exit(main())
