#!/usr/bin/env python3
"""Read-only verification of a finished compressed RG280V image; never a device."""
import argparse, gzip, hashlib, importlib.util, json, shutil, subprocess, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('image_builder', HERE / 'build-image.py')
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
PET_SHA = 'e0130f3db38238ba20df1362f6be22d05a11533f921ce8f08525d15d663851d2'
ROOT_PAIR = {'ROOTFS~1SQU', 'ROOTFS~1SHA'}

def verify_manifest(image, manifest, checksum, root_sha, pet_sha, allow_preview=False):
    actual = im.filehash(image)
    im.require(checksum == actual + '  ' + image.name + '\n', 'Compressed image checksum mismatch')
    im.require(manifest.get('image_sha256') == actual, 'Manifest image hash mismatch')
    im.require(manifest.get('image_bytes') == im.SIZE, 'Wrong raw image size in manifest')
    im.require(manifest.get('base_gzip_sha256') == im.BASE_GZ, 'Wrong base provenance')
    im.require(manifest.get('rootfs_sha256') == root_sha, 'Unexpected rootfs digest in manifest')
    im.require(pet_sha == PET_SHA and manifest.get('pet_zip_sha256') == pet_sha, 'Unexpected RC1.5 package digest')
    im.require(manifest.get('kernel_and_bootloader') == 'unchanged', 'Unexpected kernel provenance')
    preview = manifest.get('preview_writable_launcher')
    im.require(type(preview) is bool, 'Missing preview flag')
    im.require(not preview or allow_preview, 'Preview is not a release image')
    if preview:
        im.require(root_sha == im.PREVIEW, 'Unexpected preview rootfs')
    else:
        im.require(root_sha not in (im.PREVIEW, im.STOCK), 'Old or stock rootfs is not a release image')
        im.require(manifest.get('data_check') == 'e2fsck passed' and manifest.get('boot_check') == 'fsck.fat passed', 'Assembler filesystem checks missing')
    return actual, preview

def verify_boot(f, inventory, root_sha, manifest):
    im.require(im.digest(im.readat(f, 0, im.BOOT)) == inventory['prepartition_sha256'], 'Bootloader or MBR changed')
    fat = im.BootFAT(f)
    names = {k for k, (_, e) in fat.entries.items() if not e[11] & 16}
    im.require(names == set(inventory['boot_files']), 'Unexpected boot file inventory')
    unchanged = {k: v['sha256'] for k, v in inventory['boot_files'].items() if k not in ROOT_PAIR}
    im.require(manifest.get('other_boot_files_sha256') == unchanged, 'Manifest boot inventory mismatch')
    for k, sha in unchanged.items():
        b = fat.read(k)
        im.require(len(b) == inventory['boot_files'][k]['bytes'] and im.digest(b) == sha, 'Changed boot file: ' + k)
    root = fat.read('ROOTFS~1SQU')
    im.require(root.startswith(b'hsqs') and im.digest(root) == root_sha, 'Embedded rootfs mismatch')
    im.require(fat.read('ROOTFS~1SHA') == hashlib.sha1(root).hexdigest().encode() + b'\n', 'Embedded SHA-1 mismatch')

def unpack(image, boot, data):
    # Exact length and gzip CRC; bounded regular sparse files, no device writes.
    with gzip.open(image, 'rb') as r, boot.open('xb') as b, data.open('xb') as d:
        im.copy_sparse(r, b, im.DATA)
        im.copy_sparse(r, d, im.SIZE - im.DATA)
        im.require(not r.read(1), 'Oversized compressed image')

def verify(a):
    manifest_path = a.image.with_name(a.image.name + '.json')
    checksum_path = a.image.with_name(a.image.name + '.sha256')
    for p in (a.image, a.pet, manifest_path, checksum_path): im.regular(p)
    manifest = json.loads(manifest_path.read_text())
    actual, preview = verify_manifest(a.image, manifest, checksum_path.read_text(), a.rootfs_sha256, im.filehash(a.pet), a.allow_preview)
    inventory = json.loads((HERE.parent / 'BOOT-CHAIN-INVENTORY.json').read_text())
    with tempfile.TemporaryDirectory(prefix='y2-verify-', dir=a.workdir) as tmp:
        t = Path(tmp); boot = t / 'boot-prefix.img'; data = t / 'data.ext4'
        unpack(a.image, boot, data)
        with boot.open('rb') as f: verify_boot(f, inventory, a.rootfs_sha256, manifest)
        stage = t / 'stage' / 'Y2slay'; stage.mkdir(parents=True)
        im.stage_pet(a.pet, stage)
        exe = t / 'seed-data'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', str(HERE / 'seed-data.c'), '-lext2fs', '-lcom_err', '-o', str(exe)], check=True)
        subprocess.run([str(exe), str(data), str(stage), 'verify'], check=True)
        checks = {}
        for tool in ('e2fsck', 'fsck.fat'):
            if not shutil.which(tool):
                im.require(preview and a.allow_preview, tool + ' required for release verification')
                checks[tool] = 'unavailable (preview only)'; continue
            if tool == 'e2fsck': cmd = [tool, '-f', '-n', str(data)]
            else:
                partition = t / 'boot.fat'
                with boot.open('rb') as f, partition.open('xb') as w:
                    f.seek(im.BOOT); im.copy_sparse(f, w, im.DATA - im.BOOT)
                cmd = [tool, '-n', str(partition)]
            subprocess.run(cmd, check=True); checks[tool] = 'passed'
    im.require(im.filehash(a.image) == actual, 'Image changed during verification')
    return {'image': a.image.name, 'image_sha256': actual, 'rootfs_sha256': a.rootfs_sha256,
            'raw_bytes': im.SIZE, 'boot_chain': 'pinned inventory matched',
            'pet': 'RC1.5 staged file contents and ownership verified', 'filesystem_checks': checks,
            'status': 'preview verified (not release)' if preview else 'offline release checks passed',
            'physical_boot': 'not tested'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image', type=Path, required=True); p.add_argument('--pet', type=Path, required=True)
    p.add_argument('--rootfs-sha256', required=True); p.add_argument('--workdir', type=Path)
    p.add_argument('--allow-preview', action='store_true', help='Inspect old preview only; never qualifies for release')
    print(json.dumps(verify(p.parse_args()), indent=2), flush=True)

if __name__ == '__main__': main()
