#!/usr/bin/env python3
"""Prepare an explicit RTC initialization file, or compare two live USB reports.
Never enables pet RTC trust, writes an alarm directly, or suspends the device.
"""
import argparse
import datetime
import json
import math
from pathlib import Path
import re
import time


def create_request(path, boot_delay=60, now=None):
    if path.name != 'SET-RTC-ONCE.txt' or not 0 <= boot_delay <= 300:
        raise ValueError('Use SET-RTC-ONCE.txt and a delay of 0–300 seconds')
    t = datetime.datetime.fromtimestamp((time.time() if now is None else now)+boot_delay, datetime.timezone.utc)
    if not 2020 <= t.year <= 2037:
        raise ValueError('Host clock outside supported interval')
    with path.open('x') as f:
        f.write('SET-RTC '+t.strftime('%Y-%m-%dT%H:%M:%SZ')+'\n')
    return t.isoformat()


def number(v):
    if type(v) not in (int,float) or not math.isfinite(v):
        raise ValueError('Invalid numeric capture value')
    return v


def extract(report):
    if report.get('ok') is not True or report.get('action') not in ('power','snapshot'):
        raise ValueError('A successful live power/snapshot report is required')
    d = report['data']; s=d['rtc']; h=report['host_capture']
    start,end=number(h['start_epoch']),number(h['end_epoch'])
    if not 0 <= end-start <= 20:
        raise ValueError('Capture took too long or Mac clock changed; retry')
    bid=s['boot_id']
    if not isinstance(bid,str) or not re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',bid):
        raise ValueError('Missing boot identity')
    rtc,wall,up=map(number,(s['rtc_epoch'],s['system_epoch'],s['uptime_seconds']))
    if not 1577836800 <= rtc <= 2145916800 or not 0 <= up or abs(wall-rtc)>5:
        raise ValueError('RTC and system clock are not plausible and aligned')
    if not (s.get('rtc_name') or '').startswith('jz4740-rtc'):
        raise ValueError('Expected RTC driver not identified')
    if not start-90 <= rtc <= end+90:
        raise ValueError('RTC differs from host by more than the allowed initialization tolerance')
    return {'boot_id':bid,'start':start,'end':end,'rtc':rtc,'uptime':up,'hctosys':s.get('hctosys'),'setup':d.get('rtc_setup')}


def compare(before,after,confirmed_power_off=False):
    a,b=extract(before),extract(after)
    if not confirmed_power_off:
        raise ValueError('A real complete power-off of at least 60 seconds must be confirmed')
    if a['boot_id']==b['boot_id']:
        raise ValueError('Same kernel boot; no retention evidence')
    if b['setup'] is not None:
        raise ValueError('RTC setup ran during second boot; cannot establish retention')
    # The second boot must start well after the first capture, not just be a quick restart.
    if b['start']-b['uptime']-a['end']<60:
        raise ValueError('Insufficient powered-off interval evidence; repeat the controlled test')
    low=b['start']-a['end']; high=b['end']-a['start']; delta=b['rtc']-a['rtc']
    if not low-5 <= delta <= high+5:
        raise ValueError('RTC elapsed time disagrees with independent host measurements')
    return {'status':'retention-evidence-pass','rtc_elapsed_seconds':delta,'host_elapsed_bounds_seconds':[low,high],
            'after_hctosys':b['hctosys'],'pet_trust_changed':False,'alarm_wake_tested':False,
            'note':'One observed cold-boot interval only. Repeat before accepting RTC reliability; no suspend test performed.'}


def prepare_alarm(path, before, after, confirmed_power_off=False):
    if path.name != 'TEST-RTC-ALARM-ONCE.txt':
        raise ValueError('Use TEST-RTC-ALARM-ONCE.txt')
    compare(before, after, confirmed_power_off)
    with path.open('x') as f:
        f.write('TEST-AWAKE-ALARM\n')
    return 'Prepared one awake alarm test; disable pet before booting.'


def inspect_alarm(report):
    live = extract(report)
    raw = report['data'].get('rtc_alarm')
    if not isinstance(raw,str): raise ValueError('Missing alarm result')
    result = json.loads(raw)
    if result.get('status') != 'awake-alarm-evidence-pass' or result.get('cleanup') != 'confirmed-empty':
        raise ValueError('Alarm test failed or cleanup unverified: '+str(result)[:1024])
    before, after = result['before'], result['after']
    if before['boot_id'] != live['boot_id'] or after['boot_id'] != live['boot_id']:
        raise ValueError('Alarm result belongs to another boot')
    target, event, elapsed = result['alarm_epoch'], result['event'], number(result['elapsed_seconds'])
    if (type(target) is not int or target != before['rtc_epoch']+8 or type(event) is not int or
            event & 0xa0 != 0xa0 or event >> 8 == 0 or not 6 <= elapsed <= 14 or
            not target <= after['rtc_epoch'] <= target+5 or after['rtc_epoch'] > live['rtc'] or
            report['data']['rtc'].get('wakealarm') != ''):
        raise ValueError('Alarm evidence is inconsistent or another alarm is active')
    return {'status':'awake-alarm-evidence-pass','elapsed_seconds':elapsed,'alarm_epoch':target,
            'cleanup':'confirmed-empty','suspend_tested':False,'pet_trust_changed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__); sp=p.add_subparsers(dest='action',required=True)
    c=sp.add_parser('prepare'); c.add_argument('output',type=Path);c.add_argument('--boot-delay',type=int,default=60)
    c=sp.add_parser('compare');c.add_argument('before',type=Path);c.add_argument('after',type=Path);c.add_argument('--confirmed-power-off',action='store_true')
    c=sp.add_parser('prepare-alarm'); c.add_argument('before',type=Path); c.add_argument('after',type=Path); c.add_argument('output',type=Path); c.add_argument('--confirmed-power-off',action='store_true')
    c=sp.add_parser('inspect-alarm'); c.add_argument('report',type=Path)
    a=p.parse_args()
    try:
        if a.action=='prepare': print('Requested UTC:',create_request(a.output,a.boot_delay),'; copy promptly and boot at the requested time.')
        elif a.action=='prepare-alarm': print(prepare_alarm(a.output,json.loads(a.before.read_text()),json.loads(a.after.read_text()),a.confirmed_power_off))
        elif a.action=='inspect-alarm': print(json.dumps(inspect_alarm(json.loads(a.report.read_text())),indent=2))
        else: print(json.dumps(compare(json.loads(a.before.read_text()),json.loads(a.after.read_text()),a.confirmed_power_off),indent=2))
    except (OSError,ValueError,KeyError,TypeError,OverflowError) as e: p.exit(1,str(e)+'\n')
if __name__=='__main__':main()
