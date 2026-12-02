import importlib.util, pathlib, struct, tempfile, unittest, subprocess, shutil, zlib
from test_core import mod, BASE
spec=importlib.util.spec_from_file_location('audit_boot',BASE/'scripts/audit-boot-chain.py');audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)

class BootTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.base=pathlib.Path(self.tmp.name);self.root=self.base/'root';shutil.copytree(BASE/'tests/fixture',self.root);mod.patch(self.root)
    def tearDown(self):self.tmp.cleanup()
    def script(self,name):return (self.root/name).read_text()
    def stub(self,name,body):
        p=self.base/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755);return str(p)
    def test_helper_reports_real_status(self):
        cmd=self.base/'cmdline';cmd.write_text('splash\n');bind=self.base/'bind';bind.write_text('1\n');img=self.base/'image';img.write_text('image')
        fbv=self.stub('fbv','exit 7');s=self.script('usr/sbin/fbsplash').replace('/proc/cmdline',str(cmd)).replace('/sys/class/vtconsole/vtcon1/bind',str(bind)).replace('/usr/bin/fbv',fbv).replace('/dev/fb0','/dev/null').replace('dd if=/dev/zero of=/dev/null >/dev/null 2>&1',':')
        p=self.base/'helper';p.write_text(s)
        self.assertEqual(subprocess.run(['sh',str(p),str(img)]).returncode,7);self.assertEqual(bind.read_text(),'0\n')
        pathlib.Path(fbv).write_text('#!/bin/sh\nexit 0\n');self.assertEqual(subprocess.run(['sh',str(p),str(img)]).returncode,0)
        for line in ('nosplash\n','splash y2slay.debug\n'):
            cmd.write_text(line);bind.write_text('1\n');self.assertNotEqual(subprocess.run(['sh',str(p),str(img)]).returncode,0);self.assertEqual(bind.read_text(),'1\n')
        cmd.write_text('splash\n');self.assertNotEqual(subprocess.run(['sh',str(p),'missing']).returncode,0)
    def test_handoff_conditions(self):
        s=self.script('usr/sbin/frontend_start');s=s[:s.index('# Stop the gravity sensor')]
        marker=self.base/'marker';cmd=self.base/'cmdline';bind=self.base/'bind';done=self.base/'done';override=self.base/'override';recovery=self.base/'recovery';log=self.base/'log'
        reset=self.stub('reset',f'echo reset >> {log}')
        for old,new in [('/var/tmp/.boot_complete',done),('/var/run/y2slay-boot-splash-drawn',marker),('/usr/local/share/opendingux/loading.png',override),('/media/data/local/home/.y2slay-recovery',recovery),('/media/data/local/home/Y2slay/RECOVERY.txt',self.base/'recovery2'),('/sys/class/vtconsole/vtcon1/bind',bind),('/proc/cmdline',cmd),('/usr/bin/reset',reset)]:s=s.replace(old,str(new))
        p=self.base/'frontend';p.write_text(s+'\nprintf "%s\\n" "$Y2SLAY_BOOT_HANDOFF"\n')
        marker.touch();cmd.write_text('splash\n');bind.write_text('0\n')
        def result():return subprocess.check_output(['sh',str(p)],text=True).strip()
        self.assertEqual(result(),'retained');self.assertFalse(log.exists())
        for blocker in (done,override,recovery):
            blocker.touch();self.assertEqual(result(),'reset');blocker.unlink()
        bind.write_text('1\n');self.assertEqual(result(),'reset');bind.write_text('0\n')
        cmd.write_text('splash y2slay.debug\n');self.assertEqual(result(),'reset');cmd.write_text('splash\n')
        marker.unlink();self.assertEqual(result(),'reset')
    def test_boot_attempts_are_bounded_and_debug_keeps_console(self):
        s=self.script('etc/init.d/rcS');self.assertIn('splash_attempts',s);self.assertIn('SPLASH_DRAWN',s);self.assertIn('SPLASH_FAILED',s);self.assertIn('touch /var/run/y2slay-boot-splash-drawn',s);self.assertNotIn('boot-splash-drawn',self.script('etc/init.d/rcK'))
        for f in ('etc/init.d/rcS','etc/init.d/rcK','usr/sbin/fbsplash','usr/sbin/frontend_start','usr/sbin/y2slay-session'):
            subprocess.run(['sh','-n',str(self.root/f)],check=True)
    def test_audit_rejects_corrupted_kernel(self):
        payload=b'abc';head=struct.pack('>7I4B32s',0x27051956,0,0,len(payload),0x81000000,0x81000000,zlib.crc32(payload),5,5,2,0,b'Linux')
        head=head[:4]+struct.pack('>I',zlib.crc32(head))+head[8:]
        with self.assertRaisesRegex(ValueError,'header CRC'):audit.kernel_info(head[:4]+b'\0'*4+head[8:]+payload+b'bad')
        with self.assertRaisesRegex(ValueError,'data CRC'):audit.kernel_info(head+b'xxx'+b'bad')
    def test_analyzer_reports_splash_without_guessing(self):
        spec=importlib.util.spec_from_file_location('boot_analyzer',BASE/'scripts/analyze-boot.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
        r=a.analyse('SPLASH_FAILED boot\nSPLASH_DRAWN boot 1.25\nBOOT_HANDOFF retained\n','SDL1 FIRST_FLIP 0 uptime=4.2')
        self.assertEqual((r['splash_helper_success_uptime_s'],r['splash_handoff'],r['splash_failed_attempts']),(1.25,'retained',1));self.assertIsNone(a.analyse('','')['splash_handoff'])
    def test_build_keeps_gates_and_reads_back_helper(self):
        workflow=(BASE/'core-build.yml').read_text();self.assertIn('audit-boot-chain.py --base',workflow);self.assertIn('Require M4B',workflow);self.assertIn('Require all target checks',workflow)
        self.assertIn('usr/sbin/frontend_start usr/sbin/fbsplash usr/sbin/y2slay-session',(BASE/'scripts/build-rootfs.sh').read_text())
if __name__=='__main__':unittest.main()
