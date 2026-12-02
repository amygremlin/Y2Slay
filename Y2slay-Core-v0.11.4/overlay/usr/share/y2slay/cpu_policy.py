"""Read-only CPUFreq inventory and conservative, offline trial advice.
Never writes sysfs, changes permissions, or applies a governor/frequency.
"""
import math
import os
import re
from pathlib import Path

FIELDS = ('scaling_driver', 'scaling_governor', 'scaling_available_governors',
          'scaling_available_frequencies', 'scaling_min_freq', 'scaling_max_freq',
          'cpuinfo_min_freq', 'cpuinfo_max_freq', 'scaling_cur_freq',
          'cpuinfo_transition_latency', 'related_cpus', 'scaling_setspeed')
ADAPTIVE = ('schedutil', 'ondemand', 'conservative')
SLEEP_LABELS = ('watch', 'pocket-mp3', 'pocket-m4b')


def read(path):
    try:
        with path.open('r', encoding='ascii', errors='replace') as f:
            return f.read(4096).strip()
    except OSError:
        return ''


def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def positive_int(value):
    if isinstance(value, bool) or not re.fullmatch(r'[0-9]{1,10}', str(value)):
        return None
    v = int(value)
    return v if v > 0 else None


def inventory(sysfs=Path('/sys')):
    cpu = sysfs/'devices/system/cpu'
    paths = sorted(p for p in (cpu/'cpufreq').glob('policy*') if re.fullmatch(r'policy[0-9]+', p.name))
    if not paths:
        paths = sorted(p/'cpufreq' for p in cpu.glob('cpu[0-9]*') if re.fullmatch(r'cpu[0-9]+',p.name))
    policies = []
    seen = set()
    for p in paths:
        try:
            canonical = p.resolve(strict=True)
            if not canonical.is_dir() or canonical in seen:
                continue
        except (OSError, RuntimeError):
            continue
        seen.add(canonical)
        values = {k: read(p/k) for k in FIELDS}
        freqs = sorted(set(v for v in (positive_int(x) for x in values['scaling_available_frequencies'].split()) if v is not None))
        governors = sorted(set(x for x in values['scaling_available_governors'].split() if re.fullmatch(r'[a-zA-Z0-9_-]{1,32}', x)))
        policies.append(dict(path=str(p.relative_to(sysfs)), driver=values['scaling_driver'] or None,
                             governor=values['scaling_governor'] or None, governors=governors,
                             frequencies_khz=freqs, min_khz=positive_int(values['scaling_min_freq']),
                             max_khz=positive_int(values['scaling_max_freq']),
                             hardware_min_khz=positive_int(values['cpuinfo_min_freq']),
                             hardware_max_khz=positive_int(values['cpuinfo_max_freq']),
                             current_khz=positive_int(values['scaling_cur_freq']),
                             transition_latency_ns=positive_int(values['cpuinfo_transition_latency']),
                             related_cpus=values['related_cpus'],
                             requested_khz=positive_int(values['scaling_setspeed']),
                             setspeed_write_access_reported=os.access(str(p/'scaling_setspeed'), os.W_OK),
                             governor_write_access_reported=os.access(str(p/'scaling_governor'), os.W_OK)))
    return dict(schema=1, policies=policies, status='reported' if policies else 'unavailable',
                note='Access is advisory; no test writes performed. Frequencies are kernel-reported kHz, not measured clocks.')


def advice(metadata, rows, finished):
    """Gate *suggestions* on complete, comparable stock samples. Never infer safety from mean load."""
    label = metadata.get('label')
    out = dict(schema=1, label=label, action='retain-stock', candidate_governor=None,
               accepted_intervals=0, peak_interval_busy_pct=None, median_interval_busy_pct=None,
               reason='', required_checks=['audio continuity and seek', 'input and game timing',
                                            'pet attention and wake', 'measured battery discharge',
                                            'rollback on actual hardware'])
    def refuse(reason):
        out['reason'] = reason
        return out
    if label not in ('home',)+SLEEP_LABELS:
        return refuse('Gameplay, mixed or unknown workload: no CPU tuning suggested.')
    if finished.get('reason') != 'completed' or finished.get('samples') != len(rows):
        return refuse('Incomplete recording.')
    policies = metadata.get('capabilities', {}).get('cpu_policy', {}).get('policies', [])
    if len(policies) != 1:
        return refuse('Exactly one observed CPU policy is required; missing or multiple policies are not assumed.')
    p = policies[0]
    gov = p.get('governor')
    available = p.get('governors', [])
    lo, hi = positive_int(p.get('min_khz')), positive_int(p.get('max_khz'))
    hwlo, hwhi = positive_int(p.get('hardware_min_khz')), positive_int(p.get('hardware_max_khz'))
    if not p.get('driver') or not gov or gov not in available or None in (lo, hi, hwlo, hwhi) or not hwlo <= lo < hi <= hwhi:
        return refuse('Incomplete or constrained CPU policy bounds; no trial proposed.')
    interval = number(metadata.get('interval_seconds'))
    if interval is None or not 1 <= interval <= 120:
        return refuse('Missing recording interval.')
    # First measured interval and final interval may contain setup or wake.
    busy = []
    for prev, row in zip(rows[1:-2], rows[2:-1]):
        dt0, dt1 = number(prev.get('uptime_s')), number(row.get('uptime_s'))
        load = number(row.get('cpu_busy_pct'))
        freq = positive_int(row.get('cpu_freq_raw'))
        if dt0 is None or dt1 is None or not 0.8*interval <= dt1-dt0 <= 1.5*interval or load is None or not 0 <= load <= 100 or freq is None or not lo <= freq <= hi:
            return refuse('Invalid timing, CPU load or frequency sample in the interior of the recording.')
        for s in (prev, row):
            if s.get('cpu_governor') != gov or s.get('battery_status') != 'Discharging':
                return refuse('Governor changed or battery was not confirmed discharging.')
            if label in SLEEP_LABELS and (s.get('watchdog_state') != 'locked' or number(s.get('brightness_raw')) != 0):
                return refuse('Screen-off lease and zero brightness were not confirmed.')
            if label == 'home' and (s.get('watchdog_state') != 'awake' or number(s.get('brightness_raw')) is None or number(s.get('brightness_raw')) <= 0):
                return refuse('Visible Home conditions were not confirmed.')
        busy.append(load)
    out['accepted_intervals'] = len(busy)
    if len(busy) < 10:
        return refuse('At least ten stable interior intervals are required.')
    busy.sort()
    out['peak_interval_busy_pct'] = round(busy[-1],2)
    out['median_interval_busy_pct'] = round((busy[(len(busy)-1)//2]+busy[len(busy)//2])/2,2)
    if gov in ADAPTIVE:
        return refuse('An adaptive kernel governor is already active; do not add a competing controller.')
    if gov != 'performance':
        return refuse('Current governor is not performance; preserve the stock policy.')
    if label == 'pocket-m4b':
        return refuse('M4B is latency-sensitive; retain stock pending physical buffer and seek tests.')
    if busy[-1] > 40:
        return refuse('Observed interval load exceeds the conservative screening threshold; keep stock.')
    candidate = next((g for g in ADAPTIVE if g in available), None)
    if not candidate:
        return refuse('No supported adaptive governor reported.')
    if p.get('governor_write_access_reported') is not True:
        return refuse('Current user has no reported governor write access; do not grant privileges automatically.')
    out.update(action='review-governor-trial', candidate_governor=candidate,
               reason='Low interval-average load warrants a supervised governor-only trial, not an automatic change. Keep existing min/max limits; bursts and deadlines are not measured.')
    return out
