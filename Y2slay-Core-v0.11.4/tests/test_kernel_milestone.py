import importlib.util, pathlib, tempfile, unittest, subprocess
from unittest.mock import patch
from test_core import BASE

def load(name):
    s=importlib.util.spec_from_file_location(name,BASE/'scripts'/f'{name}.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
k=load('kernel-candidate');e=load('kernel-evidence')
class KernelMilestoneTests(unittest.TestCase):
    def test_logo_only_diff(self):
        before={'CONFIG_LOGO':'y','CONFIG_LOGO_LINUX_CLUT224':'y','CONFIG_USB':'y'}
        after={'CONFIG_LOGO':'n','CONFIG_USB':'y'}
        self.assertEqual(set(k.compare_logo(before,after)),{'CONFIG_LOGO','CONFIG_LOGO_LINUX_CLUT224'})
        with self.assertRaisesRegex(ValueError,'Unrelated'):k.compare_logo(before,dict(after,CONFIG_USB='n'))
        with self.assertRaisesRegex(ValueError,'No enabled logo'):k.compare_logo(after,after)
    def test_config_parsing(self):
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'config';p.write_text('CONFIG_MIPS=y\n# CONFIG_LOGO is not set\nCONFIG_CMDLINE="splash"\n')
            self.assertEqual(k.config(p),{'CONFIG_MIPS':'y','CONFIG_LOGO':'n','CONFIG_CMDLINE':'"splash"'})
    def test_wrong_commit_config_and_binary_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'config';p.write_text('CONFIG_MIPS=y')
            with self.assertRaisesRegex(ValueError,'Full reviewed'):k.validate_inputs(p.parent,'main',p,k.sha(p))
            with self.assertRaisesRegex(ValueError,'SHA-256'):k.validate_inputs(p.parent,'a'*40,p,'b'*64)
        with self.assertRaisesRegex(ValueError,'Unrecognized'):e.unpack_kernel(b'bad kernel')
    def test_pinned_source_inventory_and_dirty_refusal(self):
        with tempfile.TemporaryDirectory() as t:
            d=pathlib.Path(t);p=d/'board/opendingux/configs/gcw0_defconfig';p.parent.mkdir(parents=True);p.write_text('BR2_LINUX_KERNEL_CUSTOM_REPO_VERSION="example"\n')
            with patch.object(e,'git',side_effect=[e.BUILDROOT+'\n','',str(p.relative_to(d))+'\n']):e.inventory(d,d/'out')
            import json
            v=json.loads((d/'out/buildroot-kernel-references.json').read_text());self.assertEqual(v['status'],'review-required');self.assertEqual(v['candidate_config_paths'],[str(p.relative_to(d))]);self.assertEqual(len(v['kernel_references']),1)
            with patch.object(e,'git',return_value='bad'):
                with self.assertRaisesRegex(ValueError,'Wrong Buildroot'):e.inventory(d,d/'out2')
            with patch.object(e,'git',side_effect=[e.BUILDROOT,' M file']):
                with self.assertRaisesRegex(ValueError,'clean'):e.inventory(d,d/'out3')
    def test_art_geometry_and_no_fake_runtime_progress(self):
        import struct
        for name,wh in [('boot.png',(640,480)),('boot-preview.png',(320,240))]:
            b=(BASE/'assets'/name).read_bytes();self.assertEqual(b[:8],b'\x89PNG\r\n\x1a\n');self.assertEqual(struct.unpack_from('>II',b,16),wh);self.assertEqual(b[25],2)
        s=(BASE/'scripts/patch-rootfs.py').read_text();self.assertNotIn('sleep ',s)
    def test_normal_image_never_uses_candidate(self):
        w=(BASE/'core-build.yml').read_text();self.assertIn(e.BUILDROOT,w);self.assertIn('kernel_provenance:',w);self.assertIn('Require M4B',w);self.assertIn('scripts/build-image.py --base',w);self.assertNotIn('kernel-candidate.py',w);self.assertIn('shell: bash',w)
        s=(BASE/'scripts/build-image.py').read_text();self.assertNotIn("fat.replace('UZIMAGE BIN'",s)
