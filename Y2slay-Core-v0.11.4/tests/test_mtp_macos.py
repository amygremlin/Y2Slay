import pathlib
import shutil
import tempfile
import unittest
from test_core import BASE, mod


class MacMTPConfigTests(unittest.TestCase):
    def test_only_event_notifications_are_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'root'
            shutil.copytree(BASE / 'tests/fixture', root)
            original = (root / 'etc/umtprd/umtprd.conf').read_text()
            mod.patch(root)
            actual = (root / 'etc/umtprd/umtprd.conf').read_text()
            active = [line.strip() for line in actual.splitlines()
                      if line.strip() and not line.lstrip().startswith('#')]
            before = [line.strip() for line in original.splitlines()
                      if line.strip() and not line.lstrip().startswith('#')]
            self.assertEqual([line for line in active if line != 'no_inotify 0x1'], before)
            self.assertEqual(active.count('no_inotify 0x1'), 1)

    def test_modified_upstream_config_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'root'
            shutil.copytree(BASE / 'tests/fixture', root)
            config = root / 'etc/umtprd/umtprd.conf'
            config.write_text(config.read_text() + '\nunknown_override 1\n')
            with self.assertRaisesRegex(ValueError, 'Unexpected upstream file'):
                mod.patch(root)
