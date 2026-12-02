#!/usr/bin/env python3
"""Opt-in, unprivileged USB/MTP diagnostic mailbox. Never executes request text; fixed tests only."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile
import time

VERSION = 1
LIFETIME = 600
MAX_REQUESTS = 12
MAX_READ = 32768
ACTIONS = ('snapshot', 'system', 'usb', 'power', 'logs', 'self-test', 'media-test', 'display-test', 'screenshot')
TOKEN = re.compile(r'[0-9a-f]{32}\Z')


def safe_read(path, limit=MAX_READ, tail=False):
    try:
        fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            if tail and st.st_size > limit:
                f.seek(-limit, 2)
            return f.read(limit).decode('utf-8', 'replace')
    except OSError:
        return None


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(prefix='.dev-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(value, f, ensure_ascii=True, indent=2)
            f.write('\n')
        os.replace(name, str(path))
    finally:
        if os.path.exists(name):
            os.unlink(name)


def owner_identity(pid):
    # Start ticks prevent PID reuse from extending the session.
    s = safe_read(Path('/proc') / str(pid) / 'stat', 4096)
    try:
        fields = s[s.rindex(')') + 2:].split()
        return fields[19] if fields[0] != 'Z' else None
    except (TypeError, ValueError, IndexError, AttributeError):
        return None


def diagnostics(root, action):
    groups = {}
    if action in ('self-test','media-test','display-test','screenshot'):
        from console_tests import run
        return {'console_test':run(root,action)}
    if action in ('snapshot', 'system'):
        groups['system'] = {p: safe_read(Path(p)) for p in (
            '/proc/uptime', '/proc/meminfo', '/proc/cpuinfo', '/proc/mounts', '/proc/version')}
        try:
            v = os.statvfs(str(root))
            groups['storage'] = {'total_bytes': v.f_blocks * v.f_frsize,
                                 'available_bytes': v.f_bavail * v.f_frsize}
        except OSError:
            groups['storage'] = None
        groups['system']['launcher_code_version'] = safe_read(root / '.launcher-code-version', 64)
    if action in ('snapshot', 'usb'):
        usb = {'/proc/modules': safe_read(Path('/proc/modules'))}
        patterns = ('/sys/class/android_usb/*/state', '/sys/class/android_usb/*/functions',
                    '/sys/class/udc/*/state', '/sys/class/udc/*/current_speed',
                    '/sys/kernel/config/usb_gadget/*/UDC')
        import glob
        for pattern in patterns:
            for p in sorted(glob.glob(pattern))[:16]:
                usb[p] = safe_read(Path(p), 1024)
        groups['usb'] = usb
    if action in ('snapshot', 'power'):
        from battery_sample import sample as battery_sample
        groups['battery_sample'] = battery_sample()
        from cpu_policy import inventory
        from rtc_setup import snapshot
        from suspend_probe import inventory as suspend_inventory
        groups['rtc'] = snapshot()
        groups['suspend_probe'] = suspend_inventory()
        groups['rtc_setup'] = safe_read(Path('/var/run/y2slay-rtc-setup.json'))
        groups['rtc_alarm'] = safe_read(Path('/var/run/y2slay-rtc-alarm.json'))
        groups['cpu_policy'] = inventory()
        groups['power'] = {'display_state':safe_read(Path('/run/y2slay/power/state')), 'physical_button_lease':safe_read(Path('/run/y2slay/power/button-locked')), 'power_input_log':safe_read(Path('/run/y2slay/power/input.log')), 'report': safe_read(root / 'Power-clock-report.txt'),
                           'state': safe_read(Path('/sys/power/state')),
                           'mem_sleep': safe_read(Path('/sys/power/mem_sleep'))}
        import glob
        for pattern in ('/sys/class/power_supply/*/capacity', '/sys/class/power_supply/*/status',
                        '/sys/class/backlight/*/brightness', '/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq'):
            for p in sorted(glob.glob(pattern))[:16]:
                groups['power'][p] = safe_read(Path(p), 1024)
    if action in ('snapshot', 'logs'):
        paths = (root.parent / 'Y2slay-boot-report.txt', root.parent / 'Y2slay-diagnostic.txt',
                 root.parent / 'y2slay-session.log', root.parent / 'y2slay-pet.log',
                 root / 'game-result.txt',root/'Last-session-report.txt',root/'Power-details.json')
        groups['logs'] = {p.name: safe_read(p, tail=True) for p in paths}
    return groups


def validate_request(path, token):
    text = safe_read(path, 2049)
    if text is None or len(text) > 2048:
        return None
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or set(data) != {'version', 'session', 'id', 'action'}:
            return None
        if data['version'] != VERSION or data['session'] != token:
            return None
        rid = data['id']
        if not isinstance(rid, str) or not TOKEN.fullmatch(rid):
            return None
        if path.name != 'request-' + token + '-' + rid + '.json':
            return None
        if data['action'] not in ACTIONS:
            return None
        return data
    except (ValueError, TypeError):
        return None


def serve(root, control, pid, identity, token, lifetime=LIFETIME):
    box = root / 'DeveloperLink'
    start = time.monotonic()
    seen = set()
    reason = 'expired'
    try:
        while time.monotonic() - start < lifetime and len(seen) < MAX_REQUESTS:
            if (control / 'stop').exists() or owner_identity(pid) != identity:
                reason = 'closed'
                break
            if box.is_symlink() or not box.is_dir():
                reason = 'mailbox unavailable'
                break
            # Ignore stale and incomplete transfers; no command strings or path arguments.
            for path in sorted(box.glob('request-' + token + '-*.json'))[:MAX_REQUESTS * 4]:
                if (control / 'stop').exists() or owner_identity(pid) != identity:
                    reason = 'closed'
                    break
                req = validate_request(path, token)
                if req is None or req['id'] in seen:
                    continue
                rid = req['id']
                value = {'version': VERSION, 'session': token, 'id': rid, 'action': req['action'],
                         'ok': True, 'data': diagnostics(root, req['action'])}
                if (control / 'stop').exists() or owner_identity(pid) != identity:
                    break
                atomic_json(box / ('result-' + token + '-' + rid + '.json'), value)
                seen.add(rid)
                if len(seen) >= MAX_REQUESTS:
                    reason = 'request limit'
                    break
            time.sleep(1)
    finally:
        try:
            if box.is_dir() and not box.is_symlink():
                state = box / 'session.json'
                old = json.loads(safe_read(state, 2048) or '{}')
                if old.get('session') == token:
                    atomic_json(state, {'version': VERSION, 'session': token, 'active': False, 'reason': reason})
        finally:
            for p in (control / 'stop',):
                try: p.unlink()
                except FileNotFoundError: pass
            control.rmdir()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=('start', 'stop', 'serve'))
    ap.add_argument('root', type=Path)
    ap.add_argument('pid', type=int)
    ap.add_argument('identity', nargs='?')
    ap.add_argument('token', nargs='?')
    a = ap.parse_args()
    # UI invokes us as od; refuse root even in developer mode.
    if os.geteuid() == 0 or a.pid <= 1:
        return 1
    control = Path('/tmp/y2slay-dev-{}-{}'.format(os.getuid(), a.pid))
    if a.mode == 'stop':
        if control.is_dir() and not control.is_symlink():
            (control / 'stop').touch()
        return 0
    if a.mode == 'serve':
        if not a.token or not TOKEN.fullmatch(a.token) or not a.identity:
            return 1
        serve(a.root, control, a.pid, a.identity, a.token)
        return 0
    identity = owner_identity(a.pid)
    if identity is None:
        return 1
    box = a.root / 'DeveloperLink'
    token = secrets.token_hex(16)
    try:
        control.mkdir(mode=0o700)
    except FileExistsError:
        return 1
    try:
        box.mkdir(exist_ok=True)
        if box.is_symlink() or not box.is_dir():
            raise ValueError('unsafe mailbox')
        atomic_json(box / 'session.json', {'version': VERSION, 'session': token, 'active': True,
                    'seconds': LIFETIME, 'max_requests': MAX_REQUESTS, 'actions': ACTIONS})
        subprocess.Popen([sys.executable, __file__, 'serve', str(a.root), str(a.pid), identity, token],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except Exception:
        try:
            if box.is_dir() and not box.is_symlink():
                atomic_json(box / 'session.json', {'version': VERSION, 'session': token, 'active': False, 'reason': 'start failed'})
        except OSError:
            pass
        control.rmdir()
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
