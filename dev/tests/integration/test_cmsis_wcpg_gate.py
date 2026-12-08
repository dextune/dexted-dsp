"""Integration tests for WCPG-gated CMSIS-DSP fixed-point C header export."""
from __future__ import annotations

import unittest

from dexted_dsp import Biquad, export_cmsis_c_header


class CmsisWcpgGateTests(unittest.TestCase):
    def test_safe_q15_and_q31_filters_pass_wcpg_gate_and_annotate_header(self):
        # Strictly stable lowpass with ||h||_1 = 2/3 < 1 - 2^-15 (safe at full-scale input).
        safe = [Biquad.from_coefficients((0.25, 0.25, 0.0, -0.25, 0.0))]

        for fmt, sym in (('q15', 'safe_q15'), ('q31', 'safe_q31')):
            res = export_cmsis_c_header(
                safe,
                fmt=fmt,
                symbol=sym,
                max_gain=1.0,
                verify_wcpg=True,
                wcpg_max_input=1.0,
            )
            self.assertTrue(res.verified, res.verification_status)
            self.assertIs(res.wcpg_verified, True)
            self.assertEqual(res.wcpg_status, 'certified')
            self.assertIsNotNone(res.wcpg_max_register_peak)
            self.assertLess(res.wcpg_max_register_peak, 1.0)
            self.assertIsNotNone(res.wcpg_output_error_lsb)
            self.assertGreater(res.wcpg_output_error_lsb, 0.0)
            self.assertIn(f'#define {sym.upper()}_WCPG_VERIFIED (1)', res.header_text)
            self.assertIn('WCPG Non-Overflow:  CERTIFIED_PASS (DF1,', res.header_text)

            data = res.as_dict()
            self.assertIs(data['wcpg_verified'], True)
            self.assertEqual(data['wcpg_status'], 'certified')
            self.assertEqual(data['wcpg_max_register_peak'], res.wcpg_max_register_peak)
            self.assertEqual(data['wcpg_output_error_lsb'], res.wcpg_output_error_lsb)

    def test_h_inf_safe_but_wcpg_overflow_filter_blocks_fail_closed(self):
        # Scaled 1st-order allpass H(z) = 0.9 * (-0.6 + z^-1) / (1 - 0.6 z^-1):
        # Exact H-infinity magnitude is identically 0.9 < 1.0 across all frequencies,
        # yet its time-domain L1 norm is 0.54 + 0.576 / 0.4 = 1.98 > 1 - 2^-15!
        allpass_09 = [Biquad.from_coefficients((-0.54, 0.9, 0.0, -0.6, 0.0))]

        # Without WCPG gate: exact transfer-function H-infinity verification passes.
        transfer_only = export_cmsis_c_header(
            allpass_09,
            fmt='q15',
            symbol='ap_transfer_only',
            max_gain=1.0,
            verify_wcpg=False,
        )
        self.assertTrue(transfer_only.verified)
        self.assertIsNone(transfer_only.wcpg_verified)
        self.assertEqual(transfer_only.wcpg_status, 'not_run')
        self.assertNotIn('_WCPG_VERIFIED', transfer_only.header_text)

        # With WCPG gate at full-scale input (1.0): fails closed with empty C header!
        blocked = export_cmsis_c_header(
            allpass_09,
            fmt='q15',
            symbol='ap_wcpg_blocked',
            max_gain=1.0,
            verify_wcpg=True,
            wcpg_max_input=1.0,
        )
        self.assertFalse(blocked.verified)
        self.assertEqual(blocked.header_text, '')
        self.assertEqual(blocked.verification_status, 'wcpg_overflow_risk')
        self.assertIs(blocked.wcpg_verified, False)
        self.assertEqual(blocked.wcpg_status, 'condition_failed')
        self.assertIsNotNone(blocked.wcpg_max_register_peak)
        self.assertGreater(blocked.wcpg_max_register_peak, 1.0)

        # With reduced input headroom (max_input=0.4 -> peak ~ 0.79 < 1 - 2^-15): passes WCPG!
        scaled_input_ok = export_cmsis_c_header(
            allpass_09,
            fmt='q15',
            symbol='ap_wcpg_ok',
            max_gain=1.0,
            verify_wcpg=True,
            wcpg_max_input=0.4,
        )
        self.assertTrue(scaled_input_ok.verified)
        self.assertIs(scaled_input_ok.wcpg_verified, True)
        self.assertIn('#define AP_WCPG_OK_WCPG_VERIFIED (1)', scaled_input_ok.header_text)

    def test_verify_wcpg_rejects_floating_point_formats_and_bad_types(self):
        safe = [Biquad.from_coefficients((0.25, 0.25, 0.0, -0.25, 0.0))]
        for fmt in ('f32', 'df2t_f32', 'df2t_f64'):
            with self.assertRaises(ValueError):
                export_cmsis_c_header(safe, fmt=fmt, verify_wcpg=True)

        with self.assertRaises(TypeError):
            export_cmsis_c_header(safe, fmt='q15', verify_wcpg='yes')  # type: ignore[arg-type]

    def test_wcpg_quantization_and_guard_bits_options_forward_properly(self):
        safe = [Biquad.from_coefficients((0.25, 0.25, 0.0, -0.25, 0.0))]
        res_trunc = export_cmsis_c_header(
            safe,
            fmt='q15',
            symbol='safe_trunc',
            max_gain=1.0,
            verify_wcpg=True,
            wcpg_quantization='truncate',
            wcpg_accumulator_guard_bits=4,
        )
        self.assertTrue(res_trunc.verified)
        self.assertIs(res_trunc.wcpg_verified, True)
        self.assertIn('#define SAFE_TRUNC_WCPG_VERIFIED (1)', res_trunc.header_text)


if __name__ == '__main__':
    unittest.main()
