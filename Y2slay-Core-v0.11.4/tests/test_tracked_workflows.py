"""Ensure the development workflows compile the checked-out source."""
import pathlib
import unittest


class TrackedWorkflowTests(unittest.TestCase):
    def test_active_workflows_do_not_overwrite_source(self):
        root = pathlib.Path(__file__).resolve().parents[2]
        for name in ('core.yml', 'Y2slay-core-build-v1.0.0-rc1.yml', 'kernel-baseline.yml',
                     'Y2slay-kernel-baseline-1.0-host32.yml'):
            with self.subTest(workflow=name):
                text = (root / '.github/workflows' / name).read_text()
                self.assertNotRegex(text, r'unzip[^\n]*Core')
                self.assertIn('actions/checkout@', text)
                self.assertIn('scripts/kernel-release-config.py', text)
                self.assertIn('scripts/export-kernel-baseline.py', text)
                self.assertIn('gcc-multilib g++-multilib', text)
                self.assertIn('Verify 32-bit host compiler and runtime', text)

    def test_rc1_entry_matches_tracked_source_workflow(self):
        workflows = pathlib.Path(__file__).resolve().parents[2] / '.github/workflows'
        self.assertEqual((workflows / 'core.yml').read_bytes(),
                         (workflows / 'Y2slay-core-build-v1.0.0-rc1.yml').read_bytes())


if __name__ == '__main__':
    unittest.main()
