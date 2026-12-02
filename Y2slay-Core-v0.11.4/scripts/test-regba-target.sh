#!/usr/bin/env bash
# Exercise actual SDL startup, BIOS loading, ARM translation and video cadence.
# This generated loop ROM contains no third-party game data.
set -euo pipefail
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
rc=0
(cd "$pilot"; timeout 12 qemu-mipsel -cpu XBurstR2 -L "$root" -E LD_BIND_NOW=1 -E SDL_VIDEODRIVER=dummy -E SDL_AUDIODRIVER=dummy -E HOME="$work/home" -E Y2SLAY_MANUAL_STATE="$work/probe.y2state" -E Y2SLAY_SKIP_ANIMATION=1 ./regba.elf "$work/loop.gba") > "$work/output.log" 2>&1 || rc=$?
cat "$work/output.log"
# A running branch-to-self ends only at the explicit test timeout.
[[ $rc = 124 ]]
grep -qx Y2SLAY_GBA_FRAMES_READY "$work/output.log"
echo 'GBA native frontend, BIOS, translated ARM and three video frames passed (QEMU dummy drivers)'
