#!/usr/bin/env python3
"""Checked post-flash pet installation. Code and save data stay separate.

Runs as the existing unprivileged console user before the single-writer pet
service starts. Supplied archives are user-approved pet code, not privileged
firmware updates; ZIP CRCs, per-file hashes and lifecycle validation are checked.
"""
import argparse,fcntl,hashlib,json,os,re,shutil,stat,subprocess,sys,tempfile,uuid,zipfile
from pathlib import Path,PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pet_archive import PetArchive
from update_engine import UpdateError,atomic,atomic_json,hash_file,load_json,no_links,read_file,sync_dir,version

ALLOW=('pet/','data/','catalog/','art/runtime/','art/cries/','starter_assets/')
REQUIRED=('pet/journey.lua','pet/store.lua','pet/ui.lua')
MAX_TOTAL=512*1024*1024
MAX_ARCHIVE=256*1024*1024
MAX_FILES=30000

def inspect(archive):
    st=archive.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>MAX_ARCHIVE:raise UpdateError('Unsafe or oversized pet archive')
    with PetArchive(archive) as z:
        names=z.namelist()
        for name in names:
            p=PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name:raise UpdateError('Unsafe pet archive name')
        if len(names)>MAX_FILES+2048 or len(names)!=len(set(names)):raise UpdateError('Excessive or duplicate pet archive entries')
        roots=[name[:-len('pet/journey.lua')] for name in names if name.endswith('pet/journey.lua')]
        roots=[root for root in roots if all(root+f in names for f in REQUIRED)]
        if len(roots)!=1:raise UpdateError('Pet archive must contain exactly one complete package')
        prefix=roots[0];metadata=None
        if prefix+'core-package.json' in names:
            item=z.getinfo(prefix+'core-package.json')
            if item.file_size>8192:raise UpdateError('Oversized pet metadata')
            metadata=load_json(z.read(item))
        else:
            # The owner's supplied RC1.11 source convention. Runtime contract
            # tests are still mandatory before this inferred port is installed.
            docs=[name for name in names if name.startswith(prefix) and re.search(r'Y2slay-Pet-Integration-v0\.13\.12\.md$',name)]
            if not docs or z.getinfo(docs[0]).file_size>65536:raise UpdateError('Source archive needs a compatible Core manifest or RC1.11 integration note')
            note=z.read(docs[0]).decode('utf-8',errors='replace')
            if 'v0.13.12' not in note or 'RC1.11' not in note:raise UpdateError('Pet source identity is unclear')
            metadata={'integration_api':1,'milestone':13,'pet_version':'0.13.12','release':'RC1.11','native_core_min':'1.0.0'}
        if not isinstance(metadata,dict) or metadata.get('integration_api')!=1 or type(metadata.get('milestone')) is not int or metadata['milestone']<11:raise UpdateError('Incompatible pet integration API')
        version(metadata.get('pet_version'));files=[];total=0
        for item in z.infolist():
            if not item.filename.startswith(prefix):continue
            relative=item.filename[len(prefix):]
            if not relative.startswith(ALLOW):continue
            p=PurePosixPath(relative)
            if p.is_absolute() or '..' in p.parts or '\\' in relative or any(ord(c)<32 for c in relative):raise UpdateError('Unsafe pet path')
            mode=(item.external_attr>>16)&0o170000
            if mode not in (0,stat.S_IFREG,stat.S_IFDIR) or item.flag_bits&1:raise UpdateError('Linked/encrypted pet entry')
            if item.is_dir():continue
            if item.file_size>16*1024*1024:raise UpdateError('Oversized pet asset')
            files.append((relative,item.filename,item.file_size));total+=item.file_size
        if total>MAX_TOTAL or len(files)>MAX_FILES or not set(REQUIRED)<=set(f[0] for f in files):raise UpdateError('Incomplete or excessive pet payload')
        return metadata,files,total

