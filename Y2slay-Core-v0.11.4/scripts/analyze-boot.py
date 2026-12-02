#!/usr/bin/env python3
"""Summarise real uptime markers; bootloader time is not measured here."""
import argparse, re, json
from pathlib import Path


def analyse(boot, shell):
    # fbv can emit terminal reset sequences immediately before a BEGIN marker.
    boot=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", boot)
    starts={}; services=[]
    for line in boot.splitlines():
        m=re.fullmatch(r'(BEGIN|END) (\d+(?:\.\d+)?) (\S+)',line.strip())
        if not m:continue
        action,stamp,name=m.groups();stamp=float(stamp)
        if action=='BEGIN':starts[name]=stamp
        elif name in starts:
            start=starts.pop(name)
            if stamp>=start:services.append({'service':name,'seconds':round(stamp-start,3)})
    phases=[]
    for label in ('SEED','INDEX'):
        m=re.search(label+r'_START (\d+(?:\.\d+)?) '+label+r'_END (\d+(?:\.\d+)?)',shell)
        if m and float(m[2])>=float(m[1]):phases.append({'phase':label.lower(),'seconds':round(float(m[2])-float(m[1]),3)})
    flip=re.search(r'FIRST_FLIP 0 uptime=(\d+(?:\.\d+)?)',shell)
    cache=re.search(r'CACHE_HIT ([01])',shell)
    splash=re.search(r'^SPLASH_DRAWN boot (\d+(?:\.\d+)?)$',boot,re.M)
    handoff=re.search(r'^BOOT_HANDOFF (retained|reset|unknown)$',boot,re.M)
    return {'splash_helper_success_uptime_s':float(splash[1]) if splash else None,
            'splash_handoff':handoff[1] if handoff else None,
            'splash_failed_attempts':len(re.findall(r'^SPLASH_FAILED boot$',boot,re.M)),
            'first_successful_flip_uptime_s':float(flip[1]) if flip else None,'launcher_cache_hit':bool(int(cache[1])) if cache else None,
            'services':sorted(services,key=lambda x:x['seconds'],reverse=True),'launcher_phases':phases,
            'note':'Kernel uptime only; first frame is not proof of responsiveness. Measure power-on to responsive Home separately.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('boot_log',type=Path);p.add_argument('shell_log',type=Path);a=p.parse_args()
    print(json.dumps(analyse(a.boot_log.read_text(errors='replace'),a.shell_log.read_text(errors='replace')),indent=2))
