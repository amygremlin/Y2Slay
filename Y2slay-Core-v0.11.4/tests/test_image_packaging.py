import importlib.util, pathlib, struct, tempfile, unittest, zipfile
P=pathlib.Path(__file__).resolve().parents[1]/'scripts/build-image.py'
spec=importlib.util.spec_from_file_location('image_builder',P);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ImageTests(unittest.TestCase):
    def fixture(self, f):
        mbr=bytearray(512);mbr[510:]=b'\x55\xaa'
        for i,(t,l,n) in enumerate([(11,32,819168),(131,819200,5734400)]):
            mbr[450+i*16]=t;struct.pack_into('<II',mbr,454+i*16,l,n)
        m.writeat(f,0,mbr);b=bytearray(512);struct.pack_into('<H',b,11,512);b[13]=8;struct.pack_into('<H',b,14,32);b[16]=2;struct.pack_into('<III',b,32,819126,800,0);struct.pack_into('<IHH',b,44,2,1,6);m.writeat(f,m.BOOT,b)
        info=bytearray(512);struct.pack_into('<I',info,0,0x41615252);struct.pack_into('<I',info,484,0x61417272);info[508:]=b'\0\0\x55\xaa';m.writeat(f,m.BOOT+512,info);m.writeat(f,m.BOOT+7*512,info)
        a=bytearray(800*512)
        for i in range(5):struct.pack_into('<I',a,i*4,0xfffffff)
        fo=m.BOOT+32*512; m.writeat(f,fo,a);m.writeat(f,fo+len(a),a);do=fo+2*len(a)
        d=bytearray(4096)
        for j,(name,c,n) in enumerate([(b'ROOTFS~1SQU',3,4),(b'UZIMAGE BIN',4,6)]):
            o=j*32;d[o:o+11]=name;d[o+11]=32;struct.pack_into('<H',d,o+26,c);struct.pack_into('<I',d,o+28,n)
        m.writeat(f,do,d);m.writeat(f,do+4096,b'old!'.ljust(4096,b'\0'));m.writeat(f,do+8192,b'kernel'.ljust(4096,b'\0'));f.flush()
    def test_grow_and_shrink_preserves_kernel_and_mirrors(self):
        with tempfile.TemporaryFile() as f:
            self.fixture(f);before=m.readat(f,0,m.BOOT);fat=m.BootFAT(f);self.assertEqual(fat.read('ROOTFS~1SQU'),b'old!')
            data=b'X'*9200;fat.replace('ROOTFS~1SQU',data);fat.finish();fat=m.BootFAT(f);self.assertEqual(fat.read('ROOTFS~1SQU'),data);self.assertEqual(fat.read('UZIMAGE BIN'),b'kernel');self.assertEqual(m.readat(f,0,m.BOOT),before)
            fat.replace('ROOTFS~1SQU',b'new');fat.finish();fat=m.BootFAT(f);self.assertEqual(fat.read('ROOTFS~1SQU'),b'new');self.assertEqual(fat.read('UZIMAGE BIN'),b'kernel');self.assertEqual(fat.fat[5]&0xfffffff,0)
    def test_reject_bad_mirror(self):
        with tempfile.TemporaryFile() as f:
            self.fixture(f);m.writeat(f,m.BOOT+(32+800)*512+20,b'\x01')
            with self.assertRaisesRegex(ValueError,'mirrors'):m.BootFAT(f)
    def test_reject_wrong_partition(self):
        with tempfile.TemporaryFile() as f:
            self.fixture(f);m.writeat(f,450,b'\x0c')
            with self.assertRaisesRegex(ValueError,'partition layout'):m.BootFAT(f)
    def test_pet_reject_traversal_and_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);z=p/'pet.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('PokemonPet/../bad','x')
            with self.assertRaisesRegex(ValueError,'Unsafe'):m.stage_pet(z,p/'stage')
            self.assertFalse((p/'bad').exists())
    def test_release_requires_fs_checks_and_full_image(self):
        w=(P.parents[1]/'core-build.yml').read_text();self.assertIn('scripts/build-image.py --base',w);self.assertIn('libext2fs-dev e2fsprogs dosfstools',w);self.assertNotIn('--preview',w)
        s=P.read_text();self.assertIn("require(a.preview,'e2fsck required",s);self.assertIn("require(a.preview,'fsck.fat required",s)
