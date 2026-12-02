#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
sdk=$1; root=$2; out=$3
cc=$(find "$sdk/bin" "$sdk/usr/bin" -maxdepth 1 \( -type f -o -type l \) -name 'mipsel*g++' -print 2>/dev/null | sort | head -n1 || true)
test -n "$cc"
sysroot=$("$cc" -print-sysroot)
# QEMU 8.2 includes XBurstR2 with MXU support, unlike generic 74Kf.
# This is a CPU-family model, not full RG280V hardware emulation.
cpu=XBurstR2
ulimit -c 0
qemu-mipsel --version
# QEMU 6.2 can print a valid CPU list and return 1 for -cpu help.
# This is informational, not a runtime probe. Keep other errors fatal.
help_rc=0
cpu_list=$(qemu-mipsel -cpu help 2>&1) || help_rc=$?
printf '%s\n' "$cpu_list"
if [ "$help_rc" -ne 0 ] && [ "$help_rc" -ne 1 ]; then
    printf 'QEMU CPU inventory failed (exit %s)\n' "$help_rc" >&2
    exit "$help_rc"
fi
if ! grep -Eq "^MIPS[[:space:]]+'XBurstR2'[[:space:]]*$" <<< "$cpu_list"; then
    echo 'Required XBurstR2 CPU model missing; use QEMU 8.2 or newer with XBurst support.' >&2
    exit 1
fi
printf 'MIPS probe CPU: %s\n' "$cpu"
run_probe() {
    local exe=$1 rc
    local -a args=(-cpu "$cpu" -L "$root" -E LD_BIND_NOW=1 -E LD_LIBRARY_PATH=/usr/lib:/lib)
    echo "=== Runtime: $exe ==="
    if timeout 20 qemu-mipsel "${args[@]}" "$exe"; then
        return 0
    else
        rc=$?
    fi
    echo "Runtime failed (exit $rc); bounded diagnostic rerun follows" >&2
    # Keep the original failure even if a diagnostic rerun succeeds.
    # Retain only the last 160 lines of translated instructions/syscalls.
    timeout 20 qemu-mipsel -d in_asm -strace "${args[@]}" "$exe" 2>&1 | tail -n 160 || true
    return "$rc"
}
# Separate libc/loader startup from SDL/C++ dependencies.
"$cc" -std=gnu++11 -O2 scripts/target-smoke-baseline.cpp -o "$out.baseline"
readelf -W -h -A -l "$out.baseline"
python3 scripts/verify-target.py "$root" "$out.baseline"
if run_probe "$out.baseline"; then
    :
else
    rc=$?
    # Compare a known stock executable, without hiding the original failure.
    if [ -f "$root/bin/busybox" ]; then
        echo '=== Stock BusyBox control (diagnostic only) ==='
        timeout 20 qemu-mipsel -cpu "$cpu" -L "$root" -E LD_BIND_NOW=1 -E LD_LIBRARY_PATH=/usr/lib:/lib "$root/bin/busybox" true || echo "Stock BusyBox control exit: $?"
    fi
    exit "$rc"
fi
"$cc" -std=gnu++11 -O2 -I"$sysroot/usr/include/SDL" -Iemulators/shared scripts/target-smoke.cpp -o "$out" -lSDL_image -lSDL_mixer -lSDL -lz -lpng -lpthread
readelf -W -h -A -l "$out"
python3 scripts/verify-target.py "$root" "$out"
# Force eager relocations; no ROM or actual emulator process is run.
run_probe "$out"
