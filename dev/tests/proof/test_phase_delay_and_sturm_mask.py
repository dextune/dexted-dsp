"""Exhaustive mathematical, SymPy-differential, tamper, and CLI tests for `phase-delay/v1` and Sturm `mask/v1`."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import (
    BandSpec,
    Biquad,
    PhaseDelayBandSpec,
    certify_mask,
    certify_phase_delay,
    check_mask,
    check_minimum_phase,
    check_phase_delay,
    exact_cascade_group_delay,
    verify_mask_certificate,
    verify_phase_delay_certificate,
    verify_serialized_certificate,
)
from dexted_dsp.io.cli import main as cli_main


class PhaseDelayAndSturmMaskTests(unittest.TestCase):
    def test_minimum_phase_strict_vs_weak_classification(self):
        # 1. Strict minimum-phase (including negative b0!)
        strict_sos = [
            [-1.2, 0.6, -0.08, 1.0, -0.5, 0.1],
            [0.8, -0.4, 0.2, 1.0, -0.3, 0.05],
        ]
        rep_strict = check_minimum_phase(strict_sos, mode='strict')
        self.assertTrue(rep_strict.passed)
        self.assertTrue(rep_strict.strict_minimum_phase)
        self.assertTrue(rep_strict.weak_minimum_phase)

        # 2. Butterworth LP section: double zero at z = -1 -> weak PASS, strict FAIL
        butter_sos = [[0.25, 0.5, 0.25, 1.0, -0.2, 0.1]]
        self.assertFalse(check_minimum_phase(butter_sos, mode='strict').passed)
        rep_weak = check_minimum_phase(butter_sos, mode='weak')
        self.assertTrue(rep_weak.passed)
        self.assertFalse(rep_weak.strict_minimum_phase)
        self.assertTrue(rep_weak.weak_minimum_phase)

        # 3. Unit-circle complex conjugate notch zeros (b2 == b0, |b1| < 2*b0): weak PASS, strict FAIL
        notch_sos = [[1.0, -1.0, 1.0, 1.0, -0.9, 0.81]]
        self.assertFalse(check_minimum_phase(notch_sos, mode='strict').passed)
        self.assertTrue(check_minimum_phase(notch_sos, mode='weak').passed)

        # 4. Boundary b2 == -b0 (z^2 - 1 = 0 -> roots +1, -1): weak PASS only when b1 == 0!
        self.assertTrue(check_minimum_phase([[1.0, 0.0, -1.0, 1.0, 0.0, 0.0]], mode='weak').passed)
        self.assertFalse(check_minimum_phase([[1.0, 0.25, -1.0, 1.0, 0.0, 0.0]], mode='weak').passed)

        # 5. Pure delay b0 == 0 fails BOTH strict and weak
        delay_sos = [[0.0, 1.0, 0.0, 1.0, 0.0, 0.0]]
        self.assertFalse(check_minimum_phase(delay_sos, mode='strict').passed)
        self.assertFalse(check_minimum_phase(delay_sos, mode='weak').passed)
        self.assertEqual(check_minimum_phase(delay_sos, mode='weak').failure_kind, 'pure_delay_b0_zero')

        # 6. Maximum-phase allpass zero at z = 2.0 fails BOTH
        allpass_sos = [[0.5, -1.0, 0.0, 1.0, -0.5, 0.0]]
        self.assertFalse(check_minimum_phase(allpass_sos, mode='strict').passed)
        self.assertFalse(check_minimum_phase(allpass_sos, mode='weak').passed)

        # 7. Unstable denominator fails even with strict minimum-phase numerator
        unstable = [[1.0, 0.0, 0.0, 1.0, 0.0, 1.0]]
        rep_u = check_minimum_phase(unstable, mode='strict')
        self.assertFalse(rep_u.passed)
        self.assertFalse(rep_u.denominator_stable)

    def test_group_delay_analytical_identities_and_sympy_oracle(self):
        # 1. Pure 1-sample and 2-sample delays
        d1 = (Biquad.from_coefficients([0.0, 1.0, 0.0, 0.0, 0.0]),)
        d2 = (Biquad.from_coefficients([0.0, 0.0, 1.0, 0.0, 0.0]),)
        for c in (Fraction(-1), Fraction(-1, 3), Fraction(0), Fraction(3, 5), Fraction(1)):
            self.assertEqual(exact_cascade_group_delay(d1, c), Fraction(1))
            self.assertEqual(exact_cascade_group_delay(d2, c), Fraction(2))

        # 2. Symmetric linear-phase FIR section (1 + 2 z^-1 + z^-2) has constant group delay == 1 sample
        # everywhere away from Nyquist (c = -1 where H(-1) = 0)
        lin_fir = [[0.25, 0.5, 0.25, 1.0, 0.0, 0.0]]
        res_fir = check_phase_delay(
            lin_fir,
            [
                PhaseDelayBandSpec(
                    0.0,
                    16000.0,
                    min_group_delay_samples=0.999999,
                    max_group_delay_samples=1.000001,
                    max_group_delay_ripple_samples=1e-9,
                    label='linear-phase-band',
                )
            ],
            sample_rate_hz=48000.0,
            minimum_phase='weak',
        )
        self.assertTrue(res_fir.verified, res_fir.reason)

        # Including Nyquist (24000 Hz) where (1 + z^-1)^2 has a transmission zero MUST reject!
        res_nyq_zero = check_phase_delay(
            lin_fir,
            [PhaseDelayBandSpec(0.0, 24000.0, max_group_delay_samples=5.0)],
            sample_rate_hz=48000.0,
        )
        self.assertFalse(res_nyq_zero.verified)
        self.assertEqual(res_nyq_zero.math_status, 'condition_failed')
        self.assertEqual(res_nyq_zero.proof['violation_kind'], 'band_contains_transmission_zero')

        # 3. Differential check against exact SymPy phase derivative -d/dw arg(H(e^(jw)))
        cascade = [
            Biquad.from_coefficients([0.35, -0.25, 0.12, -1.15, 0.64]),
            Biquad.from_coefficients([1.10, -1.45, 0.72, -1.40, 0.70]),
        ]
        try:
            import sympy as sp
        except ImportError:
            sp = None

        if sp is not None:
            w_sym = sp.Symbol('w', real=True)
            ej1 = sp.cos(w_sym) - sp.I * sp.sin(w_sym)
            ej2 = sp.cos(2 * w_sym) - sp.I * sp.sin(2 * w_sym)
            tau_sym = sp.Integer(0)
            for sec in cascade:
                b0, b1, b2, a1, a2 = (sp.Rational(*v.as_integer_ratio()) for v in sec.coefficients)
                num_w = b0 + b1 * ej1 + b2 * ej2
                den_w = 1 + a1 * ej1 + a2 * ej2
                h_w = num_w / den_w
                # -Im((d/dw H) / H)
                dh_dw = sp.diff(h_w, w_sym)
                tau_sym += -sp.im(dh_dw / h_w)

            for k in range(1, 20):
                w_val = sp.pi * sp.Rational(k, 20)
                c_rat = Fraction(float(sp.cos(w_val)))
                # Evaluate at exact rational cosine c_rat via w = acos(c_rat)
                c_sym = sp.Rational(c_rat.numerator, c_rat.denominator)
                s_sym = sp.sqrt(1 - c_sym * c_sym)
                ej1_c = c_sym - sp.I * s_sym
                ej2_c = (2 * c_sym * c_sym - 1) - sp.I * (2 * s_sym * c_sym)
                sym_total = sp.Integer(0)
                for sec in cascade:
                    b0, b1, b2, a1, a2 = (sp.Rational(*v.as_integer_ratio()) for v in sec.coefficients)
                    # -Im((-j*(b1*e^-jw + 2*b2*e^-2jw)) / (b0 + b1*e^-jw + b2*e^-2jw))
                    num_gd = sp.re((b1 * ej1_c + 2 * b2 * ej2_c) / (b0 + b1 * ej1_c + b2 * ej2_c))
                    den_gd = sp.re((a1 * ej1_c + 2 * a2 * ej2_c) / (1 + a1 * ej1_c + a2 * ej2_c))
                    sym_total += sp.simplify(num_gd - den_gd)
                exact_q = exact_cascade_group_delay(tuple(cascade), c_rat)
                self.assertEqual(sp.Rational(exact_q.numerator, exact_q.denominator), sym_total)

        # 4. Negative group-delay support (minimum-phase notch/dip near resonance reaches ~ -18.5 samples)
        dip_biquad = [[1.0, -1.5, 0.90, 1.0, -1.0, 0.50]]
        c_dip = Fraction(3, 4)
        gd_dip = exact_cascade_group_delay(tuple(Biquad.from_coefficients(r[:3] + r[4:]) for r in dip_biquad), c_dip)
        self.assertIsNotNone(gd_dip)
        self.assertLess(gd_dip, 0)
        res_neg_fail = check_phase_delay(
            dip_biquad,
            [PhaseDelayBandSpec(1000.0, 10000.0, min_group_delay_samples=-15.0, max_group_delay_samples=5.0)],
            sample_rate_hz=48000.0,
            minimum_phase='strict',
        )
        self.assertFalse(res_neg_fail.verified)
        res_neg_gd = check_phase_delay(
            dip_biquad,
            [PhaseDelayBandSpec(1000.0, 10000.0, min_group_delay_samples=-25.0, max_group_delay_samples=5.0)],
            sample_rate_hz=48000.0,
            minimum_phase='strict',
        )
        self.assertTrue(res_neg_gd.verified, res_neg_gd.reason)

    def test_64_section_group_delay_ripple_and_anti_tampering(self):
        # 64-section strictly minimum-phase cascade
        sec = [0.85, -0.30, 0.08, 1.0, -0.35, 0.10]
        sos_64 = [sec for _ in range(64)]
        bands = [
            PhaseDelayBandSpec(
                20.0,
                12000.0,
                min_group_delay_samples=-5.0,
                max_group_delay_samples=30.0,
                max_group_delay_ripple_samples=12.0,
                label='64-sec-passband',
            )
        ]
        res = check_phase_delay(
            sos_64,
            bands,
            sample_rate_hz=48000.0,
            minimum_phase='strict',
        )
        self.assertTrue(res.verified, res.reason)
        cert = res.proof
        self.assertEqual(cert['schema'], 'dexted-dsp/phase-delay/v1')
        self.assertTrue(
            verify_phase_delay_certificate(
                cert, sos_64, bands, sample_rate_hz=48000.0, minimum_phase='strict'
            )
        )

        # Tight ripple failure must reject cleanly with DiagnosticWitness
        tight_fail = check_phase_delay(
            sos_64,
            [PhaseDelayBandSpec(20.0, 12000.0, max_group_delay_ripple_samples=0.05)],
            sample_rate_hz=48000.0,
            minimum_phase='strict',
        )
        self.assertFalse(tight_fail.verified)
        self.assertEqual(tight_fail.math_status, 'condition_failed')
        self.assertIsNotNone(tight_fail.diagnostic)

        # Anti-tamper checks
        bad_mp = copy.deepcopy(cert)
        self.assertFalse(
            verify_phase_delay_certificate(
                bad_mp, sos_64, bands, sample_rate_hz=48000.0, minimum_phase='weak'
            )
        )

        bad_cos = copy.deepcopy(cert)
        c_lo_q = Fraction(bad_cos['bands'][0]['cos_lo_rational']) + Fraction(1, 1 << 30)
        bad_cos['bands'][0]['cos_lo_rational'] = f'{c_lo_q.numerator}/{c_lo_q.denominator}'
        self.assertFalse(
            verify_phase_delay_certificate(
                bad_cos, sos_64, bands, sample_rate_hz=48000.0, minimum_phase='strict'
            )
        )

        bad_bound = copy.deepcopy(cert)
        hi_q = Fraction(bad_bound['bands'][0]['group_delay_upper_rational']) - Fraction(1, 2)
        bad_bound['bands'][0]['group_delay_upper_rational'] = f'{hi_q.numerator}/{hi_q.denominator}'
        self.assertFalse(
            verify_phase_delay_certificate(
                bad_bound, sos_64, bands, sample_rate_hz=48000.0, minimum_phase='strict'
            )
        )

        bad_cover = copy.deepcopy(cert)
        bad_cover['bands'][0]['cover'] = bad_cover['bands'][0]['cover'][:-1]
        self.assertFalse(
            verify_phase_delay_certificate(
                bad_cover, sos_64, bands, sample_rate_hz=48000.0, minimum_phase='strict'
            )
        )

        raw = json.dumps(cert).encode('utf-8')
        self.assertTrue(
            verify_serialized_certificate(
                raw, sos_64, fs=48000.0, bands=bands, minimum_phase='strict'
            )
        )
        self.assertFalse(
            verify_serialized_certificate(
                raw, sos_64, fs=48000.0, bands=bands, minimum_phase='none'
            )
        )

    def test_interval_sturm_mask_fallback_nondyadic_tangency_and_tamper(self):
        # Cascade with exact nondyadic peak gain == 1.0 at cos(w) = 5/6 (w ~ 0.5856855 rad -> 4474.33 Hz at 48 kHz)
        sos_tangent = [
            [-0.625, 0.0, 0.625, 1.0, -0.625, -0.25],
            [0.125, 0.25, 1.0, 1.0, 0.25, 0.125],
        ]
        # With max_depth=2, max_nodes=5 and Sturm disabled, tight ceiling 1.0 + 2^-40 is UNKNOWN
        tight_ceiling = 1.0 + 2.0 ** (-38)
        band_pass = [BandSpec(2000.0, 8000.0, max_gain=tight_ceiling, label='tangent-band')]
        no_sturm = check_mask(
            sos_tangent, band_pass, sample_rate_hz=48000.0, max_depth=2, max_nodes=5, max_sturm_steps=0
        )
        self.assertFalse(no_sturm.verified)
        self.assertEqual(no_sturm.math_status, 'unknown')

        # With interval Sturm enabled, exact positivity on [c_lo, c_hi] is proved and independently verified!
        with_sturm = check_mask(
            sos_tangent, band_pass, sample_rate_hz=48000.0, max_depth=2, max_nodes=5, max_sturm_steps=100_000
        )
        self.assertTrue(with_sturm.verified, with_sturm.reason)
        self.assertEqual(with_sturm.proof['bands'][0]['proof_kind'], 'sturm')

        # At exact equality max_gain == 1.0, interval Sturm detects the interior root c = 5/6 and REJECTS!
        eq_band = [BandSpec(2000.0, 8000.0, max_gain=1.0, label='exact-equality-tangent')]
        eq_reject = check_mask(
            sos_tangent, eq_band, sample_rate_hz=48000.0, max_depth=2, max_nodes=5, max_sturm_steps=100_000
        )
        self.assertFalse(eq_reject.verified)
        self.assertEqual(eq_reject.math_status, 'condition_failed')
        self.assertIsNotNone(eq_reject.diagnostic)
        self.assertAlmostEqual(eq_reject.diagnostic.witness_cos, 5.0 / 6.0, places=6)

        # Anti-tampering on Sturm band proof
        tampered = copy.deepcopy(with_sturm.proof)
        tampered['bands'][0]['sturm']['max_gain']['variations_lo'] += 1
        self.assertFalse(verify_mask_certificate(tampered, sos_tangent, band_pass, sample_rate_hz=48000.0))

        bool_tamper = copy.deepcopy(with_sturm.proof)
        bool_tamper['bands'][0]['sturm']['max_gain']['sign_lo'] = True
        self.assertFalse(verify_mask_certificate(bool_tamper, sos_tangent, band_pass, sample_rate_hz=48000.0))

    def test_cli_check_phase_delay_and_verify_roundtrip(self):
        sos_payload = {
            'type': 'cascade',
            'precision': 'float64',
            'sample_rate_hz': 48000.0,
            'sections': [[0.5, -0.2, 0.05, -0.4, 0.1]],
        }
        with tempfile.TemporaryDirectory() as tmp:
            in_p = Path(tmp) / 'filter.json'
            out_p = Path(tmp) / 'pd_proof.json'
            in_p.write_text(json.dumps(sos_payload), encoding='utf-8')

            buf_out = io.StringIO()
            with redirect_stdout(buf_out):
                rc = cli_main([
                    'check-phase-delay',
                    str(in_p),
                    '--minimum-phase', 'strict',
                    '--delay-band', '20:16000:-5:10:6:audio',
                    '--output', str(out_p),
                ])
            self.assertEqual(rc, 0, buf_out.getvalue())

            buf_ver = io.StringIO()
            with redirect_stdout(buf_ver):
                rc_v = cli_main([
                    'verify',
                    str(in_p),
                    str(out_p),
                    '--minimum-phase', 'strict',
                    '--delay-band', '20:16000:-5:10:6:audio',
                ])
            self.assertEqual(rc_v, 0, buf_ver.getvalue())

            # Wrong minimum-phase flag during verify must fail with exit 1
            buf_bad = io.StringIO()
            with redirect_stdout(buf_bad), redirect_stderr(io.StringIO()):
                rc_bad = cli_main([
                    'verify',
                    str(in_p),
                    str(out_p),
                    '--minimum-phase', 'weak',
                    '--delay-band', '20:16000:-5:10:6:audio',
                ])
            self.assertEqual(rc_bad, 1)


if __name__ == '__main__':
    unittest.main()
