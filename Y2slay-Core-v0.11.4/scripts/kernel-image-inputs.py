#!/usr/bin/env python3
"""Validate exported baseline products before experimental image assembly.

No source modifications, device writes, branding or hardware qualification.
"""
import gzip
import hashlib
import importlib.util
import json
import lzma
import re
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('boot_audit', HERE / 'audit-boot-chain.py')
boot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot)
LINUX = '757263488386fda8f0c9846cc35a08df693b0964'
RELEASE = '5.17.0-opendingux'
PRODUCTS = {'uzImage.bin.raw', 'rg280v.dtb', 'kernel.config',
            'Module.symvers', 'baseline-modules.tar.gz'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def validate_export(root):
    root = root.resolve()
    report_path = root / 'baseline-comparison.json'
    need(report_path.is_file() and not report_path.is_symlink(), 'Missing baseline comparison')
    report = json.loads(report_path.read_text())
    need(report.get('status') == 'NOT FLASHABLE; comparison evidence only',
         'Completed baseline export required')
    need(report.get('linux_commit') == LINUX and report.get('kernelrelease') == RELEASE,
         'Unexpected baseline source or release')
    need(report.get('hardware_qualified') is False, 'Unexpected qualification claim')
    need(set(report.get('products', {})) == PRODUCTS, 'Unexpected baseline product inventory')
    for name in PRODUCTS:
        path = root / name
        info = report['products'][name]
        need(path.is_file() and not path.is_symlink(), 'Unsafe baseline product: ' + name)
        need(path.stat().st_size == info.get('bytes') and sha(path) == info.get('sha256'),
             'Baseline product digest mismatch: ' + name)
    cfg = (root / 'kernel.config').read_text().splitlines()
    for option in ('CONFIG_MIPS=y', 'CONFIG_CPU_LITTLE_ENDIAN=y', 'CONFIG_MODULES=y',
                   'CONFIG_SQUASHFS=y', 'CONFIG_SQUASHFS_ZLIB=y'):
        need(option in cfg, 'Required baseline configuration absent: ' + option)
    need(report.get('baseline_modules'), 'Missing baseline module inventory')
    dtb = boot.dtb_info((root / 'rg280v.dtb').read_bytes())
    need(dtb.get('compatible') == ['ylm,rg280v', 'ingenic,jz4770'], 'Wrong baseline board')
    need(dtb == report.get('device_tree', {}).get('baseline'), 'Baseline DTB report mismatch')
    return report


def kernel_with_dtb(root):
    """uzImage.bin already has a uImage header; append only its matching DTB."""
    raw = (root / 'uzImage.bin.raw').read_bytes()
    need(len(raw) > 64, 'Truncated baseline uImage')
    size = struct.unpack_from('>I', raw, 12)[0]
    need(len(raw) == 64 + size, 'Baseline kernel has unexpected trailing data')
    combined = raw + (root / 'rg280v.dtb').read_bytes()
    info = boot.kernel_info(combined)  # independently checks both CRCs and DTB
    need(info['name'] == 'Linux-' + RELEASE, 'Unexpected baseline uImage name')
    need(info['load_address'] == info['entry_address'] == '0x81000000',
         'Unexpected baseline load or entry address')
    return combined, info


def module_bytes(path):
    if path.suffix == '.xz':
        return lzma.decompress(path.read_bytes())
    if path.suffix == '.gz':
        return gzip.decompress(path.read_bytes())
    need(path.suffix == '.ko', 'Unsupported module compression: ' + path.name)
    return path.read_bytes()


def validate_module_tree(root, expected):
    """Match module bytes to this build, and reject wrong CPU/release modules."""
    need(root.is_dir() and not root.is_symlink(), 'Unsafe module root')
    found = {}
    vermagics = set()
    for path in sorted(root.rglob('*')):
        need(not path.is_symlink(), 'Unsafe module path: ' + str(path))
        key = re.sub(r'\.(xz|gz)$', '', path.relative_to(root).as_posix())
        if not key.endswith('.ko'):
            continue
        need(path.is_file() and not path.is_symlink(), 'Unsafe module: ' + key)
        need(key not in found, 'Duplicate module: ' + key)
        data = module_bytes(path)
        need(len(data) >= 52 and data[:6] == b'\x7fELF\x01\x01'
             and struct.unpack_from('<H', data, 16)[0] == 1
             and struct.unpack_from('<H', data, 18)[0] == 8,
             'Module is not little-endian ELF32 MIPS: ' + key)
        matches = re.findall(rb'(?:^|\x00)vermagic=([^\x00]+)\x00', data)
        need(len(matches) == 1, 'Missing or ambiguous module vermagic: ' + key)
        magic = matches[0].decode('ascii')
        need(magic.split()[0] == RELEASE, 'Wrong module release: ' + key)
        vermagics.add(magic)
        found[key] = {'file': path.relative_to(root).as_posix(),
                      'bytes': path.stat().st_size, 'sha256': sha(path)}
    need(found == expected, 'Module inventory differs from the exported baseline')
    need(len(vermagics) == 1, 'Modules disagree on ABI vermagic')
    return next(iter(vermagics))


def validate_module_dependencies(root, expected):
    files = {info['file'] for info in expected.values()}
    dependencies = root / 'modules.dep'
    need(dependencies.is_file() and not dependencies.is_symlink(), 'Missing module dependencies')
    seen = set()
    for line in dependencies.read_text().splitlines():
        if not line.strip():
            continue
        name, separator, values = line.partition(':')
        need(separator and name in files and name not in seen,
             'Invalid or duplicate module dependency entry')
        need(all(value in files for value in values.split()), 'Unknown module dependency')
        seen.add(name)
    need(seen == files, 'Module dependencies do not cover the baseline inventory')
