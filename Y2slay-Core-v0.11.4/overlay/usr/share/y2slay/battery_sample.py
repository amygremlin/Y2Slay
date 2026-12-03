"""Read-only battery calibration evidence, collected only by Developer Link."""
from pathlib import Path


def read(path):
    try:
        return path.read_text().strip()[:128]
    except (OSError, UnicodeError):
        return None


def integer(path, lo, hi):
    try:
        n = int(read(path))
        return n if lo <= n <= hi else None
    except (ValueError, TypeError):
        return None


def counter_capacity(d):
    for counter in ('charge','energy'):
        now=integer(d/(counter+'_now'),0,20000000)
        full=integer(d/(counter+'_full'),1,20000000)
        if now is not None and full is not None and now<=full:
            return now*100//full,counter+' counters'
    return None,None


def sample(sysroot=Path('/sys'), proc=Path('/proc')):
    base = sysroot / 'class/power_supply'
    candidates = sorted(base.glob('*'))
    def battery(p):
        kind = read(p/'type')
        known = (p.name == 'battery' or p.name.startswith(('BAT', 'jz-battery',
                 'jz4770-battery', 'jz4740-battery')) or
                 (p.name.startswith('axp') and p.name.endswith('-battery')))
        return kind == 'Battery' or (kind in (None, '', 'Unknown') and known)
    batteries = [p for p in candidates if battery(p)]
    d = next((p for p in batteries if integer(p/'capacity',0,100) is not None or counter_capacity(p)[0] is not None),
             next((p for p in batteries if integer(p/'voltage_now',2500000,5000000) is not None),batteries[0] if batteries else base/'jz-battery'))
    def measure(key, lo, hi):
        return integer(d/key, lo, hi)
    # Do not infer charge from voltage, or assume an absent charger status.
    status = read(d/'status')
    if status not in ('Charging', 'Discharging', 'Not charging', 'Full'):
        status = None
    cpu = sysroot/'devices/system/cpu/cpu0/cpufreq/scaling_cur_freq'
    uptime = read(proc/'uptime')
    try:
        uptime = float(uptime.split()[0])
        if not 0 <= uptime < 1e10:
            uptime = None
    except (AttributeError, ValueError, IndexError):
        uptime = None
    capacity=measure('capacity',0,100);source='capacity' if capacity is not None else None
    if capacity is None:capacity,source=counter_capacity(d)
    return {'schema': 1, 'boot_id': read(proc/'sys/kernel/random/boot_id'), 'uptime_s': uptime,
            'available_supplies': [{'name': p.name, 'type': read(p/'type'),
                                    'voltage_uv': integer(p/'voltage_now',2500000,5000000),
                                    'capacity_percent': integer(p/'capacity',0,100)} for p in candidates],
            'supply': d.name if d.exists() else None, 'voltage_uv': measure('voltage_now',2500000,5000000),
            'capacity_percent': capacity, 'capacity_source':source, 'status': status,
            'voltage_min_design_uv':measure('voltage_min_design',2500000,5000000),
            'voltage_max_design_uv':measure('voltage_max_design',2500000,5000000),
            'usb_charger_online':integer(base/'usb-charger/online',0,1),
            'current_ua': measure('current_now',-10000000,10000000),
            'charge_now_uah': measure('charge_now',0,100000000),
            'charge_full_uah': measure('charge_full',1,100000000),
            'cpu_khz': integer(cpu,1,10000000),
            'brightness': integer(sysroot/'class/backlight/backlight/brightness',0,100000)}
