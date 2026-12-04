#!/usr/bin/env python3
"""Unprivileged, one-shot update catalog/preparation for the physical UI."""
import argparse,fcntl,json,os,re,shutil,stat,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from update_engine import UpdateError,atomic,atomic_json,hash_file,inspect_package,load_json,read_file,version
from pet_install import Installer,inspect as inspect_pet

LIB=Path(__file__).resolve().parent
SHARE=Path('/usr/share/y2slay')
ROOT=Path('/media/data/local/home/Y2slay')

def field(value):return ''.join(c if ord(c)>=32 and ord(c)!=127 else ' ' for c in str(value))[:240]

def publish(ipc,name,rows):
    atomic(ipc/name,(''.join('\t'.join(field(v) for v in row)+'\n' for row in rows)).encode())

def check_root(root,ipc):
    for p in (root,ipc):
        st=p.lstat()
        if not stat.S_ISDIR(st.st_mode) or p.is_symlink() or st.st_uid!=os.getuid():raise UpdateError('User update directory unavailable')
    if ipc.stat().st_mode&0o077:raise UpdateError('Update IPC is not private')
    directory=root/'Updates'
    if directory.is_symlink():raise UpdateError('Linked Updates folder refused')
    directory.mkdir(exist_ok=True);return directory

def scan(root,ipc,share=SHARE,library=LIB,run=Path('/run/y2slay-update')):
    directory=check_root(root,ipc)
    try:release=load_json(read_file(share/'RELEASE.json',8192))
    except (OSError,ValueError):release={'version':'1.0.0','channel':'candidate'}
    rows=[('version',release.get('version','Unknown'),release.get('channel','candidate'))]
    try:
        state=load_json(read_file(run/'status.json',4096));rows.append(('status',state.get('state','')))
        if state.get('can_rollback'):rows.append(('rollback','previous',state.get('previous_version','previous')))
    except (OSError,ValueError):pass
    try:
        report=load_json(read_file(root/'Pet-install-report.json',8192));rows.append(('pet-status',('Installed ' if report.get('installed') else 'Pet install failed: ')+str(report.get('version',report.get('error','unknown')))))
    except (OSError,ValueError):pass
    try:
        current=load_json(read_file(root/'PokemonPet/core-package.json',8192));rows.append(('pet-version',current.get('pet_version','Unknown'),current.get('release','')))
    except (OSError,ValueError):pass
    paths=sorted((p for p in directory.iterdir() if p.name.lower().endswith(('.y2u','.zip','.tar.gz','.tgz'))),key=lambda p:p.name.casefold())[:16]
    for p in paths:
        try:
            if p.is_symlink() or not p.is_file() or len(p.name)>120 or any(ord(c)<32 or ord(c)==127 for c in p.name):raise UpdateError('Unsafe update filename')
            if p.suffix.lower()=='.y2u':
                m,_,_=inspect_package(p,root,library/'update-verify',library/'update-public.pem',ipc);rows.append(('core',p.name,m['version'],m['channel']))
            else:
                m,_,_=inspect_pet(p);rows.append(('pet',p.name,m['pet_version'],m.get('release','supplied package')))
        except Exception as e:rows.append(('error',p.name,str(e)))
    publish(ipc,'firmware-catalog',rows)
    return rows

def prepare(root,ipc,filename,kind,library=LIB):
    directory=check_root(root,ipc)
    if Path(filename).name!=filename or '\\' in filename or len(filename)>120:raise UpdateError('Invalid selected filename')
    package=directory/filename
    if kind=='core':
        m,_,_=inspect_package(package,root,library/'update-verify',library/'update-public.pem',ipc)
        with zipfile.ZipFile(package) as z:
            for e in m['files']:
                import hashlib
                h=hashlib.sha256();n=0
                with z.open('payload/'+e['path']) as f:
                    for block in iter(lambda:f.read(65536),b''):
                        n+=len(block)
                        if n>e['size']:raise UpdateError('Payload expanded beyond signed size')
                        h.update(block)
                if n!=e['size'] or h.hexdigest()!=e['sha256']:raise UpdateError('Update payload integrity failed')
        atomic_json(root/'Update-request.json',{'format':1,'action':'install','file':filename,'sha256':hash_file(package)})
        return 'Verified '+m['version']+'. Restart to install; personal files stay.'
    if kind=='pet':
        m=Installer(root).prepare(package)
        return 'Prepared pet '+m['pet_version']+'. Restart to validate and install.'
    raise UpdateError('Unsupported package kind')

def action(root,ipc,operation):
    check_root(root,ipc)
    if operation=='rollback':
        atomic_json(root/'Update-request.json',{'format':1,'action':'rollback'});return 'Rollback requested. Restart to restore previous Core.'
    if operation=='cancel':
        (root/'Update-request.json').unlink(missing_ok=True)
        installer=Installer(root)
        try:pending=installer.pending()
        except FileNotFoundError:return 'Staged firmware request cancelled.'
        stage=installer.store/pending['stage'];installer.check_stage(stage);shutil.rmtree(stage);(installer.store/'pending.json').unlink()
        return 'Staged firmware and pet requests cancelled.'
    raise UpdateError('Unknown update action')

def main():
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['scan','core','pet','rollback','cancel']);p.add_argument('root',type=Path);p.add_argument('ipc',type=Path);p.add_argument('filename',nargs='?');a=p.parse_args()
    try:
        check_root(a.root,a.ipc)
        with (a.ipc/'firmware-job.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if a.operation=='scan':scan(a.root,a.ipc);return
            message=prepare(a.root,a.ipc,a.filename,a.operation) if a.operation in ('core','pet') else action(a.root,a.ipc,a.operation)
            publish(a.ipc,'firmware-result',[('ok',message)])
    except Exception as e:
        try:publish(a.ipc,'firmware-result',[('error',str(e))])
        except OSError:pass
        raise SystemExit(1)

if __name__=='__main__':main()
