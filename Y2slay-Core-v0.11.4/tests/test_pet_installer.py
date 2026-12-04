"""Post-flash installer tests with the pinned pet code and synthetic version metadata.
These tests do NOT claim that the unavailable RC1.11 source was integrated.
"""
import fcntl,hashlib,importlib.util,json,os,shutil,tempfile,unittest,zipfile
from pathlib import Path
from test_core import BASE
from test_m11_integration import PACKAGE,m as core

DIR=BASE/'overlay/usr/lib/y2slay'
import sys
sys.path.insert(0,str(DIR))
spec=importlib.util.spec_from_file_location('pet_installer_test',DIR/'pet_install.py');installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)

class PowerLoss(BaseException):pass

@unittest.skipUnless(PACKAGE,'Pinned pet package required')
class PetInstallerTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name);cls.proto=cls.base/'proto';cls.proto.mkdir();package=Path(PACKAGE)
  for directory in ('pet','data','catalog'):shutil.copytree(package/directory,cls.proto/directory)
  vm=core.Lua(package)
  try:
   cls.save=vm.eval("local J=require('pet.journey');local S=require('pet.store');local t=1796126400;local s=assert(J.action(J.new(42,t),'start_journey','start',{region_id='johto'},t,true));for i=0,2 do s=assert(J.action(s,'warm_egg','warm'..i,{},t+i*60,true))end;s=J.tick(s,t+600,true);return S.pack(s)")
   for blob in (None,cls.save):
    vm.call('pet_init',blob,42,1796126400);vm.call('pet_accept');vm.call('pet_dispatch','ui_open',{},1796126400,False,0);frame=json.loads(vm.call('pet_dispatch','ui_frame',{'key':'','operation_id':'test'},1796126400,False,0))
    for cmd in frame.get('commands',[]):
     if cmd[0] in ('I','S'):
      rel='art/runtime/'+cmd[1]+'.png' if cmd[0]=='I' else cmd[1];out=cls.proto/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(package/rel,out)
  finally:vm.l.lua_close(vm.p)
  (cls.proto/'core-package.json').write_text(json.dumps({'integration_api':1,'milestone':13,'pet_version':'0.13.6','release':'RC1.5'}));(cls.proto/'launch.sh').write_text('#!/bin/sh\nexit 0\n')
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'Y2slay';self.root.mkdir();shutil.copytree(self.proto,self.root/'PokemonPet');(self.root/'PetData').mkdir();(self.root/'PetData/journey.save').write_bytes(self.save);self.arc=self.root/'Future-fixture.zip'
  with zipfile.ZipFile(self.arc,'w',zipfile.ZIP_DEFLATED) as z:
   for p in self.proto.rglob('*'):
    if p.is_file():
     raw=p.read_bytes()
     if p.name=='core-package.json':raw=json.dumps({'integration_api':1,'milestone':13,'pet_version':'0.13.12','release':'synthetic installer fixture'}).encode()
     z.writestr('PokemonPet/'+p.relative_to(self.proto).as_posix(),raw)
  self.i=installer.Installer(self.root,BASE/'overlay/usr/share/y2slay',run=Path(self.tmp.name)/'run')
 def tearDown(self):self.tmp.cleanup()
 def test_install_preserves_progress_and_passes_real_fixture_lifecycle(self):
  self.i.prepare(self.arc);report=self.i.apply();self.assertTrue(report['installed']);self.assertEqual(self.i.current_version(),'0.13.12');self.assertTrue(report['validation']['fixture_hatched']);self.assertTrue(report['validation']['fixture_time_advanced']);self.assertTrue(report['validation']['fixture_save_reopened']);self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
  self.assertTrue((self.i.store/report['backup']/'core-package.json').is_file());self.assertEqual((self.i.store/report['save_backup']/'journey.save').read_bytes(),self.save)
 def test_interrupted_directory_swap_recovers_before_owner(self):
  self.i.prepare(self.arc)
  def fault(phase):
   if phase=='after_old_rename':raise PowerLoss()
  self.i.fault=fault
  with self.assertRaises(PowerLoss):self.i.apply()
  self.assertFalse((self.root/'PokemonPet').exists());self.i.recover();self.assertEqual(self.i.current_version(),'0.13.12');self.assertFalse((self.i.store/'pending.json').exists());self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
 def test_current_owner_lock_blocks_install(self):
  self.i.prepare(self.arc);self.i.run.mkdir(mode=0o700)
  with (self.i.run/'owner.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with self.assertRaises(BlockingIOError):self.i.apply()
  self.assertEqual(self.i.current_version(),'0.13.6');self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
 def test_staged_corruption_keeps_previous_code_and_data(self):
  self.i.prepare(self.arc);stage=self.i.store/self.i.pending()['stage'];(stage/'PokemonPet/pet/journey.lua').write_text('corrupted')
  with self.assertRaises(installer.UpdateError):self.i.apply()
  self.assertEqual(self.i.current_version(),'0.13.6');self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
 def test_downgrade_refused(self):
  meta=self.root/'PokemonPet/core-package.json';m=json.loads(meta.read_text());m['pet_version']='0.13.99';meta.write_text(json.dumps(m))
  with self.assertRaises(installer.UpdateError):self.i.prepare(self.arc)
 def test_parent_path_rejected_even_outside_selected_tree(self):
  with zipfile.ZipFile(self.arc,'a') as z:z.writestr('../outside.txt','bad')
  with self.assertRaises(installer.UpdateError):self.i.prepare(self.arc)

 def test_failed_checked_request_is_consumed_and_reported(self):
  self.i.prepare(self.arc);stage=self.i.store/self.i.pending()['stage'];(stage/'PokemonPet/pet/journey.lua').write_text('corrupt')
  with self.assertRaises(installer.UpdateError):self.i.apply_checked()
  self.assertFalse((self.i.store/'pending.json').exists());self.assertEqual(self.i.current_version(),'0.13.6');self.assertFalse(json.loads((self.root/'Pet-install-report.json').read_text())['installed']);self.assertIsNone(self.i.apply_checked())
 def test_ordinary_failure_after_swap_restores_previous_pet(self):
  self.i.prepare(self.arc)
  def fault(phase):
   if phase=='after_new_rename':raise OSError('simulated ordinary failure')
  self.i.fault=fault
  with self.assertRaises(OSError):self.i.apply_checked()
  self.assertEqual(self.i.current_version(),'0.13.6');self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save);self.assertFalse(self.i.journal.exists());self.assertFalse((self.i.store/'pending.json').exists())
 def test_power_loss_after_new_rename_recovers_new_code(self):
  self.i.prepare(self.arc)
  def fault(phase):
   if phase=='after_new_rename':raise PowerLoss()
  self.i.fault=fault
  with self.assertRaises(PowerLoss):self.i.apply_checked()
  self.i.recover();self.assertEqual(self.i.current_version(),'0.13.12');self.assertFalse((self.i.store/'pending.json').exists());self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
 def test_checked_busy_owner_retains_request(self):
  self.i.prepare(self.arc);self.i.run.mkdir(mode=0o700)
  with (self.i.run/'owner.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with self.assertRaises(BlockingIOError):self.i.apply_checked()
  self.assertTrue((self.i.store/'pending.json').is_file())

 def test_tar_gz_installs_and_preserves_progress(self):
  import tarfile,io
  archive=self.root/'Pet.tar.gz'
  with tarfile.open(archive,'w:gz') as t,zipfile.ZipFile(self.arc) as z:
   for name in z.namelist():
    raw=z.read(name);entry=tarfile.TarInfo('./'+name);entry.size=len(raw);t.addfile(entry,io.BytesIO(raw))
  self.i.prepare(archive);r=self.i.apply_checked();self.assertTrue(r['installed']);self.assertEqual((self.root/'PetData/journey.save').read_bytes(),self.save)
 def test_tar_links_and_traversal_rejected(self):
  import tarfile
  for name,kind in [('../escape',tarfile.REGTYPE),('PokemonPet/link',tarfile.SYMTYPE),('PokemonPet/hard',tarfile.LNKTYPE),('PokemonPet/device',tarfile.CHRTYPE)]:
   archive=self.root/'unsafe.tar.gz'
   with tarfile.open(archive,'w:gz') as t:
    entry=tarfile.TarInfo(name);entry.type=kind;entry.linkname='/etc/passwd';t.addfile(entry)
   with self.assertRaises((ValueError,installer.UpdateError)):self.i.prepare(archive)
