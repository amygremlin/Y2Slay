#!/usr/bin/env python3
"""Export unflashable baseline products and compare stock module/DTB inventory.
No boot image writes. All outputs are evidence, not hardware qualification.
"""
import argparse, hashlib, importlib.util, json, re, shutil, subprocess, tarfile, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('release_config',HERE/'kernel-release-config.py');r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
spec=importlib.util.spec_from_file_location('boot_audit',HERE/'audit-boot-chain.py');boot=importlib.util.module_from_spec(spec);spec.loader.exec_module(boot)
RELEASE='5.17.0-opendingux'

def need(ok,msg):
    if not ok:raise ValueError(msg)

def module_inventory(root):
    """Normalize compression suffixes only; preserve module relative paths."""
    result={}
    for p in sorted(root.rglob('*')):
        m=re.fullmatch(r'(.+\.ko)(?:\.(?:xz|gz|zst))?',p.relative_to(root).as_posix())
        if not m:continue
        need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),'Unsafe module path: '+str(p))
        key=m[1];need(key not in result,'Duplicate module: '+key)
        result[key]={'file':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':r.digest(p)}
    need(result,'No modules found: '+str(root))
    return result

def stock_module_root(root):
    # The upstream squashfs may contain lib/modules/<release> or a stripped tree.
    dirs=[p for p in root.rglob(RELEASE) if p.is_dir() and not p.is_symlink()]
    need(len(dirs)<=1,'Ambiguous stock module release directories')
    return dirs[0] if dirs else root

def compare(stock,candidate):
    return {'stock_count':len(stock),'baseline_count':len(candidate),'stock_only':sorted(stock.keys()-candidate.keys()),'baseline_only':sorted(candidate.keys()-stock.keys()),'matching_paths':len(stock.keys()&candidate.keys()),'byte_identical_files':sorted(k for k in stock.keys()&candidate.keys() if stock[k]['sha256']==candidate[k]['sha256'])}

def export(work,evidence,out):
    report=json.loads((evidence/'release-config-report.json').read_text())
    need(report.get('status','').startswith('baseline compiled; NOT FLASHABLE'),'Successful baseline report required')
    need(report.get('buildroot_commit')==r.BUILDROOT and report.get('sdk_sha256')==r.SDK_SHA and report.get('linux_source',{}).get('revision')==r.RELEASE_LINUX_COMMIT and report.get('kernel_settings_diff')=={},'Unexpected baseline provenance')
    need(report.get('kernelrelease')==RELEASE,'Wrong kernel release')
    cfg=evidence/'baseline-linux.config';need(r.digest(cfg)==report.get('baseline_linux_config_sha256'),'Baseline config digest mismatch')
    linuxes=[p.parent for p in (work/'build').glob('linux-*/.config')];need(len(linuxes)==1,'Ambiguous built Linux tree');linux=linuxes[0]
    need(r.digest(linux/'.config')==r.digest(cfg),'Built configuration mismatch')
    raw=work/'images/uzImage.bin';dtb=work/'images/rg280v.dtb';mods=work/'target/lib/modules'/RELEASE
    for p in (raw,dtb,linux/'Module.symvers'):
        need(p.is_file() and not p.is_symlink() and p.stat().st_size>0,'Missing required product: '+str(p))
    actual=boot.dtb_info(dtb.read_bytes());stock_dtb=evidence/'stock-board.dtb';stock=boot.dtb_info(stock_dtb.read_bytes())
    need(actual.get('compatible')==stock.get('compatible')==['ylm,rg280v','ingenic,jz4770'],'Wrong RG280V board')
    need(r.digest(stock_dtb)==json.loads((HERE.parent/'STOCK-KERNEL-EVIDENCE.json').read_text())['appended_dtb_sha256'],'Stock DTB digest mismatch')
    stock_sq=evidence/'stock-modules.squashfs';need(r.digest(stock_sq)==json.loads((HERE.parent/'BOOT-CHAIN-INVENTORY.json').read_text())['boot_files']['MODULE~1SQU']['sha256'],'Stock module digest mismatch')
    candidate_modules=module_inventory(mods)
    with tempfile.TemporaryDirectory(prefix='y2-stock-modules-') as tmp:
        dest=Path(tmp)/'stock';subprocess.run(['unsquashfs','-no-progress','-d',str(dest),str(stock_sq)],check=True)
        stock_modules=module_inventory(stock_module_root(dest))
    need(not out.exists(),'Export destination already exists');out.mkdir(parents=True)
    for p,name in [(raw,'uzImage.bin.raw'),(dtb,'rg280v.dtb'),(linux/'Module.symvers','Module.symvers'),(cfg,'kernel.config')]:shutil.copyfile(p,out/name)
    # Preserve module paths and index files, omit build/source links and any symlinks.
    with tarfile.open(out/'baseline-modules.tar.gz','w:gz') as tf:
        for p in sorted(mods.rglob('*')):
            if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(mods.resolve()):tf.add(p,arcname=str(Path('lib/modules')/RELEASE/p.relative_to(mods)),recursive=False)
    products={p.name:{'bytes':p.stat().st_size,'sha256':r.digest(p)} for p in sorted(out.iterdir())}
    result={'status':'NOT FLASHABLE; comparison evidence only','kernelrelease':RELEASE,'linux_commit':r.RELEASE_LINUX_COMMIT,'device_tree':{'stock':stock,'baseline':actual,'byte_identical':r.digest(dtb)==r.digest(stock_dtb)},'modules':compare(stock_modules,candidate_modules),'stock_modules':stock_modules,'baseline_modules':candidate_modules,'products':products,'hardware_qualified':False,'note':'Matching paths and DTB properties do not establish module ABI, boot container compatibility or hardware operation.'}
    (out/'baseline-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('stock_modules','baseline_modules')},indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True,type=Path);p.add_argument('--evidence',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();export(a.work,a.evidence,a.out)
