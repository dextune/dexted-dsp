"""Unit tests for practical DSP format parsers, headroom calculation, inter-stage checks, and BIBO L1 bounds."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import (
    Biquad,
    bibo_l1_bound,
    check_sos,
    compute_headroom,
    export_cmsis_c_header,
    from_cmsis_q,
    load_filter_file,
    optimize_stage_order,
    parse_autoeq_txt,
    parse_camilladsp_yaml,
    patch_autoeq_preamp,
    patch_camilladsp_preamp,
)
from dexted_dsp.io.cli import main as cli_main


AUTOEQ_SAMPLE = """# Sample AutoEq ParametricEQ.txt
Preamp: -2.0 dB
Filter 1: ON LSC Fc 105 Hz Gain 5.5 dB Q 0.71
Filter 2: ON PK Fc 2500 Hz Gain -3.0 dB Q 2.0
Filter 3: OFF PK Fc 8000 Hz Gain 10.0 dB Q 4.0
"""

CAMILLA_SAMPLE = """
filters:
  preamp:
    type: Gain
    parameters:
      gain: -1.5
  bass_boost:
    type: Biquad
    parameters:
      type: Peaking
      freq: 80
      gain: 4.5
      q: 1.2
  free_stage:
    type: Biquad
    parameters:
      type: Free
      b0: 0.5
      b1: 0.25
      b2: 0.125
      a0: 1.0
      a1: -0.25
      a2: 0.0625
"""


class FormatAndHeadroomTests(unittest.TestCase):
    def test_autoeq_parse_and_safe_preamp_certifies(self):
        parsed = parse_autoeq_txt(AUTOEQ_SAMPLE, sample_rate_hz=48000.0, apply_preamp=True)
        self.assertEqual(parsed.format, 'autoeq')
        self.assertEqual(len(parsed.sections), 2)
        self.assertEqual(parsed.preamp_db, -2.0)

        # With only -2.0 dB preamp against a +5.5 dB shelf, peak exceeds 0 dB
        rep = compute_headroom(parsed.sections, target_db=0.0, check_stages=True, include_bibo_l1=True)
        self.assertFalse(rep.passes_without_preamp)
        self.assertIsNotNone(rep.required_preamp_db)
        self.assertLess(rep.required_preamp_db, -3.0)
        self.assertEqual(len(rep.stages), 2)
        self.assertIsNotNone(rep.bibo_l1)
        # Time-domain L1 norm is always >= frequency-domain H-infinity lower bound
        self.assertGreaterEqual(rep.bibo_l1.l1_upper, rep.peak_bounds.lower_bound)

        # Applying the recommended preamp makes the cascade certify under 1.0
        scale = 10.0 ** (rep.required_preamp_db / 20.0)
        first = parsed.sections[0]
        attenuated = (
            Biquad.from_coefficients(
                [first.b[0] * scale, first.b[1] * scale, first.b[2] * scale, first.a[1], first.a[2]]
            ),
            *parsed.sections[1:],
        )
        res = check_sos(attenuated, max_gain=1.0)
        self.assertTrue(res.verified)

    def test_camilladsp_yaml_parse(self):
        parsed = parse_camilladsp_yaml(CAMILLA_SAMPLE, sample_rate_hz=44100.0)
        self.assertEqual(parsed.format, 'camilladsp')
        self.assertEqual(len(parsed.sections), 2)
        self.assertEqual(parsed.preamp_db, -1.5)

    def test_cmsis_q31_and_q15_conversion(self):
        # 0.5 gain pass-through in Q31: 2^30 = 1073741824
        q31 = from_cmsis_q([[1 << 30, 0, 0, 0, 0]], fmt='q31', post_shift=0)
        self.assertAlmostEqual(q31[0].b[0], 0.5, places=12)
        self.assertTrue(check_sos(q31, max_gain=1.0).verified)

        # Q15 with post_shift=1: 0.25 * 2 = 0.5; feedback sign negated
        q15 = from_cmsis_q([[1 << 13, 0, 0, 1 << 12, 0]], fmt='q15', post_shift=1, negate_feedback=True)
        self.assertAlmostEqual(q15[0].b[0], 0.5, places=12)
        self.assertAlmostEqual(q15[0].a[1], -0.25, places=12)

    def test_interstage_overflow_caught_even_when_output_is_unity(self):
        # Stage 1 boosts by 4x (+12 dB); Stage 2 attenuates by 0.25x (-12 dB)
        s1 = Biquad.from_coefficients([4.0, 0.0, 0.0, 0.0, 0.0])
        s2 = Biquad.from_coefficients([0.2, 0.0, 0.0, 0.0, 0.0])
        rep = compute_headroom([s1, s2], target_db=0.0, check_stages=True)
        self.assertTrue(rep.passes_without_preamp)
        self.assertGreater(rep.stages[0].peak_upper_db, 11.9)
        self.assertLess(rep.stages[1].peak_upper_db, 0.0)

    def test_cli_headroom_and_check_with_autoeq_and_scipy_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            p_txt = Path(tmp) / 'preset.txt'
            p_txt.write_text(AUTOEQ_SAMPLE, encoding='utf-8')
            p_out = Path(tmp) / 'headroom.json'
            rc = cli_main(['headroom', str(p_txt), '--check-stages', '--bibo-l1', '--output', str(p_out)])
            self.assertEqual(rc, 0)
            data = json.loads(p_out.read_text(encoding='utf-8'))
            self.assertEqual(data['format'], 'autoeq')
            self.assertIn('required_preamp_db', data)
            self.assertIn('stages', data)
            self.assertIn('bibo_l1', data)

            # Raw 6-column SciPy SOS JSON array
            p_sos = Path(tmp) / 'scipy_sos.json'
            p_sos.write_text(json.dumps([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]]), encoding='utf-8')
            parsed_sos = load_filter_file(p_sos)
            self.assertEqual(parsed_sos.format, 'scipy-sos-json')
            self.assertEqual(len(parsed_sos.sections), 1)

    def test_autoeq_preamp_patch_and_cli_apply(self):
        patched = patch_autoeq_preamp(AUTOEQ_SAMPLE, -5.56)
        self.assertIn('Preamp: -5.56 dB', patched)
        self.assertNotIn('Preamp: -2.0 dB', patched)

        no_preamp = "Filter 1: ON PK Fc 100 Hz Gain 6.0 dB Q 1.41\n"
        inserted = patch_autoeq_preamp(no_preamp, -6.05)
        self.assertTrue(inserted.startswith('Preamp: -6.05 dB\n'))

        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / 'in.txt'
            p_out = Path(tmp) / 'patched.txt'
            p_in.write_text(AUTOEQ_SAMPLE, encoding='utf-8')
            rc = cli_main(['headroom', str(p_in), '--apply-output', str(p_out)])
            self.assertEqual(rc, 0)
            reloaded = load_filter_file(p_out)
            self.assertTrue(check_sos(reloaded.sections, max_gain=1.0).verified)

    def test_optimize_stage_order_eliminates_interstage_overflow(self):
        # Boost (+12 dB) followed by cut (-14 dB): bad order peaks at +12 dB internally,
        # reversed order stays below 0 dB at every stage.
        boost = Biquad.from_coefficients([4.0, 0.0, 0.0, 0.0, 0.0])
        cut = Biquad.from_coefficients([0.2, 0.0, 0.0, 0.0, 0.0])
        opt = optimize_stage_order([boost, cut])
        self.assertEqual(opt.optimized_order, (1, 0))
        self.assertGreater(opt.original_max_internal_db, 11.9)
        self.assertLess(opt.optimized_max_internal_db, 0.0)
        self.assertGreater(opt.improvement_db, 12.0)

        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / 'bad_order.json'
            p_out = Path(tmp) / 'opt.json'
            p_in.write_text(json.dumps([
                [4.0, 0.0, 0.0, 1.0, 0.0, 0.0],
                [0.2, 0.0, 0.0, 1.0, 0.0, 0.0],
            ]), encoding='utf-8')
            rc = cli_main(['optimize-stages', str(p_in), '--output', str(p_out)])
            self.assertEqual(rc, 0)
            data = json.loads(p_out.read_text(encoding='utf-8'))
            self.assertEqual(data['optimized_order'], [1, 0])
            self.assertGreater(data['improvement_db'], 12.0)

    def test_camilladsp_preamp_patch_and_cli_apply(self):
        patched = patch_camilladsp_preamp(CAMILLA_SAMPLE, -4.52)
        self.assertIn('gain: -4.52', patched)
        self.assertNotIn('gain: -1.5', patched)

        no_gain_yaml = """
