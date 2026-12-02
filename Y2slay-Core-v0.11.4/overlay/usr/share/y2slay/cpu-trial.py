#!/usr/bin/env python3
"""Supervised, foreground CPUFreq write/readback test. Never auto-started.
No governor, bounds, voltages or privileges changed. Not an adaptive controller.
"""
import argparse
import json
import signal
import sys
import time
from pathlib import Path
from cpu_policy import inventory, read

BASELINE = 996000
TARGET = 900000
SECONDS = 10


def preflight(sysfs, compatible):
    if b'ylm,rg280v' not in compatible.split(b'\0'):
        raise ValueError('RG280V device tree not confirmed')
    policies = inventory(sysfs)['policies']
    if len(policies) != 1:
        raise ValueError('Exactly one CPUFreq policy required')
    p = policies[0]
    if (p['driver'], p['governor'], p['current_khz'], p['requested_khz']) != ('cpufreq-dt', 'userspace', BASELINE, BASELINE):
        raise ValueError('Expected stock userspace policy at 996 MHz not confirmed')
    if (p['min_khz'], p['max_khz']) != (444000, 1200000) or not {BASELINE, TARGET} <= set(p['frequencies_khz']):
        raise ValueError('Reported bounds or supported frequencies differ from hardware evidence')
    if not p['setspeed_write_access_reported']:
        raise ValueError('No existing setspeed access; no permissions changed')
    return sysfs / p['path']


def speed(path, value):
    with (path/'scaling_setspeed').open('w') as f:
        f.write(str(value)+'\n')


def confirmed(path, value):
    return (read(path/'scaling_governor') == 'userspace' and
            read(path/'scaling_setspeed') == str(value) and
            read(path/'scaling_cur_freq') == str(value))


def trial(path, sleep=time.sleep, write=speed):
    """Always attempt baseline restoration after a write, including exceptions.
    A hard kill, power loss, driver failure or competing writer is not covered.
    """
    if not confirmed(path, BASELINE):
        raise ValueError('Baseline changed before trial')
    try:
        write(path, TARGET)
        sleep(.2)
        if not confirmed(path, TARGET):
            raise RuntimeError('900 MHz readback did not match')
        for _ in range(SECONDS):
            sleep(1)
            if not confirmed(path, TARGET):
                raise RuntimeError('Policy changed during trial')
    finally:
        if read(path/'scaling_governor') != 'userspace':
            raise RuntimeError('Governor changed; cannot restore via setspeed. Reboot normally.')
        write(path, BASELINE)
        sleep(.2)
        if not confirmed(path, BASELINE):
            raise RuntimeError('Baseline restore not confirmed. Reboot normally.')
    return {'trial_khz': TARGET, 'restored_khz': BASELINE, 'seconds': SECONDS,
            'note': 'Kernel readback only; no workload or energy acceptance established.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Run supervised idle-only 10-second trial')
    a = parser.parse_args()
    if not a.apply:
        print(json.dumps(inventory(Path('/sys')), indent=2)); return 0
    # Only a directly supervised local console; never a USB request or boot marker.
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error('A local interactive terminal is required')
    path = preflight(Path('/sys'), Path('/proc/device-tree/compatible').read_bytes())
    if input('Stop games, media and pet activity first. Type IDLE to confirm: ') != 'IDLE':
        return 1
    def stop(sig, frame):
        raise KeyboardInterrupt('Trial interrupted')
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, stop)
    print(json.dumps(trial(path), indent=2)); return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as e:
        print('CPU_TRIAL_STOP: '+str(e), file=sys.stderr); sys.exit(1)
