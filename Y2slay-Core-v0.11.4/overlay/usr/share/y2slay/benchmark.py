#!/usr/bin/env python3
"""Opt-in, bounded, unprivileged RG280V measurements. Never write sysfs/procfs."""
import csv
import json
import os
import re
import signal
import stat
import sys
import tempfile
import time
from pathlib import Path
from cpu_policy import inventory, advice

LABELS = {'home', 'watch', 'pocket-mp3', 'pocket-m4b', 'gba', 'gb', 'gbc', 'rpg', 'mixed'}
INTERVAL = 60
FIELDS = ['uptime_s', 'cpu_total_ticks', 'cpu_idle_ticks', 'cpu_busy_pct', 'interrupts', 'context_switches', 'mem_available_kib', 'mem_free_kib', 'cpu_freq_raw', 'cpu_governor', 'battery_device', 'battery_status', 'capacity_raw', 'current_now_raw', 'voltage_now_raw', 'charge_now_raw', 'energy_now_raw', 'temperature_raw', 'brightness_raw', 'bl_power_raw', 'watchdog_state', 'pet_status_available']


def read(path, limit=4096):
    try:
        with path.open('r', encoding='ascii', errors='replace') as f:
            return f.read(limit).strip()
    except OSError:
        return ''


def config(path):
    # Marker is local user input, not a shell command. Never follow a symlink/FIFO.
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError('benchmark request must be a regular file')
        raw = f.read(129)
    if len(raw) > 128:
        raise ValueError('benchmark request too long')
    parts = raw.decode('ascii').split()
    if len(parts) != 2 or parts[0] not in LABELS or not re.fullmatch(r'[0-9]{1,3}', parts[1]):
        raise ValueError('expected LABEL MINUTES (5..240)')
    minutes = int(parts[1])
    if not 5 <= minutes <= 240:
        raise ValueError('duration must be 5..240 minutes')
    return parts[0], minutes


