#!/usr/bin/env python3
"""One-shot session-exit evidence; no monitoring or automatic restart."""
import sys
import time
from pathlib import Path

from recovery import atomic_write, check_regular_or_missing, check_root, regular_bytes

LOGS = ('Y2slay-diagnostic.txt', 'y2slay-session.log', 'y2slay-pet.log')
PROC = ('uptime', 'meminfo', 'sys/kernel/random/boot_id', 'sys/kernel/osrelease')


def capture(home, rc, proc=Path('/proc')):
    home = Path(home)
    root = home / 'Y2slay'
    check_root(root)
    dest = root / 'Last-session-report.txt'
    check_regular_or_missing(dest)
    if not 0 <= rc <= 255:
        raise ValueError('invalid exit status')
    # Shell codes >=128 can indicate a signal, but can also be explicit exits.
    header = ('Y2slay session exit report\nUTC: %s\nShell exit status: %d\n'
              'Codes >=128 may indicate a signal; logs are needed to interpret them.\n'
              'Memory is sampled after cleanup, not at the instant of failure.\n'
              'May contain media names. No saves or media copied.\n' %
              (time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), rc))
    parts = [header.encode()]
    for name in LOGS:
        try:
            data = regular_bytes(home / name, 64 * 1024, tail=True)
        except (OSError, ValueError):
            data = b'[unavailable or unsafe file]\n'
        parts.extend([('\n--- %s (tail) ---\n' % name).encode(), data, b'\n'])
    # procfs reports zero file sizes; bounded reads still return their contents.
    for name in PROC + ('vmstat',):
        try:
            data = regular_bytes(proc / name, 16 * 1024)
            if name == 'vmstat':
                data = b'\n'.join(line for line in data.splitlines()
                                  if line.startswith((b'oom_kill ', b'pgmajfault '))) + b'\n'
        except (OSError, ValueError):
            data = b'[unavailable]\n'
        parts.extend([('\n--- /proc/%s ---\n' % name).encode(), data])
    atomic_write(dest, b''.join(parts))
    return dest


if __name__ == '__main__':
    try:
        if len(sys.argv) != 3:
            raise ValueError('expected HOME EXIT_STATUS')
        capture(Path(sys.argv[1]), int(sys.argv[2]))
    except (OSError, ValueError) as exc:
        print('SESSION_REPORT_UNAVAILABLE:', exc, file=sys.stderr)
        sys.exit(1)
