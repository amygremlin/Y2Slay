#!/usr/bin/env bash
# Exercise actual SDL startup, BIOS loading, ARM translation and video cadence.
# This generated loop ROM contains no third-party game data.
set -euo pipefail
ulimit -c 0
root=$(realpath "$1");pilot=$(realpath "$2");work=$3
mkdir -p "$work/home";work=$(realpath "$work")
python3 - "$work/loop.gba" <<'PY'
import struct,sys
from pathlib import Path
rom=bytearray(128*1024)
struct.pack_into('<I',rom,0,0xeafffffe) # ARM branch to self
rom[0xa0:0xac]=b'Y2SLAY PROBE'
rom[0xb2]=0x96
rom[0xbd]=(-sum(rom[0xa0:0xbd])-0x19)&255
Path(sys.argv[1]).write_bytes(rom)
PY
python3 - "$root" "$pilot" "$work" <<'PYTHON'
import os,subprocess,sys
from pathlib import Path
root,pilot,work=map(Path,sys.argv[1:]);log=work/'output.log'
args=['qemu-mipsel','-cpu','XBurstR2','-L',str(root)]
for k,v in {'LD_BIND_NOW':'1','SDL_VIDEODRIVER':'dummy','SDL_AUDIODRIVER':'dummy','HOME':str(work/'home'),'Y2SLAY_MANUAL_STATE':str(work/'probe.y2state'),'Y2SLAY_SKIP_ANIMATION':'1'}.items():args+=['-E',k+'='+v]
args+=['./regba.elf',str(work/'loop.gba')]
with log.open('wb') as output:
    p=subprocess.Popen(args,cwd=pilot,stdout=output,stderr=subprocess.STDOUT)
    survived=False
    try:
        try:p.wait(timeout=8)
        except subprocess.TimeoutExpired:survived=True
    finally:
        if p.poll() is None:p.kill()
        p.wait(timeout=3)
text=log.read_text(errors='replace');print(text)
assert survived,'GBA exited before the bounded loop test completed'
assert 'Y2SLAY_GBA_FRAMES_READY' in text.splitlines(),'GBA did not produce three emulated frames'
print('GBA frontend, BIOS, translated ARM and video cadence passed for 8 seconds (QEMU dummy drivers)')
PYTHON
