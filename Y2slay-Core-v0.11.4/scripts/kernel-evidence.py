#!/usr/bin/env python3
"""Read-only provenance of the known-working kernel and pinned Buildroot tree."""
import argparse, ctypes, gzip, hashlib, importlib.util, json, re, shutil, struct, subprocess, tempfile, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('boot_audit',HERE/'audit-boot-chain.py'); boot=importlib.util.module_from_spec(spec);spec.loader.exec_module(boot)
im=boot.im
BUILDROOT='b7b803bdcb718ea6f63a268a7462dd011d1c977d'
STOCK_KERNEL='01287ca748bef7938896510337d3db39da6468198eb2bc2883ff193f2fe8413c'

def unpack_kernel(b):
    if im.digest(b)!=STOCK_KERNEL: raise ValueError('Unrecognized stock kernel')
    info=boot.kernel_info(b); n=info['payload_bytes']; payload=b[64:64+n]
    # Exact pinned payload; identify the one Zstandard frame, excluding decompressor and padding.
    magic=b'\x28\xb5\x2f\xfd'; offset=payload.find(magic)
    if offset<0: raise ValueError('Zstandard frame missing')
    src=payload[offset:]; z=ctypes.CDLL('libzstd.so.1')
    z.ZSTD_findFrameCompressedSize.argtypes=[ctypes.c_void_p,ctypes.c_size_t];z.ZSTD_findFrameCompressedSize.restype=ctypes.c_size_t
    z.ZSTD_decompress.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t];z.ZSTD_decompress.restype=ctypes.c_size_t
    z.ZSTD_isError.argtypes=[ctypes.c_size_t];z.ZSTD_isError.restype=ctypes.c_uint
    size=z.ZSTD_findFrameCompressedSize(src,len(src))
    if z.ZSTD_isError(size) or size>len(src): raise ValueError('Invalid Zstandard frame')
    dest=ctypes.create_string_buffer(32*1024*1024); count=z.ZSTD_decompress(dest,len(dest),src,size)
    if z.ZSTD_isError(count) or not count: raise ValueError('Cannot decompress stock kernel')
    raw=dest.raw[:count]; m=re.search(rb'Linux version [^\x00\n]{10,400}',raw)
    if not m: raise ValueError('Kernel banner absent')
    cfg=None; start=raw.find(b'IKCFG_ST'); end=raw.find(b'IKCFG_ED',max(0,start))
    if start>=0 and end>start:
        cfg=gzip.decompress(raw[start+8:end]);
        if not cfg.startswith(b'#'): raise ValueError('Invalid embedded config')
    return dict(info,compressed_frame_offset=offset+64,compressed_frame_bytes=size,uncompressed_bytes=count,uncompressed_sha256=im.digest(raw),banner=m.group().decode('ascii'),embedded_config=bool(cfg)),cfg,b[64+n:]

def inspect_base(base,out,export_modules=False):
    im.regular(base);out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='y2-kernel-') as td:
        g=Path(td)/'base.gz';r=Path(td)/'base.img'
        with zipfile.ZipFile(base) as z,z.open('Y2slay-RG280V-experimental/Y2slay-RG280V-v0.2.img.gz') as s,g.open('wb') as d:shutil.copyfileobj(s,d)
        im.require(im.filehash(g)==im.BASE_GZ,'Unrecognized base image')
        with gzip.open(g,'rb') as s,r.open('wb') as d:im.copy_sparse(s,d,im.SIZE);im.require(not s.read(1),'Oversized base image')
        with r.open('rb') as f:
            inventory=boot.audit(f); fat=im.BootFAT(f); info,cfg,dtb=unpack_kernel(fat.read('UZIMAGE BIN'))
            if export_modules:
                expected=json.loads((HERE.parent/'BOOT-CHAIN-INVENTORY.json').read_text())
                if inventory['boot_files']['MODULE~1SQU']!=expected['boot_files']['MODULE~1SQU']:raise ValueError('Stock module image mismatch')
                (out/'stock-modules.squashfs').write_bytes(fat.read('MODULE~1SQU'))
    (out/'stock-kernel.json').write_text(json.dumps(info,indent=2)+'\n');(out/'stock-board.dtb').write_bytes(dtb)
    if cfg:(out/'stock.config').write_bytes(cfg)
    print(json.dumps(info,indent=2))

def git(tree,*args):return subprocess.check_output(['git','-C',str(tree),*args],text=True)
def inventory(tree,out):
    if git(tree,'rev-parse','HEAD').strip()!=BUILDROOT:raise ValueError('Wrong Buildroot revision')
    if git(tree,'status','--porcelain').strip():raise ValueError('Buildroot checkout must be clean')
    paths=git(tree,'ls-files').splitlines(); candidates=[]; refs=[]
    for rel in paths:
        if not (rel.startswith(('board/opendingux/','.github/workflows/')) or rel.startswith('configs/') and any(x in rel.lower() for x in ('gcw','rg350','opendingux'))):continue
        p=tree/rel
        if p.is_symlink() or not p.is_file() or p.stat().st_size>512*1024:continue
        try:t=p.read_text()
        except UnicodeError:continue
        if 'defconfig' in p.name or 'linux' in p.name.lower() or 'kernel' in p.name.lower():candidates.append(rel)
        for n,line in enumerate(t.splitlines(),1):
            if re.search(r'BR2_LINUX_KERNEL|LINUX_(VERSION|SITE|REPO)|OpenDingux/linux|jz-5\.17|gcw0_defconfig|uzImage\.bin|modules\.squashfs',line,re.I):refs.append({'path':rel,'line':n,'text':line[:1000]})
    result={'buildroot_commit':BUILDROOT,'candidate_config_paths':candidates,'kernel_references':refs,'status':'review-required','note':'References are evidence, not an automatically verified Linux commit/config. No kernel installation.'}
    out.mkdir(parents=True,exist_ok=True);(out/'buildroot-kernel-references.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--base',type=Path);g.add_argument('--buildroot',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--export-modules',action='store_true');a=p.parse_args()
    if a.base:inspect_base(a.base,a.out,a.export_modules)
    else:inventory(a.buildroot,a.out)
