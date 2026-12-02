"""Run the actual embedded Lua interface with mocked SDL and a simulated Core service."""
import ctypes as C, os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
HARNESS=r'''
local ticks=0; local nextEvent=1; local evtkey; local sd={}; local flips=0
local pd=os.getenv('Y2SLAY_POWER_DIR'); local lockedFlips=nil; local sawLock=false; local sawWake=false
function sd.SDL_Init() return 0 end
function sd.SDL_SetVideoMode() return {w=320,h=240,pitch=640,format={}} end
function sd.SDL_ShowCursor() end
function sd.SDL_MapRGB(_,r,g,b) return r*65536+g*256+b end
function sd.SDL_FillRect(_,r,c) local v=r[0]; assert(v.w>0 and v.h>0 and v.x>=0 and v.y>=0 and v.x+v.w<=320 and v.y+v.h<=240); return 0 end
function sd.SDL_CreateRGBSurfaceFrom(b,w,h,depth) return {w=w,h=h,depth=depth} end
function sd.SDL_SetAlpha() return 0 end
function sd.SDL_UpperBlit() return 0 end
function sd.SDL_FreeSurface() end
function sd.SDL_Flip() flips=flips+1; return 0 end
function sd.SDL_PollEvent(e) if nextEvent<=#events and ticks>=events[nextEvent][1] then e[0]=events[nextEvent][3] or 2; evtkey=events[nextEvent][2]; nextEvent=nextEvent+1; return 1 end; assert(ticks<18000,'test timed out'); return 0 end
function sd.SDL_GetTicks() return ticks end
function sd.SDL_Delay(n)
 if scenario~='unavailable' then
  local u=assert(io.open('/proc/uptime')); local now=math.floor(tonumber(u:read('*l'):match('^([%d%.]+)')));u:close()
  local h=assert(io.open(pd..'/heartbeat','w')); h:write(now,'\n');h:close()
  local r=io.open(pd..'/request'); if r then local _,token=r:read('*l'):match('^(%S+) (%S+)');r:close(); local a=assert(io.open(pd..'/state','w')); a:write('locked ',token,' ok\n');a:close(); if not lockedFlips then lockedFlips=flips; sawLock=true else assert(flips==lockedFlips,'redraw while pocket locked') end
  elseif lockedFlips then lockedFlips=nil; sawWake=true end
 end
 ticks=ticks+n
end
function sd.SDL_Quit() end
package.preload.ffi=function() return {cdef=function()end,load=function()return sd end,new=function(t)return {[0]={}} end,copy=function(b,raw)b.raw=raw end,cast=function() return {keysym={sym=evtkey}} end,string=tostring} end
package.preload.bit=function()return {}end
os.exit=function(code) assert(code==0 and flips>2); if scenario=='normal' then assert(sawLock and sawWake) elseif scenario=='emergency' then assert(sawLock) else assert(not sawLock) end end
dofile('software.lua')
'''
def run_lua(path):
    exe=shutil.which('lua5.4') or shutil.which('lua')
    if exe: subprocess.run([exe,str(path)],check=True); return
    l=C.CDLL('liblua5.4.so.0');l.luaL_newstate.restype=C.c_void_p;l.luaL_openlibs.argtypes=[C.c_void_p];l.luaL_loadfilex.argtypes=[C.c_void_p,C.c_char_p,C.c_char_p];l.lua_pcallk.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_int,C.c_longlong,C.c_void_p];l.lua_tolstring.argtypes=[C.c_void_p,C.c_int,C.c_void_p];l.lua_tolstring.restype=C.c_char_p;l.lua_close.argtypes=[C.c_void_p]
    state=l.luaL_newstate();l.luaL_openlibs(state)
    try:
        result=l.luaL_loadfilex(state,os.fsencode(path),None)
        if result==0: result=l.lua_pcallk(state,0,0,0,0,None)
        if result: raise AssertionError(l.lua_tolstring(state,-1,None))
    finally: l.lua_close(state)
class ShellTests(unittest.TestCase):
    def test_pocket_cases(self):
        cases={'normal':('{{800,32},{1400,306},{2400,275},{2600,13},{2700,13,3},{3000,8},{3400,13},{4800,13,3},{5200,13},{5300,13,3},{5800,27,12}}',1), 'emergency':('{{800,32},{1400,306},{2400,13},{2500,13,3},{2700,27},{2800,278},{3000,27,12}}',0),'unavailable':('{{800,32},{1400,306},{2400,27,12}}',0)}
        source=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
        for name,(events,toggles) in cases.items():
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp); previous=Path.cwd(); old={k:os.environ.get(k) for k in ('Y2SLAY_IPC','Y2SLAY_POWER_DIR')}
                try:
                    os.chdir(d);(d/'power').mkdir();os.environ['Y2SLAY_IPC']=tmp;os.environ['Y2SLAY_POWER_DIR']=str(d/'power')
                    for filename,body in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',source,re.S): (d/filename).write_text(body+'\n')
                    (d/'tracks').write_text('Music/demo.mp3\n');(d/'games').write_text('');(d/'status').write_text('true\n84\n218\n0.65\nMusic/demo.mp3\n');(d/'commands').touch()
                    harness=HARNESS if name!='emergency' else HARNESS.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=2 and ticks>=3000)')
                    (d/'test.lua').write_text(f'local scenario="{name}"; local events={events}\n'+harness)
                    run_lua(d/'test.lua');commands=(d/'commands').read_text();self.assertEqual(commands.count('toggle\n'),toggles);self.assertIn('quit\n',commands);self.assertFalse((d/'power'/'request').exists())
                finally:
                    os.chdir(previous)
                    for k,v in old.items():
                        if v is None: os.environ.pop(k,None)
                        else: os.environ[k]=v
