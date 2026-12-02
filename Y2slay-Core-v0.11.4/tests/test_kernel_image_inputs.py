import hashlib
import importlib.util
import json
import lzma
import pathlib
import struct
import tempfile
import unittest
from unittest.mock import patch

BASE = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('kernel_image_inputs', BASE / 'scripts/kernel-image-inputs.py')
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)


class KernelImageInputTests(unittest.TestCase):
    def test_dependencies_cannot_reference_absent_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            expected = {'a.ko': {'file': 'a.ko'}, 'b.ko': {'file': 'b.ko'}}
            dep = root / 'modules.dep'
            dep.write_text('a.ko: b.ko\nb.ko:\n')
            k.validate_module_dependencies(root, expected)
            dep.write_text('a.ko: missing.ko\nb.ko:\n')
            with self.assertRaisesRegex(ValueError, 'Unknown module dependency'):
                k.validate_module_dependencies(root, expected)
            dep.write_text('a.ko:\n')
            with self.assertRaisesRegex(ValueError, 'do not cover'):
                k.validate_module_dependencies(root, expected)
    def test_export_requires_every_product_digest_and_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name in k.PRODUCTS:
                (root / name).write_bytes(b'fixture')
            (root / 'kernel.config').write_text('CONFIG_MIPS=y\nCONFIG_CPU_LITTLE_ENDIAN=y\nCONFIG_MODULES=y\nCONFIG_SQUASHFS=y\nCONFIG_SQUASHFS_ZLIB=y\n')
            board = {'compatible': ['ylm,rg280v', 'ingenic,jz4770']}
            report = {'status': 'NOT FLASHABLE; comparison evidence only',
                      'linux_commit': k.LINUX, 'kernelrelease': k.RELEASE,
                      'hardware_qualified': False, 'baseline_modules': {'a.ko': {}},
                      'device_tree': {'baseline': board},
                      'products': {name: {'bytes': (root/name).stat().st_size,
                                          'sha256': k.sha(root/name)} for name in k.PRODUCTS}}
            (root / 'baseline-comparison.json').write_text(json.dumps(report))
            with patch.object(k.boot, 'dtb_info', return_value=board):
                self.assertEqual(k.validate_export(root), report)
                (root / 'Module.symvers').write_bytes(b'tampered')
                with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                    k.validate_export(root)

    def test_kernel_already_wrapped_and_trailing_data_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            header = bytearray(64)
            struct.pack_into('>I', header, 12, 7)
            (root / 'uzImage.bin.raw').write_bytes(header + b'payload')
            (root / 'rg280v.dtb').write_bytes(b'board')
            info = {'name': 'Linux-' + k.RELEASE, 'load_address': '0x81000000',
                    'entry_address': '0x81000000'}
            with patch.object(k.boot, 'kernel_info', return_value=info) as audit:
                combined, _ = k.kernel_with_dtb(root)
                self.assertEqual(combined, header + b'payloadboard')
                audit.assert_called_once_with(combined)
            (root / 'uzImage.bin.raw').write_bytes(header + b'payloadjunk')
            with self.assertRaisesRegex(ValueError, 'trailing data'):
                k.kernel_with_dtb(root)

    def module(self, root, release=k.RELEASE, machine=8, compressed=False):
        data = bytearray(52)
        data[:6] = b'\x7fELF\x01\x01'
        struct.pack_into('<H', data, 16, 1)
        struct.pack_into('<H', data, 18, machine)
        data += b'\x00vermagic=' + release.encode() + b' mod_unload MIPS32_R2 32BIT\x00'
        path = root / ('driver.ko.xz' if compressed else 'driver.ko')
        path.write_bytes(lzma.compress(data) if compressed else data)
        expected = {'driver.ko': {'file': path.name, 'bytes': path.stat().st_size,
                                  'sha256': k.sha(path)}}
        return path, expected

    def test_modules_must_match_export_and_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path, expected = self.module(root, compressed=True)
            self.assertTrue(k.validate_module_tree(root, expected).startswith(k.RELEASE))
            expected['driver.ko']['sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'inventory differs'):
                k.validate_module_tree(root, expected)
            path.unlink()
            _, expected = self.module(root, release='5.17.0-other')
            with self.assertRaisesRegex(ValueError, 'Wrong module release'):
                k.validate_module_tree(root, expected)

    def test_wrong_cpu_and_module_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path, expected = self.module(root, machine=62)
            with self.assertRaisesRegex(ValueError, 'ELF32 MIPS'):
                k.validate_module_tree(root, expected)
            path.unlink()
            path.symlink_to('/tmp/missing-module')
            with self.assertRaisesRegex(ValueError, 'Unsafe module'):
                k.validate_module_tree(root, expected)
