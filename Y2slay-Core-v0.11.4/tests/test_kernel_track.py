import importlib.util,json,pathlib,tempfile,unittest,zipfile,tarfile,shutil
from unittest.mock import patch
from test_core import BASE
s=importlib.util.spec_from_file_location('export_kernel',BASE/'scripts/export-kernel-baseline.py');k=importlib.util.module_from_spec(s);s.loader.exec_module(k)

class KernelTrackTests(unittest.TestCase):
    def test_module_paths_and_compression(self):
        with tempfile.TemporaryDirectory() as d:
            a=pathlib.Path(d)/'stock';b=pathlib.Path(d)/'new'
            for root,name,content in [(a,'kernel/a.ko.xz',b'a'),(a,'kernel/b.ko',b'b'),(b,'kernel/a.ko',b'A'),(b,'kernel/c.ko',b'c')]:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
            result=k.compare(k.module_inventory(a),k.module_inventory(b));self.assertEqual(result['stock_only'],['kernel/b.ko']);self.assertEqual(result['baseline_only'],['kernel/c.ko']);self.assertEqual(result['matching_paths'],1);self.assertEqual(result['byte_identical_files'],[])
            (b/'kernel/a.ko.gz').write_bytes(b'a')
            with self.assertRaisesRegex(ValueError,'Duplicate'):k.module_inventory(b)
    def test_reject_symlink_and_empty_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            with self.assertRaisesRegex(ValueError,'No modules'):k.module_inventory(root)
            (root/'outside').write_bytes(b'x');(root/'bad.ko').symlink_to(root/'outside')
            with self.assertRaisesRegex(ValueError,'Unsafe'):k.module_inventory(root)
    def test_refuse_incomplete_build(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);(root/'release-config-report.json').write_text(json.dumps({'status':'baseline started; NOT FLASHABLE'}))
            with self.assertRaisesRegex(ValueError,'Successful baseline'):k.export(root,root,root/'out')
            self.assertFalse((root/'out').exists())
    def test_export_and_compare_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);work=root/'work';e=root/'evidence';out=root/'out';e.mkdir()
            linux=work/'build/linux-custom';linux.mkdir(parents=True);(work/'images').mkdir();mods=work/'target/lib/modules'/k.RELEASE/'kernel';mods.mkdir(parents=True)
            for p,data in [(linux/'.config',b'CONFIG_MIPS=y'),(linux/'Module.symvers',b'fixture symbols'),(work/'images/uzImage.bin',b'fixture kernel'),(work/'images/rg280v.dtb',b'dtb'),(e/'stock-board.dtb',b'dtb'),(e/'stock-modules.squashfs',b'fixture stock image'),(mods/'a.ko',b'a')]:p.write_bytes(data)
            shutil.copyfile(linux/'.config',e/'baseline-linux.config');(mods.parent/'build').symlink_to(linux,target_is_directory=True)
            report={'status':'baseline compiled; NOT FLASHABLE','buildroot_commit':k.r.BUILDROOT,'sdk_sha256':k.r.SDK_SHA,'linux_source':{'revision':k.r.RELEASE_LINUX_COMMIT},'kernel_settings_diff':{},'kernelrelease':k.RELEASE,'baseline_linux_config_sha256':k.r.digest(e/'baseline-linux.config')};(e/'release-config-report.json').write_text(json.dumps(report))
            fake=root/'project';fake.mkdir();(fake/'STOCK-KERNEL-EVIDENCE.json').write_text(json.dumps({'appended_dtb_sha256':k.r.digest(e/'stock-board.dtb')}));(fake/'BOOT-CHAIN-INVENTORY.json').write_text(json.dumps({'boot_files':{'MODULE~1SQU':{'sha256':k.r.digest(e/'stock-modules.squashfs')}}}))
            def unpack(args,**kwargs):
                dest=pathlib.Path(args[args.index('-d')+1])/'lib/modules'/k.RELEASE/'kernel';dest.mkdir(parents=True);(dest/'a.ko').write_bytes(b'a')
            with patch.object(k,'HERE',fake/'scripts'),patch.object(k.boot,'dtb_info',return_value={'compatible':['ylm,rg280v','ingenic,jz4770']}),patch.object(k.subprocess,'run',side_effect=unpack):k.export(work,e,out)
            result=json.loads((out/'baseline-comparison.json').read_text());self.assertFalse(result['hardware_qualified']);self.assertTrue(result['device_tree']['byte_identical']);self.assertEqual(result['modules']['matching_paths'],1)
            with tarfile.open(out/'baseline-modules.tar.gz') as tf:self.assertEqual(tf.getnames(),['lib/modules/'+k.RELEASE+'/kernel/a.ko'])
            self.assertEqual(result['products']['uzImage.bin.raw']['sha256'],k.r.digest(out/'uzImage.bin.raw'))
    def test_separate_workflow_no_image_publish(self):
        w=(BASE/'kernel-baseline.yml').read_text();self.assertIn('--baseline --jobs 2',w);self.assertIn('export-kernel-baseline.py',w);self.assertIn('if: always()',w);self.assertNotIn('build-image.py',w);self.assertNotIn('image-dist',w)
        normal=(BASE/'core-build.yml').read_text();self.assertNotIn('export-kernel-baseline.py',normal);self.assertIn('scripts/verify-image.py',normal)
