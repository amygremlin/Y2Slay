#!/usr/bin/env python3
"""Create signed offline Core updates from a verified extracted rootfs.

Private keys stay outside the source tree, firmware and CI artifacts. This
format intentionally cannot update kernels, bootloaders, libraries or user data.
"""
import argparse,hashlib,importlib.util,json,os,stat,subprocess,tempfile,zipfile
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('update_format',BASE/'overlay/usr/lib/y2slay/update_engine.py');fmt=importlib.util.module_from_spec(spec);spec.loader.exec_module(fmt)

def build(system,output,release,key,channel='candidate'):
    system=Path(system);output=Path(output);key=Path(key);fmt.version(release)
    if channel not in ('candidate','test'):raise ValueError('Hardware-qualified stable publishing is a separate reviewed step')
    if key.is_symlink() or stat.S_IMODE(key.stat().st_mode)&0o077:raise ValueError('Signing key must be private (mode 0600)')
    paths=[]
    for path in sorted((system/'usr/share/y2slay').rglob('*')):
        if path.is_symlink():raise ValueError('Linked payload source')
        if path.is_file():paths.append(path.relative_to(system).as_posix())
    paths+=list(fmt.BINARIES);entries=[];replacement={}
    for relative in sorted(set(paths)):
        if not fmt.path_ok(relative):raise ValueError('Unexpected payload source')
        source=system/relative
        if not source.is_file() or source.is_symlink():raise ValueError('Incomplete firmware source')
        mode=0o755 if source.stat().st_mode&0o111 else 0o644
        if relative=='usr/share/y2slay/RELEASE.json':
            value=json.loads(source.read_text());value.update(version=release,channel=channel,status='test update' if channel=='test' else 'release candidate',hardware_qualified=False)
            raw=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode();replacement[relative]=raw;size=len(raw);digest=hashlib.sha256(raw).hexdigest()
        else:size=source.stat().st_size;digest=fmt.hash_file(source)
        entries.append({'path':relative,'size':size,'sha256':digest,'mode':mode})
    manifest={'format':fmt.API,'kind':'core','device':'RG280V','abi':fmt.ABI,'version':release,'channel':channel,'signature':'rsa3072-sha256','files':entries}
    raw=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode();fmt.manifest(raw)
    if len(raw)>fmt.MAX_MANIFEST:raise ValueError('Manifest is too large')
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists() or output.is_symlink():raise ValueError('Output already exists')
    with tempfile.TemporaryDirectory(prefix='.update-sign-',dir=output.parent) as tmp:
        temp=Path(tmp);message=temp/'manifest';message.write_bytes(raw);sig=temp/'signature'
        subprocess.run(['openssl','dgst','-sha256','-sign',str(key),'-out',str(sig),str(message)],stdin=subprocess.DEVNULL,check=True,timeout=20)
        signature=sig.read_bytes()
        if len(signature)!=384:raise ValueError('An RSA-3072 signing key is required')
        staged=temp/'package'
        with zipfile.ZipFile(staged,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            def write(name,data,mode=0o644):
                info=zipfile.ZipInfo(name,(2022,9,22,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|mode)<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,data)
            write('manifest.json',raw);write('signature.bin',signature)
            for e in entries:
                # Build hosts may hold a small Core payload; target extraction is streamed.
                write('payload/'+e['path'],replacement.get(e['path'],b'') if e['path'] in replacement else (system/e['path']).read_bytes(),e['mode'])
        with staged.open('rb') as f:os.fsync(f.fileno())
        os.rename(staged,output);fmt.sync_dir(output.parent)
    checksum=fmt.hash_file(output);output.with_suffix(output.suffix+'.sha256').write_text(checksum+'  '+output.name+'\n')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('system',type=Path);p.add_argument('output',type=Path);p.add_argument('--version',required=True);p.add_argument('--key',required=True,type=Path);p.add_argument('--channel',choices=['candidate','test'],default='candidate');a=p.parse_args()
    m=build(a.system,a.output,a.version,a.key,a.channel);print('Signed',m['version'],m['channel'],len(m['files']),'files; kernel/bootloader and personal storage excluded')
