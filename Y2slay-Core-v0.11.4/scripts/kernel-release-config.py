#!/usr/bin/env python3
"""Recover exact release Buildroot config from the SDK; compare pinned rebuild recipe.
No installation, no kernel binary modification. Optional isolated baseline build.
"""
import argparse, hashlib, json, re, shutil, subprocess, tarfile, tempfile
from pathlib import Path

BUILDROOT='b7b803bdcb718ea6f63a268a7462dd011d1c977d'
SDK_SHA='25eb241e7088d93656d2aa42f57ba288849aa57415e0067428e8260283209c26'
MAX_CONFIG=2*1024*1024
# Confirmed by the upstream commit patch header. The pinned release SDK uses
# this exact abbreviated tarball URL, not a Git checkout or a branch.
RELEASE_LINUX_ARCHIVE='https://github.com/OpenDingux/linux/archive/757263488386.tar.gz'
RELEASE_LINUX_COMMIT='757263488386fda8f0c9846cc35a08df693b0964'
RELEASE_LINUX_FULL_ARCHIVE='https://github.com/OpenDingux/linux/archive/'+RELEASE_LINUX_COMMIT+'.tar.gz'

def require(ok,msg):
    if not ok: raise ValueError(msg)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def parse(text):
    result={}
    for line in text.splitlines():
        m=re.fullmatch(r'(BR2_[A-Za-z0-9_]+)=(.*)',line)
        if not m:
            m=re.fullmatch(r'# (BR2_[A-Za-z0-9_]+) is not set',line)
            if m: key,value=m[1],'n'
            else:continue
        else:key,value=m[1],m[2]
        require(key not in result,'Duplicate config key: '+key)
        result[key]=value
    return result

def read_sdk_config(archive):
    require(digest(archive)==SDK_SHA,'SDK SHA-256 mismatch')
    candidates=[]
    with tarfile.open(archive,'r:xz') as tf:
        for member in tf:
            if Path(member.name).name!='.config' or not member.isfile() or not 0<member.size<=MAX_CONFIG:continue
            with tf.extractfile(member) as f: data=f.read(MAX_CONFIG+1)
            try: cfg=parse(data.decode('utf-8'))
            except UnicodeError:continue
            if len(cfg)>100 and cfg.get('BR2_mipsel','n')=='y':candidates.append((member.name,data))
    require(len(candidates)==1,'Expected one MIPS Buildroot .config in verified SDK; found '+str(len(candidates)))
    return candidates[0]

def kernel_keys(config):
    return {k:v for k,v in config.items() if k.startswith(('BR2_LINUX_KERNEL','BR2_PACKAGE_HOST_LINUX_HEADERS','BR2_KERNEL_HEADERS','BR2_TOOLCHAIN_BUILDROOT')) or k in ('BR2_GLOBAL_PATCH_DIR','BR2_ARCH','BR2_GCC_VERSION','BR2_BINUTILS_VERSION','BR2_ENDIAN','BR2_mipsel','BR2_mips_32r2')}

def compare(sdk,generated):
    a,b=kernel_keys(sdk),kernel_keys(generated)
    return {k:[a.get(k,'n'),b.get(k,'n')] for k in sorted(a.keys()|b.keys()) if a.get(k,'n')!=b.get(k,'n')}

def source_pin(cfg):
    # Accept only a full Git object or the specifically verified release archive.
    # Do not accept arbitrary short hashes, tags, branches or archive hosts.
    enabled=cfg.get('BR2_LINUX_KERNEL')=='y'
    git_mode=cfg.get('BR2_LINUX_KERNEL_CUSTOM_GIT')=='y'
    tar_mode=cfg.get('BR2_LINUX_KERNEL_CUSTOM_TARBALL')=='y'
    other_mode=any(cfg.get('BR2_LINUX_KERNEL_'+key)=='y' for key in
                   ('LATEST_VERSION','LATEST_CIP_VERSION','LATEST_CIP_RT_VERSION','CUSTOM_VERSION','CUSTOM_HG','CUSTOM_SVN','CUSTOM_LOCAL'))
    if enabled and tar_mode and not git_mode and not other_mode:
        url=cfg.get('BR2_LINUX_KERNEL_CUSTOM_TARBALL_LOCATION','').strip('"')
        ok=url==RELEASE_LINUX_ARCHIVE
        return {'url':url,'revision':RELEASE_LINUX_COMMIT if ok else '',
                'immutable_supported':ok,'method':'release-tarball',
                'build_url':RELEASE_LINUX_FULL_ARCHIVE if ok else ''}
    url=cfg.get('BR2_LINUX_KERNEL_CUSTOM_REPO_URL','').strip('"')
    ref=cfg.get('BR2_LINUX_KERNEL_CUSTOM_REPO_VERSION','').strip('"')
    ok=(enabled and git_mode and not tar_mode and not other_mode and bool(re.fullmatch('[0-9a-f]{40}',ref)) and url.rstrip('/').removesuffix('.git')=='https://github.com/OpenDingux/linux')
    return {'url':url,'revision':ref,'immutable_supported':ok,'method':'git'}

