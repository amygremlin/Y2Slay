import importlib.util, pathlib, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('stage',ROOT/'firmware/stage.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class TestStage(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup); self.p=pathlib.Path(self.t.name); self.od=self.p/'od'; self.od.mkdir()
  for n in ('rootfs.squashfs','mininit-syspart','modules.squashfs','uzImage.bin','ubiboot-rg350.bin'): (self.od/n).write_bytes(b'fixture')
  (self.od/'rg280v.dtb').write_bytes(b'\xd0\x0d\xfe\xedfixture'); self.opk=self.p/'fake.opk'; self.opk.write_bytes(b'fixture'); self.out=self.p/'out'
 def runstage(self): m.stage(self.od,ROOT/'firmware/adam-subset.zip',self.opk,self.out)
 def test_layout(self):
  self.runstage(); b=self.out/'boot'; d=self.out/'data'; self.assertEqual((b/'uzImage.bin').read_bytes(),b'fixture\xd0\x0d\xfe\xedfixture'); self.assertEqual((b/'uzImage.bin.sha1').read_text(),m.digest(b/'uzImage.bin')); self.assertEqual(len(list((d/'apps').glob('*.opk'))),3); self.assertTrue((d/'local/home/.autostart').stat().st_mode&0o111); self.assertFalse((d/'local/etc/shadow').exists()); self.assertFalse((d/'local/etc/dropbear').exists()); self.assertTrue((d/'local/home/Y2slay/Music').is_dir())
 def test_missing_dtb(self):
  (self.od/'rg280v.dtb').unlink()
  with self.assertRaisesRegex(ValueError,'rg280v.dtb'): self.runstage()
 def test_bad_dtb(self):
  (self.od/'rg280v.dtb').write_bytes(b'nope')
  with self.assertRaisesRegex(ValueError,'device tree'): self.runstage()
 def test_bad_checksum(self):
  (self.od/'modules.squashfs.sha1').write_text('wrong')
  with self.assertRaisesRegex(ValueError,'checksum'): self.runstage()
if __name__=='__main__': unittest.main()
