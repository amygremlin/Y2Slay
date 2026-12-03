"""Exercise actual signed 1.0.1 package installation/launch and rollback.

File projection models the read-only mount view; physical boot/mounts are a
separate target gate. Real files, signatures, extraction and fsync are used.
"""
import importlib.util,json,os,shutil,stat,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from unittest import mock
from test_core import BASE

def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
engine=load('update_engine_test',BASE/'overlay/usr/lib/y2slay/update_engine.py');builder=load('update_builder_test',BASE/'scripts/package-update.py')

class FirmwareUpdateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tools=tempfile.TemporaryDirectory();cls.tool=Path(cls.tools.name);cls.key=cls.tool/'private.pem';cls.pub=cls.tool/'public.pem';cls.verifier=cls.tool/'verify'
  subprocess.run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',str(cls.key)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);cls.key.chmod(0o600)
  subprocess.run(['openssl','pkey','-in',str(cls.key),'-pubout','-out',str(cls.pub)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  subprocess.run(['cc','-O2',str(BASE/'tools/update-signature.c'),'-lcrypto','-o',str(cls.verifier)],check=True)
 @classmethod
 def tearDownClass(cls):cls.tools.cleanup()
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.user=self.root/'Y2slay';self.user.mkdir();self.system=self.root/'system';share=self.system/'usr/share/y2slay';share.mkdir(parents=True)
  (self.system/'usr/lib/y2slay').mkdir(parents=True);(self.system/'usr/lib/y2slay/base-release.json').write_text('{"version":"1.0.0","channel":"candidate"}')
  (share/'RELEASE.json').write_text('{"version":"1.0.0","device":"RG280V","hardware_qualified":false}')
  (share/'shell.sh').write_text('#!/bin/sh\nexit 0\n');(share/'CODE-ID').write_text(engine.hash_file(share/'shell.sh')+'\n');(share/'probe.py').write_text("import json\nfrom pathlib import Path\nprint(json.loads(Path(__file__).with_name('RELEASE.json').read_text())['version'])\n")
  for relative in engine.BINARIES:
   p=self.system/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('#!/bin/sh\nexit 0\n');p.chmod(0o755)
  self.personal={}
  for relative,data in [('saves/Game.sav',b'SRAM'),('PetData/journey.save',b'pet progress'),('Music/song.mp3',b'music'),('Audiobooks/book.m4b',b'book'),('wallpapers/pink.png',b'wall'),('wallpaper.txt',b'wallpapers/pink.png\n'),('shell-prefs.txt',b'2\noff\n')]:
   p=self.user/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);self.personal[relative]=data
  self.views={};self.context=engine.Engine(self.user,self.system,self.verifier,self.pub,binder=self.bind);self.run=self.root/'run'
 def tearDown(self):self.temp.cleanup()
 def bind(self,source,target,unmount=False):
  if unmount:self.views.pop(str(target),None)
  else:self.views[str(target)]=source
 def package(self,release='1.0.1'):
  p=self.user/(release+'.y2u');builder.build(self.system,p,release,self.key,'test');return p
 def assert_personal(self):
  for relative,data in self.personal.items():self.assertEqual((self.user/relative).read_bytes(),data)
 def test_real_101_install_launch_health_and_userdata(self):
  package=self.package();entry=self.context.stage(package);self.assertEqual(self.context.state()['current']['version'],'1.0.1');self.assertFalse(self.context.state()['trial']['booted'])
  self.context.activate(self.run);view=self.views[str(self.system/'usr/share/y2slay')]
  actual=subprocess.check_output(['python3',str(view/'probe.py')],text=True).strip();self.assertEqual(actual,'1.0.1');self.assertTrue(engine.health(self.user,self.run))
  self.context.reconcile();self.assertIsNone(self.context.state()['trial']);self.assertEqual(self.context.state()['highwater'],'1.0.1');self.assert_personal()
  with self.assertRaises(engine.UpdateError):self.context.stage(package)
 def test_unconfirmed_boot_rolls_back_to_builtin(self):
  self.context.stage(self.package());self.context.activate(self.run);self.assertEqual(self.context.reconcile()['current']['version'],'1.0.0');self.assert_personal()
 def test_explicit_rollback_retains_highwater(self):
  self.context.stage(self.package());self.context.activate(self.run);engine.health(self.user,self.run);self.context.reconcile();self.context.rollback();self.assertEqual(self.context.state()['current']['version'],'1.0.0');self.assertEqual(self.context.state()['highwater'],'1.0.1')
  with self.assertRaises(engine.UpdateError):self.context.stage(self.package('0.9.9'))
  self.assert_personal()
 def test_interruption_before_activation_keeps_old_version(self):
  def fault(phase):
   if phase=='before_activate':raise OSError('simulated interruption')
  self.context.fault=fault
  with self.assertRaises(OSError):self.context.stage(self.package())
  self.assertEqual(self.context.state()['current']['version'],'1.0.0');self.assert_personal()
 def test_corruption_rejected_before_active_state_changes(self):
  good=self.package();bad=self.user/'corrupt.y2u'
  with zipfile.ZipFile(good) as src,zipfile.ZipFile(bad,'w') as out:
   for i in src.infolist():out.writestr(i,b'altered' if i.filename.endswith('/shell.sh') else src.read(i))
  with self.assertRaises(engine.UpdateError):self.context.stage(bad)
  self.assertEqual(self.context.state()['current']['version'],'1.0.0');self.assert_personal()
 def test_signature_tamper_and_foreign_device_rejected(self):
  good=self.package();bad=self.user/'bad-signature.y2u'
  with zipfile.ZipFile(good) as src,zipfile.ZipFile(bad,'w') as out:
   for i in src.infolist():out.writestr(i,src.read(i).replace(b'RG280V',b'RG350X') if i.filename=='manifest.json' else src.read(i))
  with self.assertRaises(engine.UpdateError):self.context.inspect(bad)
  value=json.loads(zipfile.ZipFile(good).read('manifest.json'));value['device']='RG350'
  with self.assertRaises(engine.UpdateError):engine.manifest(json.dumps(value).encode())
 def test_root_paths_and_links_rejected(self):
  for name in ('usr/sbin/reboot','usr/lib/y2slay/update_engine.py','usr/share/y2slay/../../etc/passwd','/usr/share/y2slay/x','usr/share/y2slay/./x','usr/share/y2slay\\x'):
   self.assertFalse(engine.path_ok(name))
  package=self.package();linked=self.user/'linked.y2u';linked.symlink_to(package)
  with self.assertRaises(engine.UpdateError):self.context.inspect(linked)
 def test_installed_tamper_fails_integrity(self):
  entry=self.context.stage(self.package());slot=self.context.slots/entry['slot'];(slot/'payload/usr/share/y2slay/shell.sh').write_text('tampered')
  with self.assertRaises(engine.UpdateError):self.context.verify_slot(entry)
 def test_unlisted_file_refused(self):
  entry=self.context.stage(self.package());slot=self.context.slots/entry['slot'];(slot/'payload/usr/share/y2slay/injected.py').write_text('bad')
  with self.assertRaises(engine.UpdateError):self.context.verify_slot(entry)
 def test_mount_failure_unwinds_projection(self):
  self.context.stage(self.package());calls=[]
  def fail(source,target,unmount=False):
   if not unmount and len(self.views)==2:raise OSError('mount failed')
   self.bind(source,target,unmount);calls.append(unmount)
  self.context.binder=fail
  with self.assertRaises(OSError):self.context.activate(self.run)
  self.assertFalse(self.views);self.assertEqual(calls,[False,False,True,True]);self.assertEqual(self.context.state()['current']['version'],'1.0.0');self.assert_personal()
 def test_no_space_leaves_active_slot_unchanged(self):
  package=self.package()
  with mock.patch.object(engine.os,'statvfs',return_value=type('Space',(),{'f_bavail':0,'f_frsize':4096})()):
   with self.assertRaises(engine.UpdateError):self.context.stage(package)
  self.assertEqual(self.context.state()['current']['version'],'1.0.0')
 def test_actual_core_ui_launches_101_from_verified_slot(self):
  import re
  from test_shell import HARNESS
  import test_library
  share=self.system/'usr/share/y2slay';shutil.copytree(BASE/'overlay/usr/share/y2slay',share,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
  (share/'CODE-ID').write_text(engine.hash_file(share/'shell.sh')+'\n')
  self.context.stage(self.package());self.context.activate(self.run);view=self.views[str(share)]
  self.assertEqual(json.loads((view/'RELEASE.json').read_text())['version'],'1.0.1')
  ui=test_library.LibraryTests();ui.setUp()
  try:
   for name,body in re.findall(r'cat > "\$ROOT/(\w+\.lua)\.tmp" <<\'Y2SLAY_CODE_END\'\n(.*?)\nY2SLAY_CODE_END',(view/'shell.sh').read_text(),re.S):(ui.d/name).write_text(body+'\n')
   p=ui.d/'software.lua';p.write_text(p.read_text().replace('function Q.healthFrame(ut)',"function Q.healthFrame(ut) assert(Q.releaseVersion=='1.0.1','wrong installed UI version');"))
   release=str(view/'RELEASE.json');h=HARNESS.replace("dofile('software.lua')","local original=io.open;io.open=function(path,...) if path=='/usr/share/y2slay/RELEASE.json' then path="+json.dumps(release)+" end;return original(path,...) end;dofile('software.lua')")
   ui.lua('local scenario="unavailable";local events={{100,276},{200,306},{1000,0,12}}\n'+h)
  finally:ui.tearDown()
  self.assertTrue(engine.health(self.user,self.run));self.context.reconcile();self.assertEqual(self.context.state()['highwater'],'1.0.1');self.assert_personal()
 def test_launcher_follows_confirmed_slot_and_rollback(self):
  share=self.system/'usr/share/y2slay';original=(share/'shell.sh').read_bytes();old_id=(share/'CODE-ID').read_bytes();launch=self.user/'launch.sh';launch.write_bytes(original)
  updated=b'#!/bin/sh\nprintf "new launcher\\n"\n';(share/'shell.sh').write_bytes(updated);(share/'CODE-ID').write_text(engine.hash_file(share/'shell.sh')+'\n');package=self.package();(share/'shell.sh').write_bytes(original);(share/'CODE-ID').write_bytes(old_id)
  self.context.stage(package);self.context.activate(self.run);self.assertEqual(launch.read_bytes(),updated);engine.health(self.user,self.run);self.context.reconcile();self.context.rollback();self.context.activate(self.run);self.assertEqual(launch.read_bytes(),original);self.assert_personal()
