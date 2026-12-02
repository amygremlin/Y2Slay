#!/usr/bin/env python3
"""Extracted official OPK candidate: identify one compatible executable; never run on host."""
import hashlib, importlib.util, os, shutil, subprocess, sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('abi',Path(__file__).with_name('verify-target.py'))
abi=importlib.util.module_from_spec(spec);spec.loader.exec_module(abi)
def prepare(stock, unpacked, output):
    candidates=[]
    for p in unpacked.rglob('*'):
        if p.is_symlink() or not p.is_file() or not os.access(p,os.X_OK): continue
        with p.open('rb') as f:
            if f.read(4)!=b'\x7fELF': continue
        if b'--project-path' not in p.read_bytes(): continue
        candidates.append(p)
    if len(candidates)!=1: raise ValueError('Expected one EasyRPG executable supporting --project-path; got '+str(candidates))
    p=candidates[0]; abi.audit(stock,p)
    output.mkdir(parents=True,exist_ok=True)
    dst=output/'easyrpg-player';shutil.copyfile(p,dst);dst.chmod(0o755)
    print('EASYRPG CANDIDATE',p,'SHA256',hashlib.sha256(dst.read_bytes()).hexdigest())
    print('ABI only; game boot, assets, controls and sound require hardware testing.')
if __name__=='__main__': prepare(*map(Path,sys.argv[1:]))
