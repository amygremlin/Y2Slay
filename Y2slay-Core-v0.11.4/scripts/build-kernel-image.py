#!/usr/bin/env python3
"""Assemble an experimental baseline-kernel full-card image from a verified rescue.

Preserves the bootloader, rootfs, data partition and the independent rescue file.
Requires independent verify-kernel-image.py readback before distributing output.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


k = load('kernel_inputs', 'kernel-image-inputs.py')
v = load('stock_verifier', 'verify-image.py')
im = v.im
KERNEL_FILES = {'UZIMAGE BIN', 'UZIMAG~1SHA', 'MODULE~1SQU', 'MODULE~1SHA'}


def extract_modules(archive, destination):
    prefix = Path('lib/modules') / k.RELEASE
    seen = set()
    with tarfile.open(archive, 'r:gz') as tf:
        for member in tf:
            p = Path(member.name)
            k.need(member.isfile() and not p.is_absolute() and '..' not in p.parts
                   and '\\' not in member.name and p.is_relative_to(prefix),
                   'Unsafe exported module archive member')
            k.need(member.name not in seen and member.size <= 64 * 1024 * 1024,
                   'Duplicate or oversized module archive member')
            seen.add(member.name)
            target = destination / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(member) as src, target.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            target.chmod(member.mode & 0o777)
    k.need(seen, 'Empty module archive')
    return destination / prefix


def build(a):
    for path in (a.rescue, a.pet):
        im.regular(path)
    k.need(im.filehash(a.rescue) == a.rescue_sha256, 'Pinned rescue digest mismatch')
    k.need(not a.output.exists() and not a.output.is_symlink()
           and a.output.name.endswith('.img.gz'), 'Output must be a new .img.gz file')
    for suffix in ('.json', '.sha256'):
        sidecar = Path(str(a.output) + suffix)
        k.need(not sidecar.exists() and not sidecar.is_symlink(), 'Output sidecar already exists')
    # Keep all stock image gates intact, including pet ownership and both fscks.
    v.verify(SimpleNamespace(image=a.rescue, pet=a.pet, rootfs_sha256=a.rootfs_sha256,
                             allow_preview=False, workdir=a.workdir))
    report = k.validate_export(a.baseline)
    kernel, kernel_info = k.kernel_with_dtb(a.baseline)
    inventory = json.loads((HERE.parent / 'BOOT-CHAIN-INVENTORY.json').read_text())
    with tempfile.TemporaryDirectory(prefix='y2-kernel-image-', dir=a.workdir) as tmp:
        tmp = Path(tmp)
        stage = tmp / 'modules'
        modules = extract_modules(a.baseline / 'baseline-modules.tar.gz', stage)
        vermagic = k.validate_module_tree(modules, report['baseline_modules'])
        subprocess.run(['depmod', '-b', str(stage), k.RELEASE], check=True)
        k.validate_module_dependencies(modules, report['baseline_modules'])
        # Match the pinned release's create-modules-fs.sh compatibility alias.
        (modules.parent / (k.RELEASE + '+')).symlink_to(k.RELEASE)
        squash = tmp / 'modules.squashfs'
        subprocess.run(['mksquashfs', str(modules.parent), str(squash), '-noappend',
                        '-comp', 'gzip',
                        '-all-root', '-no-exports', '-no-xattrs', '-processors', '2',
                        '-all-time', '0'], check=True)
        payloads = {'UZIMAGE BIN': kernel, 'MODULE~1SQU': squash.read_bytes()}
        for name, checksum in (('UZIMAGE BIN', 'UZIMAG~1SHA'), ('MODULE~1SQU', 'MODULE~1SHA')):
            payloads[checksum] = hashlib.sha1(payloads[name]).hexdigest().encode() + b'\n'
        raw = tmp / 'candidate.img'
        with gzip.open(a.rescue, 'rb') as src, raw.open('xb') as dst:
            im.copy_sparse(src, dst, im.SIZE)
            k.need(not src.read(1), 'Oversized rescue image')
        with raw.open('r+b') as f:
            before = im.readat(f, 0, im.BOOT)
            k.need(im.digest(before) == inventory['prepartition_sha256'], 'Unexpected bootloader')
            fat = im.BootFAT(f)
            unchanged = {name: fat.read(name) for name, (_, entry) in fat.entries.items()
                         if not entry[11] & 16 and name not in KERNEL_FILES}
            for name, data in payloads.items():
                fat.replace(name, data)
            fat.finish()
            k.need(im.readat(f, 0, im.BOOT) == before, 'Bootloader changed')
            reread = im.BootFAT(f)
            for name, data in {**unchanged, **payloads}.items():
                k.need(reread.read(name) == data, 'Boot file readback mismatch: ' + name)
        a.output.parent.mkdir(parents=True, exist_ok=True)
        with raw.open('rb') as src, a.output.open('xb') as dst:
            with gzip.GzipFile(fileobj=dst, filename='', mode='wb', mtime=0, compresslevel=6) as gz:
                shutil.copyfileobj(src, gz, im.CHUNK)
    checksum = im.filehash(a.output)
    manifest = {'track': 'unmodified-baseline-experimental', 'linux_commit': k.LINUX,
                'kernelrelease': k.RELEASE, 'hardware_qualified': False,
                'image_sha256': checksum, 'raw_bytes': im.SIZE,
                'rescue_sha256': a.rescue_sha256, 'rootfs_sha256': a.rootfs_sha256,
                'baseline_comparison_sha256': k.sha(a.baseline / 'baseline-comparison.json'),
                'kernel': kernel_info, 'module_vermagic': vermagic,
                'replaced_boot_files': {name: {'sha256': im.digest(data), 'bytes': len(data)}
                                        for name, data in payloads.items()},
                'status': 'assembled; independent verification and physical testing required'}
    Path(str(a.output) + '.json').write_text(json.dumps(manifest, indent=2) + '\n')
    Path(str(a.output) + '.sha256').write_text(checksum + '  ' + a.output.name + '\n')
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('rescue', 'pet', 'baseline', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--rescue-sha256', required=True)
    p.add_argument('--rootfs-sha256', required=True)
    p.add_argument('--workdir', type=Path)
    print(json.dumps(build(p.parse_args()), indent=2))


if __name__ == '__main__':
    main()
