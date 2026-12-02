#!/usr/bin/env python3
"""Explicit, isolated kernel compilation experiment. Never installs or publishes a disk image.
Requires a reviewed full Linux commit and full configuration, not a guessed defconfig.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path

def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def config(p):
    vals={}
    for line in p.read_text().splitlines():
        m=re.fullmatch(r'(CONFIG_[A-Z0-9_]+)=(.*)',line)
        if m:vals[m[1]]=m[2]
        else:
            m=re.fullmatch(r'# (CONFIG_[A-Z0-9_]+) is not set',line)
            if m:vals[m[1]]='n'
    return vals

def compare_logo(before,after):
    require(before.get('CONFIG_LOGO')=='y' and after.get('CONFIG_LOGO','n')=='n','No enabled logo to disable')
    diff={k:(before.get(k,'n'),after.get(k,'n')) for k in before.keys()|after.keys() if before.get(k,'n')!=after.get(k,'n')}
    require(all(k=='CONFIG_LOGO' or k.startswith('CONFIG_LOGO_') for k in diff),'Unrelated kernel configuration change: '+str(diff))
    return diff

def validate_inputs(src,commit,cfg,cfg_hash):
    require(bool(re.fullmatch('[0-9a-f]{40}',commit)),'Full reviewed Linux commit required')
    require(bool(re.fullmatch('[0-9a-f]{64}',cfg_hash)) and sha(cfg)==cfg_hash,'Reviewed config SHA-256 required')
    def git(*a):return subprocess.check_output(['git','-C',str(src),*a],text=True).strip()
    require(git('rev-parse','HEAD')==commit and not git('status','--porcelain'),'Wrong or dirty Linux checkout')
    c=config(cfg);require(c.get('CONFIG_MIPS')=='y' and c.get('CONFIG_CPU_LITTLE_ENDIAN')=='y' and c.get('CONFIG_MODULES')=='y','Full little-endian MIPS modular kernel config required')
    require(len(c)>500,'Full configuration required, not a defconfig fragment')
    require((src/'scripts/config').is_file(),'Linux configuration tool absent')

def build(a):
    src=a.source.resolve();cfg=a.config.resolve();out=a.out.resolve();validate_inputs(src,a.commit,cfg,a.config_sha256)
    require(not out.exists(),'Output must not exist');out.mkdir(parents=True)
    sdk=a.sdk.resolve();ccs=sorted((sdk/'bin').glob('mipsel*gcc'))+sorted((sdk/'usr/bin').glob('mipsel*gcc'))
    require(bool(ccs),'Pinned OpenDingux MIPS SDK required');cc=ccs[0];prefix=str(cc)[:-3]
    compiler=subprocess.check_output([str(cc),'--version'],text=True);require('11.1.0' in compiler and 'b7b803bd' in compiler,'Unexpected SDK compiler revision')
    def run(*args):print('+',' '.join(map(str,args)),flush=True);subprocess.run(list(map(str,args)),check=True)
    with tempfile.TemporaryDirectory(prefix='y2-kernel-build-') as tmp:
        work=Path(tmp)/'build';work.mkdir();shutil.copyfile(cfg,work/'.config')
        base=['make','-C',str(src),'O='+str(work),'ARCH=mips','CROSS_COMPILE='+prefix]
        run(*base,'olddefconfig'); baseline=config(work/'.config')
        require(baseline==config(cfg),'olddefconfig changed reviewed full config; review first')
        shutil.copyfile(work/'.config',out/'baseline.config')
        release=subprocess.check_output(base+['-s','kernelrelease'],text=True).strip();require(release=='5.17.0-opendingux','Unexpected baseline kernel release: '+release)
        # Build and preserve baseline first, then one config-only candidate with its own modules.
        def compile_variant(label):
            dest=out/label;dest.mkdir();run(*base,'-j'+str(a.jobs),'uzImage.bin','modules','dtbs')
            files=[p for p in work.rglob('uzImage.bin') if p.is_file()];require(len(files)==1,'Expected one uzImage.bin')
            shutil.copyfile(files[0],dest/'uzImage.bin.raw');shutil.copyfile(work/'.config',dest/'kernel.config')
            run(*base,'INSTALL_MOD_PATH='+str(dest/'module-tree'),'modules_install')
            for name in ('build','source'):
                link=dest/'module-tree/lib/modules'/release/name
                if link.is_symlink():link.unlink()
            for f in work.rglob('*.dtb'):
                if 'rg280v' in f.name.lower():shutil.copyfile(f,dest/f.name)
        compile_variant('baseline')
        run(src/'scripts/config','--file',work/'.config','--disable','LOGO');run(*base,'olddefconfig');diff=compare_logo(baseline,config(work/'.config'))
        require(subprocess.check_output(base+['-s','kernelrelease'],text=True).strip()==release,'Kernel release changed unexpectedly')
        compile_variant('no-logo-candidate')
        (out/'candidate-report.json').write_text(json.dumps({'status':'NOT FLASHABLE; hardware and stock module/DTB packaging review required','linux_commit':a.commit,'input_config_sha256':a.config_sha256,'kernelrelease':release,'compiler':compiler,'config_diff':diff},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--commit',required=True);p.add_argument('--config',type=Path,required=True);p.add_argument('--config-sha256',required=True);p.add_argument('--sdk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--jobs',type=int,default=2);a=p.parse_args();require(1<=a.jobs<=8,'jobs must be 1..8');build(a)