def git(tree,*args):return subprocess.check_output(['git','-C',str(tree),*args],text=True).strip()
def run(*args):
    print('+',' '.join(map(str,args)),flush=True);subprocess.run(list(map(str,args)),check=True)

def prepare_release_archive(work):
    """Fetch the pinned Git object and create a checksum-verifiable source archive.

    This is a local archive of the exact commit, not a claimed upstream tarball hash.
    Git verifies the object graph; Buildroot verifies the generated archive bytes.
    """
    cache=work/'verified-linux-source';cache.mkdir()
    archive=cache/(RELEASE_LINUX_COMMIT+'.tar.gz')
    with tempfile.TemporaryDirectory(prefix='linux-git-',dir=work) as d:
        repo=Path(d)
        run('git','init','--bare',repo)
        run('git','-C',repo,'-c','fetch.fsckObjects=true','fetch','--depth=1','--no-tags','https://github.com/OpenDingux/linux.git',RELEASE_LINUX_COMMIT)
        require(git(repo,'rev-parse','FETCH_HEAD^{commit}')==RELEASE_LINUX_COMMIT,'Fetched Linux commit mismatch')
        run('git','-C',repo,'fsck','--full','--no-reflogs')
        tree_id=git(repo,'rev-parse',RELEASE_LINUX_COMMIT+'^{tree}')
        with archive.open('xb') as f:
            subprocess.run(['git','-C',str(repo),'-c','tar.tar.gz.command=gzip -n','archive','--format=tar.gz','--prefix=linux-'+RELEASE_LINUX_COMMIT+'/',RELEASE_LINUX_COMMIT],stdout=f,check=True)
    require(archive.stat().st_size>0,'Empty Linux archive')
    return archive,tree_id

def release_archive_build(tree,work,make_args,pin,report,save):
    # Both packages consume the same archive and the upstream headers hash file
    # is a symlink to linux/linux.hash. Never disable global hash verification.
    archive,tree_id=prepare_release_archive(work)
    checksum=digest(archive)
    hash_file=tree/'linux/linux.hash'
    header_hash=tree/'package/linux-headers/linux-headers.hash'
    require(hash_file.is_file() and not hash_file.is_symlink() and header_hash.resolve()==hash_file.resolve(),'Unexpected upstream hash file layout')
    original=hash_file.read_bytes()
    require(not any(line.split()[-1:]==[archive.name.encode()] for line in original.splitlines()),'Unexpected existing release archive hash')
    args=make_args+['LINUX_TARBALL='+pin['build_url'],
                    'LINUX_HEADERS_CUSTOM_TARBALL_LOCATION='+pin['build_url'],
                    'LINUX_DL_DIR='+str(archive.parent),
                    'LINUX_HEADERS_DL_DIR='+str(archive.parent)]
    report['baseline_source_override']={'kernel':pin['build_url'],'headers':pin['build_url']}
    report['verified_source_archive']={'commit':RELEASE_LINUX_COMMIT,'tree':tree_id,'filename':archive.name,'sha256':checksum,'bytes':archive.stat().st_size,'method':'git fetch exact commit, fsck, local git archive'}
    hash_file.write_bytes(original.rstrip(b'\n')+b'\n# Y2slay verified local Git archive\n'+f'sha256  {checksum}  {archive.name}\n'.encode())
    try:
        report['status']='source archive verification started; NOT FLASHABLE';save()
        # Fail before building GCC again if either package cannot verify its source.
        run(*args,'linux-headers-source','linux-source')
        require(digest(archive)==checksum,'Source archive changed during preflight')
        report['source_preflight_passed']=True
        # The custom uzImage target also builds a FIT image. It does not select
        # Buildroot's automatic U-Boot image dependency, so prepare the pinned
        # host mkimage explicitly before starting Linux (not in parallel).
        run(*args,'BR2_PACKAGE_HOST_UBOOT_TOOLS_FIT_SUPPORT=y','host-uboot-tools')
        report['baseline_host_tools']=['host-uboot-tools']
        report['status']='baseline started; NOT FLASHABLE';save()
        run(*args,'linux')
        require(digest(archive)==checksum,'Source archive changed during build')
    finally:
        hash_file.write_bytes(original)

