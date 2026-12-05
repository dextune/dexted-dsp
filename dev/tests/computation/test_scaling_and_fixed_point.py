"""Tests for pole-zero pairing, L-infinity stage gain scaling, and exact Parseval L2 fixed-point audit."""
from __future__ import annotations

from contextlib import redirect_stdout
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import unittest

from dexted_dsp import (
    analyze_fixed_point,
    balance_cascade_gains,
    bound_sos_peak_gain,
    coerce_sos,
    exact_sos_l2_norm_sq,
    export_cmsis_c_header,
    pair_and_scale_sos,
)
from dexted_dsp.io.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[3]


class ScalingAndFixedPointTests(unittest.TestCase):
    def test_balance_cascade_gains_eliminates_internal_clipping(self):
        # Stage 1 boosts by 8x (+18.06 dB); Stage 2 attenuates by 0.1x (-20 dB) -> overall peak 0.8 (-1.94 dB)
        bad_sos = [
            [8.0, 0.0, 0.0, 1.0, 0.0, 0.0],
            [0.1, 0.0, 0.0, 1.0, 0.0, 0.0],
        ]
        res = balance_cascade_gains(bad_sos, target_internal_db=0.0, preserve_overall_gain=True)
        self.assertGreater(res.original_max_internal_db, 17.5)
        self.assertLessEqual(res.scaled_max_internal_db, 0.05)
        self.assertGreater(res.improvement_db, 17.5)

        # Overall gain must still equal 0.8
        overall = bound_sos_peak_gain(res.scaled_sections, precision_bits=16)
        self.assertAlmostEqual(overall.upper_bound, 0.8, places=4)

        # Exporting to Q15 without scaling overflows 16x/8x or wastes post_shift, whereas with scaling post_shift == 0!
        exp_scaled = export_cmsis_c_header(bad_sos, fmt='q15', optimize_stages=False, scale_stage_gains=True)
        self.assertTrue(exp_scaled.verified)
        self.assertEqual(exp_scaled.post_shift, 0)

    def test_pair_and_scale_sos_preserves_frequency_response_and_reduces_internal_peaks(self):
        # Mispaired resonant poles (stage 1) separated from their compensating notch zeros (stage 2)
        # Stage 1: resonant poles near pi/2 (a1=0, a2=0.9025), flat numerator 0.1
        # Stage 2: compensating zeros at pi/2 (b=[1.0, 0.0, 0.9025]), damped poles (a1=0, a2=0.1)
        mispaired = [
            [0.5, 0.0, 0.0, 1.0, 0.0, 0.9025],
            [0.5, 0.0, 0.45125, 1.0, 0.0, 0.1],
        ]
        res = pair_and_scale_sos(mispaired, target_internal_db=0.0, preserve_overall_gain=True)
        self.assertTrue(res.paired_poles_zeros)
        self.assertGreater(res.original_max_internal_db, 13.0)
        self.assertLessEqual(res.scaled_max_internal_db, 0.05)

        # Frequency response magnitude across test frequencies must match original cascade
        orig_rows = coerce_sos(mispaired)
        for w in [0.0, 0.3, math.pi / 2.0, 2.1, math.pi]:
            ejw = complex(math.cos(-w), math.sin(-w))
            ej2w = complex(math.cos(-2.0 * w), math.sin(-2.0 * w))
            h_orig = 1.0 + 0.0j
            h_new = 1.0 + 0.0j
            for r in orig_rows:
                h_orig *= (r.b[0] + r.b[1] * ejw + r.b[2] * ej2w) / (1.0 + r.a[1] * ejw + r.a[2] * ej2w)
            for r in res.scaled_sections:
                h_new *= (r.b[0] + r.b[1] * ejw + r.b[2] * ej2w) / (1.0 + r.a[1] * ejw + r.a[2] * ej2w)
            self.assertAlmostEqual(abs(h_orig), abs(h_new), places=10)

    def test_exact_sos_l2_norm_matches_time_domain_impulse_energy(self):
        sos = [
            [0.25, -0.3, 0.125, 1.0, -0.75, 0.4],
            [0.6, 0.2, 0.1, 1.0, 0.35, 0.25],
        ]
        exact_l2_sq = float(exact_sos_l2_norm_sq(sos))

        # Direct time-domain impulse simulation over 512 samples
        rows = coerce_sos(sos)
        energy = 0.0
        state = [[0.0, 0.0, 0.0, 0.0] for _ in rows]
        for n in range(512):
            x = 1.0 if n == 0 else 0.0
            for idx, r in enumerate(rows):
                x1, x2, y1, y2 = state[idx]
                y = r.b[0] * x + r.b[1] * x1 + r.b[2] * x2 - r.a[1] * y1 - r.a[2] * y2
                state[idx] = [x, x1, y, y1]
                x = y
            energy += x * x
        self.assertAlmostEqual(exact_l2_sq, energy, places=13)

    def test_analyze_fixed_point_and_cli_audit(self):
        ellip8 = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic8_48k_sos.json'
        sos_data = json.loads(ellip8.read_text(encoding='utf-8'))['sections']

        rep15 = analyze_fixed_point(sos_data, fmt='q15')
        rep31 = analyze_fixed_point(sos_data, fmt='q31')
        # Q31 adds 16 fractional bits over Q15 -> ~96.33 dB lower quantization noise floor (when post_shift matches)
        self.assertAlmostEqual(rep15.rounding_noise_dbfs - rep31.rounding_noise_dbfs, 16.0 * 20.0 * math.log10(2.0), places=2)
        self.assertGreaterEqual(rep31.max_required_guard_bits, 0)
        self.assertEqual(len(rep31.stages), 4)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(['fixed-point-audit', str(ellip8), '--fmt', 'q31'])
        self.assertEqual(rc, 0)
        doc = json.loads(buf.getvalue())
        self.assertEqual(doc['format'], 'q31')
        self.assertLess(doc['rounding_noise_dbfs'], -150.0)


if __name__ == '__main__':
    unittest.main()
