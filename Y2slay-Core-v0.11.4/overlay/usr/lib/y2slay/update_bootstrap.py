#!/usr/bin/env python3
"""One-shot boot/health entry point. Never runs package-supplied code as root."""
import argparse,fcntl,json,os,re,sys,stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from update_engine import Engine,UpdateError,atomic_json,health,load_json,read_file,hash_file,no_links,MAX_TOTAL,sync_dir

ROOT=Path('/media/data/local/home/Y2slay')
RUN=Path('/run/y2slay-update')

def status(run,version,message,trial=False):
    run.mkdir(mode=0o755,parents=True,exist_ok=True);os.chmod(run,0o755)
    atomic_json(run/'status.json',{'version':version,'state':message,'trial':trial},0o644)

def apply_request(engine):
    path=engine.root/'Update-request.json'
    try:raw=read_file(path,4096)
    except FileNotFoundError:return None
    # Consume before installation so a power interruption cannot replay a
    # completed request or repeatedly attempt an invalid archive.
    used=engine.root/'Update-request.used.json'
    if used.is_symlink():raise UpdateError('Linked consumed request refused')
    os.replace(path,used);sync_dir(path.parent);request=load_json(raw)
    if request.get('format')!=1:raise UpdateError('Unknown update request format')
    if request.get('action')=='rollback':return engine.rollback()
    if request.get('action')!='install':raise UpdateError('Unknown update request action')
    filename=request.get('file');checksum=request.get('sha256')
    if not isinstance(filename,str) or len(filename)>120 or Path(filename).name!=filename or '\\' in filename or not filename.lower().endswith('.y2u') or any(ord(c)<32 for c in filename) or not re.fullmatch('[a-f0-9]{64}',str(checksum)):raise UpdateError('Invalid update request filename/hash')
    source=engine.root/'Updates'/filename
    no_links(source,engine.root)
    st=source.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>MAX_TOTAL or hash_file(source)!=checksum:raise UpdateError('Update archive changed after confirmation')
    return engine.stage(source)

def boot(root=ROOT,run=RUN,system=Path('/'),engine_factory=Engine):
    if not root.is_dir() or root.is_symlink():return
    engine=engine_factory(root,system)
    with (engine.store/'update.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        disabled=(root/'RECOVERY.txt').exists() or (root.parent/'.y2slay-recovery').exists() or (root/'DISABLE-FIRMWARE-UPDATES.txt').exists()
        try:
            if disabled:
                if (root/'DISABLE-FIRMWARE-UPDATES.txt').exists():engine.activate(run)
                status(run,engine.base['version'],'Built-in recovery firmware; updates disabled');return
            engine.reconcile();rejected=None
            try:apply_request(engine)
            except Exception as error:
                rejected=str(error);print('FIRMWARE_REQUEST_REJECTED',rejected,flush=True)
            entry=engine.activate(run)
            if rejected:status(run,entry['version'],'Update rejected: '+rejected,bool(engine.state().get('trial')))
            elif entry['slot'] is None:status(run,entry['version'],'Built-in firmware')
            print('FIRMWARE_BOOT',entry['version'],flush=True)
        except Exception as error:
            print('FIRMWARE_UPDATE_FAILED',str(error),flush=True)
            try:
                engine.rollback('Update activation failed')
                entry=engine.activate(run);status(run,entry['version'],'Update failed; previous firmware restored')
            except Exception:
                # Rootfs recovery is independent of writable slots and remains
                # bootable even if both slot metadata and archives are damaged.
                fallback={'format':1,'current':engine.base,'previous':None,'trial':None,'highwater':engine.base['version']}
                atomic_json(engine.state_path,fallback)
                status(run,engine.base['version'],'Update state failed; built-in recovery requested')
                from update_engine import atomic
                atomic(root/'RECOVERY.txt',b'Firmware update state could not recover; immutable recovery requested\n')

def main():
    p=argparse.ArgumentParser();p.add_argument('--boot',action='store_true');p.add_argument('--healthy',action='store_true');a=p.parse_args()
    if a.boot:
        if os.geteuid()!=0:raise SystemExit('Firmware boot selection requires init privileges')
        boot()
    elif a.healthy:
        try:
            first=float(read_file(Path('/run/y2slay/first-frame'),128).split()[0]);alive=float(read_file(Path('/run/y2slay/ui-alive'),128).split()[0]);now=float(Path('/proc/uptime').read_text().split()[0])
            if not (now-first>=15 and 0<=now-alive<=10 and alive>=first+15):raise ValueError('UI health not established')
        except (OSError,ValueError,IndexError):raise SystemExit('No recent healthy UI loop yet')
        try:health(ROOT,RUN)
        except (OSError,ValueError):raise SystemExit(1)
    else:p.error('Select a fixed boot or health operation')

if __name__=='__main__':main()