def resolve(tree,sdk,out,work,baseline=False,jobs=2):
    tree=tree.resolve();out=out.resolve();work=work.resolve();out.mkdir(parents=True,exist_ok=True)
    require(git(tree,'rev-parse','HEAD')==BUILDROOT and not git(tree,'status','--porcelain'),'Wrong or dirty Buildroot checkout')
    require(not work.exists(),'Build directory must not exist')
    require(not work.is_relative_to(tree),'Build directory must be outside source')
    require(digest(sdk)==SDK_SHA,'SDK SHA-256 mismatch')
    # Exact command in release rebuild.sh, with out-of-tree output.
    run('make','-C',tree,'BR2_EXTERNAL='+str(tree/'board/opendingux'),'O='+str(work),'od_gcw0_defconfig')
    generated=work/'.config';shutil.copyfile(generated,out/'reconstructed-buildroot.config')
    name,data=read_sdk_config(sdk);(out/'sdk-buildroot.config').write_bytes(data)
    a,b=parse(data.decode()),parse(generated.read_text());differences=compare(a,b);pin=source_pin(a)
    report={'buildroot_commit':BUILDROOT,'sdk_sha256':SDK_SHA,'sdk_config_member':name,'sdk_config_sha256':digest(out/'sdk-buildroot.config'),'reconstructed_config_sha256':digest(generated),'kernel_settings_diff':differences,'all_settings_diff':{k:[a.get(k,'n'),b.get(k,'n')] for k in sorted(a.keys()|b.keys()) if a.get(k,'n')!=b.get(k,'n')},'linux_source':pin,'kernel_config_settings':kernel_keys(a),'status':'release config recovered; not a verified stock Linux .config'}
    def save():
        (out/'release-config-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)
    save()
    if not baseline:return
    require(not differences,'Release kernel settings differ; baseline withheld')
    require(pin['immutable_supported'],'Linux source is not a supported immutable release reference; baseline withheld')
    require(1<=jobs<=16,'Invalid jobs')
    # Let the release Buildroot machinery apply its own patches, config fragments,
    # toolchain and packaging rules. No hand-assembled config or guessed DTB.
    make_args=['make','-C',tree,'O='+str(work),'-j'+str(jobs)]
    if pin['method']=='release-tarball':
        require(a.get('BR2_KERNEL_HEADERS_AS_KERNEL')=='y','Expected headers to use the same kernel source')
        release_archive_build(tree,work,make_args,pin,report,save)
    else:
        run(*make_args,'BR2_PACKAGE_HOST_UBOOT_TOOLS_FIT_SUPPORT=y','host-uboot-tools')
        report['baseline_host_tools']=['host-uboot-tools']
        report['status']='baseline started; NOT FLASHABLE';save()
        run(*make_args,'linux')
    configs=[p for p in (work/'build').glob('linux-*/.config') if p.is_file()]
    require(len(configs)==1,'Expected exactly one built Linux config')
    linux=configs[0].parent
    shutil.copyfile(configs[0],out/'baseline-linux.config')
    report['baseline_linux_config_sha256']=digest(out/'baseline-linux.config')
    rel=linux/'include/config/kernel.release';require(rel.is_file(),'Missing kernel release')
    report['kernelrelease']=rel.read_text().strip();require(report['kernelrelease']=='5.17.0-opendingux','Unexpected baseline kernel release')
    # Copy only diagnostics and small selected products. Never promote to image-dist.
    products=[]
    paths=list((work/'images').glob('*'))+list(linux.rglob('uzImage.bin'))+list(linux.rglob('*rg280v*.dtb'))
    for p in sorted(set(paths)):
        if p.is_file() and not p.is_symlink() and (p.name=='uzImage.bin' or p.name.endswith('.dtb') or p.name=='modules.squashfs'):
            products.append({'name':str(p.relative_to(work)),'sha256':digest(p),'bytes':p.stat().st_size})
    report['baseline_products']=products
    report['status']='baseline compiled; NOT FLASHABLE; kernel/module/DTB comparison pending';save()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--buildroot',type=Path,required=True);p.add_argument('--sdk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--baseline',action='store_true');p.add_argument('--jobs',type=int,default=2);a=p.parse_args();resolve(a.buildroot,a.sdk,a.out,a.work,a.baseline,a.jobs)
