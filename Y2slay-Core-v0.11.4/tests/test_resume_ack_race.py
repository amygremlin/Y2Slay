"""Deterministic regression: publish acknowledgement between read and poll."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from test_games import broker

qr = broker.qr

class ResumeAckRaceTests(unittest.TestCase):
    def exercise(self, native, variant, op='quit'):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rel = 'roms/GBA/Game.gba'
            rom = root / rel
            rom.parent.mkdir(parents=True)
            rom.write_bytes(b'rom')
            adapter = root / ('regba.elf' if native else 'regba-resume')
            adapter.write_bytes(b'adapter')
            c = qr.Controller(root, rel, adapter)
            c.ipc = root / 'ipc'
            c.ipc.mkdir()
            def publish(seq, sid, action, ok):
                if native:
                    (c.ipc / 'native.ack').write_text(f'{sid} {seq} {action} {int(ok)} 0 00000000\n')
                else:
                    (c.ipc / 'ack.json').write_text(json.dumps(dict(session=sid,id=seq,op=action,ok=ok,protocol=qr.PROTOCOL)))
            publish(0, c.sid, 'run', True)
            def poll():
                if variant != 'missing':
                    publish(0 if variant == 'stale' else c.seq,
                            '0'*32 if variant == 'wrong-session' else c.sid,
                            'pause' if variant == 'wrong-op' else op,
                            variant != 'rejected')
                return 0
            c.process = mock.Mock()
            c.process.poll.side_effect = poll
            if variant == 'valid' and op == 'quit':
                self.assertTrue(c.command(op)['ok'])
            else:
                with self.assertRaisesRegex(qr.ResumeError, 'Adapter rejected' if variant == 'rejected' else 'Adapter exited before'):
                    c.command(op)
            self.assertEqual(c.process.poll.call_count, 1)

    def test_native_final_ack(self):
        self.exercise(True, 'valid')

    def test_reference_final_ack(self):
        self.exercise(False, 'valid')

    def test_exit_alone_or_invalid_ack_never_succeeds(self):
        for native in (True, False):
            for variant in ('missing', 'stale', 'wrong-session', 'wrong-op', 'rejected'):
                with self.subTest(native=native, variant=variant):
                    self.exercise(native, variant)

    def test_unexpected_exit_during_run_still_rejected(self):
        for native in (True, False):
            with self.subTest(native=native):
                self.exercise(native, 'valid', 'run')
