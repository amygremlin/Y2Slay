import hashlib, importlib.util, io, json, pathlib, tarfile, tempfile, unittest, subprocess
from unittest.mock import patch
from test_core import BASE
s=importlib.util.spec_from_file_location('release_config',BASE/'scripts/kernel-release-config.py');r=importlib.util.module_from_spec(s);s.loader.exec_module(r)

def sample(ref='a'*40):
    return ('BR2_mipsel=y\nBR2_LINUX_KERNEL=y\nBR2_LINUX_KERNEL_CUSTOM_GIT=y\nBR2_LINUX_KERNEL_CUSTOM_REPO_URL="https://github.com/OpenDingux/linux.git"\nBR2_LINUX_KERNEL_CUSTOM_REPO_VERSION="'+ref+'"\n'+''.join('BR2_TEST_%d=y\n'%i for i in range(101))).encode()

class ReleaseConfigTests(unittest.TestCase):
    def archive(self,root,entries):
        p=root/'sdk.tar.xz'
        with tarfile.open(p,'w:xz') as t:
            for name,data in entries:
                m=tarfile.TarInfo(name);m.size=len(data);t.addfile(m,io.BytesIO(data))
        return p
    def test_config_and_pin(self):
        c=r.parse(sample().decode());self.assertEqual(c['BR2_mipsel'],'y');self.assertTrue(r.source_pin(c)['immutable_supported']);self.assertFalse(r.source_pin(r.parse(sample('jz-5.17').decode()))['immutable_supported']);self.assertFalse(r.source_pin(dict(c,BR2_LINUX_KERNEL_CUSTOM_REPO_URL='"https://other.example/linux"'))['immutable_supported'])
        with self.assertRaisesRegex(ValueError,'Duplicate'):r.parse('BR2_mipsel=y\nBR2_mipsel=n')
    def test_verified_archive_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);p=self.archive(root,[('sdk/.config',sample()),('sdk/other/.config',b'CONFIG_MIPS=y')]);
            with self.assertRaisesRegex(ValueError,'SHA-256'):r.read_sdk_config(p)
            with patch.object(r,'SDK_SHA',r.digest(p)):self.assertEqual(r.read_sdk_config(p),('sdk/.config',sample()))
            p=self.archive(root,[('one/.config',sample()),('two/.config',sample())]);
            with patch.object(r,'SDK_SHA',r.digest(p)):
                with self.assertRaisesRegex(ValueError,'found 2'):r.read_sdk_config(p)
    def test_compare_kernel_fields(self):
        a=r.parse(sample().decode());b=dict(a,BR2_TEST_0='n');self.assertEqual(r.compare(a,b),{})
        b['BR2_LINUX_KERNEL_CUSTOM_REPO_VERSION']='"b"';self.assertIn('BR2_LINUX_KERNEL_CUSTOM_REPO_VERSION',r.compare(a,b))
    def test_release_recipe_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);tree=root/'source';tree.mkdir();out=root/'evidence';work=root/'work';p=self.archive(root,[('sdk/.config',sample())]);calls=[]
            def fake_run(*args):
                calls.append(args);work.mkdir();(work/'.config').write_bytes(sample('b'*40))
            with patch.object(r,'SDK_SHA',r.digest(p)),patch.object(r,'git',side_effect=[r.BUILDROOT,'']),patch.object(r,'run',side_effect=fake_run):
                with self.assertRaisesRegex(ValueError,'settings differ'):r.resolve(tree,p,out,work,True)
            self.assertEqual(calls[0][-1],'od_gcw0_defconfig');self.assertIn('BR2_EXTERNAL='+str(tree/'board/opendingux'),calls[0]);self.assertEqual(len(calls),1)
            self.assertTrue(json.loads((out/'release-config-report.json').read_text())['kernel_settings_diff'])
    def test_baseline_only_after_source_and_config_match(self):
        for ref in ('a'*40,'moving-branch'):
            with self.subTest(ref=ref), tempfile.TemporaryDirectory() as d:
                root=pathlib.Path(d);tree=root/'source';tree.mkdir();out=root/'evidence';work=root/'work';p=self.archive(root,[('sdk/.config',sample(ref))]);calls=[]
                def fake_run(*args):
                    calls.append(args)
                    if args[-1]=='od_gcw0_defconfig':work.mkdir();(work/'.config').write_bytes(sample(ref))
                    elif args[-1]=='linux':
                        linux=work/'build/linux-test';(linux/'include/config').mkdir(parents=True);(linux/'.config').write_text('CONFIG_MIPS=y\n');(linux/'include/config/kernel.release').write_text('5.17.0-opendingux\n');(linux/'uzImage.bin').write_bytes(b'test kernel')
                with patch.object(r,'SDK_SHA',r.digest(p)),patch.object(r,'git',side_effect=[r.BUILDROOT,'']),patch.object(r,'run',side_effect=fake_run):
                    if ref=='moving-branch':
                        with self.assertRaisesRegex(ValueError,'baseline withheld'):r.resolve(tree,p,out,work,True)
                        self.assertEqual(len(calls),1)
                    else:
                        r.resolve(tree,p,out,work,True);self.assertEqual(calls[-1][-1],'linux');self.assertTrue((out/'baseline-linux.config').is_file());report=json.loads((out/'release-config-report.json').read_text());self.assertIn('NOT FLASHABLE',report['status']);self.assertEqual(report['baseline_products'][0]['bytes'],11)
    def test_exact_release_tarball_pin(self):
        c={'BR2_LINUX_KERNEL':'y','BR2_LINUX_KERNEL_CUSTOM_TARBALL':'y',
           'BR2_LINUX_KERNEL_CUSTOM_TARBALL_LOCATION':'"'+r.RELEASE_LINUX_ARCHIVE+'"'}
        pin=r.source_pin(c)
        self.assertTrue(pin['immutable_supported'])
        self.assertEqual(pin['revision'],'757263488386fda8f0c9846cc35a08df693b0964')
        self.assertEqual(pin['build_url'],'https://github.com/OpenDingux/linux/archive/'+pin['revision']+'.tar.gz')
        for url in ('https://github.com/OpenDingux/linux/archive/master.tar.gz',
                    'https://github.com/OpenDingux/linux/archive/757263488387.tar.gz',
                    'https://example.org/OpenDingux/linux/archive/757263488386.tar.gz',
                    r.RELEASE_LINUX_ARCHIVE+'?x=1'):
            self.assertFalse(r.source_pin(dict(c,BR2_LINUX_KERNEL_CUSTOM_TARBALL_LOCATION='"'+url+'"'))['immutable_supported'])
        self.assertFalse(r.source_pin(dict(c,BR2_LINUX_KERNEL_CUSTOM_GIT='y'))['immutable_supported'])
        self.assertFalse(r.source_pin(dict(c,BR2_LINUX_KERNEL_CUSTOM_VERSION='y'))['immutable_supported'])
    def hash_layout(self,tree):
        h=tree/'linux/linux.hash';h.parent.mkdir();h.write_bytes(b'# original hashes\n')
        hdr=tree/'package/linux-headers/linux-headers.hash';hdr.parent.mkdir(parents=True);hdr.symlink_to('../../linux/linux.hash')
        return h
    def fake_archive(self,work):
        a=work/'verified-linux-source'/(r.RELEASE_LINUX_COMMIT+'.tar.gz');a.parent.mkdir();a.write_bytes(b'fixture archive');return a,'b'*40
    def test_baseline_uses_full_tarball_commit_without_rewriting_config(self):
        data=sample().decode().replace('BR2_LINUX_KERNEL_CUSTOM_GIT=y','BR2_KERNEL_HEADERS_AS_KERNEL=y\nBR2_LINUX_KERNEL_CUSTOM_TARBALL=y\nBR2_LINUX_KERNEL_CUSTOM_TARBALL_LOCATION="'+r.RELEASE_LINUX_ARCHIVE+'"').encode()
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);tree=root/'source';tree.mkdir();out=root/'evidence';work=root/'work';p=self.archive(root,[('sdk/.config',data)]);calls=[];h=self.hash_layout(tree);original=h.read_bytes()
            def fake_run(*args):
                calls.append(args)
                if args[-1]=='od_gcw0_defconfig':work.mkdir();(work/'.config').write_bytes(data)
                else:
                    self.assertIn(r.digest(work/'verified-linux-source'/(r.RELEASE_LINUX_COMMIT+'.tar.gz')),h.read_text())
                    if args[-1]=='linux':
                        linux=work/'build/linux-custom';(linux/'include/config').mkdir(parents=True);(linux/'.config').write_text('CONFIG_MIPS=y\n');(linux/'include/config/kernel.release').write_text('5.17.0-opendingux\n')
            with patch.object(r,'SDK_SHA',r.digest(p)),patch.object(r,'git',side_effect=[r.BUILDROOT,'']),patch.object(r,'run',side_effect=fake_run),patch.object(r,'prepare_release_archive',side_effect=self.fake_archive):
                r.resolve(tree,p,out,work,True)
            self.assertEqual(calls[-3][-2:],('linux-headers-source','linux-source'))
            self.assertEqual(calls[-2][-1],'host-uboot-tools')
            self.assertIn('BR2_PACKAGE_HOST_UBOOT_TOOLS_FIT_SUPPORT=y',calls[-2])
            self.assertEqual(calls[-1][-1],'linux')
            for args in calls[-3:]:
                self.assertIn('LINUX_TARBALL='+r.RELEASE_LINUX_FULL_ARCHIVE,args)
                self.assertIn('LINUX_HEADERS_CUSTOM_TARBALL_LOCATION='+r.RELEASE_LINUX_FULL_ARCHIVE,args)
                self.assertIn('LINUX_DL_DIR='+str(work/'verified-linux-source'),args)
                self.assertIn('LINUX_HEADERS_DL_DIR='+str(work/'verified-linux-source'),args)
                self.assertFalse(any('NO_CHECK_HASH' in str(a) for a in args))
            self.assertEqual((work/'.config').read_bytes(),data);self.assertEqual(h.read_bytes(),original)
            report=json.loads((out/'release-config-report.json').read_text());self.assertEqual(report['kernel_settings_diff'],{});self.assertIn('NOT FLASHABLE',report['status']);self.assertTrue(report['source_preflight_passed'])
    def test_preflight_failure_restores_hash_and_skips_build(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);tree=root/'source';tree.mkdir();work=root/'work';work.mkdir();h=self.hash_layout(tree);original=h.read_bytes();report={}
            with patch.object(r,'prepare_release_archive',side_effect=self.fake_archive),patch.object(r,'run',side_effect=subprocess.CalledProcessError(1,['make'])) as run:
                with self.assertRaises(subprocess.CalledProcessError):r.release_archive_build(tree,work,['make'],{'build_url':r.RELEASE_LINUX_FULL_ARCHIVE},report,lambda:None)
            self.assertEqual(run.call_count,1);self.assertEqual(h.read_bytes(),original);self.assertNotIn('source_preflight_passed',report)
    def test_host_tools_failure_restores_hash_and_skips_linux(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);tree=root/'source';tree.mkdir();work=root/'work';work.mkdir();h=self.hash_layout(tree);original=h.read_bytes();report={};calls=[]
            def fail_tools(*args):
                calls.append(args)
                if args[-1]=='host-uboot-tools':raise subprocess.CalledProcessError(2,list(args))
            with patch.object(r,'prepare_release_archive',side_effect=self.fake_archive),patch.object(r,'run',side_effect=fail_tools):
                with self.assertRaises(subprocess.CalledProcessError):r.release_archive_build(tree,work,['make'],{'build_url':r.RELEASE_LINUX_FULL_ARCHIVE},report,lambda:None)
            self.assertEqual([c[-1] for c in calls],['linux-source','host-uboot-tools'])
            self.assertEqual(h.read_bytes(),original);self.assertTrue(report['source_preflight_passed'])
    def test_archive_tamper_stops_before_compile(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);tree=root/'source';tree.mkdir();work=root/'work';work.mkdir();h=self.hash_layout(tree);original=h.read_bytes();report={}
            def tamper(*args):(work/'verified-linux-source'/(r.RELEASE_LINUX_COMMIT+'.tar.gz')).write_bytes(b'corrupt')
            with patch.object(r,'prepare_release_archive',side_effect=self.fake_archive),patch.object(r,'run',side_effect=tamper) as run:
                with self.assertRaisesRegex(ValueError,'changed during preflight'):r.release_archive_build(tree,work,['make'],{'build_url':r.RELEASE_LINUX_FULL_ARCHIVE},report,lambda:None)
            self.assertEqual(run.call_count,1);self.assertEqual(h.read_bytes(),original)
    def test_git_archive_from_real_local_commit(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);source=root/'local';source.mkdir();work=root/'work';work.mkdir()
            subprocess.run(['git','init','-q',str(source)],check=True);(source/'Makefile').write_text('fixture\n')
            subprocess.run(['git','-C',str(source),'add','Makefile'],check=True)
            subprocess.run(['git','-C',str(source),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture'],check=True)
            rev=r.git(source,'rev-parse','HEAD');tree=r.git(source,'rev-parse','HEAD^{tree}');real_run=r.run
            def local_run(*args):real_run(*(source.as_uri() if a=='https://github.com/OpenDingux/linux.git' else a for a in args))
            with patch.object(r,'RELEASE_LINUX_COMMIT',rev),patch.object(r,'run',side_effect=local_run):archive,tree_id=r.prepare_release_archive(work)
            self.assertEqual(tree_id,tree)
            with tarfile.open(archive,'r:gz') as tf:self.assertEqual(tf.extractfile('linux-'+rev+'/Makefile').read(),b'fixture\n')
    def test_workflow_preserves_release_gates(self):
        w=(BASE/'core-build.yml').read_text();self.assertIn('kernel-release-config.py',w);self.assertIn('build_kernel_baseline:',w);self.assertIn('Require M4B',w);self.assertIn('Require all target checks',w);self.assertNotIn('kernel-candidate.py',w)
        self.assertNotIn("fat.replace('UZIMAGE BIN'",(BASE/'scripts/build-image.py').read_text())
