#!/usr/bin/env python3
"""Stage only the files required by the RG280V image, from explicit inputs."""
import argparse, hashlib, pathlib, shutil, zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent

def digest(p): return hashlib.sha1(p.read_bytes()).hexdigest()+'\n'
def write_kernel(od, boot):
    required=['rootfs.squashfs','mininit-syspart','modules.squashfs','uzImage.bin','rg280v.dtb','ubiboot-rg350.bin']
    for f in required:
        if not (od/f).is_file() or not (od/f).stat().st_size: raise ValueError('Missing OD component: '+f)
    dtb=(od/'rg280v.dtb').read_bytes()
    if dtb[:4]!=b'\xd0\x0d\xfe\xed': raise ValueError('Invalid RG280V device tree magic')
    for name in required[:3]:
        shutil.copyfile(od/name,boot/name)
        (boot/(name+'.sha1')).write_text(digest(boot/name))
        upstream=od/(name+'.sha1')
        if upstream.exists() and upstream.read_text().split()[0].lower()!=digest(boot/name).strip(): raise ValueError('Upstream checksum mismatch: '+name)
    with (boot/'uzImage.bin').open('wb') as out:
        for f in ('uzImage.bin','rg280v.dtb'):
            with (od/f).open('rb') as src: shutil.copyfileobj(src,out)
    (boot/'uzImage.bin.sha1').write_text(digest(boot/'uzImage.bin'))
    (boot/'dev').mkdir(); (boot/'root').mkdir()
    loader=(od/'ubiboot-rg350.bin').read_bytes()
    if not 0<len(loader)<=8192: raise ValueError('Unexpected bootloader length; compare Adam 16-sector layout')
    return loader

def stage(od, adam, opk, out):
    if out.exists(): raise ValueError('Staging directory must not exist')
    boot=out/'boot'; data=out/'data'; boot.mkdir(parents=True); data.mkdir()
    (out/'ubiboot.bin').write_bytes(write_kernel(od,boot))
    for d in ('apps','local/etc/init.d','local/home/Y2slay/Music','local/home/Y2slay/roms/GBA','local/var/lib','local/bin','local/home/.gmenu2x/sections/emulators','local/home/.gmenu2x/sections/applications'):
        (data/d).mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(adam) as z:
        prefix='RG280v_adam_image-master/data/'
        mapping={
          'apps/regba_rg350_odbeta.opk':'apps/regba_rg350_odbeta.opk',
          'apps/commander-rg350-new-od.opk':'apps/commander-rg350-new-od.opk',
          'local/etc/localfsinit.conf':'local/etc/localfsinit.conf',
          'local/etc/brightness.state':'local/etc/brightness.state',
          'local/etc/volume.state':'local/etc/volume.state',
          'local/home/.gmenu2x/sections/emulators/regba_rg350_odbeta':'local/home/.gmenu2x/sections/emulators/regba_rg350_odbeta',
        }
        for src,dst in mapping.items(): (data/dst).write_bytes(z.read(prefix+src))
    shutil.copyfile(opk,data/'apps/Y2slay-v0.2.opk')
    for src,dst in [('autostart','local/home/.autostart'),('setup-media.sh','local/etc/init.d/S10_y2slay_media.sh')]:
        shutil.copyfile(HERE/src,data/dst); (data/dst).chmod(0o755)
    (data/'y2slay_version.txt').write_text('0.2\n')
    (data/'local/home/.gmenu2x/sections/applications/Y2slay').write_text('title=Y2slay\nexec=/media/data/apps/Y2slay-v0.2.opk\n')

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--od',type=P,required=True); a.add_argument('--adam',type=P,required=True); a.add_argument('--opk',type=P,required=True); a.add_argument('--out',type=P,required=True); args=a.parse_args(); stage(args.od,args.adam,args.opk,args.out)
