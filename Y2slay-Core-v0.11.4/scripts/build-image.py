#!/usr/bin/env python3
"""Offline, pinned RG280V image assembler. Never accepts block devices.
Only two existing FAT files and optional new data files are changed.
"""
import argparse, gzip, hashlib, json, os, shutil, stat, struct, subprocess, tempfile, zipfile
from pathlib import Path
BASE_GZ='e5d1b349604ea445adb3fa333c31c244a618d4bf3626279d5422b7fd46754585'
STOCK='4ace023b9ea566e025e926e5a1106bcb60d38f8c1251acea84e9d5d16eee2173'
PREVIEW='9fbebd538e363a0342af36ba5945c526ff0eaec02883cb6ce58cd59bf502ab11'
SIZE=3355443200; BOOT=32*512; DATA=819200*512; CHUNK=4*1024*1024
HERE=Path(__file__).resolve().parent

def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(data): return hashlib.sha256(data).hexdigest()
def filehash(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def regular(p):
    require(stat.S_ISREG(p.lstat().st_mode),f'Not a regular file: {p}')
def copy_sparse(src,dst,n=None):
    total=0; zero=b'\0'*CHUNK
    while n is None or total<n:
        b=src.read(CHUNK if n is None else min(CHUNK,n-total))
        if not b: break
        if b==zero[:len(b)]: dst.seek(len(b),1)
        else: dst.write(b)
        total+=len(b)
    if n is not None: require(total==n,'Short image copy')
    dst.truncate(dst.tell()); return total

def readat(f,off,n):
    f.seek(off); b=f.read(n); require(len(b)==n,'Short read'); return b
def writeat(f,off,b): f.seek(off); f.write(b)

class BootFAT:
    def __init__(self,f):
        self.f=f; m=readat(f,0,512)
        require(m[510:]==b'\x55\xaa','Invalid MBR')
        entries=[(m[450+i*16],*struct.unpack_from('<II',m,454+i*16)) for i in range(4)]
        require(entries==[(11,32,819168),(131,819200,5734400),(0,0,0),(0,0,0)],'Unexpected partition layout')
        b=readat(f,BOOT,512); self.bpb=b
        ss=struct.unpack_from('<H',b,11)[0]; sp=b[13]; rs=struct.unpack_from('<H',b,14)[0]; nf=b[16]; fat=struct.unpack_from('<I',b,36)[0]; root=struct.unpack_from('<I',b,44)[0]
        require((ss,sp,rs,nf,fat,root)==(512,8,32,2,800,2),'Unexpected FAT geometry')
        total=struct.unpack_from('<I',b,32)[0]; require(total<=819168,'Invalid FAT length')
        self.cs=ss*sp; self.fo=BOOT+rs*ss; self.fb=fat*ss; self.do=self.fo+nf*self.fb
        self.max=(total-rs-nf*fat)//sp+1
        a=readat(f,self.fo,self.fb);require(a==readat(f,self.fo+self.fb,self.fb),'FAT mirrors differ')
        self.fat=list(struct.unpack('<%dI'%(self.fb//4),a)); self.entries={}
        for c in self.chain(root):
            off=self.pos(c); d=readat(f,off,self.cs)
            for i in range(0,len(d),32):
                e=d[i:i+32]
                if not e[0]: return
                if e[0]==229 or e[11]==15 or e[11]&8: continue
                name=e[:11].decode('ascii'); require(name not in self.entries,'Duplicate root entry')
                self.entries[name]=(off+i,e)
    def pos(self,c): require(2<=c<=self.max,'Cluster out of bounds');return self.do+(c-2)*self.cs
    def chain(self,c):
        seen=set(); out=[]
        while c<0x0ffffff8:
            require(2<=c<=self.max and c not in seen,'Broken FAT chain');seen.add(c);out.append(c);c=self.fat[c]&0x0fffffff
        return out
    def entry(self,name):
        off,e=self.entries[name]; c=(struct.unpack_from('<H',e,20)[0]<<16)|struct.unpack_from('<H',e,26)[0]; n=struct.unpack_from('<I',e,28)[0];return off,e,c,n
    def read(self,name):
        _,e,c,n=self.entry(name); require(not e[11]&16,'Not a regular boot file')
        chain=self.chain(c);require(len(chain)==(n+self.cs-1)//self.cs,'Unexpected allocated length')
        return b''.join(readat(self.f,self.pos(x),self.cs) for x in chain)[:n]
    def replace(self,name,b):
        off,e,c,n=self.entry(name); old=self.chain(c); require(len(old)==(n+self.cs-1)//self.cs,'Unexpected old chain')
        count=(len(b)+self.cs-1)//self.cs; require(count>0,'Empty replacement')
        # Reuse current allocation; allocate only from verified free clusters.
        new=old[:count]; need=count-len(new)
        if need:
            free=[i for i in range(2,self.max+1) if self.fat[i]&0x0fffffff==0];require(len(free)>=need,'Boot partition full');new+=free[:need]
        for i in old: self.fat[i]&=0xf0000000
        for j,i in enumerate(new):
            self.fat[i]=(self.fat[i]&0xf0000000)|(new[j+1] if j+1<len(new) else 0x0fffffff)
            writeat(self.f,self.pos(i),b[j*self.cs:(j+1)*self.cs].ljust(self.cs,b'\0'))
        ent=bytearray(e);struct.pack_into('<H',ent,20,new[0]>>16);struct.pack_into('<H',ent,26,new[0]&65535);struct.pack_into('<I',ent,28,len(b));writeat(self.f,off,ent)
        self.entries[name]=(off,bytes(ent))
    def finish(self):
        a=struct.pack('<%dI'%len(self.fat),*self.fat);writeat(self.f,self.fo,a);writeat(self.f,self.fo+self.fb,a)
        # Recompute free count and next free hint in primary and backup FSInfo.
        free=[i for i in range(2,self.max+1) if self.fat[i]&0x0fffffff==0]
        info=struct.unpack_from('<H',self.bpb,48)[0]; backup=struct.unpack_from('<H',self.bpb,50)[0]
        for sec in (info,backup+info):
            if sec>=32: continue
            off=BOOT+sec*512; b=bytearray(readat(self.f,off,512))
            if struct.unpack_from('<I',b,0)[0]==0x41615252 and struct.unpack_from('<I',b,484)[0]==0x61417272 and b[508:]==b'\0\0\x55\xaa':
                struct.pack_into('<II',b,488,len(free),free[0] if free else 0xffffffff);writeat(self.f,off,b)
        self.f.flush()

def stage_pet(zpath,stage):
    with zipfile.ZipFile(zpath) as z:
        seen=set()
        for i in z.infolist():
            p=Path(i.filename)
            if (p.parts and p.parts[0]=='PokemonPet') or i.filename=='ENABLE-POKEMON-PET.txt':
                require(not p.is_absolute() and '..' not in p.parts and '\\' not in i.filename,'Unsafe pet path')
                require(i.filename not in seen,'Duplicate pet path');seen.add(i.filename)
                require(((i.external_attr>>16)&0o170000) in (0,0o100000,0o040000),'Nonregular pet entry')
                dest=stage/p
                if i.is_dir():dest.mkdir(parents=True,exist_ok=True);continue
                dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as r, dest.open('wb') as w:shutil.copyfileobj(r,w)
        require((stage/'PokemonPet/pet/journey.lua').is_file() and (stage/'ENABLE-POKEMON-PET.txt').is_file(),'Incomplete pet package')
        require(json.loads((stage/'PokemonPet/core-package.json').read_text()),'Missing package metadata')

def build(a):
    for p in (a.base,a.rootfs,a.sha1,a.pet):regular(p)
    require(not a.output.exists() and not a.output.is_symlink(),'Output already exists')
    require(a.output.name.endswith('.img.gz'),'Output must be .img.gz')
    root=a.rootfs.read_bytes(); sha=a.sha1.read_bytes(); require(root[:4]==b'hsqs','Not SquashFS');require(sha==hashlib.sha1(root).hexdigest().encode()+b'\n','Rootfs SHA-1 mismatch')
    expected=a.sha256.lower();require(len(expected)==64 and digest(root)==expected,'Rootfs SHA-256 mismatch')
    if a.preview:require(expected==PREVIEW,'Preview requires the verified v0.11.4m rootfs')
    with tempfile.TemporaryDirectory(prefix='y2-image-',dir=a.workdir) as tmp:
        t=Path(tmp); gz=t/'base.gz'; img=t/'image.img'; ext=t/'data.ext4'; stage=t/'stage/Y2slay';stage.mkdir(parents=True)
        with zipfile.ZipFile(a.base) as z, z.open('Y2slay-RG280V-experimental/Y2slay-RG280V-v0.2.img.gz') as r,gz.open('wb') as w:shutil.copyfileobj(r,w)
        require(filehash(gz)==BASE_GZ,'Unrecognized base image')
        with gzip.open(gz,'rb') as r,img.open('wb') as w:require(copy_sparse(r,w,SIZE)==SIZE and not r.read(1),'Wrong base size')
        print('Verified pinned base; raw size',SIZE,flush=True)
        with img.open('r+b') as f:
            before=readat(f,0,BOOT); fat=BootFAT(f); old=fat.read('ROOTFS~1SQU');require(digest(old)==STOCK,'Stock rootfs differs')
            require(fat.read('ROOTFS~1SHA')==hashlib.sha1(old).hexdigest().encode()+b'\n','Stock SHA-1 differs')
            preserve={k:digest(fat.read(k)) for k,(_,e) in fat.entries.items() if not e[11]&16 and k not in ('ROOTFS~1SQU','ROOTFS~1SHA')}
            fat.replace('ROOTFS~1SQU',root);fat.replace('ROOTFS~1SHA',sha);fat.finish(); again=BootFAT(f)
            require(again.read('ROOTFS~1SQU')==root and again.read('ROOTFS~1SHA')==sha,'Boot pair readback mismatch')
            require(readat(f,0,BOOT)==before,'Prepartition bytes changed')
            require(all(digest(again.read(k))==v for k,v in preserve.items()),'Other boot file changed')
            f.seek(DATA)
            with ext.open('wb') as w:copy_sparse(f,w,SIZE-DATA)
        print('Verified rootfs pair, all other boot files and bootloader bytes',flush=True)
        stage_pet(a.pet,stage)
        if a.preview:
            s=(HERE.parent/'overlay/usr/share/y2slay/shell.sh').read_text(); old="printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit 0";require(s.count(old)==1,'Shell patch anchor missing'); (stage/'launch.sh').write_text(s.replace(old,"printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit \"$rc\""));(stage/'launch.sh').chmod(0o755)
        exe=t/'seed-data';subprocess.run(['cc','-O2','-Wall','-Wextra',str(HERE/'seed-data.c'),'-lext2fs','-lcom_err','-o',str(exe)],check=True)
        subprocess.run([str(exe),str(ext),str(stage),'write'],check=True)
        subprocess.run([str(exe),str(ext),str(stage),'verify'],check=True)
        if shutil.which('e2fsck'):
            subprocess.run(['e2fsck','-f','-n',str(ext)],check=True); ext_check='e2fsck passed'
        else:
            require(a.preview,'e2fsck required for full-build release');ext_check='e2fsck unavailable; file readback only'
        with img.open('r+b') as f, ext.open('rb') as r:
            f.seek(DATA)
            # Existing image may contain nonzero bytes in newly cleared blocks.
            # Compare first, then overwrite changed blocks, including zeros.
            while True:
                b=r.read(CHUNK)
                if not b:break
                pos=f.tell()
                if f.read(len(b))!=b:writeat(f,pos,b)
        require(img.stat().st_size==SIZE,'Final image size mismatch')
        # Verify partition copy independently before compression.
        with img.open('rb') as f, ext.open('rb') as r:
            f.seek(DATA)
            while True:
                b=r.read(CHUNK)
                if not b:break
                require(f.read(len(b))==b,'Data partition copy mismatch')
        if shutil.which('fsck.fat'):
            boot=t/'boot.fat'
            with img.open('rb') as f,boot.open('wb') as w:f.seek(BOOT);copy_sparse(f,w,DATA-BOOT)
            subprocess.run(['fsck.fat','-n',str(boot)],check=True);fat_check='fsck.fat passed'
        else:
            require(a.preview,'fsck.fat required for full-build release');fat_check='fsck.fat unavailable; FAT mirror/file readback only'
        part=a.output.with_name(a.output.name+'.partial');require(not part.exists() and not part.is_symlink(),'Partial output already exists')
        try:
            with img.open('rb') as r,part.open('xb') as out,gzip.GzipFile(filename='',mode='wb',fileobj=out,compresslevel=1,mtime=0) as w:shutil.copyfileobj(r,w,CHUNK)
            with gzip.open(part,'rb') as r,img.open('rb') as f:
                while True:
                    b=r.read(CHUNK)
                    if not b:break
                    require(f.read(len(b))==b,'Compressed image readback mismatch')
                require(not f.read(1),'Compressed image incomplete')
            os.replace(part,a.output)
        finally:
            if part.exists():part.unlink()
        h=filehash(a.output);a.output.with_name(a.output.name+'.sha256').write_text(h+'  '+a.output.name+'\n')
        report={'image_sha256':h,'image_bytes':SIZE,'base_gzip_sha256':BASE_GZ,'rootfs_sha256':expected,'pet_zip_sha256':filehash(a.pet),'kernel_and_bootloader':'unchanged','data_check':ext_check,'boot_check':fat_check,'preview_writable_launcher':a.preview,'other_boot_files_sha256':preserve,'physical_boot':'not tested'}
        a.output.with_name(a.output.name+'.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('base','rootfs','sha1','pet','output'):p.add_argument('--'+x,type=Path,required=True)
    p.add_argument('--sha256',required=True);p.add_argument('--preview',action='store_true');p.add_argument('--workdir',type=Path,default=None);a=p.parse_args();build(a)
