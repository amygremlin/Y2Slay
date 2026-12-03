"""Immutable offline Core updater: signed slots, trial boot and safe fallback.

No package may replace this bootstrap, its trust key, kernel, bootloader, root
libraries or user data. Only verified Core files are mounted read-only. Recovery
always stays in the immutable base rootfs.
"""
import fcntl,hashlib,json,os,re,shutil,stat,subprocess,tempfile,time,uuid,zipfile
from pathlib import Path,PurePosixPath

API=1
ABI='opendingux-2022.09.22-mips32r2-libressl46'
MAX_FILES=1024
MAX_MANIFEST=262144
MAX_TOTAL=128*1024*1024
BINARIES=('usr/sbin/y2slay-session','usr/sbin/y2slay-status','usr/sbin/y2slay-power')
REQUIRED=set(BINARIES)|{'usr/share/y2slay/shell.sh','usr/share/y2slay/RELEASE.json','usr/share/y2slay/CODE-ID'}

class UpdateError(ValueError):pass

def version(s):
    if not isinstance(s,str) or not re.fullmatch(r'(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})',s):raise UpdateError('Invalid firmware version')
    return tuple(map(int,s.split('.')))

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise UpdateError('Duplicate manifest field')
        result[key]=value
    return result

def load_json(raw):
    try:return json.loads(raw,object_pairs_hook=unique)
    except (ValueError,UnicodeError) as e:raise UpdateError('Invalid JSON metadata') from e

