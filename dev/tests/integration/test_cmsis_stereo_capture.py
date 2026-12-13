"""Check bare-metal capture validation without installing the Arm toolchain."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[3] / 'dev/tools/validation'
with patch.object(sys, 'path', [str(TOOLS), *sys.path]):
    import verify_cortex_m_stereo as stereo


class StereoCaptureTests(unittest.TestCase):
    def replay(self, ticks, payload=b'gold', hz=48_000_000):
        def capture(command, *, cwd, **kwargs):
            data = payload + struct.pack(f'<{len(ticks)}I', *ticks)
            (cwd / 'capture.bin').write_bytes(data)
            return subprocess.CompletedProcess(command, 0, b'PASS stereo capture', b'')

        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, 'run', capture):
            return stereo._replay(['simulator'], Path(tmp) / 'run', b'gold', hz)

    def test_exact_deadline_fits_and_one_tick_over_counts(self):
        ticks = [64_000] * (stereo.BLOCKS - 1) + [64_001]
        row = self.replay(ticks)
        self.assertEqual(row['missed_blocks'], 1)
        self.assertAlmostEqual(row['p95_us'], 1e6 * stereo.FRAMES / stereo.RATE)
        self.assertGreater(row['max_us'], row['p95_us'])
        self.assertEqual(self.replay(ticks, hz=None), {'parity': 'passed'})

    def test_bad_capture_cannot_pass(self):
        ticks = [1] * stereo.BLOCKS
        with self.assertRaisesRegex(RuntimeError, 'mismatch'):
            self.replay(ticks, payload=b'golD')
        with self.assertRaisesRegex(RuntimeError, 'mismatch'):
            self.replay(ticks[:-1])
        for invalid in (0, 1 << 24):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(RuntimeError, 'SysTick'):
                self.replay([invalid, *ticks[1:]])
