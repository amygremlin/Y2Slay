#!/usr/bin/env python3
"""Read-only, bounded suspend diagnostics. Never writes sysfs or arms an alarm."""
import os
from pathlib import Path
import re
import time


def read(path, limit=4096):
    try:
        with path.open('rb') as f:
            return f.read(limit).decode('ascii', 'replace').strip()
    except OSError:
        return None


def inventory(sysfs=Path('/sys'), proc=Path('/proc'), dev=Path('/dev'),
              clock=time.clock_gettime):
    power = sysfs/'power'
    # Do not read wakeup_count: kernel may block until pending wake events drain.
    # These are only interface presence/permission hints for this unprivileged user.
    boot = read(proc/'sys/kernel/random/boot_id')
    try:
        m1 = clock(time.CLOCK_MONOTONIC)
        b = clock(time.CLOCK_BOOTTIME)
        m2 = clock(time.CLOCK_MONOTONIC)
        timing = {'boottime':b,'monotonic_before':m1,'monotonic_after':m2}
    except (OSError, AttributeError, ValueError):
        timing = None
    watchdogs = {}
    for p in sorted((sysfs/'class/watchdog').glob('watchdog*'))[:16]:
        if re.fullmatch(r'watchdog[0-9]+',p.name):
            watchdogs[p.name] = {k:read(p/k) for k in ('identity','state','status','timeout','nowayout','bootstatus')}
    wake = {}
    for p in sorted((sysfs/'class/wakeup').glob('wakeup*'))[:64]:
        if re.fullmatch(r'wakeup[0-9]+',p.name):
            wake[p.name] = {k:read(p/k) for k in ('name','event_count','wakeup_count','active_count')}
    stats = {k:read(power/'suspend_stats'/k) for k in ('success','fail','failed_freeze','failed_prepare','failed_suspend','failed_suspend_late','failed_suspend_noirq','failed_resume','failed_resume_early','failed_resume_noirq','last_failed_dev','last_failed_errno','last_failed_step')}
    return {'schema':1,'boot_id':boot,'board':read(proc/'device-tree/compatible'),
            'clocks':timing,'state':read(power/'state'),'mem_sleep':read(power/'mem_sleep'),
            'pm_test':read(power/'pm_test'),'pm_wakeup_irq':read(power/'pm_wakeup_irq'),
            'wakeup_count_present':(power/'wakeup_count').is_file(),
            'state_writable_as_session_user':os.access(power/'state',os.W_OK),
            'watchdogs':watchdogs,'watchdog_nodes':[p.name for p in sorted(dev.glob('watchdog*'))[:16]],
            'wake_sources':wake,'suspend_stats':stats,'writes_performed':False}
