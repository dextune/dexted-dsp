"""Tests for DiagnosticWitness (Hz/dB) and piecewise frequency-mask verification (mask/v1)."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import (
    BandSpec,
    Biquad,
    certify_mask,
    check_biquad,
    check_filter,
    check_hybrid_sos,
    check_mask,
    check_partitioned_sos,
    check_sos,
    hz_to_cos_enclosure,
    verify_mask_certificate,
    verify_serialized_certificate,
)
from dexted_dsp.io.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[3]


class DiagnosticAndMaskTests(unittest.TestCase):
    def test_diagnostic_witness_across_all_gates(self):
        # Single section with hidden peak at cos(w) = 0 -> w = pi/2 -> 12000 Hz at fs = 48000 Hz
        bq = Biquad.from_coefficients([1.0, 0.0, 0.0, 0.0, 0.5], precision='float64')
        r_bq = check_biquad(bq, max_gain=1.5, sample_rate_hz=48000.0)
        self.assertFalse(r_bq.verified)
        self.assertIsNotNone(r_bq.diagnostic)
        self.assertAlmostEqual(r_bq.diagnostic.witness_hz, 12000.0, places=2)
        self.assertAlmostEqual(r_bq.diagnostic.witness_gain_linear, 2.0, places=5)
        self.assertAlmostEqual(r_bq.diagnostic.witness_gain_db, 20.0 * math.log10(2.0), places=2)
        self.assertIn('12000.00 Hz', r_bq.summary())

        # Cascade v1, partitioned, and hybrid gates must all populate DiagnosticWitness
        sos = [[1.0, 0.0, 0.0, 1.0, 0.0, 0.5], [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]]
        for fn in (check_sos, check_partitioned_sos, check_hybrid_sos):
            res = fn(sos, max_gain=1.5, sample_rate_hz=48000.0)
            self.assertFalse(res.verified)
            self.assertIsNotNone(res.diagnostic)
            self.assertGreaterEqual(res.diagnostic.witness_gain_linear, 1.5)
            self.assertIsNotNone(res.diagnostic.witness_hz)
            self.assertIn('Hz', res.summary())

    def test_hz_to_cos_enclosure_exact_cardinals_and_soundness(self):
        # Exact cardinal frequencies: DC -> +1, Nyquist/2 -> 0, Nyquist -> -1
        self.assertEqual(hz_to_cos_enclosure(0.0, 0.0, 48000.0), (1, 1))
        self.assertEqual(hz_to_cos_enclosure(12000.0, 12000.0, 48000.0), (0, 0))
        self.assertEqual(hz_to_cos_enclosure(24000.0, 24000.0, 48000.0), (-1, -1))

        # Outward soundness across arbitrary frequencies in both quadrants
        try:
            import sympy as sp
        except ImportError:
            sp = None
        for f_lo, f_hi in [(20.0, 3456.78), (4000.0, 19999.5), (12345.0, 23999.0)]:
            c_lo, c_hi = hz_to_cos_enclosure(f_lo, f_hi, 48000.0)
            if sp is not None:
                lo_r = sp.Rational(*f_hi.as_integer_ratio()) * 2 / 48000
                hi_r = sp.Rational(*f_lo.as_integer_ratio()) * 2 / 48000
                exact_lo = sp.cos(lo_r * sp.pi)
                exact_hi = sp.cos(hi_r * sp.pi)
                self.assertTrue(sp.Rational(c_lo.numerator, c_lo.denominator) <= exact_lo)
                self.assertTrue(sp.Rational(c_hi.numerator, c_hi.denominator) >= exact_hi)
                self.assertLess(float(sp.N(sp.Rational(c_hi.numerator, c_hi.denominator) - exact_hi, 30)), 1e-18)
                self.assertLess(float(sp.N(exact_lo - sp.Rational(c_lo.numerator, c_lo.denominator), 30)), 1e-18)
            else:
                true_lo = math.cos(2.0 * math.pi * f_hi / 48000.0)
                true_hi = math.cos(2.0 * math.pi * f_lo / 48000.0)
                self.assertLessEqual(float(c_lo), true_lo + 1e-15)
                self.assertGreaterEqual(float(c_hi), true_hi - 1e-15)

    def test_elliptic_mask_pass_fail_and_anti_tampering(self):
        ellip8 = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic8_48k_sos.json'
        ellip6 = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic6_48k_sos.json'
        bands = [
            BandSpec.from_db(0.0, 4000.0, min_db=-0.5, max_db=0.05, label='passband'),
            BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label='stopband'),
        ]

        bad = check_mask(ellip6, bands, sample_rate_hz=48000.0)
        self.assertFalse(bad.verified)
        self.assertEqual(bad.math_status, 'condition_failed')
        self.assertIsNotNone(bad.diagnostic)
        self.assertAlmostEqual(bad.diagnostic.witness_hz, 5200.0, places=1)
        self.assertIn('>= ceiling', bad.summary())

        # Passband droop diagnostic must report <= floor
        droop = check_mask(
            ellip8,
            [BandSpec.from_db(0.0, 4000.0, min_db=-0.1, max_db=0.05, label='strict-passband')],
            sample_rate_hz=48000.0,
        )
        self.assertFalse(droop.verified)
        self.assertIsNotNone(droop.diagnostic)
        self.assertEqual(droop.diagnostic.bound_kind, 'min_gain')
        self.assertIn('<= floor', droop.summary())

        ok = check_mask(ellip8, bands, sample_rate_hz=48000.0)
        self.assertTrue(ok.verified)
        cert = ok.proof
        sos_data = json.loads(ellip8.read_text(encoding='utf-8'))['sections']
        self.assertTrue(verify_mask_certificate(cert, sos_data, bands, sample_rate_hz=48000.0))

        # Serialized envelope verification
        raw_bytes = json.dumps(cert).encode('utf-8')
        self.assertTrue(
            verify_serialized_certificate(raw_bytes, sos_data, fs=48000.0, bands=bands)
        )
        self.assertFalse(
            verify_serialized_certificate(raw_bytes, sos_data, fs=44100.0, bands=bands)
        )

        # Tamper 1: shrink cosine interval inward to evade edge checks -> must fail!
        shrunk = copy.deepcopy(cert)
        shrunk['bands'][0]['cos_hi_rational'] = '999/1000'
        self.assertFalse(verify_mask_certificate(shrunk, sos_data, bands, sample_rate_hz=48000.0))

        # Tamper 2: drop one leaf from dyadic cover -> must fail!
        gapped = copy.deepcopy(cert)
        gapped['bands'][0]['cover'].pop()
        self.assertFalse(verify_mask_certificate(gapped, sos_data, bands, sample_rate_hz=48000.0))

        # Tamper 3: verify against stricter band spec -> must fail!
        tighter = [
            BandSpec.from_db(0.0, 4000.0, min_db=-0.45, max_db=0.05, label='passband'),
            BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label='stopband'),
        ]
        self.assertFalse(verify_mask_certificate(cert, sos_data, tighter, sample_rate_hz=48000.0))

    def test_cli_check_mask_and_verify(self):
        ellip8 = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic8_48k_sos.json'
        ellip6 = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic6_48k_sos.json'
        mask_json = ROOT / 'examples' / 'filter-mask-verification' / 'mask_spec.json'

        with tempfile.TemporaryDirectory() as tmp:
            proof_path = Path(tmp) / 'mask_proof.json'
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_fail = cli_main([
                    'check-mask', str(ellip6), '--sample-rate', '48000', '--mask', str(mask_json)
                ])
            self.assertEqual(rc_fail, 1)
            fail_doc = json.loads(buf.getvalue())
            self.assertIn('diagnostic', fail_doc)
            self.assertAlmostEqual(fail_doc['diagnostic']['witness_hz'], 5200.0, places=1)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_pass = cli_main([
                    'check-mask', str(ellip8), '--sample-rate', '48000',
                    '--mask', str(mask_json), '--output', str(proof_path),
                ])
            self.assertEqual(rc_pass, 0)
            self.assertTrue(proof_path.is_file())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_ver = cli_main([
                    'verify', str(ellip8), str(proof_path),
                    '--sample-rate', '48000', '--mask', str(mask_json),
                ])
            self.assertEqual(rc_ver, 0)
            self.assertTrue(json.loads(buf.getvalue())['verified'])


if __name__ == '__main__':
    unittest.main()
