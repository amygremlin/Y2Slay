#!/usr/bin/env python3
"""Bake exactly the existing 4x4 supersampled launcher shapes, using host Lua.

No target graphics libraries needed. Original runtime geometry is retained as
fallback and as the source of truth; --check detects stale baked assets.
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'tests'))
from test_shell import run_lua
SHELL=BASE/'overlay/usr/share/y2slay/shell.sh'
PATTERN=r'(?m)^return \{(?:atlas=\{[^\n]*\},)?icons='

def generate(source):
    tile=source[source.index('local function sharedTile(size)'):source.index('local function artIcon(i)')]
    bracket=source[source.index('local function brackets(x,y,w,h)'):source.index('local function tile(i,x,y)')]
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); out=root/'atlas.txt'; lua=root/'atlas.lua'
        experience=root/'experience.lua';experience.write_text(re.search(r'cat > \"\$ROOT/experience.lua.tmp\" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',source,re.S).group(1))
        lua.write_text('local Experience=dofile('+repr(str(experience))+');local darkMode=false;local sprites={};local polish={atlas={}}\n'
            'local out=assert(io.open('+repr(str(out))+',"w"))\n'
            'local function sprite(raw,w,h) out:write(w," ",h," ",(raw:gsub(".",function(c)return string.format("%02x",c:byte())end)),"\\n");return {} end\n'
            'local function blit()end\n'+tile+bracket+
            '\nsharedTile(48);sharedTile(62);brackets(0,0,54,54);brackets(0,0,68,68);brackets(0,0,70,70);out:close()\n')
        run_lua(lua)
        data={}
        for name,line in zip(('frame48','frame62','bracket54:54','bracket68:68','bracket70:70'),out.read_text().splitlines(),strict=True):
            w,h,raw=line.split(); assert len(raw)==int(w)*int(h)*8
            data[name]=raw
    return 'return {atlas={'+','.join('["'+k+'"]="'+v+'"' for k,v in data.items())+'},icons='

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');a=ap.parse_args()
    s=SHELL.read_text(); replacement=generate(s); updated,n=re.subn(PATTERN,lambda _:replacement,s);assert n==1
    if a.check:
        if updated!=s:raise SystemExit('Launcher atlas differs from source geometry')
        print('Atlas verified byte-for-byte: 5 shapes')
    else:SHELL.write_text(updated)
if __name__=='__main__':main()
