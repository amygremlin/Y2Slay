#!/usr/bin/env python3
"""Assess live USB evidence; produces no activation marker and never suspends."""
import argparse
import importlib.util
import json
from pathlib import Path
import re

spec=importlib.util.spec_from_file_location('rtc_check',Path(__file__).with_name('rtc-check.py'))
rtc=importlib.util.module_from_spec(spec);spec.loader.exec_module(rtc)


def probe(report):
    live=rtc.extract(report)
    p=report['data']['suspend_probe']
    if p.get('schema') != 1 or p.get('writes_performed') is not False or p.get('boot_id') != live['boot_id']:
        raise ValueError('Missing or mismatched suspend snapshot')
    if 'ylm,rg280v' not in (p.get('board') or '').split('\0'):
        raise ValueError('RG280V board not confirmed')
    return live,p


def timing(p):
    c=p['clocks']; m1,m2,b=map(rtc.number,(c['monotonic_before'],c['monotonic_after'],c['boottime']))
    if not 0<=m1<=m2 or m2-m1>0.1 or b<m1-0.01:
        raise ValueError('Invalid or imprecise paired clocks')
    return b-m2,b-m1


def counter(p,k):
    v=p['suspend_stats'].get(k)
    if not isinstance(v,str) or not re.fullmatch(r'[0-9]{1,20}',v):
        raise ValueError('Missing suspend counter: '+k)
    return int(v)


def readiness(before,after,alarm,confirmed_power_off=False):
    retention=rtc.compare(before,after,confirmed_power_off)
    irq=rtc.inspect_alarm(alarm)
    live,p=probe(alarm)
    # Require the awake IRQ capture to be no earlier than the retained-clock capture.
    if live['start']<rtc.extract(after)['start']:
        raise ValueError('Alarm capture predates retention test')
    blockers=[]
    if 'freeze' not in (p.get('state') or '').split(): blockers.append('suspend-to-idle interface not reported')
    if not p.get('wakeup_count_present'): blockers.append('wakeup_count interface missing')
    if p.get('pm_test') is not None and '[none]' not in p['pm_test'].split(): blockers.append('kernel PM test mode is not none')
    nodes=p.get('watchdog_nodes',[])
    known=p.get('watchdogs',{})
    if (nodes and not known) or any(re.fullmatch(r'watchdog[0-9]+',n) and n not in known for n in nodes):
        blockers.append('watchdog state unavailable')
    for name,w in p.get('watchdogs',{}).items():
        if w.get('state')!='inactive': blockers.append(name+' active or unknown; suspend behavior must be audited')
    if not p.get('wake_sources'): blockers.append('wake-source inventory unavailable')
    if alarm['data']['rtc'].get('wakeup')!='enabled': blockers.append('RTC wake capability no longer enabled')
    try: timing(p);counter(p,'success');counter(p,'fail')
    except (ValueError,KeyError,TypeError): blockers.append('sleep timing/counters unavailable')
    return {'status':'blocked' if blockers else 'candidate-for-engineering-review',
            'blockers':blockers,'retention':retention,'awake_alarm':irq,
            'boot_id':live['boot_id'],'candidate_state':'freeze',
            'physical_wake_and_watchdog_review_required':True,
            'suspend_authorized':False,'deep_sleep_authorized':False,'pet_trust_changed':False}


def compare_suspend(before,after):
    a,p=probe(before);b,q=probe(after)
    if a['boot_id']!=b['boot_id'] or b['start']<a['end']:
        raise ValueError('Need ordered captures from the same boot')
    xlo,xhi=timing(p);ylo,yhi=timing(q)
    low,high=ylo-xhi,yhi-xlo
    elapsed=b['end']-a['start']
    if low < -0.2 or high>elapsed+1:
        raise ValueError('Inconsistent sleep clock delta')
    success=counter(q,'success')-counter(p,'success');fail=counter(q,'fail')-counter(p,'fail')
    if success<0 or fail<0: raise ValueError('Suspend counters reset')
    observed=success==1 and fail==0 and low>=1
    return {'status':'one-suspend-observed' if observed else 'inconclusive',
            'sleep_seconds_bounds':[max(0,low),max(0,high)],'success_delta':success,'fail_delta':fail,
            'wake_irq_before':p.get('pm_wakeup_irq'),'wake_irq_after':q.get('pm_wakeup_irq'),
            'rtc_wake_verified':False,'deep_sleep_verified':False,'pet_trust_changed':False,
            'note':'Clock delta and kernel counters cannot alone establish wake source or suspend variant.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    c=sub.add_parser('readiness');c.add_argument('before',type=Path);c.add_argument('after',type=Path);c.add_argument('alarm',type=Path);c.add_argument('--confirmed-power-off',action='store_true')
    c=sub.add_parser('compare');c.add_argument('before',type=Path);c.add_argument('after',type=Path)
    a=parser.parse_args()
    try:
        before=json.loads(a.before.read_text());after=json.loads(a.after.read_text())
        result=readiness(before,after,json.loads(a.alarm.read_text()),a.confirmed_power_off) if a.action=='readiness' else compare_suspend(before,after)
        print(json.dumps(result,indent=2));return 0 if result['status'] in ('candidate-for-engineering-review','one-suspend-observed') else 1
    except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError) as e: parser.exit(1,str(e)+'\n')
if __name__=='__main__':raise SystemExit(main())
