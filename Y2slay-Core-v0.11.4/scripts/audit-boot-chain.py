#!/usr/bin/env python3
"""Read-only inventory of the pinned RG280V base; no device access or binary patches."""
import argparse, gzip, importlib.util, json, struct, tempfile, zipfile, zlib
from pathlib import Path
spec=importlib.util.spec_from_file_location('image_builder',Path(__file__).with_name('build-image.py'))
im=importlib.util.module_from_spec(spec);spec.loader.exec_module(im)

def dtb_info(d):
    magic,total,st,ss,_,version,_,_,ns,nt=struct.unpack_from('>10I',d)
    im.require(magic==0xd00dfeed and total==len(d) and version==17 and st+nt<=total and ss+ns<=total,'Unexpected appended DTB')
    p=st; stack=[]; info={}
    while p<st+nt:
        t=struct.unpack_from('>I',d,p)[0];p+=4
        if t==1:
            end=d.index(0,p,st+nt);stack.append(d[p:end].decode('ascii'));p=(end+4)&~3
        elif t==2:
            im.require(bool(stack),'DTB node underflow');stack.pop()
        elif t==3:
            n,o=struct.unpack_from('>II',d,p);p+=8
            im.require(o<ns and p+n<=st+nt,'Invalid DTB property')
            name=d[ss+o:d.index(0,ss+o,ss+ns)].decode('ascii');val=d[p:p+n];p=(p+n+3)&~3
            if (stack==[''] and name in ('model','compatible')) or (stack==['','chosen'] and name in ('bootargs','stdout-path')):
                info[name]=val.rstrip(b'\0').decode('ascii').split('\0')
        elif t==4: continue
        elif t==9:
            im.require(not stack,'DTB incomplete');return info
        else: raise ValueError('Invalid DTB token')
    raise ValueError('DTB END missing')

def kernel_info(b):
    magic,hcrc,ts,n,load,entry,dcrc,os,arch,typ,comp,name=struct.unpack_from('>7I4B32s',b)
    im.require(magic==0x27051956 and (os,arch,typ,comp)==(5,5,2,0),'Unexpected uImage type')
    im.require(zlib.crc32(b[:4]+b'\0'*4+b[8:64])==hcrc,'uImage header CRC mismatch')
    im.require(64+n<len(b) and zlib.crc32(b[64:64+n])==dcrc,'uImage data CRC mismatch')
    dtb=b[64+n:];info=dtb_info(dtb)
    im.require(info.get('compatible')==['ylm,rg280v','ingenic,jz4770'],'Wrong target DTB')
    return {'name':name.rstrip(b'\0').decode('ascii'),'payload_bytes':n,'load_address':hex(load),'entry_address':hex(entry),'timestamp':ts,'header_and_payload_crc':'verified','appended_dtb_sha256':im.digest(dtb),'device_tree':info}

def audit(f):
    f.seek(0,2);im.require(f.tell()==im.SIZE,'Unexpected base size')
    pre=im.readat(f,0,im.BOOT);fat=im.BootFAT(f)
    components={}
    for name,(_,e) in fat.entries.items():
        if not e[11]&16:
            b=fat.read(name);components[name]={'bytes':len(b),'sha256':im.digest(b)}
    import hashlib
    for name,checksum in [('UZIMAGE BIN','UZIMAG~1SHA'),('MININI~1   ','MININI~1SHA'),('MODULE~1SQU','MODULE~1SHA'),('ROOTFS~1SQU','ROOTFS~1SHA')]:
        im.require(fat.read(checksum)==hashlib.sha1(fat.read(name)).hexdigest().encode()+b'\n','Boot SHA-1 mismatch: '+name)
    im.require(components['ROOTFS~1SQU']['sha256']==im.STOCK,'Wrong stock rootfs')
    tokens=['splash','logo.nologo','console=tty0','console=ttyS2,57600','init=/mininit-syspart','earlycon']
    return {'prepartition_sha256':im.digest(pre),'boot_files':components,'kernel':kernel_info(fat.read('UZIMAGE BIN')),'bootloader_literal_strings_present':[x for x in tokens if x.encode()+b'\0' in pre], 'note':'Literal strings do not establish active kernel arguments. Read /proc/cmdline on hardware. No boot files modified.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);a=p.parse_args();im.regular(a.base)
    with tempfile.TemporaryDirectory(prefix='y2-boot-audit-') as tmp:
        g=Path(tmp)/'base.gz';r=Path(tmp)/'base.img'
        import shutil
        with zipfile.ZipFile(a.base) as z,z.open('Y2slay-RG280V-experimental/Y2slay-RG280V-v0.2.img.gz') as src,g.open('wb') as dst:shutil.copyfileobj(src,dst)
        im.require(im.filehash(g)==im.BASE_GZ,'Unrecognized base image')
        with gzip.open(g,'rb') as src,r.open('wb') as dst:im.copy_sparse(src,dst,im.SIZE);im.require(not src.read(1),'Oversized base image')
        with r.open('rb') as f: print(json.dumps(audit(f),indent=2))
if __name__=='__main__':main()
