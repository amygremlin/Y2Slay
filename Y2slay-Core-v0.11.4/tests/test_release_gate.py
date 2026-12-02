import gzip, hashlib, importlib.util, pathlib, tempfile, unittest
from unittest.mock import patch
P = pathlib.Path(__file__).resolve().parents[1]
s = importlib.util.spec_from_file_location('verify_image', P/'scripts/verify-image.py')
v = importlib.util.module_from_spec(s); s.loader.exec_module(v)

class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = pathlib.Path(self.tmp.name)/'test.img.gz'; self.path.write_bytes(b'test')
        self.sha = hashlib.sha256(b'test').hexdigest(); self.root = 'a'*64
        self.checksum = self.sha+'  '+self.path.name+'\n'
        self.m = dict(image_sha256=self.sha, image_bytes=v.im.SIZE, base_gzip_sha256=v.im.BASE_GZ,
                      rootfs_sha256=self.root, pet_zip_sha256=v.PET_SHA, kernel_and_bootloader='unchanged',
                      preview_writable_launcher=False, data_check='e2fsck passed', boot_check='fsck.fat passed')
    def check(self, **kw):
        args = dict(image=self.path, manifest=self.m, checksum=self.checksum, root_sha=self.root, pet_sha=v.PET_SHA)
        args.update(kw); return v.verify_manifest(**args)
    def test_valid_manifest(self): self.assertEqual(self.check(), (self.sha, False))
    def test_corrupted_compressed_bytes(self):
        self.path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'): self.check()
    def test_manifest_mismatch(self):
        for key, value in [('image_sha256','bad'), ('image_bytes',1), ('base_gzip_sha256','bad'), ('rootfs_sha256','bad'), ('pet_zip_sha256','bad'), ('kernel_and_bootloader','changed'), ('preview_writable_launcher',0), ('boot_check','skipped'), ('data_check','skipped')]:
            with self.subTest(key=key), self.assertRaises(ValueError): self.check(manifest=dict(self.m, **{key:value}))
    def test_external_pet_hash(self):
        with self.assertRaisesRegex(ValueError,'RC1.5'): self.check(pet_sha='b'*64)
    def test_preview_gate(self):
        m=dict(self.m, preview_writable_launcher=True, rootfs_sha256=v.im.PREVIEW)
        with self.assertRaisesRegex(ValueError,'Preview is not'): self.check(manifest=m,root_sha=v.im.PREVIEW)
        self.assertEqual(self.check(manifest=m,root_sha=v.im.PREVIEW,allow_preview=True),(self.sha,True))
        for root in (v.im.PREVIEW,v.im.STOCK):
            with self.assertRaisesRegex(ValueError,'not a release'): self.check(manifest=dict(self.m,rootfs_sha256=root),root_sha=root)
    def test_bounded_unpack(self):
        for raw, expected in [(b'abcde',None),(b'abcd','Short image copy'),(b'abcdef','Oversized')]:
            with self.subTest(raw=raw), patch.object(v.im,'DATA',2), patch.object(v.im,'SIZE',5):
                self.path.write_bytes(gzip.compress(raw)); b=self.path.with_suffix('.boot');d=self.path.with_suffix('.data')
                try:
                    if expected:
                        with self.assertRaisesRegex(ValueError,expected): v.unpack(self.path,b,d)
                    else:
                        v.unpack(self.path,b,d);self.assertEqual((b.read_bytes(),d.read_bytes()),(b'ab',b'cde'))
                finally: b.unlink(missing_ok=True);d.unlink(missing_ok=True)
    def test_boot_inventory_and_root_readback(self):
        import io
        from unittest.mock import MagicMock
        raw=b'a'*v.im.BOOT; root=b'hsqs-test'; sha=hashlib.sha256(root).hexdigest(); kernel=b'kernel'; ksha=hashlib.sha256(kernel).hexdigest()
        files={'ROOTFS~1SQU':root,'ROOTFS~1SHA':hashlib.sha1(root).hexdigest().encode()+b'\n','UZIMAGE BIN':kernel}
        fat=MagicMock(); fat.entries={k:(0,b'\0'*32) for k in files};fat.read.side_effect=files.__getitem__
        inv={'prepartition_sha256':hashlib.sha256(raw).hexdigest(),'boot_files':{'ROOTFS~1SQU':{},'ROOTFS~1SHA':{},'UZIMAGE BIN':{'bytes':len(kernel),'sha256':ksha}}}
        manifest={'other_boot_files_sha256':{'UZIMAGE BIN':ksha}}
        with patch.object(v.im,'BootFAT',return_value=fat):
            v.verify_boot(io.BytesIO(raw),inv,sha,manifest)
            for key,val,err in [('UZIMAGE BIN',b'altered','Changed boot file'),('ROOTFS~1SQU',b'hsqs-bad','rootfs mismatch'),('ROOTFS~1SHA',b'bad','SHA-1 mismatch')]:
                prev=files[key];files[key]=val
                with self.assertRaisesRegex(ValueError,err):v.verify_boot(io.BytesIO(raw),inv,sha,manifest)
                files[key]=prev
            with self.assertRaisesRegex(ValueError,'Bootloader'):v.verify_boot(io.BytesIO(b'b'*len(raw)),inv,sha,manifest)
            fat.entries['EXTRA   BIN']=(0,b'\0'*32)
            with self.assertRaisesRegex(ValueError,'inventory'):v.verify_boot(io.BytesIO(raw),inv,sha,manifest)
    def test_ci_verifies_before_publish(self):
        w=(P/'core-build.yml').read_text()
        self.assertLess(w.index('scripts/build-image.py --base'),w.index('scripts/verify-image.py --image'))
        self.assertLess(w.index('scripts/verify-image.py --image'),w.index('name: Y2slay-RG280V-v1.0.0-rc1-flashable'))
        self.assertIn('shell: bash',w);self.assertNotIn('--allow-preview',w)
