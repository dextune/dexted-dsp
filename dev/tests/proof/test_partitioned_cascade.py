"""Differential, tamper, high-order (33..64 section), and web-demo staging tests for 0.09."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import importlib.util
import io
import json
import math
from pathlib import Path
import random
import tempfile
import unittest
import zipfile

from dexted_dsp import (
    __version__,
    Biquad,
    certify_partitioned_cascade,
    check_filter,
    check_partitioned_sos,
    check_sos,
    coerce_sos,
    compute_headroom,
    export_cmsis_c_header,
    parse_autoeq_txt,
    run_isolated,
    verify_partitioned_cascade,
    verify_serialized_certificate,
    WorkerLimits,
)
from dexted_dsp.certification.verify_partitioned import _verify_cover_fraction
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[3]


class PartitionedCascadeTests(unittest.TestCase):
    def invoke_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            rc = cli_main([str(a) for a in args])
            return rc, json.loads(out.getvalue() or err.getvalue())

    def test_cross_section_compensation_and_64_section_boundaries(self):
        # Section 0 peaks at 1.75 (> 1.0), Section 63 scales by 0.5, middle 62 sections are 0.99x pass-through
        s_boost = Biquad.from_coefficients([1.0, -0.75, 0.0, -0.125, 0.0])
        s_comp = Biquad.from_coefficients([0.75, -0.09375, 0.0, -0.75, 0.0])
        s_mid = Biquad.from_coefficients([0.99, 0.0, 0.0, 0.0, 0.0])
        rows_64 = (s_boost, *([s_mid] * 62), s_comp)
        self.assertEqual(len(rows_64), 64)

        res = check_partitioned_sos(rows_64, max_gain=1.0)
        self.assertTrue(res.verified)
        self.assertTrue(_verify_cover_fraction(rows_64, 1.0, res.proof['cover']))
        wire = canonical_json_bytes(res.proof)
        self.assertTrue(verify_serialized_certificate(wire, rows_64, max_gain=1.0))

        # Exact strict equality at 1.0 must fail closed with condition_failed
        unity_64 = [Biquad.from_coefficients([0.5, 0.25, 0.25, 0.0, 0.0])] * 64
        eq_res = check_partitioned_sos(unity_64, max_gain=1.0)
        self.assertFalse(eq_res.verified)
        self.assertEqual(eq_res.math_status, 'condition_failed')

        # Unstable denominator even when followed by zero section must return denominator_not_schur
        unstable_40 = [Biquad.from_coefficients([0.5, 0.0, 0.0, 0.0, 0.0])] * 39 + [
            Biquad.from_coefficients([0.0, 0.0, 0.0, 0.0, 1.0])
        ]
        bad_schur = check_partitioned_sos(unstable_40, max_gain=1.0)
        self.assertEqual(bad_schur.math_status, 'denominator_not_schur')
        self.assertFalse(bad_schur.verified)

        # Budget exhaustion returns unknown and never approves
        tight = certify_partitioned_cascade(rows_64, max_gain=0.76, max_depth=0, max_nodes=1)
        self.assertEqual(tight['status'], 'unknown')
        self.assertFalse(verify_partitioned_cascade(tight, rows_64, max_gain=0.76))

    def test_tampering_rejected_by_independent_consumer(self):
        s1 = Biquad.from_coefficients([1.0, -0.75, 0.0, -0.125, 0.0], precision='float32')
        s2 = Biquad.from_coefficients([0.75, -0.09375, 0.0, -0.75, 0.0], precision='float32')
        rows = (s1, s2) * 20  # 40 sections
        proof = certify_partitioned_cascade(rows, max_gain=1.0, precision='float32')
        self.assertTrue(verify_partitioned_cascade(proof, rows, max_gain=1.0, precision='float32'))
        self.assertTrue(_verify_cover_fraction(rows, 1.0, proof['cover']))

        # Wrong precision, threshold, or section order
        self.assertFalse(verify_partitioned_cascade(proof, rows, max_gain=1.0, precision='float64'))
        self.assertFalse(verify_partitioned_cascade(proof, rows, max_gain=0.9, precision='float32'))
        self.assertFalse(verify_partitioned_cascade(proof, rows[::-1], max_gain=1.0, precision='float32'))

        # Cover gap, overlap, forged node count, forged schema
        for mutator in (
            lambda d: d['cover'].pop(),
            lambda d: d.update(nodes=d['nodes'] + 2),
            lambda d: d.update(schema='dexted-dsp/cascade/v1'),
            lambda d: d.update(input_digest='0' * 64),
            lambda d: d.update(cover=[[0, 1], [0, 1]], nodes=3, max_depth=1),
        ):
            bad = copy.deepcopy(proof)
            mutator(bad)
            self.assertFalse(verify_partitioned_cascade(bad, rows, max_gain=1.0, precision='float32'))

    def test_public_48_section_room_eq_example_and_isolated_worker(self):
        preset = ROOT / 'examples' / 'high-order-room-eq' / 'room_crossover_48_rew.txt'
        parsed = parse_autoeq_txt(preset.read_text(encoding='utf-8'), sample_rate_hz=48000.0)
        self.assertEqual(len(parsed.sections), 48)

        # Legacy v1 cleanly returns unknown rather than raising ValueError on degree 96 subdivision
        legacy = check_sos(parsed.sections, max_gain=1.0)
        self.assertEqual(legacy.math_status, 'unknown')

        # Headroom works cleanly above 32 sections
        hr = compute_headroom(parsed.sections, target_db=0.0, peak_bits=8)
        self.assertEqual(hr.peak_bounds.status, 'bounded')
        self.assertLess(hr.peak_upper_db, -4.0)

        with tempfile.TemporaryDirectory() as tmp:
            req_path = Path(tmp) / 'room48.request.json'
            prf_path = Path(tmp) / 'room48.proof.json'
            hdr_path = Path(tmp) / 'room48.h'

            rc_prep, _ = self.invoke_cli('prepare', preset, '--sample-rate', '48000', '--max-gain', '1.0', '--output', req_path)
            self.assertEqual(rc_prep, 0)

            rc_chk, rep_chk = self.invoke_cli('check', req_path, '--engine', 'partitioned', '--output', prf_path)
            self.assertEqual((rc_chk, rep_chk['schema']), (0, 'dexted-dsp/cascade-partitioned/v1'))

            rc_ver, rep_ver = self.invoke_cli('verify', req_path, prf_path)
            self.assertEqual((rc_ver, rep_ver['verified']), (0, True))

            # Supervised two-process isolated check with partitioned engine
            iso = run_isolated(
                req_path.read_bytes(),
                WorkerLimits(wall_seconds=15.0, address_space_bytes=None, engine='partitioned'),
            )
            self.assertTrue(iso.verified)

            # CMSIS-DSP DF2T 48-stage export
            rc_exp, rep_exp = self.invoke_cli(
                'export-cmsis', preset, '--sample-rate', '48000', '--fmt', 'df2t_f32',
                '--symbol', 'room_48', '--no-optimize-stages', '--engine', 'partitioned',
                '--max-gain', '1.0', '--output', hdr_path,
            )
            self.assertEqual((rc_exp, rep_exp['verified']), (0, True))
            self.assertIn('#define ROOM_48_STATE_LEN (96U)', hdr_path.read_text(encoding='utf-8'))

    @unittest.skipUnless(importlib.util.find_spec('sympy'), 'optional exact symbolic oracle')
    def test_differential_agreement_with_sympy_and_fraction_verifier(self):
        from sympy import Poly, Rational, symbols
        from dexted_dsp.certification.reference import polynomial

        x = symbols('x')
        rng = random.Random(2026120609)
        resolved = 0
        for _ in range(40):
            count = rng.randint(1, 5)
            rows = tuple(
                Biquad.from_coefficients(
                    [rng.randint(-6, 6) / 8 for _ in range(3)] + [rng.randint(-3, 3) / 8, rng.randint(-3, 3) / 8]
                )
                for _ in range(count)
            )
            gamma = rng.choice([0.5, 1.0, 2.0, 4.0])
            coeffs, stable = polynomial(rows, gamma)
            poly = Poly(sum(Rational(v.numerator, v.denominator) * x ** i for i, v in enumerate(coeffs)), x)
            oracle_pass = bool(stable and not poly.is_zero and poly.eval(0) > 0 and poly.count_roots(-1, 1) == 0)

            res = check_partitioned_sos(rows, max_gain=gamma, max_depth=24, max_nodes=4096)
            if res.math_status == 'unknown':
                continue
            resolved += 1
            self.assertEqual(res.verified, oracle_pass)
            if oracle_pass:
                self.assertTrue(_verify_cover_fraction(rows, gamma, res.proof['cover']))
        self.assertGreaterEqual(resolved, 35)

    def test_web_demo_staging_pins_sha256_and_forbids_unpinned_micropip(self):
        import runpy

        mod = runpy.run_path(str(ROOT / 'dev' / 'tools' / 'build' / 'stage_web_demo.py'))
        html_text = (ROOT / 'docs' / 'web-demo' / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn('micropip.install', html_text)
        self.assertIn("crypto.subtle.digest('SHA-256'", html_text)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_whl = tmp_path / 'dexted_dsp-0.2.0-py3-none-any.whl'
            with zipfile.ZipFile(fake_whl, 'w') as zf:
                zf.writestr('dexted_dsp/__init__.py', "__version__ = '0.2.0'\n")
            staged_dir = tmp_path / 'staged'
            manifest = mod['stage_demo'](staged_dir, wheel_path=fake_whl)
            verified = mod['verify_staged_demo'](staged_dir)
            self.assertEqual(manifest, verified)
            self.assertEqual(manifest['version'], __version__)

            # Tampering with staged wheel bytes must fail verification
            (staged_dir / manifest['wheel']).write_bytes(b'corrupted')
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                mod['verify_staged_demo'](staged_dir)

    def test_ergonomic_check_filter_accepts_raw_sos_arrays_and_files(self):
        # Raw 6-column SciPy SOS list (including normalize_a0=True)
        raw_sos = [[0.6, 0.0, 0.0, 2.0, -0.5, 0.0]]
        with self.assertRaises(ValueError):
            check_filter(raw_sos, max_gain=1.0)
        res = check_filter(raw_sos, max_gain=0.75, precision='float32', normalize_a0=True)
        self.assertTrue(res.verified)
        self.assertIn('VERIFIED PASS', res.summary())

        # Direct check_sos / compute_headroom / export_cmsis_c_header on 6-col SOS
        norm_sos = [[0.3, 0.0, 0.0, 1.0, -0.25, 0.0], [0.5, 0.0, 0.0, 1.0, 0.0, 0.0]]
        self.assertTrue(check_sos(norm_sos, max_gain=1.0).verified)
        self.assertTrue(compute_headroom(norm_sos).passes_without_preamp)
        self.assertTrue(export_cmsis_c_header(norm_sos, fmt='df2t_f32').verified)

        # Reject strings or dicts passed as section sequences
        for invalid in ('12345', {'a': 1}, ['12345']):
            with self.assertRaises(ValueError):
                coerce_sos(invalid)

        # File path auto-routing across 48 sections via engine='auto'
        preset_48 = ROOT / 'examples' / 'high-order-room-eq' / 'room_crossover_48_rew.txt'
        res_48 = check_filter(preset_48, max_gain=1.0, sample_rate_hz=48000.0)
        self.assertTrue(res_48.verified)
        self.assertEqual(res_48.proof['schema'], 'dexted-dsp/cascade-partitioned/v1')


if __name__ == '__main__':
    unittest.main()
