import datetime
import os
import unittest
import test_m11_integration as integration


@unittest.skipUnless(os.environ.get('Y2PET_TEST_PACKAGE'), 'original pet package required')
class PetLiveClockTests(unittest.TestCase):
    def setUp(self):
        integration.M11Tests.setUp(self)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clock_draw_advances_without_committing_simulation_time(self):
        self.o.query('ui_open')
        before = self.save.read_bytes()
        original = self.o.query('status')['utc']
        now = original + 61
        frame = self.o.query('ui_frame', {'key': '', 'operation_id': 'clock-render'},
                             utc=now, trusted=True)
        label = datetime.datetime.fromtimestamp(now, datetime.timezone.utc).strftime('%H:%M')
        texts = [c[-1] for c in frame['commands'] if c[0] == 'T']
        self.assertTrue(any(str(text).startswith(label + ' ') for text in texts), texts)
        self.assertEqual(self.o.query('status')['utc'], original)
        self.assertEqual(self.save.read_bytes(), before)
