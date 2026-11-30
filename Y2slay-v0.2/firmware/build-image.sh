#!/usr/bin/env bash
# Builds a regular image file only. No physical disks, loop devices or mounts.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 3 ]]; then echo 'Usage: sudo bash firmware/build-image.sh ADAM.zip OD-update.opk Y2slay.opk' >&2; exit 2; fi
for t in unsquashfs mkfs.vfat mcopy mke2fs sfdisk python3 readelf; do command -v "$t" >/dev/null || { echo "Missing $t" >&2; exit 1; }; done
[[ $(id -u) == 0 ]] || { echo 'Run via sudo for correct ext4 ownership; no block devices are used.' >&2; exit 1; }
adam=$(realpath "$1"); od=$(realpath "$2"); opk=$(realpath "$3")
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
unsquashfs -d "$work/od" "$od" >/dev/null
# Fail early if the launcher requests a shared library absent from the stock rootfs.
unsquashfs -d "$work/app" "$opk" >/dev/null
unsquashfs -d "$work/rootfs" "$work/od/gcw0/rootfs.squashfs" >/dev/null
readelf -h "$work/app/y2slay.mips" | grep -q 'MIPS'
while IFS= read -r lib; do
  [[ -n $(find "$work/rootfs" -name "$lib" -print -quit) ]] || { echo "Target library missing: $lib" >&2; exit 1; }
done < <(readelf -d "$work/app/y2slay.mips" | sed -n 's/.*Shared library: \[\(.*\)\].*/\1/p')
python3 firmware/stage.py --adam "$adam" --od "$work/od/gcw0" --opk "$opk" --out "$work/stage"
# Original Adam geometry: 512-byte sectors, FAT32 at 32, ext4 at 819200.
# Keep 3200 MiB image for initial compatibility, shrink only after hardware tests.
truncate -s $((819168*512)) "$work/boot.fat"
mkfs.vfat -F 32 "$work/boot.fat" >/dev/null
mcopy -i "$work/boot.fat" -s "$work/stage/boot/"* ::/
chown -R 1000:100 "$work/stage/data/apps" "$work/stage/data/local"
chown -R 0:0 "$work/stage/data/local/etc" "$work/stage/data/local/var/lib"
truncate -s $(((3200*2048-819200)*512)) "$work/data.ext4"
mke2fs -q -F -t ext4 -O ^64bit,^metadata_csum,uninit_bg -d "$work/stage/data" "$work/data.ext4"
mkdir -p dist
img="$work/Y2slay-RG280V-v0.2.img"
truncate -s $((3200*1024*1024)) "$img"
printf 'label: dos\nunit: sectors\n\nstart=32, size=819168, type=b\nstart=819200, size=%s, type=83\n' "$((3200*2048-819200))" | sfdisk --no-reread --no-tell-kernel "$img" >/dev/null
# Explicit regular files only; bootloader occupies sectors 1–16.
dd if="$work/stage/ubiboot.bin" of="$img" bs=512 seek=1 conv=notrunc status=none
dd if="$work/boot.fat" of="$img" bs=512 seek=32 conv=notrunc,sparse status=none
dd if="$work/data.ext4" of="$img" bs=512 seek=819200 conv=notrunc,sparse status=none
python3 firmware/verify-image.py "$img" "$work/stage/ubiboot.bin"
gzip -1 -c "$img" > "$work/image.gz"
mv "$work/image.gz" dist/Y2slay-RG280V-v0.2.img.gz
(cd dist && sha256sum Y2slay-RG280V-v0.2.img.gz > Y2slay-RG280V-v0.2.img.gz.sha256)
if [[ -n ${SUDO_UID:-} ]]; then chown "$SUDO_UID:${SUDO_GID}" dist/Y2slay-RG280V-v0.2.img.gz*; fi
