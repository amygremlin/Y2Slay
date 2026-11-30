#!/bin/sh
cd "$(dirname "$0")" || exit 1
root=/media/data/local/home/Y2slay
if grep -qs ' /media/sdcard ' /proc/mounts; then root=/media/sdcard; fi
exec ./y2slay.mips --root "${Y2SLAY_ROOT:-$root}" --fullscreen
