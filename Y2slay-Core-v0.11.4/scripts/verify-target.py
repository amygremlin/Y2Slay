#!/usr/bin/env python3
"""Offline ABI/dependency audit against the *actual* target rootfs, never host ldd."""
import argparse, re, subprocess
from pathlib import Path

def readelf(path, *opts):
    return subprocess.check_output(['readelf','-W',*opts,str(path)],text=True,stderr=subprocess.STDOUT)

def resolve(root, path):
    # Absolute symlinks in a target filesystem are relative to its own root.
    todo=list(Path(path).parts[1:]); done=[]; hops=0
    while todo:
        part=todo.pop(0)
        if part in ('','.'): continue
        if part=='..':
            if not done: raise ValueError('path escapes root')
            done.pop(); continue
        p=root.joinpath(*done,part)
        if p.is_symlink():
            import os
            target=Path(os.readlink(p)); hops+=1
            if hops>40: raise ValueError('symlink loop')
            if target.is_absolute(): done=[]; todo=list(target.parts[1:])+todo
            else: todo=list(target.parts)+todo
        else: done.append(part)
    return root.joinpath(*done)

def audit(root, executable):
    root=root.resolve(); seen=set(); deps=[]
    def visit(p, main=False):
        if p in seen: return
        seen.add(p)
        h=readelf(p,'-h'); a=readelf(p,'-A'); d=readelf(p,'-d'); l=readelf(p,'-l')
        if not all(v in h for v in ('ELF32','little endian','MIPS R3000','o32')):
            raise ValueError(f'{p}: not MIPS little-endian o32')
        if 'mips32r2' not in h and 'mips32,' not in h and not re.search(r'\bmips32\s*$',h,re.M):
            raise ValueError(f'{p}: unexpected ISA')
        if main and 'Hard float' not in a: raise ValueError(f'{p}: unexpected floating-point ABI')
        if main:
            interp=re.search(r'Requesting program interpreter: ([^\]]+)\]',l)
            if not interp or interp[1] not in ('/lib/ld-uClibc.so.0','/lib/ld-uClibc.so.1','/usr/lib/ld-uClibc.so.1'):
                raise ValueError(f'{p}: not the expected uClibc interpreter')
            loader=resolve(root,interp[1]);
            if not loader.is_file(): raise ValueError('Missing target interpreter')
            visit(loader)
        if main and re.search(r'\((RPATH|RUNPATH)\)',d): raise ValueError(f'{p}: unexpected runtime search path')
        for name in re.findall(r'\(NEEDED\).*?\[([^\]]+)\]',d):
            if '/' in name: raise ValueError('Absolute or relative dependency path')
            lib=next((v for v in (resolve(root,'/usr/lib/'+name),resolve(root,'/lib/'+name)) if v.is_file()),None)
            if lib is None: raise ValueError(f'{p.name}: missing target library {name}')
            deps.append((p.name,name)); visit(lib)
    visit(executable,True)
    print(f'ABI PASS {executable.name}: {len(seen)-1} target libraries/loader',flush=True)
    for parent,lib in sorted(set(deps)): print(f'  {parent} -> {lib}')
    return deps

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('binaries',type=Path,nargs='+');args=p.parse_args()
    for exe in args.binaries: audit(args.root,exe)
