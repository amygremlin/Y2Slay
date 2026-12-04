import json, hashlib, re, unittest
from pathlib import Path
from test_core import BASE

class RC1Tests(unittest.TestCase):
    def test_identity(self):
        marker=BASE/'overlay/usr/share/y2slay/RELEASE.json'
        self.assertEqual(marker.read_bytes(),(BASE/'RELEASE.json').read_bytes())
        data=json.loads(marker.read_text())
        self.assertEqual(data['version'],'1.0.2');self.assertFalse(data['hardware_qualified']);self.assertFalse(data['automatic_cpu_scaling'])
        shell=(marker.parent/'shell.sh').read_text()
        self.assertIn("'Firmware release',Q.releaseVersion",shell)
        self.assertIn('!= "$code_id" ]',shell)
        self.assertIn("printf '%s\\n' \"$code_id\"",shell)
    def test_migration_from_previous_candidate(self):
        wrapper=(BASE/'overlay/usr/sbin/y2slay-session').read_text()
        # Historical identities stay fixed as current launcher features evolve.
        for digest in ('dc21fb97f82a2c89b34bbbd0bf173b02e316037d2ad93f30994518cdad525971',
                       '089efe92cea6a5112a39fbfbc0ad6215b91196c02fdcf8089f92fde2d980544b'):
            self.assertIn('[ "$installed" = "'+digest+'" ]',wrapper)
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
