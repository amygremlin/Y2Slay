"""Host tests for probe orchestration; mocked tools, not MIPS execution."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

class TargetSmokeRunnerTests(unittest.TestCase):
    def run_case(self, failure='', help_rc=1, xburst=True, stock_control=False):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bin_dir = root/'bin'; bin_dir.mkdir()
            sdk = root/'sdk'; (sdk/'bin').mkdir(parents=True)
            (root/'stock').mkdir()
            if stock_control:
                (root/'stock/bin').mkdir(); (root/'stock/bin/busybox').touch()
            log = root/'calls'
            def script(path, body):
                path.write_text('#!/bin/sh\n'+body+'\n'); path.chmod(0o755)
            script(sdk/'bin/mipsel-test-g++', 'if [ "$1" = -print-sysroot ]; then echo /fake/sysroot; fi\nexit 0')
            for tool in ('python3','readelf'):
                script(bin_dir/tool, 'exit 0')
            script(bin_dir/'qemu-mipsel', '''
printf '%s\\n' "$*" >> "$CALL_LOG"
case "$*" in
  '-cpu help') printf "MIPS '24Kf'\\nMIPS '74Kf'\\n"; [ "$HAS_XBURST" != yes ] || printf "MIPS 'XBurstR2'\\n"; exit "$HELP_RC";;
  *' -d in_asm '*|'-d in_asm '*) echo 'diagnostic trace'; exit 0;;
  *probe.baseline) [ "$FAIL_STAGE" != baseline ] || exit 132;;
  *probe) [ "$FAIL_STAGE" != full ] || exit 132;;
esac
exit 0''')
            env = dict(os.environ, PATH=str(bin_dir)+':'+os.environ['PATH'], CALL_LOG=str(log), FAIL_STAGE=failure, HELP_RC=str(help_rc), HAS_XBURST="yes" if xburst else "no")
            p = subprocess.run(['bash',str(BASE/'scripts/target-smoke.sh'),str(sdk),str(root/'stock'),str(root/'probe')],env=env,text=True,capture_output=True,timeout=10)
            return p,log.read_text().splitlines()

    def test_pass_requires_both_probes_with_explicit_cpu(self):
        p,calls=self.run_case()
        self.assertEqual(p.returncode,0,p.stderr)
        runtime=[x for x in calls if 'LD_BIND_NOW=1' in x]
        self.assertEqual(len(runtime),2)
        self.assertTrue(all(x.startswith('-cpu XBurstR2 ') for x in runtime))
        self.assertTrue(runtime[0].endswith('probe.baseline'))
        self.assertTrue(runtime[1].endswith('probe'))

    def test_cpu_help_exit_one_is_not_runtime_failure(self):
        p,calls=self.run_case(help_rc=1)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertIn("MIPS 'XBurstR2'",p.stdout)
        self.assertIn('MIPS probe CPU: XBurstR2',p.stdout)
        self.assertTrue(any(x.endswith('/probe.baseline') for x in calls))
        self.assertTrue(any(x.endswith('/probe') for x in calls))

    def test_cpu_help_exit_zero_also_works(self):
        p,calls=self.run_case(help_rc=0)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertTrue(any(x.endswith('/probe') for x in calls))

    def test_unexpected_cpu_help_error_blocks_probe(self):
        p,calls=self.run_case(help_rc=127)
        self.assertEqual(p.returncode,127,p.stdout+p.stderr)
        self.assertFalse(any('LD_BIND_NOW=1' in x for x in calls))

    def test_baseline_failure_blocks_full_probe(self):
        p,calls=self.run_case('baseline')
        self.assertEqual(p.returncode,132)
        self.assertIn('diagnostic trace',p.stdout)
        self.assertFalse(any(x.endswith('/probe') for x in calls))

    def test_full_failure_remains_failure_even_if_trace_succeeds(self):
        p,calls=self.run_case('full')
        self.assertEqual(p.returncode,132)
        self.assertIn('Runtime failed (exit 132)',p.stderr)
        self.assertTrue(any(x.startswith('-d in_asm -strace -cpu XBurstR2 ') for x in calls))

    def test_generic_only_qemu_rejected_before_probe(self):
        p,calls=self.run_case(xburst=False)
        self.assertEqual(p.returncode,1)
        self.assertIn('Required XBurstR2 CPU model missing',p.stderr)
        self.assertFalse(any('LD_BIND_NOW=1' in x for x in calls))

    def test_stock_control_never_masks_baseline_failure(self):
        p,calls=self.run_case('baseline',stock_control=True)
        self.assertEqual(p.returncode,132)
        self.assertIn('Stock BusyBox control',p.stdout)
        self.assertTrue(any(x.endswith('/bin/busybox true') for x in calls))
        self.assertFalse(any(x.endswith('/probe') for x in calls))

    def test_workflow_uses_new_runner_and_same_cpu_for_m4b(self):
        workflow=(BASE/'core-build.yml').read_text()
        self.assertIn('runs-on: ubuntu-24.04',workflow)
        self.assertIn('scripts/test-m4b-target.sh',workflow)
        self.assertIn('--qemu', (BASE/'scripts/test-m4b-target.sh').read_text())
        self.assertIn("'-cpu','XBurstR2','-L'",(BASE/'overlay/usr/share/y2slay/m4b_decode.py').read_text())
        self.assertIn('success/success/success/success',workflow)
        self.assertNotIn('-cpu 74Kf',workflow)
