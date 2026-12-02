#!/usr/bin/env python3
"""Transactional resume controller. Stock OPKs never use this experimental path.
The adapter owns emulator state and input; optional backlight lease, no poweroff.
"""
import hashlib, json, os, re, secrets, stat, subprocess, tempfile, time, fcntl, zlib
from pathlib import Path

MAX_STATE = 32 * 1024 * 1024
MAX_JSON = 16384
PROTOCOL = 1
ADAPTER_DIR = Path('/usr/share/y2slay/emulators')
ADAPTERS = {'.gb':'gambatte-resume', '.gbc':'gambatte-resume', '.gba':'regba-resume'}

class ResumeError(Exception): pass

def syncdir(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def write_atomic(path, data):
    fd, tmp = tempfile.mkstemp(prefix='.resume-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, str(path)); syncdir(path.parent)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def put(path, obj):
    write_atomic(path, (json.dumps(obj, sort_keys=True, ensure_ascii=True)+'\n').encode('ascii'))

def read(path):
    try:
        with path.open('rb') as f: raw = f.read(MAX_JSON+1)
        if len(raw)>MAX_JSON: raise ResumeError('Oversized protocol message')
        obj=json.loads(raw.decode('utf-8'))
        if not isinstance(obj, dict): raise ResumeError('Invalid protocol message')
        return obj
    except (ValueError, UnicodeError) as e: raise ResumeError('Invalid protocol JSON') from e

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(131072),b''): h.update(chunk)
    return h.hexdigest()

def identity(root, rel, adapter):
    p=root/rel
    return {'rom':rel,'rom_sha256':sha(p),'adapter_sha256':sha(adapter),'protocol':PROTOCOL}

def regular_bytes(path, maxsize=MAX_STATE):
    fd=os.open(str(path),os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or not 0<s.st_size<=maxsize: raise ResumeError('Invalid state size/type')
        b=f.read(maxsize+1)
        if len(b)!=s.st_size: raise ResumeError('State changed while reading')
        return b

def adapter_for(root, rel, directory=ADAPTER_DIR):
    # Explicit pilot only. Stock emulators and saves remain untouched.
    if not (root/'ENABLE-RESUME-PILOT.txt').is_file(): return None
    name=ADAPTERS.get(Path(rel).suffix.lower())
    if not name: return None
    p=directory/name
    if not p.is_symlink() and p.is_file() and os.access(str(p),os.X_OK): return p
    # The native peer is the exact binary whose digest is stored, not a wrapper.
    p=directory/'pilot'/('regba/regba.elf' if name=='regba-resume' else 'gambatte/gambatte-dms')
    if p.is_symlink() or not p.is_file() or not os.access(str(p),os.X_OK): return None
    return p

class Store:
    def __init__(self, root, name="QuickResume"):
        self.root=root
        self.dir=root/name
        if self.dir.is_symlink(): raise ResumeError('Resume directory is a symlink')
        self.dir.mkdir(mode=0o700,exist_ok=True)
    def _record(self): return self.dir/'committed.json'
    def commit(self, ident, staged, ack):
        data=regular_bytes(staged)
        digest=hashlib.sha256(data).hexdigest()
        if type(ack.get('bytes')) is not int or ack['bytes']!=len(data) or ack.get('sha256')!=digest or ack.get('ram_flushed') is not True:
            raise ResumeError('Save acknowledgement mismatch')
        fmt=ack.get('format')
        if not isinstance(fmt,str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',fmt): raise ResumeError('Missing state format')
        generation=secrets.token_hex(16)
        name='state-'+generation+'.bin'
        # Never overwrite old state or manual files. Record is the commit point.
        write_atomic(self.dir/name,data)
        record=dict(ident, generation=generation, file=name, bytes=len(data), sha256=digest, format=fmt)
        previous=self.current_record()
        if previous: put(self.dir/'previous.json',previous)
        put(self._record(),record)
        self.prune()
        return record
    def current_record(self):
        try: return read(self._record())
        except FileNotFoundError: return None
    def prune(self):
        keep=set()
        for p in (self._record(),self.dir/'previous.json',self.dir/'boot.json'):
            try:
                name=read(p).get('file')
                if isinstance(name,str): keep.add(name)
            except (OSError,ResumeError): pass
        for p in self.dir.glob('state-*.bin'):
            if re.fullmatch(r'state-[a-f0-9]{32}\.bin',p.name) and p.name not in keep:
                p.unlink()
        syncdir(self.dir)
    def validate(self, record, ident):
        if any(record.get(k)!=v for k,v in ident.items()): raise ResumeError('ROM or emulator build changed')
        generation=record.get('generation')
        if not isinstance(generation,str) or not re.fullmatch(r'[a-f0-9]{32}',generation): raise ResumeError('Invalid generation')
        name='state-'+generation+'.bin'
        if record.get('file')!=name: raise ResumeError('Invalid state path')
        data=regular_bytes(self.dir/name)
        if record.get('bytes')!=len(data) or record.get('sha256')!=hashlib.sha256(data).hexdigest(): raise ResumeError('State integrity failed')
        return self.dir/name
    def arm(self, record):
        # Only after a confirmed save AND acknowledged clean adapter exit.
        if record!=self.current_record(): raise ResumeError('Not latest committed state')
        put(self.dir/'boot.json',record)
    def consume(self):
        p=self.dir/'boot.json'
        if not p.exists(): return None
        # Remove before any load attempt; even malformed intent cannot boot-loop.
        try: return read(p)
        finally: p.unlink(); syncdir(self.dir)
    def disarm(self):
        p=self.dir/'boot.json'
        if p.exists(): p.unlink(); syncdir(self.dir)

class ScreenLease:
    def __init__(self, directory=Path('/run/y2slay/power'), uptime=Path('/proc/uptime')):
        self.dir=directory;self.uptime=uptime;self.token=str(secrets.randbelow(999999999)+1);self.active=False;self.last=-1
    def start(self):
        if not self.dir.is_dir() or self.dir.is_symlink() or (self.dir/'request').exists(): return
        self.active=True;self.refresh()
    def refresh(self):
        if not self.active: return
        try:
            now=int(self.uptime.read_text().split()[0].split('.')[0])
            if now==self.last:return
            p=self.dir/'request'
            if p.exists() and p.read_text().split()[1]!=self.token:
                self.active=False;return
            write_atomic(p,f'lock {self.token} {now}\n'.encode('ascii'));self.last=now
        except (OSError,ValueError,IndexError):self.release()
    def release(self):
        if self.active:
            try:
                p=self.dir/'request'
                if p.read_text().split()[1]==self.token:p.unlink()
            except (OSError,IndexError):pass
        self.active=False

class Controller:
    def __init__(self, root, rel, adapter, timeout=5, standby=60):
        self.root=root; self.rel=rel; self.adapter=adapter; self.timeout=timeout; self.standby=standby
        self.ident=identity(root,rel,adapter); self.store=Store(root)
        self.sid=secrets.token_hex(16); self.seq=0; self.last_event=0
        self.process=None; self.state='running'; self.deadline=None
        self.native=adapter.name in ('regba.elf','gambatte-dms')
        if self.native:
            self.timeout=max(timeout,20)
            if standby==60:
                try:
                    value=int((root/'standby-seconds.txt').read_text().strip())
                    if 10<=value<=600:self.standby=value
                except (OSError,ValueError):pass
        self.lease=ScreenLease() if self.native else None
    def command(self, op, **extra):
        self.seq+=1; request=dict(extra,session=self.sid,id=self.seq,op=op,protocol=PROTOCOL)
        if self.native:
            write_atomic(self.ipc/'native.request',f'{self.sid} {self.seq} {op}\n'.encode('ascii'))
        else: put(self.ipc/'request.json',request)
        def matching_ack():
            try: ack=self.native_ack(op) if self.native else read(self.ipc/'ack.json')
            except FileNotFoundError: return None
            if ack.get('session')==self.sid and ack.get('id')==self.seq and ack.get('op')==op and ack.get('protocol')==PROTOCOL:
                if ack.get('ok') is not True: raise ResumeError('Adapter rejected '+op)
                return ack
            return None
        end=time.monotonic()+self.timeout
        while time.monotonic()<end:
            ack=matching_ack()
            if ack is not None: return ack
            if self.process.poll() is not None:
                # A terminal acknowledgement is published before exit, but
                # may arrive between our read and poll. Re-read once after
                # observing exit; never infer acknowledgement from exit alone.
                if op in ('quit','abort'):
                    ack=matching_ack()
                    if ack is not None: return ack
                raise ResumeError('Adapter exited before '+op+' acknowledgement')
            time.sleep(.02)
        raise ResumeError('Timed out: '+op)
    def native_ack(self, op):
        with (self.ipc/'native.ack').open('rb') as f: raw=f.read(256)
        parts=raw.decode('ascii').split()
        if len(parts)!=6 or parts[:3]!=[self.sid,str(self.seq),op]: return {}
        if parts[3] not in ('0','1'): raise ResumeError('Invalid native acknowledgement')
        ack={'session':self.sid,'id':self.seq,'op':op,'protocol':PROTOCOL,'ok':parts[3]=='1'}
        if op=='save' and ack['ok']:
            data=regular_bytes(self.ipc/'state.tmp')
            if parts[4]!=str(len(data)) or parts[5]!=f'{zlib.crc32(data)&0xffffffff:08x}':
                raise ResumeError('Native save CRC/length mismatch')
            ack.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),format=self.native_format(),ram_flushed=True)
        return ack
    def native_format(self):
        return 'regba-native-v1' if self.adapter.name=='regba.elf' else 'gambatte-native-v1'
    def event(self):
        if not self.native: return read(self.ipc/'event.json')
        with (self.ipc/'native.event').open('rb') as f: parts=f.read(256).decode('ascii').split()
        if len(parts)!=3 or parts[0]!=self.sid or not parts[1].isdigit(): return {}
        return {'session':parts[0],'id':int(parts[1]),'op':parts[2]}
    def save(self):
        staged=self.ipc/'state.tmp'
        if staged.exists(): staged.unlink()
        ack=self.command('save',file='state.tmp')
        return self.store.commit(self.ident,staged,ack)
    def checkpoint_and_exit(self):
        return self.exit_committed(self.save())
    def exit_committed(self,rec):
        self.command('quit')
        try: rc=self.process.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired: raise ResumeError('Adapter did not exit cleanly')
        if rc!=0: raise ResumeError('Adapter returned nonzero after save')
        self.store.arm(rec)
        return 'Save verified; boot resume armed (manual poweroff only)'
    def run(self, restore=None):
        return self._run_once(restore,self.store)
    def _run_once(self, restore=None, restore_store=None):
        # Exclusive owner of transaction store; old state survives failure.
        with (self.store.dir/'lock').open('a+b') as lock:
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise ResumeError('Another resume session is active')
            self.store.disarm()
            with tempfile.TemporaryDirectory(prefix='y2slay-resume-') as d:
                self.ipc=Path(d)
                env=os.environ.copy();env['HOME']=str(self.root.parent)
                for k in ('Y2SLAY_IPC','Y2SLAY_AUDIO_WORKER','SDL_VIDEODRIVER','Y2SLAY_SKIP_ANIMATION','Y2SLAY_MUTE_ANIMATION','Y2SLAY_RESUME_IPC','Y2SLAY_RESUME_SESSION'): env.pop(k,None)
                args=[str(self.adapter),str(self.root/self.rel),str(self.ipc),self.sid]
                cwd=str(self.root.parent)
                if not self.native: env.pop('Y2SLAY_MEDIA_COMMANDS',None)
                if self.native:
                    manual=self.root/'QuickStates'
                    if manual.is_symlink(): raise ResumeError('Unsafe quick-state directory')
                    manual.mkdir(mode=0o700,exist_ok=True)
                    env.update(Y2SLAY_RESUME_IPC=str(self.ipc),Y2SLAY_RESUME_SESSION=self.sid,
                        Y2SLAY_MANUAL_STATE=str(manual/(self.ident['rom_sha256']+'-'+self.ident['adapter_sha256']+'.y2state')),
                        Y2SLAY_ART=str(self.adapter.parent.parent/'art'),Y2SLAY_CONSOLE=Path(self.rel).suffix[1:].upper())
                    env.pop('Y2SLAY_PET_GAME',None)
                    if restore or (self.root/'SKIP-CARTRIDGE-ANIMATION.txt').exists(): env['Y2SLAY_SKIP_ANIMATION']='1'
                    if (self.root/'MUTE-CARTRIDGE-ANIMATION.txt').exists() or env.get('Y2SLAY_MEDIA_COMMANDS'): env['Y2SLAY_MUTE_ANIMATION']='1'
                    if restore and restore.get('format')!=self.native_format(): raise ResumeError('Native state format mismatch')
                    args=args[:2];cwd=str(self.adapter.parent)
                if restore:
                    path=(restore_store or self.store).validate(restore,self.ident)
                    write_atomic(self.ipc/'restore.bin',regular_bytes(path))
                self.process=subprocess.Popen(args,cwd=cwd,env=env)
                try:
                    self.command('hello')
                    if restore:
                        self.command('load',file='restore.bin',format=restore['format'])
                    self.command('run')
                    while self.process.poll() is None:
                        try: event=self.event()
                        except FileNotFoundError: event={}
                        event_id=event.get('id')
                        if event.get('session')==self.sid and type(event_id) is int and event_id>self.last_event:
                            self.last_event=event_id; op=event.get('op')
                            if op=='exit':
                                self.command('quit'); rc=self.process.wait(timeout=self.timeout)
                                if rc: raise ResumeError('Adapter exit failed')
                                return 'Returned without new quick save'
                            if op=='standby' and self.state=='running':
                                self.command('pause');self.state='paused';self.deadline=time.monotonic()+self.standby
                                if self.lease: self.lease.start()
                            elif op=='wake' and self.state=='paused':
                                self.command('run');self.state='running';self.deadline=None
                                if self.lease: self.lease.release()
                            elif op=='save-exit':
                                if self.state=='running': self.command('pause')
                                return self.checkpoint_and_exit()
                        if self.state=='paused' and self.lease: self.lease.refresh()
                        if self.state=='paused' and time.monotonic()>=self.deadline:
                            if not self.native: return self.checkpoint_and_exit()
                            try: rec=self.save()
                            except (OSError,ResumeError) as error:
                                # If the peer is still responsive, recover the live game instead
                                # of throwing away progress on a failed storage operation.
                                print('NATIVE_SAVE_FAILED '+str(error),flush=True)
                                self.lease.release()
                                self.command('run');self.state='running';self.deadline=None
                                continue
                            return self.exit_committed(rec)
                        time.sleep(.025)
                    return 'Adapter exited; no new boot resume armed'
                finally:
                    if self.lease: self.lease.release()
                    if self.process.poll() is None:
                        # No forced shutdown or kill; adapter must implement channel-loss timeout.
                        # Keep IPC alive while the process releases display/audio on its own.
                        try: self.command('abort')
                        except (OSError,ResumeError): pass
                        if self.native:
                            try: self.process.wait(timeout=3)
                            except subprocess.TimeoutExpired:
                                self.process.terminate()
                                try: self.process.wait(timeout=3)
                                except subprocess.TimeoutExpired: self.process.kill();self.process.wait()
                        else: self.process.wait()  # reference protocol