def int_or_none(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def sample(proc=Path('/proc'), sysfs=Path('/sys'), runtime=Path('/run/y2slay'), pet_runtime=None, previous=None):
    out = dict.fromkeys(FIELDS, '')
    upt = read(proc/'uptime').split()
    if upt:
        out['uptime_s'] = upt[0]
    for line in read(proc/'stat', 65536).splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == 'cpu':
            try:
                ticks = [int(v) for v in parts[1:9]]
                if len(ticks) < 4 or min(ticks) < 0:
                    continue
                total, idle = sum(ticks), ticks[3] + (ticks[4] if len(ticks)>4 else 0)
                out.update(cpu_total_ticks=total, cpu_idle_ticks=idle)
                if previous:
                    old_total = int_or_none(previous.get('cpu_total_ticks'))
                    old_idle = int_or_none(previous.get('cpu_idle_ticks'))
                    if old_total is not None and old_idle is not None:
                        dt, di = total-old_total, idle-old_idle
                        if dt > 0 and 0 <= di <= dt:
                            out['cpu_busy_pct'] = round(100.0*(dt-di)/dt, 2)
            except ValueError:
                pass
        elif parts[0] in ('intr', 'ctxt') and len(parts)>1:
            out['interrupts' if parts[0]=='intr' else 'context_switches'] = parts[1]
    for line in read(proc/'meminfo').splitlines():
        key, _, value = line.partition(':')
        if key in ('MemAvailable','MemFree') and value.split():
            out['mem_available_kib' if key=='MemAvailable' else 'mem_free_kib'] = value.split()[0]
    cpus = [sysfs/'devices/system/cpu/cpu0/cpufreq', sysfs/'devices/system/cpu/cpufreq/policy0']
    for cpu in cpus:
        if cpu.is_dir():
            out['cpu_freq_raw'] = read(cpu/'scaling_cur_freq') or read(cpu/'cpuinfo_cur_freq')
            out['cpu_governor'] = read(cpu/'scaling_governor')
            break
    for battery in sorted((sysfs/'class/power_supply').glob('*')):
        if read(battery/'type') == 'Battery':
            out['battery_device'] = battery.name
            out['battery_status'] = read(battery/'status')
            for name in ('capacity','current_now','voltage_now','charge_now','energy_now','temp'):
                out['temperature_raw' if name=='temp' else name+'_raw'] = read(battery/name)
            break
    for bl in sorted((sysfs/'class/backlight').glob('*')):
        if (bl/'brightness').is_file():
            out['brightness_raw'] = read(bl/'brightness')
            out['bl_power_raw'] = read(bl/'bl_power')
            break
    # Never collect a pet save, ROM name, media title or other private content.
    out['watchdog_state'] = (read(runtime/'power/state').split() or [''])[0]
    if pet_runtime:
        out['pet_status_available'] = int((pet_runtime/'status.txt').is_file())
    return out


def capabilities(sysfs=Path('/sys')):
    out = {}
    for cpu in (sysfs/'devices/system/cpu/cpu0/cpufreq', sysfs/'devices/system/cpu/cpufreq/policy0'):
        if cpu.is_dir():
            for name in ('scaling_available_frequencies','scaling_available_governors','scaling_min_freq','scaling_max_freq','cpuinfo_min_freq','cpuinfo_max_freq','scaling_driver'):
                out[name] = read(cpu/name)
            break
    out['cpu_policy'] = inventory(sysfs)
    out['sleep_states'] = read(sysfs/'power/state')
    out['mem_sleep'] = read(sysfs/'power/mem_sleep')
    out['cpuidle_states'] = [dict(name=read(p/'name'),desc=read(p/'desc')) for p in sorted((sysfs/'devices/system/cpu/cpu0/cpuidle').glob('state*'))]
    return out


def record(root, label, minutes, interval=INTERVAL, sleeper=time.sleep, monotonic=time.monotonic, sampler=sample, stop=lambda:False):
    folder = root/'Benchmarks'
    folder.mkdir(exist_ok=True)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('unsafe benchmark directory')
    run = Path(tempfile.mkdtemp(prefix=label+'-', dir=str(folder)))
    # Labels are self-reported; changing activity during the test invalidates comparisons.
    metadata = dict(schema=1, label=label, duration_minutes=minutes, interval_seconds=interval,
                    version='0.11.4', capabilities=capabilities(), note='Raw battery readings; missing values are blank. CPU busy is interval tick fraction, not energy or suspend duty cycle.')
    (run/'info.json').write_text(json.dumps(metadata, indent=2)+'\n')
    marker = root/'BENCHMARK.txt'
    start = monotonic(); end = start+60*minutes; previous = None
    reason = 'completed'; count = 0; rows = []
    try:
        with (run/'samples.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS); writer.writeheader(); f.flush()
            while count <= (60*minutes)//interval:
                if stop() or not marker.is_file():
                    reason = 'stopped'; break
                row = sampler(previous=previous); writer.writerow(row); f.flush()
                previous = row; count += 1; rows.append(row)
                if monotonic() >= end or count > (60*minutes)//interval:
                    break
                # No catch-up burst after a delayed wake; use at most one sample per interval.
                deadline = min(end, monotonic()+interval)
                while not stop() and monotonic() < deadline:
                    sleeper(max(0, deadline-monotonic()))
                if stop():
                    reason = 'stopped'; break
    except InterruptedError:
        reason = 'stopped'
    except BaseException:
        reason = 'error'; raise
    finally:
        finished = dict(reason=reason, samples=count)
        (run/'finished.json').write_text(json.dumps(finished,indent=2)+'\n')
        (run/'cpu-advice.json').write_text(json.dumps(advice(metadata, rows, finished),indent=2)+'\n')
    return run


def main():
    if len(sys.argv) not in (2,4):
        raise SystemExit('usage: benchmark.py ROOT [CONTROL_DIR OWNER_PID]')
    root=Path(sys.argv[1]); marker=root/'BENCHMARK.txt'
    control=Path(sys.argv[2]) if len(sys.argv)==4 else None
    owner=int(sys.argv[3]) if control is not None else None
    stopped=[False]
    def on_signal(*args):
        stopped[0]=True
        # Interrupt the sleep (Python may otherwise restart it until deadline).
        raise InterruptedError('benchmark stopped')
    signal.signal(signal.SIGTERM,on_signal); signal.signal(signal.SIGINT,on_signal)
    try:
        label,minutes=config(marker)
        pet=Path(os.environ.get('Y2SLAY_PET_RUNTIME','/tmp/y2slay-pet-'+str(os.getuid())))
        run=record(root,label,minutes,sampler=lambda **kw:sample(pet_runtime=pet,**kw),stop=lambda:stopped[0] or (control is not None and (not control.is_dir() or os.getppid()!=owner)))
        print('BENCHMARK_COMPLETE',run.name,flush=True)
    except InterruptedError:
        print('BENCHMARK_INTERRUPTED',flush=True)
    except (OSError, ValueError, UnicodeError) as exc:
        print('BENCHMARK_REFUSED',exc,flush=True)

if __name__=='__main__':
    main()
