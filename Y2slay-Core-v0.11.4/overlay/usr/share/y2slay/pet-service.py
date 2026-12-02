#!/usr/bin/env python3
"""M11 single writer. Local JSON IPC; Lua executes only fixed adapter calls."""
import ctypes as C, json, os, socket, stat, sys, time, tempfile, fcntl, signal, secrets, datetime, re
from pathlib import Path
MAX=65536; SAVE_MAX=1048576; WEEK=604800; MIN_UTC=1577836800; MAX_UTC=2145916800

def literal(v):
    if v is None:return 'nil'
    if isinstance(v,bool):return 'true' if v else 'false'
    if isinstance(v,(int,float)):
        if not -1e15<=v<=1e15:raise ValueError('invalid number')
        return repr(v)
    if isinstance(v,(str,bytes)):
        b=v.encode() if isinstance(v,str) else v
        return '"'+''.join('\\%03d'%c for c in b)+'"'
    if isinstance(v,list):return '{'+','.join(map(literal,v))+'}'
    if isinstance(v,dict):return '{'+','.join('['+literal(k)+']='+literal(x) for k,x in v.items())+'}'
    raise ValueError('invalid value')

class Lua:
    def __init__(self,package):
        self.l=C.CDLL(os.environ.get('Y2PET_LUA_LIBRARY','libluajit-5.1.so.2'));l=self.l
        l.luaL_newstate.restype=C.c_void_p;self.p=l.luaL_newstate()
        for n,args,r in [('luaL_openlibs',[C.c_void_p],None),('luaL_loadstring',[C.c_void_p,C.c_char_p],C.c_int),('lua_tolstring',[C.c_void_p,C.c_int,C.POINTER(C.c_size_t)],C.c_void_p),('lua_settop',[C.c_void_p,C.c_int],None),('lua_close',[C.c_void_p],None)]:
            f=getattr(l,n);f.argtypes=args;f.restype=r
        l.luaL_openlibs(self.p)
        if hasattr(l,'lua_pcall'):self.callfn=l.lua_pcall;self.callfn.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_int];self.extra=[]
        else:self.callfn=l.lua_pcallk;self.callfn.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_int,C.c_longlong,C.c_void_p];self.extra=[0,None]
        self.callfn.restype=C.c_int
        path=str(package);self.eval('package.path='+literal(path+'/?.lua;'+path+'/?/init.lua;')+'..package.path; dofile('+literal(str(Path(__file__).with_name('pet-engine.lua')))+');return "ok"')
    def eval(self,src):
        l=self.l;p=self.p;r=l.luaL_loadstring(p,src.encode());r=r or self.callfn(p,0,1,0,*self.extra);n=C.c_size_t();ptr=l.lua_tolstring(p,-1,C.byref(n));b=C.string_at(ptr,n.value) if ptr else b'';l.lua_settop(p,0)
        if r:raise RuntimeError(b.decode(errors='replace'))
        return b
    def call(self,name,*args):return self.eval('return '+name+'('+','.join(map(literal,args))+')')

