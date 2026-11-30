#!/bin/sh
set -eu
exe=${1:-./build/y2slay}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir -p "$tmp/Music" "$tmp/roms/GBA"
ffmpeg -hide_banner -loglevel error -f lavfi -i 'sine=frequency=440:duration=3' -q:a 5 "$tmp/Music/Test Track.mp3"
: > "$tmp/roms/GBA/Test Cartridge.gba"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$exe" --root "$tmp" --self-test
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$exe" --root "$tmp" --screenshots "$tmp/shots"
for page in home music library games settings; do test -s "$tmp/shots/$page.ppm"; done
printf 'Five screenshot outputs verified.\n'
