"""Check bare-metal capture validation without installing the Arm toolchain."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[3] / 'dev/tools/validation'
with patch.object(sys, 'path', [str(TOOLS), *sys.path]):
    import measure_cmsis_realtime as host
    import verify_cortex_m_stereo as stereo
    import verify_cortex_m_simd as simd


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

    def test_compare_preserves_baseline_and_limits_mve_to_m55(self):
        for cpu, _ in stereo.BOARDS.values():
            baseline = dict(stereo._variants(cpu, False))
            variants = dict(stereo._variants(cpu, True))
            self.assertEqual(baseline, {'baseline': variants['baseline']})
            self.assertEqual('mve-check' in variants, cpu == 'cortex-m55')
            self.assertNotIn('-DDEXTED_EQ_FIXED_Q31', variants['compiler'])
            self.assertIn('-DDEXTED_EQ_FIXED_Q31', variants['fixed'])
            if 'mve-check' in variants:
                self.assertIn('-DARM_MATH_AUTOVECTORIZE', variants['mve-check'])

    def test_host_comparison_checks_every_trial(self):
        result = SimpleNamespace(raw_coefficients=[()] * 48)
        apps = dict(baseline='a', compiler='b', fixed='c')
        # One block, 128 output words and 384 state words, followed by timing.
        raw = bytes(2048) + struct.pack('=9I', 20, 0, 20, 20, 0, 0, 0, 0, 0)
        with patch.object(host, 'BLOCKS', 1), patch.object(host, '_check_blocks') as oracle:
            with patch.object(subprocess, 'check_output', return_value=raw) as read:
                report = host._compare(apps, result)
            oracle.assert_called_once_with(raw, result)
            self.assertEqual(read.call_count, 3 + 12*3)
            self.assertEqual(report['summary']['fixed']['median_p95_us'], .02)
            damaged = bytearray(raw)
            damaged[2047] = 1
            with patch.object(subprocess, 'check_output', side_effect=[raw]*38 + [damaged]):
                with self.assertRaisesRegex(RuntimeError, 'output or state mismatch'):
                    host._compare(apps, result)

    def test_simd_diff_keeps_state_and_audio_separate(self):
        for fmt, code in [('q15', 'h'), ('q31', 'i')]:
            words = 2*stereo.FRAMES + 8
            data = [0] * (2*words)
            raw = struct.pack(f'<{len(data)}{code}', *data)
            data[words-1] = -7
            data[words+stereo.FRAMES+3] = 2
            changed = struct.pack(f'<{len(data)}{code}', *data)
            diff = simd._diff(raw, changed, fmt, 1)
            self.assertEqual(diff['first_difference'],
                             dict(block=0, channel=1, kind='state', offset=3, scalar=0, candidate=-7))
            self.assertEqual(diff['sample_differences'], 1)
            self.assertEqual(diff['state_word_differences'], 1)
            self.assertEqual(diff['peak_sample_delta_lsb'], 2)
            with self.assertRaisesRegex(RuntimeError, 'malformed'):
                simd._diff(raw, changed[:-1], fmt, 1)

    def test_q31_boundary_is_a_negative_control(self):
        fixture = next(f for f in simd._fixtures() if f[0] == 'boundary')
        with tempfile.TemporaryDirectory() as tmp:
            case, scalar = simd._fixture(Path(tmp), *fixture)
        self.assertEqual(struct.unpack_from('<i', scalar)[0], -2)
        candidate = bytearray(scalar)
        for ch in range(2):
            struct.pack_into('<i', candidate, ch*stereo.FRAMES*4, -1)
        case['targets'] = [simd._diff(scalar, candidate, 'q31', 1)]
        simd._check_regression(case)
        case['targets'] = [simd._diff(scalar, scalar, 'q31', 1)]
        with self.assertRaisesRegex(RuntimeError, 'counterexample'):
            simd._check_regression(case)
