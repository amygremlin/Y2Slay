#!/usr/bin/env python3
"""Mac-side Codex client. One MTP session per transfer, no network."""
import argparse
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

ACTIONS = ('snapshot', 'system', 'usb', 'power', 'logs', 'self-test', 'media-test', 'display-test', 'screenshot')

def transfer(binary, mode, remote, local):
    return subprocess.run([str(binary), mode, remote, str(local)], timeout=20).returncode

def request(binary, action, timeout=60):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / 'exchange.json'
        if transfer(binary, 'get', 'session.json', p) != 0:
            raise RuntimeError('Cannot read session. Close OpenMTP, select MTP and open Developer Link on RG280V.')
        state = json.loads(p.read_text())
        token = state.get('session', '')
        if state.get('version') != 1 or state.get('active') is not True or not isinstance(token, str) or not re.fullmatch('[0-9a-f]{32}', token):
            raise RuntimeError('No active Developer Link session. Start one on the console.')
        rid = secrets.token_hex(16)
        p.write_text(json.dumps({'version': 1, 'session': token, 'id': rid, 'action': action}))
        if transfer(binary, 'put', 'request-' + token + '-' + rid + '.json', p) != 0:
            raise RuntimeError('USB request upload failed.')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            p.unlink(missing_ok=True)
            rc = transfer(binary, 'get', 'result-' + token + '-' + rid + '.json', p)
            if rc == 0:
                result = json.loads(p.read_text())
                if any(result.get(k) != v for k, v in {'version': 1, 'session': token, 'id': rid, 'action': action, 'ok': True}.items()):
                    raise RuntimeError('Result identity mismatch.')
                return result
            if rc != 4:
                raise RuntimeError('USB response transfer failed.')
            time.sleep(2)
        raise RuntimeError('No result. Session may have expired or MTP may cache device-side files. Reconnect USB and retry with a new session.')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=ACTIONS)
    p.add_argument('--output', type=Path, default=Path('y2dev-report.json'))
    p.add_argument('--transport', type=Path, default=Path(__file__).resolve().with_name('y2mtp'))
    a = p.parse_args()
    try:
        started = time.time()
        result = request(a.transport.resolve(), a.action)
        if a.action in ('power', 'snapshot'):
            result['host_capture'] = {'start_epoch': started, 'end_epoch': time.time()}
        # Never replace an existing host report implicitly.
        with a.output.open('x') as f:
            json.dump(result, f, indent=2); f.write('\n')
        print('Report saved:', a.output)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as e:
        p.exit(1, str(e) + '\n')

if __name__ == '__main__':
    main()
