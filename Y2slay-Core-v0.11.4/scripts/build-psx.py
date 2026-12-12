#!/usr/bin/env python3
"""Build the tracked PCSX4All source, never a prebuilt OPK."""
import argparse,shutil,subprocess,tempfile,hashlib
from pathlib import Path
B=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('sdk',type=Path);p.add_argument('out',type=Path);a=p.parse_args();sdk=a.sdk.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
cc=next((sdk/'bin').glob('mipsel*gcc'));cxx=cc.with_name(cc.name[:-3]+'g++');sysroot=Path(subprocess.check_output([str(cc),'-print-sysroot'],text=True).strip())
with tempfile.TemporaryDirectory(prefix='y2-psx-') as td:
 work=Path(td)/'emulators';work.mkdir();shutil.copytree(B/'emulators/pcsx4all',work/'pcsx4all',ignore=shutil.ignore_patterns('obj','pcsx4all','core','core.[0-9]*','__pycache__'));shutil.copytree(B/'emulators/shared',work/'shared')
 subprocess.run(['make','-C',str(work/'pcsx4all'),'-f','Makefile.y2slay','-j2','CC='+str(cc),'CXX='+str(cxx),'LD='+str(cxx),'HAVE_RUMBLE=0','PROFILE=NO','SDL_CFLAGS=-I'+str(sysroot/'usr/include/SDL'),'SDL_LIBS=-lSDL','LDFLAGS=-lSDL -lz -lm -lpthread -lrt'],check=True)
 binary=work/'pcsx4all/pcsx4all';header=binary.read_bytes()[:20]
 if header[:6]!=b'\x7fELF\x01\x01' or header[18:20]!=b'\x08\0':raise SystemExit('Not MIPS32 LE')
 shutil.copy2(binary,out/'pcsx4all');shutil.copy2(B/'emulators/pcsx4all/gpl.txt',out/'COPYING');licenses=out/'licenses';licenses.mkdir(exist_ok=True)
 for source,name in [('src/libchdr/LICENSE.txt','libchdr.txt'),('src/libchdr/deps/lzma-19.00/LICENSE','lzma.txt'),('src/external_lib/LICENSE.minizip','minizip.txt')]:shutil.copy2(B/'emulators/pcsx4all'/source,licenses/name)
 print('PSX SHA256',hashlib.sha256(binary.read_bytes()).hexdigest())