def read_file(path,limit):
    fd=os.open(str(path),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>limit:raise UpdateError('Unsafe or oversized update file')
        raw=f.read(limit+1)
        if len(raw)>limit:raise UpdateError('Update file grew while reading')
        return raw

def sync_dir(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def atomic(path,data,mode=0o600):
    fd,tmp=tempfile.mkstemp(prefix='.update-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fchmod(f.fileno(),mode);os.fsync(f.fileno())
        os.replace(tmp,path);sync_dir(path.parent)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def atomic_json(path,value,mode=0o600):atomic(path,(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode(),mode)

def path_ok(value):
    if not isinstance(value,str) or len(value)>240 or '\\' in value or any(ord(c)<32 or ord(c)==127 for c in value):return False
    p=PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts or str(p)!=value:return False
    if value in BINARIES:return True
    return value.startswith('usr/share/y2slay/') and len(p.parts)>3

def hash_file(path):
    h=hashlib.sha256();fd=os.open(str(path),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise UpdateError('Unsafe file for hashing')
        for block in iter(lambda:f.read(65536),b''):h.update(block)
    return h.hexdigest()

def no_links(path,base):
    relative=path.relative_to(base);current=base
    if base.is_symlink():raise UpdateError('Linked update storage is refused')
    for part in relative.parts:
        current=current/part
        if current.is_symlink():raise UpdateError('Linked update path is refused')


def manifest(raw):
    m=load_json(raw)
    if not isinstance(m,dict) or type(m.get('format')) is not int or m.get('format')!=API or m.get('device')!='RG280V' or m.get('abi')!=ABI or m.get('kind')!='core' or m.get('signature')!='rsa3072-sha256':raise UpdateError('Incompatible firmware package')
    version(m.get('version'))
    if m.get('channel') not in ('candidate','test','stable'):raise UpdateError('Invalid update channel')
    entries=m.get('files')
    if not isinstance(entries,list) or not 1<=len(entries)<=MAX_FILES:raise UpdateError('Invalid payload file count')
    seen=set();total=0
    for e in entries:
        if not isinstance(e,dict) or not path_ok(e.get('path')) or e['path'] in seen:raise UpdateError('Unsafe or duplicate payload path')
        if type(e.get('size')) is not int or not 0<=e['size']<=32*1024*1024 or not re.fullmatch('[a-f0-9]{64}',str(e.get('sha256',''))) or e.get('mode') not in (0o644,0o755):raise UpdateError('Invalid payload metadata')
        seen.add(e['path']);total+=e['size']
    if total>MAX_TOTAL or not REQUIRED<=seen:raise UpdateError('Incomplete or excessive Core payload')
    return m


def check_signed(raw,signature,verifier,public_key,temporary):
    if not 0<len(raw)<=MAX_MANIFEST or len(signature)!=384:raise UpdateError('Invalid signed manifest size')
    with tempfile.TemporaryDirectory(prefix='.verify-',dir=temporary) as temp:
        p=Path(temp);(p/'manifest').write_bytes(raw);(p/'signature').write_bytes(signature)
        r=subprocess.run([str(verifier),str(public_key),str(p/'manifest'),str(p/'signature')],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=10)
        if r.returncode:raise UpdateError('Firmware signature verification failed')
    return manifest(raw)

def inspect_package(package,root,verifier,public_key,temporary):
    no_links(package,root)
    if package.stat().st_size>MAX_TOTAL:raise UpdateError('Update archive is too large')
    with zipfile.ZipFile(package) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or len(names)>MAX_FILES+2:raise UpdateError('Duplicate/excessive archive entries')
        for i in z.infolist():
            if i.flag_bits&1 or i.is_dir() or ((i.external_attr>>16)&0o170000) not in (0,0o100000):raise UpdateError('Nonregular or encrypted archive entry')
        if z.getinfo('manifest.json').file_size>MAX_MANIFEST or z.getinfo('signature.bin').file_size!=384:raise UpdateError('Invalid manifest or signature size')
        raw=z.read('manifest.json');signature=z.read('signature.bin');m=check_signed(raw,signature,verifier,public_key,temporary)
        expected={'manifest.json','signature.bin'}|{'payload/'+e['path'] for e in m['files']}
        if set(names)!=expected:raise UpdateError('Archive and signed manifest disagree')
        for e in m['files']:
            if z.getinfo('payload/'+e['path']).file_size!=e['size']:raise UpdateError('Payload size mismatch')
        release=next(e for e in m['files'] if e['path']=='usr/share/y2slay/RELEASE.json')
        if release['size']>8192:raise UpdateError('Oversized release metadata')
        r=z.read('payload/'+release['path'])
        if hashlib.sha256(r).hexdigest()!=release['sha256']:raise UpdateError('Release metadata hash mismatch')
        meta=load_json(r)
        if meta.get('version')!=m['version'] or meta.get('device')!='RG280V':raise UpdateError('Release identity mismatch')
        identity=next(e for e in m['files'] if e['path']=='usr/share/y2slay/CODE-ID')
        if identity['size']>128:raise UpdateError('Oversized code identity')
        code=z.read('payload/usr/share/y2slay/CODE-ID')
        shell=next(e for e in m['files'] if e['path']=='usr/share/y2slay/shell.sh')
        if len(code)>128 or code.decode('ascii',errors='replace').strip()!=shell['sha256']:raise UpdateError('Launcher code identity mismatch')
        return m,raw,signature


class Engine:
    def __init__(self,root,system=Path('/'),verifier=None,public_key=None,binder=None,fault=None):
        self.root=Path(root);self.system=Path(system);self.store=self.root/'.firmware';self.slots=self.store/'slots';self.state_path=self.store/'state.json'
        self.verifier=Path(verifier) if verifier else self.system/'usr/lib/y2slay/update-verify'
        self.public_key=Path(public_key) if public_key else self.system/'usr/lib/y2slay/update-public.pem'
        self.binder=binder or self.mount;self.fault=fault or (lambda phase:None)
        if not self.root.is_dir() or self.root.is_symlink():raise UpdateError('User storage unavailable')
        for path in (self.store,self.slots):
            if path.is_symlink():raise UpdateError('Linked firmware storage is refused')
            path.mkdir(mode=0o700,exist_ok=True)
        base=load_json(read_file(self.system/'usr/lib/y2slay/base-release.json',8192));version(base.get('version'))
        self.base={'slot':None,'version':base['version'],'channel':base.get('channel','candidate')}
    def state(self):
        try:s=load_json(read_file(self.state_path,8192))
        except FileNotFoundError:return {'format':1,'current':self.base,'previous':None,'trial':None,'highwater':self.base['version']}
        if not isinstance(s,dict) or s.get('format')!=1:raise UpdateError('Invalid update state')
        for name in ('current','previous'):
            entry=s.get(name)
            if entry is None and name=='previous':continue
            if not isinstance(entry,dict):raise UpdateError('Invalid update slot')
            version(entry.get('version'))
            if entry.get('slot') is not None and not re.fullmatch('[a-f0-9]{64}',str(entry['slot'])):raise UpdateError('Invalid update slot digest')
        version(s.get('highwater'))
        trial=s.get('trial')
        if trial is not None and (not isinstance(trial,dict) or not re.fullmatch('[a-f0-9]{32}',str(trial.get('token',''))) or trial.get('booted') not in (True,False)):raise UpdateError('Invalid update trial')
        return s
    def verify_signature(self,raw,signature):
        return check_signed(raw,signature,self.verifier,self.public_key,self.store)
    def inspect(self,package):
        return inspect_package(package,self.root,self.verifier,self.public_key,self.store)
    def verify_slot(self,entry):
        if entry['slot'] is None:
            if entry['version']!=self.base['version']:raise UpdateError('Built-in version mismatch')
            return self.base
        slot=self.slots/entry['slot'];no_links(slot,self.store)
        raw=read_file(slot/'manifest.json',MAX_MANIFEST);signature=read_file(slot/'signature.bin',384)
        if hashlib.sha256(raw).hexdigest()!=entry['slot']:raise UpdateError('Slot identity mismatch')
        m=self.verify_signature(raw,signature)
        if m['version']!=entry['version']:raise UpdateError('Slot version mismatch')
        for e in m['files']:
            p=slot/'payload'/e['path'];no_links(p,slot)
            st=p.stat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size!=e['size'] or stat.S_IMODE(st.st_mode)!=e['mode'] or hash_file(p)!=e['sha256']:raise UpdateError('Installed firmware file failed integrity checks')
        expected={e['path'] for e in m['files']};actual=set()
        for directory,dirs,files in os.walk(slot/'payload',followlinks=False):
            if any((Path(directory)/d).is_symlink() for d in dirs):raise UpdateError('Linked installed directory')
            actual.update(str((Path(directory)/f).relative_to(slot/'payload')) for f in files)
        if actual!=expected:raise UpdateError('Unlisted installed firmware file')
        return m
    def stage(self,package):
        m,raw,signature=self.inspect(package);s=self.state()
        if version(m['version'])<=version(s['current']['version']) or version(m['version'])<version(s['highwater']):raise UpdateError('Same-version or older update refused; use explicit rollback')
        if s.get('trial'):raise UpdateError('Finish or roll back the current trial before another update')
        needed=sum(e['size'] for e in m['files'])+16*1024*1024
        v=os.statvfs(self.store)
        if v.f_bavail*v.f_frsize<needed:raise UpdateError('Not enough free user-storage space for a safe update')
        digest=hashlib.sha256(raw).hexdigest();destination=self.slots/digest
        temporary=Path(tempfile.mkdtemp(prefix='.stage-',dir=self.slots))
        try:
            with zipfile.ZipFile(package) as z:
                for e in m['files']:
                    target=temporary/'payload'/e['path'];target.parent.mkdir(parents=True,exist_ok=True)
                    h=hashlib.sha256();written=0
                    with z.open('payload/'+e['path']) as src,target.open('xb') as out:
                        for block in iter(lambda:src.read(65536),b''):
                            written+=len(block)
                            if written>e['size']:raise UpdateError('Payload grew while extracting')
                            h.update(block);out.write(block)
                        out.flush();os.fchmod(out.fileno(),e['mode']);os.fsync(out.fileno())
                    if written!=e['size'] or h.hexdigest()!=e['sha256']:raise UpdateError('Payload failed SHA-256 validation')
            atomic(temporary/'manifest.json',raw,0o644);atomic(temporary/'signature.bin',signature,0o644)
            for directory,_,_ in os.walk(temporary,topdown=False):sync_dir(Path(directory))
            self.fault('after_extract')
            if destination.exists():
                self.verify_slot({'slot':digest,'version':m['version']});shutil.rmtree(temporary)
            else:os.rename(temporary,destination);sync_dir(self.slots)
            entry={'slot':digest,'version':m['version'],'channel':m['channel']}
            self.verify_slot(entry);self.fault('before_activate')
            s['previous']=s['current'];s['current']=entry;s['trial']={'token':uuid.uuid4().hex,'booted':False}
            atomic_json(self.state_path,s);self.fault('after_activate');self.prune(s)
            return entry
        finally:
            if temporary.exists():shutil.rmtree(temporary)
    def prune(self,s):
        keep={e['slot'] for e in (s.get('current'),s.get('previous')) if e and e.get('slot')}
        old=sorted((p for p in self.slots.iterdir() if p.is_dir() and not p.is_symlink() and re.fullmatch('[a-f0-9]{64}',p.name) and p.name not in keep),key=lambda p:p.stat().st_mtime,reverse=True)
        for p in old[max(0,3-len(keep)):]:shutil.rmtree(p)
    def rollback(self,reason='Explicit rollback'):
        s=self.state();previous=s.get('previous')
        if previous is None:raise UpdateError('No previous firmware slot is available')
        self.verify_slot(previous);s['current'],s['previous']=previous,s['current'];s['trial']=None;atomic_json(self.state_path,s)
        return {'version':previous['version'],'reason':reason}
    def reconcile(self):
        s=self.state();trial=s.get('trial')
        if trial and trial['booted']:
            try:ack=load_json(read_file(self.root/'.update-health.json',4096))
            except (OSError,ValueError):ack={}
            if ack.get('token')==trial['token'] and ack.get('slot')==s['current']['slot']:
                s['highwater']=max((s['highwater'],s['current']['version']),key=version);s['trial']=None;atomic_json(self.state_path,s)
            else:
                self.rollback('Unconfirmed trial boot; restored previous firmware');s=self.state()
        self.verify_slot(s['current']);return s
    def mount(self,source,target,unmount=False):
        command=['/bin/umount',str(target)] if unmount else ['/bin/mount','--bind',str(source),str(target)]
        subprocess.run(command,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=10)
        if not unmount:
            try:subprocess.run(['/bin/mount','-o','remount,bind,ro',str(target)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=10)
            except BaseException:
                subprocess.run(['/bin/umount',str(target)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=10);raise
    def activate(self,run):
        old_shell=self.system/'usr/share/y2slay/shell.sh';old_hash=hash_file(old_shell) if old_shell.is_file() else None
        s=self.reconcile();entry=s['current'];known_hashes={old_hash}
        for record in (s.get('current'),s.get('previous')):
            if record and record.get('slot'):
                folder=self.slots/record['slot']
                try:
                    raw=read_file(folder/'manifest.json',MAX_MANIFEST);signed=self.verify_signature(raw,read_file(folder/'signature.bin',384))
                    if hashlib.sha256(raw).hexdigest()!=record['slot']:continue
                    known_hashes.add(next(e['sha256'] for e in signed['files'] if e['path']=='usr/share/y2slay/shell.sh'))
                except (OSError,ValueError,StopIteration):pass
        run=Path(run);run.mkdir(mode=0o755,parents=True,exist_ok=True);os.chmod(run,0o755)
        if (self.root/'DISABLE-FIRMWARE-UPDATES.txt').exists() or entry['slot'] is None:
            self.sync_launcher(known_hashes,self.system/'usr/share/y2slay/shell.sh');return self.base
        slot=self.slots/entry['slot']/'payload';mounted=[]
        try:
            for rel in ('usr/share/y2slay',)+BINARIES:
                target=self.system/rel;source=slot/rel
                if not target.exists():raise UpdateError('Base rootfs lacks an update mount point')
                self.binder(source,target);mounted.append((source,target))
            self.sync_launcher(known_hashes,slot/'usr/share/y2slay/shell.sh')
            if s.get('trial'):
                s['trial']['booted']=True;atomic_json(self.state_path,s)
                atomic_json(run/'trial.json',{'token':s['trial']['token'],'slot':entry['slot'],'version':entry['version']},0o644)
            atomic_json(run/'status.json',{'version':entry['version'],'channel':entry['channel'],'trial':bool(s.get('trial')),'state':'active','can_rollback':s.get('previous') is not None,'previous_version':s['previous']['version'] if s.get('previous') else None},0o644)
            self.fault('after_mount');return entry
        except BaseException:
            for source,target in reversed(mounted):self.binder(source,target,unmount=True)
            if self.state().get('trial') and self.state().get('previous') is not None:self.rollback('Trial activation failed')
            raise

    def sync_launcher(self,previous_hashes,source):
        launch=self.root/'launch.sh'
        try:
            old=read_file(launch,8*1024*1024);info=launch.stat()
        except FileNotFoundError:return
        if hashlib.sha256(old).hexdigest() not in previous_hashes:return
        new=read_file(source,8*1024*1024)
        if new==old:return
        backup=self.root/'launch.pre-update-backup.sh'
        if backup.is_symlink():raise UpdateError('Linked launcher backup refused')
        atomic(backup,old,0o755);atomic(launch,new,0o755);atomic(self.root/'RESEED-LAUNCHER.txt',b'Verified firmware update\n')
        if os.geteuid()==0:
            for p in (backup,launch,self.root/'RESEED-LAUNCHER.txt'):os.chown(p,info.st_uid,info.st_gid)


def health(root,run):
    root=Path(root);run=Path(run)
    if not (root/'.firmware').is_dir():return False
    ticket=load_json(read_file(run/'trial.json',4096))
    if not re.fullmatch('[a-f0-9]{32}',str(ticket.get('token',''))) or not re.fullmatch('[a-f0-9]{64}',str(ticket.get('slot',''))):raise UpdateError('Invalid trial ticket')
    atomic_json(root/'.update-health.json',ticket);return True
