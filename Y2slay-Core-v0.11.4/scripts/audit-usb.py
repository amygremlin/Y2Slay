#!/usr/bin/env python3
"""Offline inventory: never follows symlinks or executes target programs."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat

NAMES = re.compile(r'usb|mtp|ptp|gadget|functionfs|dropbear|sshd|inetd', re.I)
TEXT = re.compile(r'usb|mtp|ptp|gadget|functionfs|dropbear|sshd|inetd', re.I)


def inventory(root):
    result = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs + files):
            p = Path(directory) / name
            rel = p.relative_to(root).as_posix()
            mode = p.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            named = bool(NAMES.search(rel))
            lines = []
            if stat.S_ISLNK(mode):
                target = os.readlink(p)
                if named or NAMES.search(target):
                    result[rel] = ('link ' + target, lines)
            elif stat.S_ISREG(mode):
                # Include references in init/config scripts even if generically named.
                if rel.startswith(('etc/init.d/', 'etc/udev/', 'etc/default/')) or rel == 'etc/inetd.conf' or (named and rel.startswith(('etc/', 'usr/sbin/', 'usr/bin/'))):
                    if p.stat().st_size <= 131072:
                        data = p.read_bytes()
                        if b'\0' not in data:
                            lines = [f'{i}: {line[:400]}' for i, line in enumerate(data.decode('utf-8', 'replace').splitlines(), 1) if TEXT.search(line)][:80]
                if named or lines:
                    with p.open('rb') as f:
                        digest = hashlib.sha256()
                        for chunk in iter(lambda: f.read(65536), b''):
                            digest.update(chunk)
                    result[rel] = (f'sha256={digest.hexdigest()} mode={stat.S_IMODE(mode):04o}', lines)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    args = ap.parse_args()
    if not args.root.is_dir():
        ap.error('root directory missing')
    items = inventory(args.root)
    print('Offline USB/MTP and SSH inventory; not a physical transfer test.')
    print(f'{len(items)} candidate files or symlinks')
    for name, (description, lines) in sorted(items.items()):
        print(f'{name}: {description}')
        for line in lines:
            print('  ' + line)


if __name__ == '__main__':
    main()