class Installer:
    def __init__(self,root,share=Path('/usr/share/y2slay'),run=None,fault=None):
        self.root=Path(root);self.share=Path(share);self.store=self.root/'.pet-updates';self.run=Path(run) if run else Path('/tmp/y2slay-pet-'+str(os.getuid()));self.fault=fault or (lambda phase:None)
        if self.root.is_symlink() or not self.root.is_dir() or self.store.is_symlink():raise UpdateError('Pet/user storage unavailable')
        self.store.mkdir(mode=0o700,exist_ok=True);self.journal=self.store/'transaction.json'
    def current_version(self):
        p=self.root/'PokemonPet/core-package.json'
        try:m=load_json(read_file(p,8192));version(m.get('pet_version'));return m['pet_version']
        except FileNotFoundError:return '0.0.0'
    def prepare(self,archive):
        no_links(archive,self.root);meta,files,total=inspect(archive)
        if version(meta['pet_version'])<=version(self.current_version()):raise UpdateError('Same or older pet version refused')
        free=os.statvfs(self.store)
        if free.f_bavail*free.f_frsize<total+16*1024*1024:raise UpdateError('Insufficient space for safe pet installation')
        if (self.store/'pending.json').exists():raise UpdateError('A pet update is already prepared')
        stage=Path(tempfile.mkdtemp(prefix='stage-',dir=self.store));package=stage/'PokemonPet';package.mkdir();entries=[]
        try:
            with PetArchive(archive) as z:
                for relative,name,size in files:
                    destination=package/relative;destination.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256();written=0
                    with z.open(name) as source,destination.open('xb') as out:
                        for block in iter(lambda:source.read(65536),b''):
                            written+=len(block)
                            if written>size:raise UpdateError('Pet entry grew')
                            h.update(block);out.write(block)
                        out.flush();os.fsync(out.fileno())
                    if written!=size:raise UpdateError('Truncated pet entry')
                    entries.append({'path':relative,'size':size,'sha256':h.hexdigest()})
            meta=dict(meta);meta['source_archive_sha256']=hash_file(archive)
            atomic_json(package/'core-package.json',meta)
            atomic(package/'launch.sh',b'#!/bin/sh\nexec /usr/bin/python3 /usr/share/y2slay/pet-frontend.py\n',0o755)
            for name in ('core-package.json','launch.sh'):
                p=package/name;entries.append({'path':name,'size':p.stat().st_size,'sha256':hash_file(p)})
            atomic_json(stage/'files.json',entries)
            for directory,_,_ in os.walk(stage,topdown=False):sync_dir(Path(directory))
            atomic_json(self.store/'pending.json',{'stage':stage.name,'version':meta['pet_version'],'archive_sha256':meta['source_archive_sha256']})
            return meta
        except BaseException:shutil.rmtree(stage);raise
    def pending(self):
        value=load_json(read_file(self.store/'pending.json',8192));name=value.get('stage','')
        if not re.fullmatch('stage-[a-zA-Z0-9_-]+',name):raise UpdateError('Invalid pet staging identity')
        version(value.get('version'));return value
    def check_stage(self,stage,package=None):
        no_links(stage,self.store);entries=load_json(read_file(stage/'files.json',8*1024*1024))
        if not isinstance(entries,list) or not 1<=len(entries)<=MAX_FILES+2:raise UpdateError('Invalid staged pet manifest')
        package=stage/'PokemonPet' if package is None else package;actual=set();expected=set()
        for e in entries:
            relative=e.get('path');p=PurePosixPath(relative) if isinstance(relative,str) else None
            if not p or p.is_absolute() or '..' in p.parts or '\\' in relative or relative in expected:raise UpdateError('Unsafe staged pet path')
            expected.add(relative);path=package/relative;no_links(path,self.root)
            if not path.is_file() or path.stat().st_size!=e['size'] or hash_file(path)!=e['sha256']:raise UpdateError('Staged pet integrity check failed')
        for directory,dirs,files in os.walk(package,followlinks=False):
            if any((Path(directory)/d).is_symlink() for d in dirs):raise UpdateError('Linked pet directory')
            actual.update(str((Path(directory)/f).relative_to(package)) for f in files)
        if actual!=expected:raise UpdateError('Unlisted staged pet file')
    def snapshot_saves(self,folder):
        source=self.root/'PetData';folder.mkdir(mode=0o700);entries={};total=0
        if not source.exists():return entries
        if source.is_symlink():raise UpdateError('Linked pet saves refused')
        for p in sorted(source.rglob('*')):
            if p.is_symlink():raise UpdateError('Linked pet save entry refused')
            if not p.is_file():continue
            if len(entries)>=128:raise UpdateError('Unexpected pet save file count')
            raw=read_file(p,4*1024*1024);total+=len(raw)
            if total>16*1024*1024:raise UpdateError('Pet backup exceeds bounded size')
            relative=p.relative_to(source);out=folder/relative;out.parent.mkdir(parents=True,exist_ok=True);atomic(out,raw);entries[str(relative)]=hashlib.sha256(raw).hexdigest()
        return entries
    def recover(self,prefer_old=False):
        try:j=load_json(read_file(self.journal,8192))
        except FileNotFoundError:return
        if not re.fullmatch('stage-[a-zA-Z0-9_-]+',str(j.get('stage',''))) or not re.fullmatch('previous-[a-f0-9]{32}',str(j.get('backup',''))):raise UpdateError('Invalid pet recovery journal')
        active=self.root/'PokemonPet';old=self.store/j['backup'];stage=self.store/j['stage']
        for p in (active,old,stage):no_links(p,self.root)
        if prefer_old and old.is_dir():
            if active.exists():
                if (stage/'PokemonPet').exists():raise UpdateError('Ambiguous pet rollback staging')
                os.rename(active,stage/'PokemonPet')
            os.rename(old,active);sync_dir(self.root)
        elif not active.exists():
            if (stage/'PokemonPet').is_dir():self.check_stage(stage);os.rename(stage/'PokemonPet',active)
            elif old.is_dir():os.rename(old,active)
            else:raise UpdateError('No pet code available for transaction recovery')
            sync_dir(self.root)
        if not prefer_old and active.is_dir() and not (stage/'PokemonPet').exists():
            self.check_stage(stage,active)
            m=load_json(read_file(active/'core-package.json',8192))
            if m.get('pet_version')!=j['version']:raise UpdateError('Recovered pet version mismatch')
            (self.store/'pending.json').unlink(missing_ok=True)
            atomic_json(self.root/'Pet-install-report.json',{'installed':True,'version':j['version'],'recovered_transaction':True,'backup':j['backup'],'validation':j.get('validation',{}),'hardware_renderer_test':False})
        self.journal.unlink();sync_dir(self.store)
    def apply(self):
        self.run.mkdir(mode=0o700,parents=True,exist_ok=True)
        with (self.run/'owner.lock').open('a') as owner,(self.root/'.pokemon-pet.lock').open('a') as foreground:
            fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(foreground,fcntl.LOCK_EX|fcntl.LOCK_NB);self.recover()
            try:pending=self.pending()
            except FileNotFoundError:return None
            stage=self.store/pending['stage'];self.check_stage(stage)
            if version(pending['version'])<=version(self.current_version()):raise UpdateError('Pet update would downgrade or reinstall current code')
            # Validation is delayed to this quiescent point: no second pet VM
            # competes with the active owner or writes to its live save.
            actual_save=self.root/'PetData/journey.save';actual_backup=Path(str(actual_save)+'.bak')
            prior=read_file(actual_save,1024*1024) if actual_save.exists() else None
            with tempfile.TemporaryDirectory(prefix='.validate-',dir=self.store) as temporary:
                scratch=Path(temporary);data=scratch/'PetData';data.mkdir()
                if prior is not None:atomic(data/'journey.save',prior)
                if actual_backup.exists():atomic(data/'journey.save.bak',read_file(actual_backup,1024*1024))
                command=[sys.executable,'-I',str(Path(__file__).with_name('pet_validate.py')),str(stage/'PokemonPet'),str(data/'journey.save'),'--core-share',str(self.share)]
                env=dict(os.environ,Y2SLAY_CORE_ROOT=str(scratch),Y2SLAY_PET_ROOT=str(stage/'PokemonPet'))
                result=subprocess.run(command,cwd=scratch,env=env,capture_output=True,text=True,timeout=45)
            if result.returncode:raise UpdateError('Pet lifecycle/save validation failed: '+result.stderr[-500:])
            after=read_file(actual_save,1024*1024) if actual_save.exists() else None
            if prior!=after:raise UpdateError('Live pet save changed; installation refused')
            validation=load_json(result.stdout);token=uuid.uuid4().hex;backup='previous-'+token
            saves=self.snapshot_saves(self.store/('saves-'+token));self.fault('after_validation')
            atomic_json(self.journal,{'stage':stage.name,'backup':backup,'version':pending['version'],'validation':validation})
            active=self.root/'PokemonPet'
            if active.is_symlink():raise UpdateError('Linked active pet directory refused')
            if active.exists():os.rename(active,self.store/backup);sync_dir(self.root);sync_dir(self.store)
            self.fault('after_old_rename')
            os.rename(stage/'PokemonPet',active);sync_dir(self.root);self.fault('after_new_rename')
            self.journal.unlink();(self.store/'pending.json').unlink();sync_dir(self.store)
            report={'installed':True,'version':pending['version'],'backup':backup,'save_backup':'saves-'+token,'saved_files_sha256':saves,'validation':validation,'hardware_renderer_test':False}
            atomic(self.root/'ENABLE-POKEMON-PET.txt',b'Checked pet package installed\n')
            atomic_json(self.root/'Pet-install-report.json',report);self.prune();return report
    def apply_checked(self):
        """Reject failed requests once; preserve pending work while an owner is busy."""
        try:return self.apply()
        except BlockingIOError:raise
        except Exception as error:
            # This wrapper is only called at session startup, before the owner.
            # Restore old code if an ordinary failure interrupted the swap.
            self.recover(prefer_old=True)
            (self.store/'pending.json').unlink(missing_ok=True)
            sync_dir(self.store)
            atomic_json(self.root/'Pet-install-report.json',{'installed':False,'error':str(error)[:500],'hardware_renderer_test':False})
            raise
    def prune(self):
        old=sorted(self.store.glob('previous-*'),key=lambda p:p.stat().st_mtime,reverse=True)
        for p in old[2:]:
            if p.is_dir() and not p.is_symlink() and re.fullmatch('previous-[a-f0-9]{32}',p.name):
                token=p.name[len('previous-'):];shutil.rmtree(p);backup=self.store/('saves-'+token)
                if backup.is_dir() and not backup.is_symlink():shutil.rmtree(backup)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');p.add_argument('--prepare',type=Path);p.add_argument('--core-share',type=Path,default=Path('/usr/share/y2slay'));p.add_argument('root',type=Path);a=p.parse_args()
    if os.geteuid()==0:raise SystemExit('Pet installation must run as the console user, not root')
    try:
        installer=Installer(a.root,a.core_share)
        if a.prepare:result=installer.prepare(a.prepare)
        elif a.apply:result=installer.apply_checked()
        else:p.error('Select prepare or apply')
        print(json.dumps(result))
    except Exception as e:print('PET_INSTALL_REJECTED '+str(e),file=sys.stderr);raise SystemExit(1)
