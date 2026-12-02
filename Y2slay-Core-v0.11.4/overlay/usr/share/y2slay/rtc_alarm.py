#!/usr/bin/env python3
"""One-shot awake RTC interrupt test. Never suspends or modifies either clock."""
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import struct
import sys
import time

# Python -I excludes script directory; import only from immutable system path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rtc_setup as rtc

REQUEST = 'TEST-RTC-ALARM-ONCE.txt'
PAYLOAD = b'TEST-AWAKE-ALARM\n'
RESULT = Path('/var/run/y2slay-rtc-alarm.json')
BLOCKERS = ('RECOVERY.txt', '../.y2slay-recovery', 'RTC-VERIFIED.txt',
            'ENABLE-POKEMON-PET.txt', 'SET-RTC-ONCE.txt')
DELAY = 8
TIMEOUT = 14


def consume(root):
    fd = rtc.open_directory(root)
    try:
        if any(rtc.present(fd, name) for name in BLOCKERS):
            raise ValueError('Disable pet and RTC trust; no recovery or clock setup during alarm test')
        with os.fdopen(os.open(REQUEST, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), 'rb') as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or f.read(64) != PAYLOAD:
                raise ValueError('Invalid alarm request')
            current = os.stat(REQUEST, dir_fd=fd, follow_symlinks=False)
            if (st.st_dev, st.st_ino) != (current.st_dev, current.st_ino):
                raise ValueError('Request replaced')
            os.unlink(REQUEST, dir_fd=fd)
            os.fsync(fd)
    finally:
        os.close(fd)


def preflight(s, compatible, setup_present, device_ok):
    if b'ylm,rg280v' not in compatible.split(b'\0') or not (s.get('rtc_name') or '').startswith('jz4740-rtc'):
        raise ValueError('Unexpected board or RTC driver')
    if setup_present or not device_ok or s.get('wakealarm') != '' or s.get('wakeup') != 'enabled':
        raise ValueError('Requires a separate boot, accessible RTC, enabled wake capability and no existing alarm')
    a, b = s.get('rtc_epoch'), s.get('system_epoch')
    if type(a) is not int or type(b) is not int or not rtc.MIN <= a <= rtc.MAX - TIMEOUT or abs(a-b)>5:
        raise ValueError('RTC and system clock must be initialized and aligned')
    if not re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', s.get('boot_id') or ''):
        raise ValueError('Missing boot ID')


class Device:
    def __init__(self, fd):
        self.fd = fd
        self.poller = select.poll()
        self.poller.register(fd, select.POLLIN)
    def sample(self): return rtc.snapshot()
    def alarm(self): return rtc.text(rtc.RTC/'wakealarm')
    def set_alarm(self, n):
        with (rtc.RTC/'wakealarm').open('w') as f:
            f.write(str(n)+'\n')
    def event(self, seconds):
        events = self.poller.poll(max(0, int(seconds*1000)))
        if not events: return None
        if events[0][1] & (select.POLLERR | select.POLLHUP | select.POLLNVAL):
            raise OSError('RTC poll error')
        try: data = os.read(self.fd, struct.calcsize('@L'))
        except BlockingIOError: return None
        if len(data) != struct.calcsize('@L'): raise OSError('Short RTC event')
        return struct.unpack('@L', data)[0]


def run_trial(dev, mono=time.monotonic):
    before = dev.sample()
    result = {'status':'failed', 'before':before, 'suspend_tested':False, 'pet_trust_changed':False,
              'cleanup':'not-needed', 'alarm_epoch':None, 'event':None}
    target = None
    attempted = False
    try:
        if dev.alarm() != '': raise ValueError('Alarm no longer empty')
        # A queued event is ambiguous; do not consume it and pretend it was ours.
        if dev.event(0) is not None: raise ValueError('Stale RTC event before arm')
        target = before['rtc_epoch'] + DELAY
        result['alarm_epoch'] = target
        start = mono()
        attempted = True
        dev.set_alarm(target)
        if dev.alarm() != str(target): raise RuntimeError('Alarm readback mismatch')
        deadline = start + TIMEOUT
        for _ in range(32):  # Bounded even if unexpected periodic IRQs flood the device.
            remaining = deadline - mono()
            if remaining <= 0: break
            event = dev.event(remaining)
            if event is None: break
            # Linux rtc-dev read: low byte flags, upper bits interrupt count.
            if event & 0xA0 != 0xA0 or event >> 8 == 0: continue
            after = dev.sample()
            elapsed = mono()-start
            result.update(event=event, elapsed_seconds=elapsed, after=after)
            if (after.get('boot_id') != before.get('boot_id') or not DELAY-2 <= elapsed <= TIMEOUT or
                    type(after.get('rtc_epoch')) is not int or not target <= after['rtc_epoch'] <= target+5 or
                    type(after.get('system_epoch')) is not int or abs(after['system_epoch']-after['rtc_epoch'])>5):
                raise RuntimeError('Alarm IRQ timing or clock identity mismatch')
            result['status'] = 'awake-alarm-evidence-pass'
            break
        else: raise RuntimeError('Too many RTC events')
        if result['status'] != 'awake-alarm-evidence-pass': raise RuntimeError('No matching alarm interrupt before deadline')
    except (Exception, KeyboardInterrupt) as exc:
        result['error'] = str(exc)[:512] or 'Interrupted'
    finally:
        if attempted:
            try:
                current = dev.alarm()
                if current == str(target): dev.set_alarm(0)
                elif current != '': raise RuntimeError('Alarm ownership changed or unreadable; left untouched')
                if dev.alarm() != '': raise RuntimeError('Alarm did not clear')
                result['cleanup'] = 'confirmed-empty'
            except Exception as exc:
                result['cleanup'] = 'unverified'
                result['cleanup_error'] = str(exc)[:512]
                result['status'] = 'failed'
    return result


def main():
    if os.geteuid() != 0: raise SystemExit('Requires existing root boot context')
    # SIGTERM follows the same bounded cleanup path as Ctrl-C.
    def stop(*_): raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, stop)
    try:
        consume(rtc.ROOT)
        p = Path('/dev/rtc0')
        preflight(rtc.snapshot(), Path('/proc/device-tree/compatible').read_bytes(),
                  rtc.RESULT.exists(), stat.S_ISCHR(p.stat().st_mode))
        fd = os.open(str(p), os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try: result = run_trial(Device(fd))
        finally: os.close(fd)
    except (Exception, KeyboardInterrupt) as exc:
        result = {'status':'refused-or-failed','error':str(exc)[:512] or 'Interrupted',
                  'suspend_tested':False,'pet_trust_changed':False}
    # Reuse the existing atomic root-owned result publishing logic.
    rtc.RESULT = RESULT
    rtc.publish(result)
    print('Y2SLAY_RTC_ALARM', result['status'], flush=True)
    return 0 if result['status']=='awake-alarm-evidence-pass' else 1


if __name__ == '__main__': raise SystemExit(main())
