#!/usr/bin/env python3
"""Best-effort, read-only gadget probe; never claim a file transfer is active."""
from pathlib import Path

def read(path, fold=True):
    try:
        with path.open() as f:
            value = f.read(256).strip()
            return value.lower() if fold else value
    except OSError:
        return ''

def probe(sys=Path('/sys')):
    mtp = False
    other = False
    configured = False
    mtp_configured = False
    for gadget in sorted((sys/'class/android_usb').glob('*'))[:16]:
        functions = read(gadget/'functions').split(',')
        mtp |= 'mtp' in functions
        other |= any(functions) and 'mtp' not in functions
        connected = read(gadget/'state') == 'configured'
        configured |= connected
        mtp_configured |= connected and 'mtp' in functions
    for gadget in sorted((sys/'kernel/config/usb_gadget').glob('*'))[:16]:
        udc = read(gadget/'UDC', fold=False)
        if not udc:
            continue
        for config in sorted((gadget/'configs').glob('*'))[:16]:
            funcs = [p.name.lower() for p in sorted(config.iterdir())[:64] if p.is_symlink()]
            # ffs.mtp and mtp.* are explicit MTP functions; do not infer MTP
            # from arbitrary FunctionFS names or from a connected cable alone.
            has_mtp = any(n == 'ffs.mtp' or n.startswith('mtp.') for n in funcs)
            mtp |= has_mtp
            if has_mtp and '/' not in udc and udc not in ('.', '..'):
                mtp_configured |= read(sys/'class/udc'/udc/'state') == 'configured'
            other |= bool(funcs) and not has_mtp
    for udc in sorted((sys/'class/udc').glob('*'))[:16]:
        configured |= read(udc/'state') == 'configured'
    if mtp:
        return 'mtp_configured' if mtp_configured else 'mtp_wait'
    if other:
        return 'other_mode'
    return 'usb_configured' if configured else 'unknown'

if __name__ == '__main__':
    try:
        print(probe())
    except OSError:
        print('unknown')
