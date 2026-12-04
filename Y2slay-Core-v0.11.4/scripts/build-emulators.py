#!/usr/bin/env python3
from pathlib import Path
import subprocess,sys,os,re,shutil,argparse,hashlib
B=Path(__file__).resolve().parents[1]; E=B/'emulators'
p=argparse.ArgumentParser();p.add_argument('sdk',type=Path);p.add_argument('out',type=Path);p.add_argument('--only',choices=['gambatte','regba','both'],default='both');args=p.parse_args();sdk=args.sdk.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
def run(*args,cwd=None):
    print('+',' '.join(map(str,args)),flush=True); subprocess.run(list(map(str,args)),cwd=cwd,check=True)
ccs=sorted((sdk/'bin').glob('mipsel*gcc'))+sorted((sdk/'usr/bin').glob('mipsel*gcc'))
if not ccs: raise SystemExit('MIPS cross compiler missing in SDK')
cc=ccs[0]; cxx=cc.with_name(cc.name[:-3]+'g++'); sysroot=Path(subprocess.check_output([str(cc),'-print-sysroot'],text=True).strip()); assert cxx.exists() and sysroot.is_dir()
print('Compiler:',cc,'Sysroot:',sysroot,flush=True);run(cc,'--version');run(cc,'-dumpmachine')
assert (sysroot/'usr/include/SDL/SDL.h').is_file(), 'Target SDL 1.2 development headers missing'
assert 'mipsel' in subprocess.check_output([str(cc),'-dumpmachine'],text=True), 'Wrong compiler target'
run(cc,'-Os',B/'tools/power-input.c','-o',out/'y2slay-power-input')
sdl=['-I'+str(sysroot/'usr/include/SDL')]; flags=['-O2','-fomit-frame-pointer','-ffunction-sections','-fdata-sections','-DHAVE_STDINT_H','-DVERSION_GCW0']+sdl
# Compile Gambatte using the exact upstream file lists; no legacy Python 2 SCons dependency.
if args.only in ('gambatte','both'):
    g=E/'gambatte-dms-master'; build=out/'obj';shutil.rmtree(build,ignore_errors=True);build.mkdir(parents=True,exist_ok=True); objects=[]
    for sub in ('libgambatte','gambatte_sdl'):
        d=g/sub; txt=(d/'SConstruct').read_text(); files=re.search(r"sourceFiles = Split\('''(.*?)'''\)",txt,re.S).group(1).split()
        if sub=='libgambatte':files+=['src/file/unzip/unzip.c','src/file/unzip/ioapi.c','src/file/file_zip.cpp']
        else:files=[f for f in files if not f.endswith('.a')]+['src/gambatte_sdl.cpp']
        includes=['-I'+str(d/'src'),'-I'+str(sysroot/'usr/include'),'-I'+str(g/'libgambatte/include'),'-I'+str(g/'common')]
        for f in files:
            p=(d/f).resolve(); obj=build/(str(len(objects))+'.o'); objects.append(obj)
            opts=['-std=gnu++11','-fno-exceptions','-fno-rtti'] if p.suffix=='.cpp' else ['-std=gnu99']
            if p.name=='gambatte_sdl.cpp':opts+=['-DGAMBATTE_SDL_VERSION_STR="Y2slay-pilot"']
            run(cxx if p.suffix=='.cpp' else cc,*flags,*includes,*opts,'-c',p,'-o',obj)
    (out/'gambatte').mkdir(exist_ok=True); run(cxx,*objects,'-Wl,--gc-sections','-lSDL_image','-lSDL_mixer','-lSDL','-lz','-lpthread','-lm','-o',out/'gambatte/gambatte-dms')
    shutil.rmtree(build)
if args.only in ('regba','both'):
    r=E/'regba-master'; run('make','-f','Makefile.gcw0','-B','-j2','V=1','all','CC='+str(cc),'STRIP='+str(cc.with_name(cc.name[:-3]+'strip')),'SDL_CFLAGS='+' '.join(sdl),'SDL_LIBS=-lSDL','DEFS=-DGCW_ZERO -DMIPS_XBURST -DLOAD_ALL_ROM -DMIPS_32R2 -DGIT_VERSION=y2slay_pilot',cwd=r)
    (out/'regba').mkdir(exist_ok=True)
    for f in ('regba.elf','game_config.txt','regba-sp-border-silver.png'): shutil.copy2(r/'regba'/f,out/'regba'/f)
    # Uploaded upstream documents this as Normmatt's open BIOS replacement; refuse actual retail BIOS.
    bios=r/'bios/gba_bios.bin'; assert hashlib.sha1(bios.read_bytes()).hexdigest()=='598c0b2c6c5d15bbba218773574c9e7856d141f3';shutil.copy2(bios,out/'regba/gba_bios.bin')
# Pinned responder source is tracked; use a private build directory so no
# host object files can be reused accidentally in a target build.
import tempfile
with tempfile.TemporaryDirectory(prefix='y2-mtp-build-') as td:
    mtp=Path(td)/'umtprd';shutil.copytree(B/'vendor/umtprd',mtp,ignore=shutil.ignore_patterns('obj','umtprd','__pycache__'))
    run('make','-C',mtp,'-j2','CC='+str(cc))
    shutil.copy2(mtp/'umtprd',out/'y2slay-umtprd')
run(cc,'-O2','-I'+str(B/'vendor/umtprd/inc'),B/'tests/mtp_receive_harness.c','-lpthread','-o',out/'y2slay-mtp-receive-test')
run(cc,'-O2','-I'+str(B/'vendor/umtprd/inc'),B/'tests/mtp_usb_write_harness.c','-o',out/'y2slay-mtp-write-test')
run(cc,'-O2','-I'+str(B/'vendor/umtprd/inc'),B/'tests/mtp_packet_harness.c','-o',out/'y2slay-mtp-packet-test')
run(cc,'-O2','-I'+str(B/'vendor/umtprd/inc'),B/'tests/mtp_sequence_harness.c','-o',out/'y2slay-mtp-sequence-test')
run(cc,'-O2',B/'tools/update-signature.c','-lcrypto','-o',out/'y2slay-update-verify')
shutil.copytree(E/'art',out/'art',dirs_exist_ok=True)
for f in (out/'gambatte/gambatte-dms',out/'regba/regba.elf'):
    if not f.exists(): continue
    header=f.read_bytes()[:20];assert header[:6]==b'\x7fELF\x01\x01' and header[18:20]==b'\x08\x00',f'Not MIPS32 LE: {f}'
    print(f'{f.name} SHA256 {hashlib.sha256(f.read_bytes()).hexdigest()}')
