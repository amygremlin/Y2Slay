#!/usr/bin/env python3
"""One-shot, explicitly requested RTC initialization and read-only evidence.
No alarm or suspend writes. No automatic pet-clock trust or background process.
"""
import datetime
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time

ROOT = Path('/media/data/local/home/Y2slay')
REQUEST = 'SET-RTC-ONCE.txt'
MIN = 1577836800  # Same supported interval as pet-service.py.
MAX = 2145916800
RESULT = Path('/var/run/y2slay-rtc-setup.json')
RTC = Path('/sys/class/rtc/rtc0')
BUSYBOX = '/bin/busybox'


def text(path):
    try:
        with path.open() as f:
            return f.read(4096).strip()
    except OSError:
        return None


def epoch(path):
    v = text(path)
    return int(v) if v and re.fullmatch(r'[0-9]{1,12}', v) else None


def snapshot(sysfs=Path('/sys'), proc=Path('/proc')):
    rtc = sysfs/'class/rtc/rtc0'
    up = text(proc/'uptime')
    return {'boot_id': text(proc/'sys/kernel/random/boot_id'),
            'uptime_seconds': float(up.split()[0]) if up and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', up.split()[0]) else None,
            'system_epoch': int(time.time()), 'rtc_epoch': epoch(rtc/'since_epoch'),
            'rtc_name': text(rtc/'name'), 'hctosys': text(rtc/'hctosys'),
            'wakealarm': text(rtc/'wakealarm'), 'wakeup': text(rtc/'device/power/wakeup'),
            'sleep_states': text(sysfs/'power/state'), 'mem_sleep': text(sysfs/'power/mem_sleep'),
            'rtc_device_rw': os.access('/dev/rtc0', os.R_OK | os.W_OK)}


def parse_request(raw):
    if not re.fullmatch(rb'SET-RTC (?:20[0-9]{2})-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\n', raw):
        raise ValueError('Expected one SET-RTC UTC timestamp line')
    dt = datetime.datetime.strptime(raw[8:-1].decode('ascii'), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
    value = int(dt.timestamp())
    if not MIN <= value <= MAX:
        raise ValueError('Timestamp outside supported pet clock interval')
    return value


def open_directory(path):
    # Walk the fixed path without following user-controlled symlinks.
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in Path(path).parts[1:]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def present(fd, name):
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def consume(root):
    fd = open_directory(root)
    try:
        if present(fd, 'RECOVERY.txt') or present(fd, 'RTC-VERIFIED.txt') or present(fd, '../.y2slay-recovery'):
            raise ValueError('Recovery or existing pet RTC trust marker; refusing clock setup')
        req = os.open(REQUEST, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(req, 'rb') as f:
            s = os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError('Request must be a regular unlinked-to file')
            raw = f.read(65)
            value = parse_request(raw)
            current = os.stat(REQUEST, dir_fd=fd, follow_symlinks=False)
            if (s.st_dev,s.st_ino) != (current.st_dev,current.st_ino):
                raise ValueError('Request changed during read')
            # Consume durably before any clock write, so reboot cannot replay it.
            os.unlink(REQUEST, dir_fd=fd)
            os.fsync(fd)
        return value
    finally:
        os.close(fd)


def hwclock():
    subprocess.run([BUSYBOX, 'hwclock', '-w', '-u', '-f', '/dev/rtc0'], check=True, timeout=5,
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def preflight(s, compatible, applets, device_ok):
    if b'ylm,rg280v' not in compatible.split(b'\0') or not (s.get('rtc_name') or '').startswith('jz4740-rtc'):
        raise ValueError('Expected RG280V and JZ RTC not confirmed')
    if not device_ok or 'hwclock' not in applets.splitlines():
        raise ValueError('RTC character device or BusyBox hwclock unavailable')
    if s.get('wakealarm') != '':
        raise ValueError('Alarm already active or unreadable; refusing clock setup')
    if s.get('rtc_epoch') is None or not 0 <= s['rtc_epoch'] < MIN or not 0 <= s['system_epoch'] < MIN:
        raise ValueError('Clock is already plausible or unreadable; no automatic overwrite')


def initialize(value, sample=snapshot, set_wall=lambda t: time.clock_settime(time.CLOCK_REALTIME,t), write_rtc=hwclock, mono=time.monotonic):
    before = sample()
    start = mono()
    try:
        set_wall(value)
        write_rtc()
        after = sample()
        expected = value + (mono()-start)
        if any(type(after.get(k)) is not int or abs(after[k]-expected)>5 for k in ('system_epoch','rtc_epoch')):
            raise RuntimeError('RTC/system readback did not match requested time')
        return {'status':'initialized-not-verified','before':before,'after':after,'requested_epoch':value}
    except BaseException:
        # Best-effort wall restoration; RTC may have been partially written.
        set_wall(before['system_epoch'] + max(0, mono()-start))
        raise


def publish(result):
    fd, tmp = tempfile.mkstemp(prefix='.y2rtc-', dir=str(RESULT.parent))
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(result,f,sort_keys=True); f.write('\n'); f.flush(); os.fchmod(f.fileno(),0o644)
        os.replace(tmp,RESULT)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def main():
    if os.geteuid() != 0:
        raise SystemExit('RTC setup requires the existing root boot context')
    try:
        value = consume(ROOT)
        s = snapshot()
        compatible = Path('/proc/device-tree/compatible').read_bytes()
        applets = subprocess.check_output([BUSYBOX,'--list'], timeout=3, text=True)
        dev = Path('/dev/rtc0')
        preflight(s, compatible, applets, stat.S_ISCHR(dev.stat().st_mode) and os.access(dev,os.R_OK|os.W_OK))
        result = initialize(value)
    except Exception as exc:
        result = {'status':'refused-or-failed','error':str(exc)[:512],'after':snapshot(),
                  'note':'If a hardware write was attempted, RTC may have changed. Pet trust remains unchanged.'}
    publish(result)
    print('Y2SLAY_RTC_SETUP',result['status'],flush=True)
    return 0 if result['status']=='initialized-not-verified' else 1


if __name__ == '__main__':
    raise SystemExit(main())
