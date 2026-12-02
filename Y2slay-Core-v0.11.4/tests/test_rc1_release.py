import json, hashlib, re, unittest
from pathlib import Path
from test_core import BASE

class RC1Tests(unittest.TestCase):
    def test_identity(self):
        marker=BASE/'overlay/usr/share/y2slay/RELEASE.json'
        self.assertEqual(marker.read_bytes(),(BASE/'RELEASE.json').read_bytes())
        data=json.loads(marker.read_text())
        self.assertEqual(data['version'],'1.0.0-rc1');self.assertFalse(data['hardware_qualified']);self.assertFalse(data['automatic_cpu_scaling'])
        shell=(marker.parent/'shell.sh').read_text()
        self.assertIn("'Firmware release','1.0.0-rc1'",shell)
        self.assertIn('!= 1.0.0-rc1 ]',shell)
        self.assertIn("printf '1.0.0-rc1\\n'",shell)
    def test_migration_from_previous_candidate(self):
        shell=(BASE/'overlay/usr/share/y2slay/shell.sh').read_text()
        old=shell.replace('1.0.0-rc1','0.12.14').replace('release candidate 1.','capacity and battery evidence.').replace('Release Candidate 1','Capacity & Battery Evidence')
        raw=old;patched=old.replace("printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit 0", "printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit \"$rc\"")
        wrapper=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        for s in (raw,patched):self.assertIn('[ "$installed" = "'+hashlib.sha256(s.encode()).hexdigest()+'" ]',wrapper)
    def test_required_build_and_packaging(self):
        w=(BASE/'core-build.yml').read_text();b=(BASE/'scripts/build-rootfs.sh').read_text()
        self.assertLess(w.index('25eb241e7088d93656d2aa42f57ba288849aa57415e0067428e8260283209c26'),w.index('tar -xf "$RUNNER_TEMP/sdk.tar.xz"'))
        for k in ('audit_kernel_source','check_easyrpg'):
            self.assertRegex(w,rf'{k}:\n        description: [^\n]*\n        type: boolean\n        default: false')
        self.assertIn('cmp RELEASE.json "$work/check/usr/share/y2slay/RELEASE.json"',b)
        self.assertIn('cp INSTALL.txt ACCEPTANCE.md image-dist/',w)
        self.assertIn('cp RELEASE.json image-dist/RELEASE.json',w)
    def test_patch_and_install(self):
        from test_core import CoreTests
        t=CoreTests();t.setUp()
        try:
            from test_core import mod
            mod.patch(t.root)
            self.assertEqual((t.root/'usr/share/y2slay/RELEASE.json').read_bytes(),(BASE/'RELEASE.json').read_bytes())
        finally:t.tearDown()
        install=(BASE/'INSTALL.txt').read_text();self.assertIn('1.0.0-rc1.img.gz',install);self.assertIn('rootfs-only artifact is NOT flashable',install)
