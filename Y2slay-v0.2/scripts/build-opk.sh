#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${OD_CXX:?Set OD_CXX to OpenDingux target g++}"
: "${OD_PKG_CONFIG:?Set OD_PKG_CONFIG to target pkg-config wrapper}"
command -v mksquashfs >/dev/null
case "$("$OD_CXX" -dumpmachine)" in mipsel*) ;; *) echo 'Expected little-endian MIPS toolchain' >&2; exit 1;; esac
"$OD_PKG_CONFIG" --exists sdl2 libmpg123 || { echo 'SDK needs target SDL2 and libmpg123' >&2; exit 1; }
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT HUP INT TERM
if [ -n "${OD_STATIC_MPG123:-}" ]; then mpg="$OD_STATIC_MPG123 -lm"; else mpg=$("$OD_PKG_CONFIG" --libs libmpg123); fi
"$OD_CXX" -std=c++17 -Os -static-libstdc++ -static-libgcc $("$OD_PKG_CONFIG" --cflags sdl2 libmpg123) src/main.cpp -o "$stage/y2slay.mips" $("$OD_PKG_CONFIG" --libs sdl2) $mpg ${OD_EXTRA_LIBS:-}
readelf -h "$stage/y2slay.mips" | tee dist/elf-header.txt
readelf -d "$stage/y2slay.mips" | tee dist/elf-dependencies.txt
cp packaging/default.gcw0.desktop packaging/launch.sh packaging/y2slay.png "$stage/"
chmod +x "$stage/launch.sh"
rm -f dist/Y2slay-v0.2.opk
mksquashfs "$stage" dist/Y2slay-v0.2.opk -noappend -all-root -comp gzip
