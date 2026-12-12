#!/usr/bin/env bash
# Build from the same release that booted on the RG280V. No devices/mounts used.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ ( $# == 2 || $# == 3 || $# == 4 ) && -f $1 && -f $2 ]] || { echo 'Usage: sudo bash scripts/build-rootfs.sh /path/to/gcw0-update.opk /path/to/gambatte.opk'; exit 2; }
[[ $(id -u) == 0 ]] || { echo 'Run under sudo so original ownership and permissions are preserved.'; exit 2; }
for t in unsquashfs mksquashfs sha1sum sha256sum python3; do command -v "$t" >/dev/null; done
source_opk=$(realpath "$1")
gambatte_opk=$(realpath "$2")
pilot="${3:-}"
if [[ -n $pilot ]]; then pilot=$(realpath "$pilot"); fi
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
unsquashfs -d "$work/upstream" "$source_opk" gcw0/rootfs.squashfs >/dev/null
stock="$work/upstream/gcw0/rootfs.squashfs"
[[ -s $stock ]]
python3 - "$stock" <<'PY'
import json,hashlib,sys
from pathlib import Path
assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==json.load(open('upstream-lock.json'))['rootfs_sha256'], 'Upstream rootfs mismatch'
PY
unsquashfs -d "$work/root" "$stock" >/dev/null
python3 scripts/patch-rootfs.py "$work/root" --source "$stock"
python3 scripts/audit-usb.py "$work/root"
python3 scripts/build-pet-bounds.py ../Y2slay-Pet-RC1.5-install.zip "$work/root/usr/share/y2slay/pet-sprite-bounds.json"
# Inspect the official MULTI package instead of assuming its desktop entry/ABI.
unsquashfs -d "$work/gb" "$gambatte_opk" default.gcw0.desktop gambatte-dms.gcw0 >/dev/null
python3 scripts/check-gambatte.py "$work/gb"
install -D -m 0644 "$gambatte_opk" "$work/root/usr/share/y2slay/emulators/gambatte-dms.opk"

if [[ -n $pilot ]]; then
  install -D -m 0755 "$pilot/y2slay-umtprd" "$work/root/usr/sbin/umtprd"
  install -D -m 0644 vendor/umtprd/LICENSE "$work/root/usr/share/y2slay/licenses/umtprd-COPYING"
  python3 scripts/verify-target.py "$work/root" "$work/root/usr/sbin/umtprd"
  install -D -m 0755 "$pilot/y2slay-update-verify" "$work/root/usr/lib/y2slay/update-verify"
  python3 scripts/verify-target.py "$work/root" "$work/root/usr/lib/y2slay/update-verify"
  install -D -m 0755 "$pilot/y2slay-power-input" "$work/root/usr/share/y2slay/power-input"
  python3 scripts/verify-target.py "$work/root" "$work/root/usr/share/y2slay/power-input"
  test -x "$pilot/regba/regba.elf" && test -x "$pilot/gambatte/gambatte-dms" && test -x "$pilot/psx/pcsx4all"
  python3 scripts/verify-target.py "$work/root" "$pilot/regba/regba.elf" "$pilot/gambatte/gambatte-dms" "$pilot/psx/pcsx4all"
  install -d "$work/root/usr/share/y2slay/emulators/pilot"
  cp -a "$pilot/regba" "$pilot/gambatte" "$pilot/psx" "$pilot/art" "$work/root/usr/share/y2slay/emulators/pilot/"
  printf 'Native Y2slay shortcuts; compiled and ABI checked. Physical acceptance pending.\n' > "$work/root/usr/share/y2slay/emulators/pilot/native-default"
  chmod 0644 "$work/root/usr/share/y2slay/emulators/pilot/native-default"
  chown -R root:root "$work/root/usr/share/y2slay/emulators/pilot"