def read_save(p):
    try:fd=os.open(str(p),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:return None
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise ValueError('not a regular save')
        b=f.read(SAVE_MAX+1)
    if len(b)>SAVE_MAX:raise ValueError('oversized save')
    return b

def atomic(p,data):
    fd,tmp=tempfile.mkstemp(prefix='.'+p.name+'-',dir=str(p.parent))
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        if Path(tmp).read_bytes()!=data:raise OSError('write verification failed')
        os.replace(tmp,str(p));d=os.open(str(p.parent),os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def runtime():return Path('/tmp/y2slay-pet-'+str(os.getuid()))
class Clock:
    def __init__(self,verified=False):self.trusted=verified;self.last=None;self.manual=None
    def sample(self,utc=None,mono=None):
        utc=int(time.time() if utc is None else utc);mono=(time.clock_gettime(getattr(time,'CLOCK_BOOTTIME',time.CLOCK_MONOTONIC)) if mono is None else mono)
        if self.manual is not None:
            anchor, start=self.manual;utc=anchor+int(mono-start)
        gap=False;valid=MIN_UTC<=utc<=MAX_UTC
        if self.last:
            prev,m=self.last;delta=utc-prev;elapsed=mono-m;gap=elapsed>90
            if delta<0 or elapsed<0 or delta>WEEK or abs(delta-elapsed)>5:valid=False
        self.last=(utc,mono)
        if not valid:self.trusted=False
        return utc,self.trusted and valid,gap
    def set_manual(self,utc):
        if not MIN_UTC<=utc<=MAX_UTC:raise ValueError("manual UTC outside supported range")
        mono=time.clock_gettime(getattr(time,"CLOCK_BOOTTIME",time.CLOCK_MONOTONIC))
        self.manual=(utc,mono);self.last=None;self.trusted=True
    def confirm(self,utc):
        if not MIN_UTC<=utc<=MAX_UTC:raise ValueError('CLOCK_UNSET: set system time first')
        self.trusted=True

class Owner:
    def __init__(self,root,run,clock=None):
        self.root=Path(root);self.run=Path(run);self.package=self.root/'PokemonPet';self.save=self.root/'PetData'/'journey.save';self.save.parent.mkdir(mode=0o700,exist_ok=True);assert not self.save.parent.is_symlink(),'unsafe save directory';self.lua=Lua(self.package);self.clock=clock or Clock((self.root/'RTC-VERIFIED.txt').is_file());self.cursor=0;self.ui_token=None;self.ui_last=0;self.suppress=True;self.failed=False
        b=read_save(self.save);backup=Path(str(self.save)+'.bak')
        if b is None and backup.exists():raise RuntimeError('PRIMARY_MISSING: explicit recovery required')
        self.lua.call('pet_init',b,secrets.randbelow(2147483645)+1,max(0,int(time.time())));self.commit();self.cursor=self.query('status')['seq'];self.advance(force=True);self.query('ui_close');self.suppress=False;self.publish(False)
    def commit(self):
        blob=self.lua.call('pet_blob')
        if not blob:return
        old=read_save(self.save)
        try:
            if old is not None:self.lua.call('pet_validate',old);atomic(Path(str(self.save)+'.bak'),old)
            atomic(self.save,blob);self.lua.call('pet_accept')
        except Exception:self.failed=True;raise
    def query(self,method,p=None,utc=None,trusted=None):
        if utc is None:
            if self.clock.last is None:utc,trusted,_=self.clock.sample()
            else:utc,trusted=self.clock.last[0],self.clock.trusted
        data=json.loads(self.lua.call('pet_dispatch',method,p or {},utc,trusted,time.monotonic()).decode());self.commit();return data
    def rebase_manual(self,utc):
        if (self.root/'RTC-VERIFIED.txt').exists():raise ValueError('remove RTC-VERIFIED.txt before selecting manual clock')
        self.clock.set_manual(utc);now,_,_=self.clock.sample();self.query('confirm_clock',utc=now,trusted=True);self.publish(False)
    def manual_request(self):
        # Explicit one-shot request. Consume before rebasing; never replay on reboot.
        path=self.root/"PetClockSet.txt"
        if not path.is_file():return False
        try:
            raw=read_save(path)
            if len(raw)>64:raise ValueError("oversized clock request")
            value=raw.decode("ascii").strip()
            if not re.fullmatch(r"CONFIRM [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",value):raise ValueError("expected CONFIRM YYYY-MM-DDTHH:MM:SSZ")
            utc=int(datetime.datetime.strptime(value[8:],"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp())
            if not MIN_UTC<=utc<=MAX_UTC:raise ValueError("clock outside supported range")
            if (self.root/"RTC-VERIFIED.txt").exists():raise ValueError("remove RTC-VERIFIED.txt for manual clock")
        except (OSError,ValueError,UnicodeError,TypeError) as exc:
            if getattr(self,"clock_error",None)!=str(exc):print("PET_CLOCK_REQUEST_INVALID",exc,flush=True);self.clock_error=str(exc)
            return False
        os.replace(path,self.root/"PetClockSet.used.txt")
        d=os.open(str(self.root),os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
        self.rebase_manual(utc);return True
    def advance(self,force=False,publish=True):
        if self.manual_request():return self.clock.last[0],True
        utc,trusted,gap=self.clock.sample();s=self.query('status',utc=utc,trusted=trusted)
        # An unwarmed egg has no event deadline, but its age/cooldown must still
        # advance. Commit at most once per minute between real event deadlines.
        due=s.get('next_due_utc')
        if s['clock_valid']:due=min(due if due is not None else s['utc']+60,s['utc']+60)
        if force or (s['clock_valid'] and not trusted) or (due is not None and utc>=due):self.query('tick',utc=utc,trusted=trusted)
        if publish:self.publish(not gap and not self.suppress)
        if self.ui_token and time.monotonic()-self.ui_last>5:self.query('ui_close');self.ui_token=None
        return utc,trusted
    def publish(self,live):
        s=self.query('status');e=self.query('events',{'after_seq':self.cursor});self.cursor=e['seq'];now=self.clock.last[0];calls=s.get('active_calls') or [];ids={c['call_id']:c for c in calls};eligible=[]
        if live and s['clock_valid'] and self.clock.trusted and s['stage']=='juvenile':
            for x in e.get('events') or []:
                p=x['payload'];c=ids.get(p.get('call_id'))
                if x['type'] in ('attention.started','attention.reminder','attention.resumed') and x.get('pet_id')==s.get('pet_id') and c and c.get('priority') in (1,2) and c['deadline_utc']>now and 0<=now-x['utc']<=15 and p.get('cry_asset_id')=='pokemon.'+str(s.get('species_id')):eligible.append((x,c))
        label='clock' if not s['clock_valid'] else 'attention' if calls else 'egg' if s['stage']=='egg' else 'ready' if s['stage']=='juvenile' else 'idle'
        # atomic status and current alert together; retain live alert briefly only while still outstanding.
        alert=None
        try:alert=json.loads((self.run/'attention.json').read_text())
        except (OSError,ValueError):pass
        if not live or not s['clock_valid'] or not alert or alert.get('call') not in ids or alert.get('pet')!=s.get('pet_id') or now>=alert.get('expires',0):alert=None
        if eligible:
            x,c=max(eligible,key=lambda q:(q[1]['priority'],q[0]['seq']));alert={'seq':x['seq'],'species':s['species_id'],'call':c['call_id'],'pet':s['pet_id'],'expires':min(c['deadline_utc'],x['utc']+15)}
        # Runtime-only effective UTC anchor. Audio and launcher use the same clock, not raw wall time.
        uptime=float(Path('/proc/uptime').read_text().split()[0]);beat=int(uptime)//5*5
        if getattr(self,'last_beat',None)!=beat:atomic(self.run/'heartbeat.txt',(str(beat)+'\n').encode());self.last_beat=beat
        manual=self.clock.manual is not None
        if manual and self.clock.trusted and s['clock_valid']:
            clock_line='%d %.3f\n'%(now,uptime)
        else:clock_line=''
        clock_path=self.run/'clock.txt'
        # Avoid a disk-backed write for every UI poll; runtime directory is temporary.
        if clock_line:
            if getattr(self,'last_clock_publish',None)!=now:atomic(clock_path,clock_line.encode());self.last_clock_publish=now
        elif clock_path.exists():clock_path.unlink();self.last_clock_publish=None
        payload='' if not alert else '%s %s %s\n'%(alert['seq'],alert['species'],alert['expires']);
        for p,b in [('attention.txt',payload.encode()),('attention.json',json.dumps(alert).encode()),('status.txt',(label+'\n').encode())]:
            target=self.run/p
            if not target.exists() or target.read_bytes()!=b:atomic(target,b)
    def handle(self,method,p):
        if self.failed:raise RuntimeError('SAVE_FAILED: restart and inspect')
        utc,trusted=self.advance(publish=method not in ('ui_frame','ui_open'));now=time.monotonic()
        if self.ui_token and now-self.ui_last>5:self.query('ui_close');self.ui_token=None
        if method=='status' or method=='snapshot' or method=='events':return self.query(method,p)
        if method=='flush':self.advance(force=True);return {'flushed':True}
        if method=='clock_sync':
            if p.get('confirm') is not True:raise ValueError('explicit clock confirmation required')
            self.clock.confirm(utc);self.query('confirm_clock',utc=utc,trusted=True);self.publish(False);return {'clock_valid':True}
        if method=='clock_set':
            if not self.ui_token or p.get('token')!=self.ui_token or p.get('confirm') is not True or type(p.get('utc')) is not int:raise ValueError('explicit UI clock confirmation required')
            self.ui_last=now;self.rebase_manual(p['utc']);return {'clock_valid':True}
        if method=='timezone':self.advance(force=True);return self.query('timezone',p)
        if method=='action':
            if p.get('action') in ('admit_companion','confirm_clock') or not isinstance(p.get('operation_id'),str) or not isinstance(p.get('action'),str):raise ValueError('invalid action')
            r=self.query(method,p);self.publish(True);return r
        if method=='ui_open':
            if self.ui_token:raise ValueError('UI_BUSY')
            self.query(method);self.ui_token=secrets.token_hex(12);self.ui_last=now;return {'token':self.ui_token}
        if method in ('ui_frame','ui_close'):
            if not self.ui_token or p.get('token')!=self.ui_token:raise ValueError('UI_SESSION_INVALID')
            self.ui_last=now;r=self.query(method,p)
            if r.pop('confirm',False):
                if MIN_UTC<=utc<=MAX_UTC:
                    self.clock.confirm(utc);self.query('confirm_clock',utc=utc,trusted=True);self.publish(False);r=self.query('ui_frame',{'operation_id':secrets.token_hex(12)})
                else:
                    r['commands'] += [['R',8,211,304,28,'e7eff9'],['T',160,213,'344563','c','System time is unset.'],['T',160,225,'344563','c','Set clock before confirming.']]
            if method=='ui_close':self.ui_token=None
            else:
                view=self.query('status');r['clock_valid']=view['clock_valid'];r['clock_utc']=utc;r['saved_utc']=view['utc']
            self.publish(True);return r
        raise ValueError('UNKNOWN_METHOD')

def serve(root, run=None):
    run=runtime() if run is None else Path(run);run.mkdir(mode=0o700,exist_ok=True);st=run.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:raise RuntimeError('unsafe runtime')
    with (run/'owner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        sock=run/'service.sock';sock.unlink(missing_ok=True) if sys.version_info>=(3,8) else (sock.unlink() if sock.exists() else None)
        atomic(run/'attention.txt',b'');atomic(run/'attention.json',b'null');atomic(run/'status.txt',b'offline\n');(run/'clock.txt').unlink(missing_ok=True)
        manifest=json.loads((root/'PokemonPet'/'core-package.json').read_text())
        milestone=manifest.get('milestone');assert manifest.get('integration_api')==1 and type(milestone) is int and milestone>=11,'incompatible pet package'
        highest=root/'PetData'/'highest-milestone.txt'
        if highest.exists() and int(highest.read_text())>milestone:raise RuntimeError('pet downgrade refused')
        owner=Owner(root,run);atomic(highest,(str(milestone)+'\n').encode())
        # A trusted backup recovery can move the event cursor back. Initial history is
        # suppressed by Owner, so clearing only this transient dedupe file is safe.
        if (run/'played').exists():(run/'played').unlink()
        tz=root/'PetTimezone.txt'
        if tz.is_file():
            try:
                offset=int(tz.read_text().strip());assert -840<=offset<=840;owner.handle('timezone',{'offset':offset})
            except (ValueError,AssertionError) as exc:print('PET_TIMEZONE_INVALID',exc,flush=True)
        server=socket.socket(socket.AF_UNIX);server.bind(str(sock));os.chmod(str(sock),0o600);server.listen(4)
        stop=[False]
        def stopping(*_):
            stop[0]=True;server.close()
        signal.signal(signal.SIGTERM,stopping);signal.signal(signal.SIGINT,stopping)
        try:
            while not stop[0]:
                s=owner.query('status');due=s.get('next_due_utc')
                try:
                    if stop[0]:break
                    server.settimeout(max(.1,min(30,(due-owner.clock.last[0]) if due and owner.clock.last else 30, max(.1,5-(time.monotonic()-owner.ui_last)) if owner.ui_token else 30)))
                    conn,_=server.accept()
                except socket.timeout:owner.advance();continue
                except OSError:
                    if stop[0]:break
                    raise
                with conn:
                    conn.settimeout(1);ident=None
                    try:
                        if hasattr(socket,'SO_PEERCRED'):
                            import struct
                            if struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]!=os.getuid():raise ValueError('unauthorized')
                        with conn.makefile('rb') as f:line=f.readline(MAX+1)
                        if len(line)>MAX or not line.endswith(b'\n'):raise ValueError('invalid frame')
                        q=json.loads(line);ident=q.get('id');assert q.get('version')==1 and isinstance(q.get('params',{}),dict)
                        result=owner.handle(q['method'],q.get('params',{}));reply={'id':ident,'ok':True,'result':result}
                    except Exception as ex:reply={'id':ident,'ok':False,'error':str(ex)[:300]}
                    try:
                        b=json.dumps(reply,separators=(',',':')).encode()+b'\n';conn.sendall(b if len(b)<=MAX else b'{"ok":false,"error":"RESPONSE_TOO_LARGE"}\n')
                    except OSError:pass
                if owner.failed:raise RuntimeError('durable commit failed')
        finally:
            if not owner.failed:owner.advance(force=True);owner.query('ui_close')
            server.close();sock.unlink();atomic(run/'attention.txt',b'');atomic(run/'status.txt',b'offline\n');(run/'clock.txt').unlink(missing_ok=True)
def recover(root):
    run=runtime();run.mkdir(mode=0o700,exist_ok=True)
    with (run/'owner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=root/'PetData'/'journey.save';backup=Path(str(path)+'.bak');lua=Lua(root/'PokemonPet')
        b=read_save(backup)
        if b is None:raise RuntimeError('backup missing')
        lua.call('pet_validate',b)
        old=read_save(path)
        if old is not None:
            try:lua.call('pet_validate',old)
            except RuntimeError:pass
            else:raise RuntimeError('primary is valid; recovery refused')
            atomic(path.with_name('corrupt-'+secrets.token_hex(8)+'.save'),old)
        atomic(path,b)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='--recover-backup':recover(Path(sys.argv[1]))
    elif len(sys.argv)==2:serve(Path(sys.argv[1]))
    else:sys.exit(2)
