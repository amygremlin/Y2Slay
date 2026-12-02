"""Host checks for the decoder build gate; no actual MIPS execution."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]

class M4BBuildTests(unittest.TestCase):
    def test_upstream_compatibility_flag_and_failure_log(self):
        s=(BASE/'scripts/build-m4b.sh').read_text()
        self.assertIn('--extra-cflags=-Dstatic_assert=_Static_assert',s)
        self.assertIn('trap cleanup EXIT',s)
        self.assertIn('exit "$rc"',s)
        self.assertIn('"$out/config.log"',s)
    def test_required_for_rootfs(self):
        s=(BASE/'core-build.yml').read_text()
        self.assertIn('if: inputs.build_m4b || inputs.package_rootfs',s)
        self.assertIn('test "$M4B" = success',s)
        self.assertLess(s.index('Require M4B for installation artifacts'),s.index('Build replacement root filesystem'))
        self.assertIn('test -x "$Y2SLAY_M4B_DECODER"',s)
        self.assertIn('m4b-config.log',s)
    @unittest.skipUnless(shutil.which('ffmpeg'),'host FFmpeg unavailable')
    def test_real_host_aac_and_alac_pcm_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); q=p/'qemu-mipsel'
            # Strip QEMU arguments only for local host FFmpeg execution.
            q.write_text('#!/bin/sh\nwhile [ "$1" = -cpu ] || [ "$1" = -L ] || [ "$1" = -E ]; do shift 2; done\nexec "$@"\n');q.chmod(0o755)
            env=dict(os.environ,PATH=str(p)+':'+os.environ['PATH'])
            args=['bash',str(BASE/'scripts/test-m4b-target.sh'),str(p),shutil.which('ffmpeg'),str(p/'fixtures')]
            ok=subprocess.run(args,env=env,capture_output=True,text=True,timeout=40)
            self.assertEqual(ok.returncode,0,ok.stdout+ok.stderr)
            self.assertEqual(ok.stdout.count('M4B PASS'),8)
            q.write_text('#!/bin/sh\nexit 0\n')
            bad=subprocess.run(args,env=env,capture_output=True,text=True,timeout=40)
            self.assertNotEqual(bad.returncode,0)
            self.assertIn('returned no audio',bad.stderr)
