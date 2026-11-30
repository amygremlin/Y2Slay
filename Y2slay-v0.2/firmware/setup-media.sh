#!/bin/sh
# Never write to the bare mountpoint when TF2 is absent.
case "$1" in
 start)
  if grep -qs ' /media/sdcard ' /proc/mounts; then
   mkdir -p /media/sdcard/Music /media/sdcard/roms/GBA
  fi
  ;;
 stop) ;;
 *) exit 1 ;;
esac
