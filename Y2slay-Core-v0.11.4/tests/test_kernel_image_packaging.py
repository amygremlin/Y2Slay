import importlib.util
import io
import pathlib
import tarfile
import tempfile
import unittest
from types import SimpleNamespace

BASE = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('kernel_packager', BASE / 'scripts/build-kernel-image.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class KernelArchiveTests(unittest.TestCase):
    def test_broken_output_sidecar_link_is_not_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rescue = root / 'rescue.gz'
            pet = root / 'pet.zip'
            rescue.write_bytes(b'fixture')
            pet.write_bytes(b'fixture')
            output = root / 'candidate.img.gz'
            pathlib.Path(str(output) + '.json').symlink_to(root / 'outside')
            a = SimpleNamespace(rescue=rescue, pet=pet, output=output,
                                rescue_sha256=b.im.filehash(rescue))
            with self.assertRaisesRegex(ValueError, 'Output sidecar'):
                b.build(a)
            self.assertFalse((root / 'outside').exists())

    def archive(self, root, name, link=False):
        path = root / 'modules.tar.gz'
        with tarfile.open(path, 'w:gz') as tf:
            member = tarfile.TarInfo(name)
            if link:
                member.type = tarfile.SYMTYPE
                member.linkname = '/outside'
                tf.addfile(member)
            else:
                member.size = 7
                member.mode = 0o644
                tf.addfile(member, io.BytesIO(b'module!'))
        return path

    def test_only_baseline_module_release_can_be_extracted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            name = 'lib/modules/' + b.k.RELEASE + '/kernel/driver.ko'
            archive = self.archive(root, name)
            modules = b.extract_modules(archive, root / 'out')
            self.assertEqual((modules / 'kernel/driver.ko').read_bytes(), b'module!')

    def test_links_traversal_and_other_release_rejected(self):
        for name, link in (('../outside', False), ('/absolute', False),
                           ('lib/modules/other/a.ko', False),
                           ('lib/modules/' + b.k.RELEASE + '/a.ko', True)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                with self.assertRaisesRegex(ValueError, 'Unsafe'):
                    b.extract_modules(self.archive(root, name, link), root / 'out')

    def test_duplicate_archive_members_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            archive = root / 'modules.tar.gz'
            with tarfile.open(archive, 'w:gz') as tf:
                member = tarfile.TarInfo('lib/modules/' + b.k.RELEASE + '/a.ko')
                for _ in range(2):
                    tf.addfile(member, io.BytesIO(b''))
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                b.extract_modules(archive, root / 'out')
