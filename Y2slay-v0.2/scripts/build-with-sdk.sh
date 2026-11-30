#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# == 1 ]] || { echo 'Usage: scripts/build-with-sdk.sh /path/to/extracted/sdk'; exit 2; }
sdk=$(realpath "$1")
# SDK must already be relocated. Locate compiler and target pkg-config wrapper.
cc=$(find "$sdk" \( -type f -o -type l \) -name 'mipsel*-g++'  -print -quit)
[[ -n $cc ]] || { echo 'No MIPS C++ compiler in SDK'; exit 1; }
export OD_CXX="$cc"
export PATH="$(dirname "$cc"):$PATH"
sysroot=$("$cc" -print-sysroot)
[[ -d $sysroot ]] || { echo 'SDK sysroot missing; relocate the SDK'; exit 1; }
export PKG_CONFIG_SYSROOT_DIR="$sysroot"
export PKG_CONFIG_LIBDIR="$sysroot/usr/lib/pkgconfig:$sysroot/usr/share/pkgconfig:$sysroot/lib/pkgconfig"
unset PKG_CONFIG_PATH
export OD_PKG_CONFIG=$(command -v pkg-config)
# Do not silently use host libraries. If missing, build mpg123 statically with the target compiler.
if ! "$OD_PKG_CONFIG" --exists libmpg123; then
 work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
 curl -fL --retry 3 https://www.mpg123.de/download/mpg123-1.32.10.tar.bz2 -o "$work/mpg123.tar.bz2"
 echo "87b2c17fe0c979d3ef38eeceff6362b35b28ac8589fbf1854b5be75c9ab6557c  $work/mpg123.tar.bz2" | sha256sum -c -
 tar -xf "$work/mpg123.tar.bz2" -C "$work"
 target=$("$cc" -dumpmachine); gcc="${cc%g++}gcc"
 (cd "$work/mpg123-1.32.10"; CC="$gcc" CFLAGS='-Os' ./configure --host="$target" --prefix=/usr --disable-shared --enable-static --with-cpu=generic; make -j2; make DESTDIR="$sysroot" install)
fi
# Static mpg123 prevents relying on the release rootfs having the same decoder installed.
if [[ -f "$sysroot/usr/lib/libmpg123.a" ]]; then
 export OD_STATIC_MPG123="$sysroot/usr/lib/libmpg123.a"
fi
bash scripts/build-opk.sh
