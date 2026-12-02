#!/usr/bin/env python3
"""One-shot capacity probe for the current media filesystem; never writes."""
import os
import sys


def capacity(path):
    v = os.statvfs(path)
    total, free = v.f_blocks * v.f_frsize, v.f_bavail * v.f_frsize
    if not 0 <= free <= total <= 2**53 - 1 or total == 0:
        raise ValueError('invalid filesystem capacity')
    return total, free


if __name__ == '__main__':
    try:
        print(*capacity('.'))
    except (OSError, ValueError):
        sys.exit(1)
