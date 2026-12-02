#!/usr/bin/env python3
"""On-demand read-only hardware evidence, not a power-consumption measurement."""
import json,sys
from pathlib import Path
from battery_sample import sample,read
from recovery import atomic_write,check_root,check_regular_or_missing

def report(sysroot=Path('/sys'),proc=Path('/proc')):
    b=sample(sysroot,proc);cpu=sysroot/'devices/system/cpu/cpu0/cpufreq'
    rows=['Battery: '+(str(b['capacity_percent'])+'%' if b['capacity_percent'] is not None else 'percentage not reported'),
          'Voltage: '+('%.3f V'%(b['voltage_uv']/1000000) if b['voltage_uv'] is not None else 'not reported'),
          'Charge status: '+str(b['status'] or 'not reported'),
          'CPU: '+str(read(cpu/'scaling_cur_freq') or 'unavailable')+' kHz',
          'Governor: '+str(read(cpu/'scaling_governor') or 'unavailable'),
          'Sleep states: '+str(read(sysroot/'power/state') or 'unavailable'),
          'Read-only; no suspend or clock changes']
    return rows,{'battery':b,'cpu_governor':read(cpu/'scaling_governor'),'sleep_states':read(sysroot/'power/state'),'hardware_power_test':'NOT PERFORMED; read-only snapshot'}
if __name__=='__main__':
    rows,data=report()
    if len(sys.argv)==3 and sys.argv[1]=='--export':
        root=Path(sys.argv[2]);check_root(root);dest=root/'Power-details.json';check_regular_or_missing(dest);atomic_write(dest,(json.dumps(data,indent=2)+'\n').encode())
    else:print('\n'.join(rows))
