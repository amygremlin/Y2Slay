import importlib.util, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('audit',BASE/'scripts/verify-target.py');audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
class TargetBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'usr/lib').mkdir(parents=True);(self.root/'lib').symlink_to('/usr/lib');self.exe=self.root/'test';self.exe.touch();self.loader=self.root/'usr/lib/loader';self.loader.touch();(self.root/'usr/lib/ld-uClibc.so.1').symlink_to('loader');self.lib=self.root/'usr/lib/libfoo.so';self.lib.touch()
    def tearDown(self):self.tmp.cleanup()
    def elf(self,p,*opts):
        if opts==('-h',):return 'ELF32 little endian MIPS R3000 o32 mips32r2'
        if opts==('-A',):return 'Hard float'
        if opts==('-l',):return '[Requesting program interpreter: /lib/ld-uClibc.so.1]' if p==self.exe else ''
        if opts==('-d',):return '(NEEDED) Shared library: [libfoo.so]' if p==self.exe else ''
        raise AssertionError(opts)
    def test_target_absolute_symlink(self):self.assertEqual(audit.resolve(self.root,'/lib/ld-uClibc.so.1'),self.loader)
    def test_dependency_audit(self):
        with patch.object(audit,'readelf',side_effect=self.elf):self.assertEqual(audit.audit(self.root,self.exe),[('test','libfoo.so')])
    def test_missing_dependency_rejected(self):
        self.lib.unlink()
        with patch.object(audit,'readelf',side_effect=self.elf),self.assertRaisesRegex(ValueError,'missing target library'):audit.audit(self.root,self.exe)
    def test_wrong_architecture_rejected(self):
        with patch.object(audit,'readelf',return_value='ELF64 x86-64'),self.assertRaisesRegex(ValueError,'not MIPS'):audit.audit(self.root,self.exe)
    def test_symlink_loop_rejected(self):
        (self.root/'a').symlink_to('b');(self.root/'b').symlink_to('a')
        with self.assertRaisesRegex(ValueError,'symlink loop'):audit.resolve(self.root,'/a')
