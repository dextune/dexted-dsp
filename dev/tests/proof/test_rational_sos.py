"""Exhaustive proof, tamper, Lean 4 exporter, and standard corpus tests for `rational-sos/v1`."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

from dexted_dsp import Biquad, check_sos
from dexted_dsp.certification.prepared import prepare_cascade
from dexted_dsp.certification.rational_sos import (
    SCHEMA,
    certify_rational_sos,
    check_rational_sos,
)
from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
from dexted_dsp.io._eq import _rbj_biquad

ROOT = Path(__file__).resolve().parents[3]


def _design_butterworth_lp(order: int, fc: float, fs: float, *, precision: str = 'float64') -> tuple[Biquad, ...]:
    k = math.tan(math.pi * fc / fs)
    k2 = k * k
    sections: list[Biquad] = []
    for idx in range(order // 2):
        angle = math.pi * (2 * idx + 1) / (2 * order)
        c = 2.0 * math.sin(angle)
        a0 = 1.0 + c * k + k2
        sections.append(
            Biquad.from_coefficients(
                [k2 / a0, 2.0 * k2 / a0, k2 / a0, 2.0 * (k2 - 1.0) / a0, (1.0 - c * k + k2) / a0],
                precision=precision,
            )
        )
    return tuple(sections)


class RationalSosTests(unittest.TestCase):
    def test_constant_and_odd_degree_gap_polynomials(self):
        # Degree 0 constant positive gap: pure scalar gain 0.5 < 1.0
        sec_const = (Biquad((0.5, 0.0, 0.0), (1.0, 0.0, 0.0)),)
        res0 = check_rational_sos(sec_const, 1.0)
        self.assertTrue(res0.verified)
        self.assertIsNotNone(res0.proof)
        self.assertEqual(res0.proof['schema'], SCHEMA)
        self.assertEqual(res0.proof['degree'], 0)
        self.assertEqual(res0.proof['half_degree'], 0)
        self.assertEqual(res0.proof['L0'], [['1/1']])
        self.assertEqual(res0.proof['L1'], [])
        self.assertEqual(res0.proof['D1'], [])

        # Degree 1 odd gap: first-order section (b2 = 0, a2 = 0)
        sec_odd = (Biquad((0.2, 0.2, 0.0), (1.0, -0.6, 0.0)),)
        res1 = check_rational_sos(sec_odd, 1.1)
        self.assertTrue(res1.verified)
        self.assertIsNotNone(res1.proof)
        self.assertEqual(res1.proof['degree'], 1)
        self.assertEqual(res1.proof['half_degree'], 1)
        self.assertTrue(verify_rational_sos_certificate(res1.proof, sec_odd, 1.1))

    def test_1_section_2_section_compensating_and_prepared_cascade(self):
        # 1-section RBJ lowpass (both float64 and float32)
        lp64 = (_rbj_biquad('LP', 1000.0, 48000.0, q=0.7071067811865476, precision='float64'),)
        r1 = check_rational_sos(lp64, 1.05)
        self.assertTrue(r1.verified)
        self.assertEqual(r1.proof['degree'], 2)
        self.assertEqual(r1.proof['half_degree'], 1)

        lp32 = (_rbj_biquad('LP', 1000.0, 48000.0, q=0.7071067811865476, precision='float32'),)
        r1_32 = check_rational_sos(lp32, 1.05, precision='float32')
        self.assertTrue(r1_32.verified)
        self.assertEqual(r1_32.proof['precision'], 'float32')

        # PreparedCascade reuse path
        prepared = prepare_cascade(lp64, precision='float64')
        r1_prep = check_rational_sos(prepared, 1.05, precision='float64')
        self.assertTrue(r1_prep.verified)

        # 2-section compensating cascade (+6 dB peak followed by -6.5 dB cut)
        comp = (
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=6.0, q=4.0),
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=-6.5, q=4.0),
        )
        r2 = check_rational_sos(comp, 1.02)
        self.assertTrue(r2.verified)
        self.assertEqual(r2.proof['degree'], 4)
        self.assertEqual(r2.proof['half_degree'], 2)
        self.assertTrue(verify_rational_sos_certificate(r2.proof, comp, 1.02))

    def test_4_section_elliptic_and_tight_margin_fixed_dimension(self):
        ellip_path = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic8_48k_sos.json'
        data = json.loads(ellip_path.read_text(encoding='utf-8'))
        sections = tuple(Biquad.from_coefficients(row) for row in data['sections'])

        r_std = check_rational_sos(sections, data['max_gain'])
        self.assertTrue(r_std.verified)
        self.assertEqual(r_std.proof['degree'], 8)
        self.assertEqual(r_std.proof['half_degree'], 4)
        self.assertEqual(len(r_std.proof['D0']), 5)
        self.assertEqual(len(r_std.proof['D1']), 4)

        # Near-tight margin (1.00001 above ~1.00000 passband equiripple peak):
        # Dyadic Bernstein increases leaf count as margin tightens, while Rational SOS
        # keeps a fixed (5x5)+(4x4) algebraic certificate dimension!
        r_bern_loose = check_sos(sections, 1.1)
        r_bern_tight = check_sos(sections, 1.00001)
        r_sos_tight = check_rational_sos(sections, 1.00001)
        self.assertTrue(r_bern_loose.verified)
        self.assertTrue(r_bern_tight.verified)
        self.assertTrue(r_sos_tight.verified)
        self.assertGreater(len(r_bern_tight.proof['cover']), len(r_bern_loose.proof['cover']))
        self.assertEqual(len(r_sos_tight.proof['D0']), 5)
        self.assertEqual(len(r_sos_tight.proof['D1']), 4)

    def test_8_section_butterworth_cascade(self):
        # 16th-order Butterworth (8 sections, degree 16, half-degree 8)
        butter16_f64 = _design_butterworth_lp(16, 4000.0, 48000.0, precision='float64')
        r8_f64 = check_rational_sos(butter16_f64, 1.05, precision='float64')
        self.assertTrue(r8_f64.verified)
        self.assertEqual(r8_f64.proof['degree'], 16)
        self.assertEqual(r8_f64.proof['half_degree'], 8)
        self.assertTrue(verify_rational_sos_certificate(r8_f64.proof, butter16_f64, 1.05, precision='float64'))

        butter16_f32 = _design_butterworth_lp(16, 4000.0, 48000.0, precision='float32')
        r8_f32 = check_rational_sos(butter16_f32, 1.05, precision='float32')
        self.assertTrue(r8_f32.verified)
        self.assertEqual(r8_f32.proof['degree'], 16)
        self.assertEqual(r8_f32.proof['half_degree'], 8)
        self.assertTrue(verify_rational_sos_certificate(r8_f32.proof, butter16_f32, 1.05, precision='float32'))

    def test_strict_equality_and_interior_violation_rejected(self):
        # Exact equality at DC: unity gain H(z) = 1 vs max_gain = 1.0 MUST fail strictly (<, never <=)
        unity = (Biquad((1.0, 0.0, 0.0), (1.0, 0.0, 0.0)),)
        r_eq = check_rational_sos(unity, 1.0)
        self.assertFalse(r_eq.verified)
        self.assertEqual(r_eq.math_status, 'condition_failed')

        # Endpoint equality on non-constant LP: DC gain == 1.0 vs max_gain = 1.0
        lp_exact_dc = (Biquad((0.25, 0.5, 0.25), (1.0, 0.0, 0.0)),)
        r_dc = check_rational_sos(lp_exact_dc, 1.0)
        self.assertFalse(r_dc.verified)
        self.assertEqual(r_dc.math_status, 'condition_failed')

        # Interior peak violation detected via Sturm root count on (-1, 1)
        peak = (_rbj_biquad('PK', 2000.0, 48000.0, gain_db=6.0, q=3.0),)
        r_peak = check_rational_sos(peak, 1.5, sample_rate_hz=48000.0)
        self.assertFalse(r_peak.verified)
        self.assertEqual(r_peak.math_status, 'condition_failed')
        self.assertIsNotNone(r_peak.diagnostic)

    def test_unstable_denominator_rejected_even_under_pole_zero_cancellation(self):
        # Pole outside unit circle (a2 = 1.0 -> |a2| not < 1)
        unstable = (Biquad((0.1, 0.0, 0.0), (1.0, 0.0, 1.0)),)
        r_u = check_rational_sos(unstable, 2.0)
        self.assertFalse(r_u.verified)
        self.assertEqual(r_u.math_status, 'denominator_not_schur')

        # Exact pole-zero cancellation with unstable denominator (N == D, |H| == 1, yet unstable!)
        cancelling = (Biquad((1.0, -2.5, 1.2), (1.0, -2.5, 1.2)),)
        r_c = check_rational_sos(cancelling, 2.0)
        self.assertFalse(r_c.verified)
        self.assertEqual(r_c.math_status, 'denominator_not_schur')

    def test_fail_closed_when_bit_budget_exhausted(self):
        comp = (
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=6.0, q=4.0),
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=-6.5, q=4.0),
        )
        # Tight 64-bit cap must fail closed with 'unknown', never approve!
        r_lim = check_rational_sos(comp, 1.02, max_rational_bits=64)
        self.assertFalse(r_lim.verified)
        self.assertEqual(r_lim.math_status, 'unknown')

    def test_comprehensive_anti_tampering(self):
        sections = (
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=4.0, q=2.5),
            _rbj_biquad('PK', 1000.0, 48000.0, gain_db=-4.5, q=2.5),
        )
        gamma = 1.05
        res = check_rational_sos(sections, gamma)
        self.assertTrue(res.verified)
        cert = res.proof
        self.assertIsNotNone(cert)
        self.assertTrue(verify_rational_sos_certificate(cert, sections, gamma))

        # 1. L0 non-unit diagonal
        bad = copy.deepcopy(cert)
        bad['L0'][0][0] = '2/1'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 2. L0 nonzero upper-triangular entry
        bad = copy.deepcopy(cert)
        bad['L0'][0][1] = '1/1000'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 3. L1 non-unit diagonal and upper-triangular tamper
        bad = copy.deepcopy(cert)
        bad['L1'][0][0] = '3/2'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))
        bad = copy.deepcopy(cert)
        bad['L1'][0][1] = '1/10'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 4. D0 zero weight and negative weight
        bad = copy.deepcopy(cert)
        bad['D0'][0] = '0/1'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))
        bad = copy.deepcopy(cert)
        bad['D0'][1] = '-1/100'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 5. D1 negative weight
        bad = copy.deepcopy(cert)
        bad['D1'][0] = '-1/1000'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 6. Altered rational entry breaking polynomial equality
        bad = copy.deepcopy(cert)
        num_s, den_s = bad['D0'][0].split('/', 1)
        bad['D0'][0] = f'{int(num_s) + 1}/{den_s}'
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 7. Boolean-as-int tampering
        bad = copy.deepcopy(cert)
        bad['degree'] = True
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))
        bad = copy.deepcopy(cert)
        bad['half_degree'] = True
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 8. Extra/missing fields and digest mismatch
        bad = copy.deepcopy(cert)
        bad['extra'] = 1
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))
        bad = copy.deepcopy(cert)
        del bad['D1']
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))
        bad = copy.deepcopy(cert)
        bad['input_digest'] = '0' * 64
        self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 9. Malformed rational token syntax
        for bad_tok in ('1/0', '-0/1', '01/2', '1/02', '1', '1/2/3', 1):
            bad = copy.deepcopy(cert)
            bad['D0'][0] = bad_tok
            self.assertFalse(verify_rational_sos_certificate(bad, sections, gamma))

        # 10. Signed-zero (-0.0 vs +0.0) tampering
        sec_pos_zero = (Biquad((0.5, 0.0, 0.0), (1.0, 0.0, 0.0)),)
        sec_neg_zero = (Biquad((0.5, -0.0, 0.0), (1.0, 0.0, 0.0)),)
        res_pz = check_rational_sos(sec_pos_zero, 1.0)
        self.assertTrue(res_pz.verified)
        self.assertTrue(verify_rational_sos_certificate(res_pz.proof, sec_pos_zero, 1.0))
        self.assertFalse(verify_rational_sos_certificate(res_pz.proof, sec_neg_zero, 1.0))

    def test_lean4_vector_exporter_check_mode(self):
        script = ROOT / 'dev' / 'tools' / 'validation' / 'lean4_verifier' / 'export_lean_vectors.py'
        proc = subprocess.run(
            [sys.executable, str(script), '--check'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f'stderr: {proc.stderr}\nstdout: {proc.stdout}')
        summary = json.loads(proc.stdout)
        self.assertTrue(summary['deterministic'])
        self.assertEqual(summary['lean_toolchain'], 'leanprover/lean4:v4.14.0')
        for name, info in summary['vectors'].items():
            self.assertTrue(info['verified_python'], msg=f'vector {name} failed Python consumer check')

    def test_standard_filter_corpus_builder_and_auditor_64(self):
        script = ROOT / 'dev' / 'tools' / 'validation' / 'build_standard_filter_corpus.py'
        proc = subprocess.run(
            [sys.executable, str(script), '--count', '64', '--sample-limit', '16'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f'stderr: {proc.stderr}\nstdout: {proc.stdout}')
        report = json.loads(proc.stdout)
        self.assertEqual(report['corpus_count'], 64)
        self.assertEqual(report['false_approvals'], 0)
        self.assertEqual(report['rational_sos_summary']['disagreements'], 0)
        self.assertGreater(report['magnitude_summary']['verified'], 0)
        self.assertGreater(report['magnitude_summary']['rejected'], 0)
        self.assertGreater(report['rational_sos_summary']['verified'], 0)
        self.assertEqual(len(report['corpus_sha256']), 64)


if __name__ == '__main__':
    unittest.main()
