#!/usr/bin/env python3
"""Independent readback of an experimental full-card baseline-kernel image."""
import argparse
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v = load('stock_verifier', 'verify-image.py')
k = load('kernel_inputs', 'kernel-image-inputs.py')
im = v.im
CHANGED = {'UZIMAGE BIN', 'UZIMAG~1SHA', 'MODULE~1SQU', 'MODULE~1SHA'}


def verify(a):
    for path in (a.image, a.rescue, a.pet):
        im.regular(path)
    for image in (a.image, a.rescue):
        for suffix in ('.json', '.sha256'):
            im.regular(Path(str(image) + suffix))
    k.need(im.filehash(a.rescue) == a.rescue_sha256, 'Pinned rescue digest mismatch')
    baseline = k.validate_export(a.baseline)
    expected_kernel, expected_info = k.kernel_with_dtb(a.baseline)
    manifest = json.loads(Path(str(a.image) + '.json').read_text())
    k.need(manifest.get('hardware_qualified') is False, 'Unexpected hardware qualification claim')
    original = im.filehash(a.image)
    k.need(Path(str(a.image) + '.sha256').read_text() == original + '  ' + a.image.name + '\n',
           'Candidate checksum file mismatch')
    expected_fields = {'track': 'unmodified-baseline-experimental', 'linux_commit': k.LINUX,
                       'kernelrelease': k.RELEASE, 'hardware_qualified': False,
                       'image_sha256': original, 'raw_bytes': im.SIZE,
                       'rescue_sha256': a.rescue_sha256, 'rootfs_sha256': a.rootfs_sha256,
                       'baseline_comparison_sha256': k.sha(a.baseline / 'baseline-comparison.json'),
                       'kernel': expected_info}
    for name, value in expected_fields.items():
        k.need(manifest.get(name) == value, 'Candidate manifest mismatch: ' + name)
    rescue_manifest = json.loads(Path(str(a.rescue) + '.json').read_text())
    v.verify_manifest(a.rescue, rescue_manifest,
                      Path(str(a.rescue) + '.sha256').read_text(), a.rootfs_sha256,
                      im.filehash(a.pet))
    inventory = json.loads((HERE.parent / 'BOOT-CHAIN-INVENTORY.json').read_text())
    with tempfile.TemporaryDirectory(prefix='y2-candidate-readback-', dir=a.workdir) as tmp:
        tmp = Path(tmp)
        pb, pd, cb, cd = [tmp / name for name in ('parent.boot', 'parent.data', 'candidate.boot', 'candidate.data')]
        v.unpack(a.rescue, pb, pd)
        v.unpack(a.image, cb, cd)
        k.need(im.filehash(pd) == im.filehash(cd), 'Candidate data partition changed')
        with pb.open('rb') as parent, cb.open('rb') as candidate:
            v.verify_boot(parent, inventory, a.rootfs_sha256, rescue_manifest)
            k.need(im.readat(candidate, 0, im.BOOT) == im.readat(parent, 0, im.BOOT),
                   'Bootloader or partition table changed')
            pf, cf = im.BootFAT(parent), im.BootFAT(candidate)
            names = {name for name, (_, entry) in cf.entries.items() if not entry[11] & 16}
            k.need(names == set(inventory['boot_files']), 'Unexpected candidate boot inventory')
            for name in names - CHANGED:
                k.need(cf.read(name) == pf.read(name), 'Unrelated boot file changed: ' + name)
            kernel = cf.read('UZIMAGE BIN')
            k.need(kernel == expected_kernel, 'Candidate kernel or appended DTB differs from baseline')
            k.need(k.boot.kernel_info(kernel) == expected_info, 'Candidate kernel CRC/board mismatch')
            for name, checksum in (('UZIMAGE BIN', 'UZIMAG~1SHA'), ('MODULE~1SQU', 'MODULE~1SHA')):
                k.need(cf.read(checksum) == hashlib.sha1(cf.read(name)).hexdigest().encode() + b'\n',
                       'Candidate boot SHA-1 mismatch: ' + name)
            actual_files = {name: {'bytes': len(cf.read(name)), 'sha256': im.digest(cf.read(name))}
                            for name in CHANGED}
            k.need(manifest.get('replaced_boot_files') == actual_files, 'Candidate boot manifest mismatch')
            squash = tmp / 'modules.squashfs'
            squash.write_bytes(cf.read('MODULE~1SQU'))
        extracted = tmp / 'extracted-modules'
        subprocess.run(['unsquashfs', '-no-progress', '-d', str(extracted), str(squash)], check=True)
        alias = extracted / (k.RELEASE + '+')
        k.need(alias.is_symlink() and alias.readlink() == Path(k.RELEASE), 'Missing module compatibility alias')
        k.need({p.name for p in extracted.iterdir()} == {k.RELEASE, k.RELEASE + '+'},
               'Unexpected module filesystem root')
        vermagic = k.validate_module_tree(extracted / k.RELEASE, baseline['baseline_modules'])
        k.need(manifest.get('module_vermagic') == vermagic, 'Candidate module ABI report mismatch')
        k.validate_module_dependencies(extracted / k.RELEASE, baseline['baseline_modules'])
        # Reuse the existing independent pet file/ownership verifier on readback.
        stage = tmp / 'stage' / 'Y2slay'
        stage.mkdir(parents=True)
        im.stage_pet(a.pet, stage)
        exe = tmp / 'seed-data'
        subprocess.run(['cc', '-O2', '-Wall', '-Wextra', str(HERE / 'seed-data.c'),
                        '-lext2fs', '-lcom_err', '-o', str(exe)], check=True)
        subprocess.run([str(exe), str(cd), str(stage), 'verify'], check=True)
        subprocess.run(['e2fsck', '-f', '-n', str(cd)], check=True)
        partition = tmp / 'boot.fat'
        with cb.open('rb') as src, partition.open('xb') as dst:
            src.seek(im.BOOT)
            im.copy_sparse(src, dst, im.DATA - im.BOOT)
        subprocess.run(['fsck.fat', '-n', str(partition)], check=True)
    k.need(im.filehash(a.image) == original, 'Candidate image changed during verification')
    return {'status': 'offline experimental image checks passed', 'image_sha256': original,
            'raw_bytes': im.SIZE, 'linux_commit': k.LINUX, 'kernelrelease': k.RELEASE,
            'module_vermagic': vermagic, 'bootloader': 'unchanged',
            'rootfs_and_data': 'unchanged from verified rescue',
            'filesystem_checks': {'e2fsck': 'passed', 'fsck.fat': 'passed'},
            'physical_boot': 'NOT TESTED; spare-card hardware acceptance required'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('image', 'rescue', 'pet', 'baseline'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--rescue-sha256', required=True)
    p.add_argument('--rootfs-sha256', required=True)
    p.add_argument('--workdir', type=Path)
    print(json.dumps(verify(p.parse_args()), indent=2), flush=True)


if __name__ == '__main__':
    main()
