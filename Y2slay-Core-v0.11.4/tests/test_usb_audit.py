import importlib.util
from pathlib import Path
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('audit_usb', BASE/'scripts/audit-usb.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class USBInventoryTests(unittest.TestCase):
    def test_usb_inventory_and_generic_init_reference(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'etc/init.d').mkdir(parents=True)
            (root/'etc/init.d/S50service').write_text('#!/bin/sh\nstart_mtp\n')
            (root/'etc/init.d/S51other').write_text('unrelated\n')
            (root/'etc/usb-mode').write_text('mtp\n')
            (root/'etc/usb-link').symlink_to('/not/a/host/path')
            items = audit.inventory(root)
            self.assertEqual(set(items), {'etc/init.d/S50service', 'etc/usb-mode', 'etc/usb-link'})
            self.assertEqual(items['etc/init.d/S50service'][1], ['2: start_mtp'])
            self.assertEqual(items['etc/usb-link'][0], 'link /not/a/host/path')

    def test_patch_preserves_stock_usb(self):
        import test_core
        t = test_core.CoreTests()
        t.setUp()
        try:
            p = t.root/'etc/init.d/S50usb'
            p.write_text('#!/bin/sh\nstart_mtp\n')
            old = p.read_bytes()
            test_core.mod.patch(t.root)
            self.assertEqual(p.read_bytes(), old)
        finally:
            t.tearDown()
