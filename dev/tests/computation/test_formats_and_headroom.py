"""Unit tests for practical DSP format parsers, headroom calculation, inter-stage checks, and BIBO L1 bounds."""
from __future__ import annotations

import json
from fractions import Fraction
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import (
    Biquad,
    bibo_l1_bound,
    check_sos,
    compute_headroom,
    export_cmsis_c_header,
    from_cmsis_float,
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
devices:
  samplerate: 44100
  chunksize: 64
  capture: {type: Stdin, channels: 2, format: FLOAT64LE}
  playback: {type: Stdout, channels: 2, format: FLOAT64LE}
pipeline:
  - type: Filter
    names: [preamp, bass_boost, free_stage]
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

    @unittest.skipUnless(find_spec('yaml'), 'requires camilladsp extra')
    def test_camilladsp_yaml_parse(self):
        parsed = parse_camilladsp_yaml(CAMILLA_SAMPLE, sample_rate_hz=44100.0)
        self.assertEqual(parsed.format, 'camilladsp')
        self.assertEqual(len(parsed.sections), 3)
        self.assertEqual(parsed.preamp_db, -1.5)
        self.assertEqual(parsed.sample_rate_hz, 44100)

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

    @unittest.skipUnless(find_spec('yaml'), 'requires camilladsp extra')
    def test_camilladsp_preamp_patch_and_cli_apply(self):
        patched = patch_camilladsp_preamp(CAMILLA_SAMPLE, -4.52)
        self.assertIn('gain: -4.52', patched)
        self.assertIn('gain: -1.5', patched)
        self.assertIn('dexted_preamp:', patched)
        self.assertAlmostEqual(parse_camilladsp_yaml(patched).preamp_db, -6.02)
        with self.assertRaisesRegex(ValueError, 'complete pipeline'):
            patch_camilladsp_preamp('filters: {}', -5.05)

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
        # This test covers the transfer-only preparation and output format.
        exp_q31 = export_cmsis_c_header(
            parsed.sections,
            fmt='q31',
            symbol='my_headphone_eq',
            verification_level='transfer_only',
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
        self.assertIn('static const q31_t my_headphone_eq_coeffs[10]', exp_q31.header_text)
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
            self.assertIn('static const float32_t eq_f32_coeffs[10]', hdr)
            self.assertIn('#define EQ_F32_VERIFIED (1)', hdr)

    def test_exact_bibo_repeated_poles_in_cascade(self):
        r = Fraction(63, 64)
        section = Biquad.from_coefficients([1, 0, 0, -2*r, r*r])
        for count in (1, 2, 4):
            exact_l1 = 1 / (1 - r) ** (2 * count)
            for samples in (1, 64, 256):
                with self.subTest(count=count, samples=samples):
                    result = bibo_l1_bound([section] * count, max_samples=samples)
                    self.assertLessEqual(Fraction(result.l1_lower), exact_l1)
                    self.assertGreaterEqual(Fraction(result.l1_upper), exact_l1)
        with self.assertRaisesRegex(ValueError, 'Schur'):
            bibo_l1_bound([Biquad.from_coefficients([1, 0, 0, -2, 1])])

    def test_exact_bibo_fir_and_close_to_unit_pole(self):
        a = Biquad.from_coefficients([0.125, -0.25, 0.5, 0, 0])
        b = Biquad.from_coefficients([-0.5, -0.25, 0.125, 0, 0])
        result = bibo_l1_bound([a, b], max_samples=5)
        taps = [sum(Fraction(a.b[i]) * Fraction(b.b[k-i])
                    for i in range(3) if 0 <= k-i < 3) for k in range(5)]
        self.assertEqual(result.l1_upper, sum(map(abs, taps)))
        self.assertEqual(result.l1_lower, result.l1_upper)
        near = Biquad.from_coefficients([1, 0, 0, -1, 2.0 ** -100])
        self.assertGreaterEqual(bibo_l1_bound([near], max_samples=2).l1_upper, 2.0 ** 100)

    def test_autoeq_rejects_unknown_or_partially_parsed_lines(self):
        for line in ('GraphicEQ: 20 3', 'Include: another.txt', 'Channel: R',
                     'Preamp: 0 dB', 'Filter 6: ON PK Fc 100 Hz Gain 3 dB BW Oct 1',
                     'Filter 7: ON unsupported Fc 100 Hz'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                parse_autoeq_txt(AUTOEQ_SAMPLE + line)
        parse_autoeq_txt(AUTOEQ_SAMPLE + 'Filter 7: OFF unsupported # disabled')

    @unittest.skipUnless(find_spec('yaml'), 'requires camilladsp extra')
    def test_camilla_channels_order_and_signed_gain(self):
        extra = CAMILLA_SAMPLE.replace(
            'names: [preamp, bass_boost, free_stage]',
            'channels: [0]\n    names: [free_stage, polarity, free_stage]\n'
            '  - {type: Filter, names: [absent], bypassed: true}\n'
            '  - {type: Filter, channels: [1], names: [preamp]}',
        ) + '  polarity: {type: Gain, parameters: {gain: 0.5, scale: linear, inverted: true}}\n'
        with self.assertRaisesRegex(ValueError, 'different pipelines'):
            parse_camilladsp_yaml(extra)
        left = parse_camilladsp_yaml(extra, channel=0)
        self.assertEqual(left.sections[0], left.sections[2])
        self.assertEqual(left.sections[1].b[0], -0.5)
        self.assertEqual(len(parse_camilladsp_yaml(extra, channel=1).sections), 1)
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            parse_camilladsp_yaml(extra, channel=0, sample_rate_hz=48000)
        with self.assertRaisesRegex(ValueError, 'unique strings'):
            parse_camilladsp_yaml(CAMILLA_SAMPLE + 'filters: {}\n')
        with self.assertRaisesRegex(ValueError, 'unsupported'):
            parse_camilladsp_yaml(CAMILLA_SAMPLE.replace('    names: [preamp, bass_boost, free_stage]',
                                                          '    names: [unknown]').replace('type: Filter', 'type: Mixer'))

    def test_cmsis_rejects_unverified_output_and_fixed_point_clipping(self):
        unity = Biquad.from_coefficients([1, 0, 0, 0, 0])
        result = export_cmsis_c_header([unity], fmt='q15')
        self.assertFalse(result.verified)
        self.assertEqual(result.header_text, '')
        self.assertEqual(result.raw_coefficients, ((16384, 0, 0, 0, 0, 0),))
        with self.assertRaisesRegex(ValueError, 'cannot be represented'):
            export_cmsis_c_header([unity], fmt='q15', post_shift=0)
        with self.assertRaisesRegex(ValueError, 'padding'):
            from_cmsis_q([[16384, 1, 0, 0, 0, 0]], fmt='q15')
        with self.assertRaises(ValueError):
            from_cmsis_q([[32768, 0, 0, 0, 0]], fmt='q15')
        with self.assertRaisesRegex(ValueError, 'does not use'):
            export_cmsis_c_header([unity], fmt='f32', post_shift=1)
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / 'unity.json'
            header_path = Path(tmp) / 'unity.h'
            input_path.write_text('[[1, 0, 0, 0, 0]]', encoding='utf-8')
            self.assertEqual(cli_main(['export-cmsis', str(input_path), '--output', str(header_path)]), 1)
            self.assertFalse(header_path.exists())
            header_path.write_text('previous good header', encoding='utf-8')
            self.assertEqual(cli_main(['export-cmsis', str(input_path), '--output', str(header_path)]), 1)
            self.assertEqual(header_path.read_text(), 'previous good header')

    def test_apply_keeps_destination_on_independent_verification_failure(self):
        from unittest.mock import patch
        from dexted_dsp.certification.gate import CheckResult

        rejected = CheckResult('unknown', 'completed', 'not_run', '', None, 'test rejection')
        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / 'preset.txt'
            output_path = Path(tmp) / 'config.txt'
            input_path.write_text(AUTOEQ_SAMPLE, encoding='utf-8')
            output_path.write_text('previous verified config', encoding='utf-8')
            with patch('dexted_dsp.certification.gate.check_sos', return_value=rejected) as verify:
                self.assertEqual(cli_main(['headroom', str(input_path), '--apply-output', str(output_path)]), 3)
            self.assertEqual(verify.call_count, 2)
            self.assertEqual(output_path.read_text(), 'previous verified config')
            self.assertEqual(input_path.read_text(), AUTOEQ_SAMPLE)

    def test_cmsis_df2t_f32_and_f64_export_and_roundtrip(self):
        parsed = parse_autoeq_txt(AUTOEQ_SAMPLE, sample_rate_hz=48000.0, apply_preamp=True)
        exp_df1 = export_cmsis_c_header(
            parsed.sections, fmt='f32', symbol='eq_df1', max_gain=1.0, apply_safe_preamp=True
        )
        exp_df2t_32 = export_cmsis_c_header(
            parsed.sections, fmt='df2t_f32', symbol='eq_df2t', max_gain=1.0, apply_safe_preamp=True
        )
        exp_df2t_64 = export_cmsis_c_header(
            parsed.sections, fmt='df2t_f64', symbol='eq_df2t64', max_gain=1.0, apply_safe_preamp=True
        )
        self.assertTrue(exp_df1.verified and exp_df2t_32.verified and exp_df2t_64.verified)
        # Domain separation between DF1 F32 and DF2T F32 digests
        self.assertNotEqual(exp_df1.coefficients_sha256, exp_df2t_32.coefficients_sha256)
        self.assertIn('#define EQ_DF1_STATE_LEN (8U)', exp_df1.header_text)
        self.assertIn('#define EQ_DF2T_STATE_LEN (4U)', exp_df2t_32.header_text)
        self.assertIn('arm_biquad_cascade_df2T_init_f32', exp_df2t_32.header_text)
        self.assertIn('#define EQ_DF2T64_STATE_LEN (4U)', exp_df2t_64.header_text)
        self.assertIn('static const float64_t eq_df2t64_coeffs[10]', exp_df2t_64.header_text)
        self.assertIn('arm_biquad_cascade_df2T_init_f64', exp_df2t_64.header_text)

        decoded_32 = from_cmsis_float(exp_df2t_32.raw_coefficients, fmt='df2t_f32')
        decoded_64 = from_cmsis_float(exp_df2t_64.raw_coefficients, fmt='df2t_f64')
        self.assertEqual(decoded_32, exp_df2t_32.quantized_sections)
        self.assertEqual(decoded_64, exp_df2t_64.quantized_sections)

        with self.assertRaisesRegex(ValueError, 'does not use post_shift'):
            export_cmsis_c_header(parsed.sections, fmt='df2t_f32', post_shift=1)
        with self.assertRaisesRegex(ValueError, '5 coefficients'):
            from_cmsis_float([[0.5, 0.0, 0.0, 0.0]], fmt='df2t_f32')

    def test_rew_metadata_none_slots_and_extended_rbj_types(self):
        rew_text = """Filter Settings file
Room EQ V5.31.3
Dated: 2026-12-06
Notes: Subwoofer and phase alignment
Equaliser: Generic
Preamp: -4.0 dB
Filter  1: ON  PEQ      Fc    32.0 Hz  Gain  -6.0 dB  Q  6.00
Filter  2: ON  NO       Fc    60.0 Hz  Q 10.00
Filter  3: ON  AP       Fc  1,000 Hz  Q  0.7071
Filter  4: ON  BP       Fc  2,500 Hz  Q  2.00
Filter  5: ON  None
"""
        parsed = parse_autoeq_txt(rew_text, sample_rate_hz=48000.0, apply_preamp=True)
        self.assertEqual(len(parsed.sections), 4)
        self.assertTrue(check_sos(parsed.sections, max_gain=1.0).verified)

        # Standalone Allpass has exact unity magnitude everywhere: < 1.0 fails, < 1.0001 certifies
        ap_only = parse_autoeq_txt('Filter 1: ON AP Fc 1000 Hz Q 1.2', sample_rate_hz=48000.0).sections
        self.assertFalse(check_sos(ap_only, max_gain=1.0).verified)
        self.assertTrue(check_sos(ap_only, max_gain=1.0001).verified)
        with self.assertRaises(ValueError):
            parse_autoeq_txt('Filter 1: ON AP Fc 1000 Hz', sample_rate_hz=48000.0)


if __name__ == '__main__':
    unittest.main()
