import hashlib, tempfile, unittest, shutil, os
from pathlib import Path
from test_games import broker, BASE
qr=broker.qr

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)/'Y2slay'; self.root.mkdir()
        self.rel='roms/GBA/Fixture.gba';self.rom=self.root/self.rel;self.rom.parent.mkdir(parents=True);self.rom.write_text('save')
        self.adapters=self.root/'adapters';self.adapters.mkdir();self.adapter=self.adapters/'regba-resume';shutil.copy2(BASE/'tests/reference-adapter.py',self.adapter)
        self.adapter.chmod(0o755);self.store=qr.Store(self.root)
        self.ident=qr.identity(self.root,self.rel,self.adapter)
    def tearDown(self): self.tmp.cleanup()
    def ctl(self):return qr.Controller(self.root,self.rel,self.adapter,timeout=2,standby=.12)
    def test_pilot_opt_in_and_missing_adapter(self):
        self.assertIsNone(qr.adapter_for(self.root,self.rel,self.adapters));(self.root/'ENABLE-RESUME-PILOT.txt').touch()
        self.assertEqual(qr.adapter_for(self.root,self.rel,self.adapters),self.adapter)
        self.adapter.unlink();self.assertIsNone(qr.adapter_for(self.root,self.rel,self.adapters))
    def test_end_to_end_save_boot_load(self):
        self.assertIn('boot resume armed',self.ctl().run());record=self.store.current_record()
        data=self.store.validate(record,self.ident).read_bytes();self.assertTrue(data.isdigit())
        (self.root/'ENABLE-RESUME-PILOT.txt').touch()
        self.assertEqual(broker.boot_resume(self.root,self.adapters),0)
        self.assertEqual((self.rom.parent/'loaded-counter.txt').read_bytes(),data)
        self.assertFalse((self.store.dir/'boot.json').exists()); self.assertEqual(broker.boot_resume(self.root,self.adapters),0)
    def test_standby_timeout(self):
        self.rom.write_text('standby');self.assertIn('boot resume armed',self.ctl().run());self.assertIsNotNone(self.store.current_record())
    def test_wake_then_save(self):
        self.rom.write_text('wake');self.assertIn('boot resume armed',self.ctl().run())
    def test_failed_save_preserves_prior(self):
        self.ctl().run();old=self.store.current_record();olddata=(self.store.dir/old['file']).read_bytes()
        for mode in ('bad-digest','no-flush','save-crash','stale','no-hello'):
            with self.subTest(mode=mode):
                self.rom.write_text(mode)
                with self.assertRaises((qr.ResumeError,OSError)):self.ctl().run()
                self.assertEqual(self.store.current_record(),old);self.assertEqual((self.store.dir/old['file']).read_bytes(),olddata)
                self.assertFalse((self.store.dir/'boot.json').exists())
    def test_corrupt_state_refuses_boot(self):
        self.ctl().run();record=self.store.current_record();(self.store.dir/record['file']).write_bytes(b'bad');(self.root/'ENABLE-RESUME-PILOT.txt').touch()
        self.assertEqual(broker.boot_resume(self.root,self.adapters),1);self.assertFalse((self.store.dir/'boot.json').exists())
        self.assertFalse((self.rom.parent/'loaded-counter.txt').exists())
    def test_rom_and_adapter_changes_refused(self):
        self.ctl().run();record=self.store.current_record();self.rom.write_text('changed')
        with self.assertRaises(qr.ResumeError):self.store.validate(record,qr.identity(self.root,self.rel,self.adapter))
        self.rom.write_text('save');self.adapter.write_text(self.adapter.read_text()+'\n# changed\n')
        with self.assertRaises(qr.ResumeError):self.store.validate(record,qr.identity(self.root,self.rel,self.adapter))
    def test_previous_generation_retained(self):
        self.ctl().run();old=self.store.current_record();self.ctl().run();self.assertEqual(qr.read(self.store.dir/'previous.json'),old)
        self.assertTrue((self.store.dir/old['file']).is_file());self.ctl().run();self.assertFalse((self.store.dir/old['file']).exists())
    def test_skip_and_bad_intent_one_shot(self):
        self.ctl().run();(self.root/'SKIP-RESUME.txt').touch();self.assertEqual(broker.boot_resume(self.root,self.adapters),0)
        self.assertFalse((self.store.dir/'boot.json').exists());(self.store.dir/'boot.json').write_text('invalid')
        self.assertEqual(broker.boot_resume(self.root,self.adapters),1);self.assertFalse((self.store.dir/'boot.json').exists())
    def test_manual_saves_never_touched(self):
        manual=self.root.parent/'.gpsp';manual.mkdir();p=manual/'Fixture.sav';p.write_bytes(b'manual');self.ctl().run();self.assertEqual(p.read_bytes(),b'manual')
    def test_refuse_state_symlink_and_traversal(self):
        self.ctl().run();record=self.store.current_record();p=self.store.dir/record['file'];p.unlink();p.symlink_to(self.rom)
        with self.assertRaises(OSError):self.store.validate(record,self.ident)
        record['file']='../../manual.sav'
        with self.assertRaises(qr.ResumeError):self.store.validate(record,self.ident)
    def test_broker_pilot_dispatch(self):
        (self.root/'ENABLE-RESUME-PILOT.txt').touch();req=self.root/'request';req.write_text(self.rel+'\n')
        self.assertEqual(broker.run_game(self.root,req,adapter_directory=self.adapters),0)
        self.assertIsNotNone(self.store.current_record());self.assertIn('boot resume armed',(self.root/'game-result.txt').read_text())