filters:
  bass:
    type: Biquad
    parameters:
      type: Peaking
      freq: 100
      gain: 5.0
      q: 1.4
"""
        inserted = patch_camilladsp_preamp(no_gain_yaml, -5.05)
        self.assertIn('dexted_preamp:', inserted)
        self.assertIn('gain: -5.05', inserted)

        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / 'eq.yml'
            p_out = Path(tmp) / 'eq_safe.yml'
            p_in.write_text(CAMILLA_SAMPLE, encoding='utf-8')
            rc = cli_main(['headroom', str(p_in), '--apply-output', str(p_out)])
            self.assertEqual(rc, 0)
            reloaded = load_filter_file(p_out)
            self.assertTrue(check_sos(reloaded.sections, max_gain=1.0).verified)

    def test_export_cmsis_c_header_q31_and_f32_and_cli(self):
        parsed = parse_autoeq_txt(AUTOEQ_SAMPLE, sample_rate_hz=48000.0, apply_preamp=True)
        # With apply_safe_preamp=True and optimize_stages=True, Q31 export must certify under 1.0
        exp_q31 = export_cmsis_c_header(
            parsed.sections,
            fmt='q31',
            symbol='my_headphone_eq',
            max_gain=1.0,
            optimize_stages=True,
            apply_safe_preamp=True,
        )
        self.assertTrue(exp_q31.verified)
        self.assertTrue(exp_q31.stable)
        self.assertGreaterEqual(exp_q31.post_shift, 1)
        self.assertEqual(exp_q31.num_stages, 2)
        self.assertIn('#define MY_HEADPHONE_EQ_NUM_STAGES (2U)', exp_q31.header_text)
        self.assertIn('#define MY_HEADPHONE_EQ_VERIFIED (1)', exp_q31.header_text)
        self.assertIn('static const int32_t my_headphone_eq_coeffs[10]', exp_q31.header_text)
        self.assertEqual(len(exp_q31.coefficients_sha256), 64)

        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / 'preset.txt'
            p_hdr = Path(tmp) / 'eq_filter.h'
            p_in.write_text(AUTOEQ_SAMPLE, encoding='utf-8')
            rc = cli_main([
                'export-cmsis', str(p_in),
                '--fmt', 'f32',
                '--symbol', 'eq_f32',
                '--safe-preamp',
                '--output', str(p_hdr),
            ])
            self.assertEqual(rc, 0)
            hdr = p_hdr.read_text(encoding='utf-8')
            self.assertIn('static const float eq_f32_coeffs[10]', hdr)
            self.assertIn('#define EQ_F32_VERIFIED (1)', hdr)


if __name__ == '__main__':
    unittest.main()
