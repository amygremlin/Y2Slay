#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v pkg-config >/dev/null && pkg-config --exists libmtp || { echo 'Install libmtp and pkg-config first (Mac: brew install libmtp pkgconf).'; exit 1; }
cc -std=gnu99 -Wall -Wextra -Werror $(pkg-config --cflags libmtp) y2mtp.c -o y2mtp $(pkg-config --libs libmtp)
echo 'Client ready beside this script. From that folder: python3 y2dev.py snapshot --output device-report.json'
