#!/usr/bin/env bash
# Optional AAC/ALAC decoder. Static FFmpeg libraries, target dynamic libc.
set -euo pipefail
sdk=$(realpath "$1"); root=$(realpath "$2"); out=$(realpath -m "$3"); mkdir -p "$out"
cc=$(find "$sdk/bin" "$sdk/usr/bin" -maxdepth 1 \( -type f -o -type l \) -name 'mipsel*gcc' -print 2>/dev/null | sort | head -n1 || true)
test -n "$cc"
"$cc" --version
"$cc" -print-sysroot
# Retain the exact corresponding source archive, configure log and license with the build report.
version=7.1.5; curl -fL --retry 2 "https://ffmpeg.org/releases/ffmpeg-$version.tar.xz" -o "$out/ffmpeg-source.tar.xz"
sha256sum "$out/ffmpeg-source.tar.xz" > "$out/source.sha256"
work=$(mktemp -d); # Preserve configure diagnostics even on failure; never mask the original status.
cleanup() {
    local rc=$?
    trap - EXIT
    if [[ -f "$work/ffmpeg-$version/ffbuild/config.log" ]]; then
        cp "$work/ffmpeg-$version/ffbuild/config.log" "$out/config.log" || true
    fi
    rm -rf "$work"
    exit "$rc"
}
trap cleanup EXIT; tar -xf "$out/ffmpeg-source.tar.xz" -C "$work"; cd "$work/ffmpeg-$version"
# Older uClibc lacks the assert.h convenience macro; GCC 11 implements the keyword.
# Buildroot upstream b922ae919859f69319302dea49685d63f1576f2a.
./configure --extra-cflags=-Dstatic_assert=_Static_assert --enable-cross-compile --cross-prefix="${cc%gcc}" --cc="$cc" --arch=mips --target-os=linux --cpu=mips32r2 --disable-asm --disable-autodetect --disable-network --disable-doc --disable-debug --disable-ffplay --disable-ffprobe --disable-postproc --disable-everything --enable-ffmpeg --enable-avcodec --enable-avformat --enable-avfilter --enable-swresample --enable-demuxer=mov --enable-decoder=aac,alac --enable-parser=aac --enable-encoder=pcm_s16le --enable-muxer=pcm_s16le --enable-protocol=file,pipe --enable-filter=aresample,aformat,anull,atrim --enable-small --disable-shared --enable-static
make -j2 ffmpeg
cp ffmpeg "$out/ffmpeg"; cp COPYING.LGPLv2.1 "$out/"; cp ffbuild/config.log "$out/config.log"; cp config.h "$out/config.h"