fi
if [[ $# == 4 ]]; then
  rpg=$(realpath "$4")
  test -x "$rpg"
  python3 scripts/verify-target.py "$work/root" "$rpg"
  install -D -m 0755 "$rpg" "$work/root/usr/share/y2slay/emulators/easyrpg/easyrpg-player"
fi
if [[ -n ${Y2SLAY_M4B_DECODER:-} ]]; then
  test -x "$Y2SLAY_M4B_DECODER"
  python3 scripts/verify-target.py "$work/root" "$Y2SLAY_M4B_DECODER"
  install -D -m 0755 "$Y2SLAY_M4B_DECODER" "$work/root/usr/share/y2slay/media/ffmpeg"
  install -D -m 0644 "$(dirname "$Y2SLAY_M4B_DECODER")/COPYING.LGPLv2.1" "$work/root/usr/share/y2slay/media/COPYING.LGPLv2.1"
fi
for s in etc/init.d/S96y2slay-update etc/init.d/rcS etc/init.d/rcK etc/init.d/S49dropbear-keys.sh etc/init.d/S98y2slay-status etc/init.d/S98y2slay-power usr/sbin/y2slay-power usr/sbin/frontend_start usr/sbin/fbsplash usr/sbin/y2slay-session usr/sbin/y2slay-recovery usr/sbin/y2slay-status usr/share/y2slay/shell.sh; do sh -n "$work/root/$s"; done
mkdir -p dist
mksquashfs "$work/root" "$work/rootfs.squashfs" -noappend -comp zstd -b 131072 -processors 2 >/dev/null
# Read back the actual packed files and compare them before publishing.
unsquashfs -d "$work/check" "$work/rootfs.squashfs" usr/lib/y2slay usr/sbin/umtprd etc/umtprd/umtprd.conf etc/init.d/S96y2slay-update etc/init.d/rcS etc/init.d/rcK etc/init.d/S49dropbear-keys.sh etc/init.d/S98y2slay-status etc/init.d/S98y2slay-power usr/sbin/y2slay-power usr/sbin/frontend_start usr/sbin/fbsplash usr/sbin/y2slay-session usr/sbin/y2slay-recovery usr/sbin/y2slay-status usr/share/y2slay usr/share/opendingux/loading.png >/dev/null
diff -qr "$work/root/usr/lib/y2slay" "$work/check/usr/lib/y2slay"
for f in usr/sbin/umtprd etc/umtprd/umtprd.conf etc/init.d/S96y2slay-update etc/init.d/rcS etc/init.d/rcK etc/init.d/S49dropbear-keys.sh etc/init.d/S98y2slay-status etc/init.d/S98y2slay-power usr/sbin/y2slay-power usr/sbin/frontend_start usr/sbin/fbsplash usr/sbin/y2slay-session usr/sbin/y2slay-recovery usr/sbin/y2slay-status usr/share/y2slay/shell.sh usr/share/y2slay/game-session.py usr/share/y2slay/psx_session.py usr/share/y2slay/developer-link.py usr/share/y2slay/rtc_setup.py usr/share/y2slay/rtc_alarm.py usr/share/y2slay/suspend_probe.py usr/share/y2slay/recovery.py usr/share/y2slay/session-report.py usr/share/y2slay/alsoft.conf usr/share/y2slay/artwork_import.py usr/share/y2slay/m4b_decode.py usr/share/y2slay/console_tests.py usr/share/y2slay/power-report.py usr/share/y2slay/pet-sprite-bounds.json usr/share/y2slay/quickresume.py usr/share/y2slay/emulators/gambatte-dms.opk usr/share/y2slay/boot.png usr/share/y2slay/shutdown.png usr/share/opendingux/loading.png; do cmp "$work/root/$f" "$work/check/$f"; done
cmp RELEASE.json "$work/check/usr/share/y2slay/RELEASE.json"
diff -qr "$work/root/usr/share/y2slay/recovery-art" "$work/check/usr/share/y2slay/recovery-art"
if [[ -n $pilot ]]; then
  cmp "$work/root/usr/share/y2slay/power-input" "$work/check/usr/share/y2slay/power-input"
  for file in native-default regba/regba.elf gambatte/gambatte-dms psx/pcsx4all psx/COPYING; do
    cmp "$work/root/usr/share/y2slay/emulators/pilot/$file" "$work/check/usr/share/y2slay/emulators/pilot/$file"
  done
  diff -qr "$work/root/usr/share/y2slay/emulators/pilot/psx" "$work/check/usr/share/y2slay/emulators/pilot/psx"
  diff -qr "$work/root/usr/share/y2slay/emulators/pilot/art" "$work/check/usr/share/y2slay/emulators/pilot/art"
fi
if [[ $# == 4 ]]; then
  cmp "$work/root/usr/share/y2slay/emulators/easyrpg/easyrpg-player" "$work/check/usr/share/y2slay/emulators/easyrpg/easyrpg-player"
fi
if [[ -n ${Y2SLAY_M4B_DECODER:-} ]]; then
  cmp "$Y2SLAY_M4B_DECODER" "$work/check/usr/share/y2slay/media/ffmpeg"
  cp "$(dirname "$Y2SLAY_M4B_DECODER")/ffmpeg-source.tar.xz" dist/ffmpeg-source.tar.xz
  cp "$(dirname "$Y2SLAY_M4B_DECODER")/config.h" dist/ffmpeg-config.h
  cp scripts/build-m4b.sh dist/build-m4b.sh
fi
cp "$work/rootfs.squashfs" dist/rootfs.squashfs
# Match the existing boot partition checksum format (bare digest and newline).
sha1sum dist/rootfs.squashfs | cut -d ' ' -f1 > dist/rootfs.squashfs.sha1
(cd dist; sha256sum rootfs.squashfs > SHA256SUMS)
cp INSTALL.txt dist/INSTALL.txt
cp ACCEPTANCE.md RELEASE.json dist/
cp USB-TRANSFER.md dist/USB-TRANSFER.md
cp DEVELOPER-LINK.md dist/DEVELOPER-LINK.md
cp RTC-FOUNDATION.md dist/RTC-FOUNDATION.md
cp PEARL-RECOVERY.md dist/PEARL-RECOVERY.md
cp LCD-PROFILES.md dist/LCD-PROFILES.md
cp RESUME-ADAPTER.md dist/RESUME-ADAPTER.md
cp NATIVE-RESUME.md dist/NATIVE-RESUME.md
cp README.md dist/BUILD-README.md
cp EASYRPG.md dist/EASYRPG.md
sha256sum "$gambatte_opk" | cut -d ' ' -f1 > dist/GAMBATTE-SHA256.txt
if [[ -n ${SUDO_UID:-} ]]; then chown -R "$SUDO_UID:${SUDO_GID}" dist; fi
