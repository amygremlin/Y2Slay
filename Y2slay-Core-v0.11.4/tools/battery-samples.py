#!/usr/bin/env python3
"""Export Developer Link power/snapshot reports as a calibration evidence CSV.
No percentage estimation, no hardware writes, no claim of a calibrated curve.
"""
import argparse
import csv
import json
from pathlib import Path
import math
import uuid

FIELDS = ('boot_id','uptime_s','supply','voltage_uv','capacity_percent','status','current_ua','charge_now_uah','charge_full_uah','cpu_khz','brightness')


def collect(paths):
    rows = {}
    for p in paths:
        value = json.loads(p.read_text())
        s = value.get('data', {}).get('battery_sample')
        if value.get('ok') is not True or value.get('action') not in ('power','snapshot') or not isinstance(s,dict) or s.get('schema') != 1:
            raise ValueError(f'{p}: missing battery evidence')
        try:
            boot = str(uuid.UUID(s['boot_id']))
            t, v = s['uptime_s'], s['voltage_uv']
            if type(t) not in (int,float) or not math.isfinite(t) or not 0 <= t < 1e10 or type(v) is not int or not 2500000 <= v <= 5000000:
                raise ValueError('invalid time or voltage')
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            raise ValueError(f'{p}: invalid boot, time or voltage') from e
        row = {k:s.get(k) for k in FIELDS}; row['boot_id'] = boot
        key = (boot,t)
        if key in rows and rows[key] != row:
            raise ValueError(f'{p}: conflicting duplicate sample')
        rows[key] = row
    return [rows[k] for k in sorted(rows)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reports',nargs='+',type=Path);p.add_argument('-o','--output',required=True,type=Path)
    a=p.parse_args()
    try:
        rows=collect(a.reports)
        with a.output.open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    except (OSError, ValueError, TypeError) as e:
        p.exit(1,f'{e}\n')
    print(f'{len(rows)} samples exported; no battery percentage inferred.')


if __name__=='__main__':main()
