import os
import pathlib
import subprocess
import tempfile
import unittest
from test_core import BASE
from test_capacity_battery import battery as diagnostics


class BatteryBackendTests(unittest.TestCase):
    def test_on_demand_report_discovers_untyped_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            supplies = root/'sys/class/power_supply'
            battery = supplies/'jz-battery.0'
            battery.mkdir(parents=True)
            (battery/'voltage_now').write_text('4161000\n')
            result = diagnostics.sample(root/'sys', root/'proc')
            self.assertEqual(result['supply'], 'jz-battery.0')
            self.assertEqual(result['voltage_uv'], 4161000)
            self.assertIsNone(result['capacity_percent'])
            self.assertEqual(result['available_supplies'][0]['name'], 'jz-battery.0')

    def sample(self, root):
        env = dict(os.environ, Y2SLAY_POWER_SUPPLY_ROOT=str(root))
        text = subprocess.check_output(['sh', str(BASE/'overlay/usr/sbin/y2slay-status'),
                                        '--battery-sample'], env=env, text=True)
        return dict(line.split('=', 1) for line in text.splitlines())

    def test_untyped_suffixed_battery_and_usb_voltage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            usb = root/'a-usb'; usb.mkdir()
            (usb/'type').write_text('USB\n'); (usb/'voltage_now').write_text('5000000\n')
            battery = root/'jz-battery.0'; battery.mkdir()
            (battery/'voltage_now').write_text('4161000\n')
            result = self.sample(root)
            self.assertEqual(result['battery_voltage_uv'], '4161000')
            self.assertEqual(result['battery_percent'], 'unknown')
            (battery/'type').write_text('Unknown\n')
            self.assertEqual(self.sample(root)['battery_voltage_uv'], '4161000')
            (battery/'capacity').write_text('0\n')
            self.assertEqual(self.sample(root)['battery_percent'], '0')

    def test_empty_first_supply_does_not_hide_working_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name in ('a-empty', 'b-real'):
                p = root/name; p.mkdir(); (p/'type').write_text('Battery\n')
            (root/'b-real/voltage_now').write_text('3900000\n')
            self.assertEqual(self.sample(root)['battery_voltage_uv'], '3900000')

    def test_percentage_uses_measured_counters_not_voltage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);p=root/'jz-battery';p.mkdir();(p/'charge_full').write_text('2000000\n');(p/'charge_now').write_text('1000000\n')
            self.assertEqual(self.sample(root)['battery_percent'],'50')
            (p/'charge_now').write_text('0\n');self.assertEqual(self.sample(root)['battery_percent'],'0')
            (p/'charge_full').write_text('0\n');(p/'voltage_now').write_text('4161000\n');self.assertEqual(self.sample(root)['battery_percent'],'unknown')

    def test_incomplete_counter_does_not_hide_another_supply(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);supplies=root/'sys/class/power_supply'
            for name in ('a-partial','b-real'):
                p=supplies/name;p.mkdir(parents=True);(p/'type').write_text('Battery\n')
            (supplies/'a-partial/charge_full').write_text('2000000\n')
            (supplies/'b-real/voltage_now').write_text('3900000\n')
            result=diagnostics.sample(root/'sys',root/'proc');self.assertEqual(result['supply'],'b-real');self.assertEqual(result['voltage_uv'],3900000)

    def test_wrong_units_and_non_battery_are_not_inferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p = root/'jz-battery'; p.mkdir(); (p/'voltage_now').write_text('4161\n')
            self.assertEqual(self.sample(root)['battery_voltage_uv'], 'unknown')
            (p/'type').write_text('Mains\n'); (p/'voltage_now').write_text('4200000\n')
            self.assertEqual(self.sample(root)['battery_voltage_uv'], 'unknown')
