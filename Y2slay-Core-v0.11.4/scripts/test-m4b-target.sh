#!/usr/bin/env bash
# Decode both supported codecs with the same options as the Lua player.
set -euo pipefail
root=$1; decoder=$2; work=$3
mkdir -p "$work"
for codec in aac alac; do
    ffmpeg -nostdin -v error -y -f lavfi -i sine=frequency=440:duration=2 -c:a "$codec" -f mp4 "$work/$codec.m4b"
    python3 "$(dirname "$0")/large-m4b-fixture.py" "$work/$codec.m4b" "$work/$codec-large.m4b"
    for variant in small large; do
    input="$work/$codec.m4b";[[ $variant = small ]] || input="$work/$codec-large.m4b"
    for seek in 0 0.5; do
        raw="$work/$codec-$seek.raw"
        timeout -k 2 30 python3 "$(dirname "$0")/../overlay/usr/share/y2slay/m4b_decode.py" --qemu "$(command -v qemu-mipsel)" --sysroot "$root" --decoder "$decoder" --start "$seek" "$input" > "$raw"
        python3 - "$raw" "$seek" "$codec/$variant" <<'PY'
import sys
from pathlib import Path
raw = Path(sys.argv[1]).read_bytes()
expected = int((2-float(sys.argv[2]))*32000*4)
if len(raw)%4 or abs(len(raw)-expected)>12800 or not any(raw):
    raise SystemExit(f'M4B {sys.argv[3]} seek {sys.argv[2]}: invalid PCM ({len(raw)} bytes, expected about {expected})')
print(f'M4B PASS {sys.argv[3]} seek={sys.argv[2]} PCM={len(raw)} bytes', flush=True)
PY
    done
    done
done
