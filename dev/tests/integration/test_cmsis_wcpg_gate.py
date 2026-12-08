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
            expected_gb = 33 if fmt == 'q15' else 1
            self.assertIn(f'#define {sym.upper()}_WCPG_ACC_GUARD_BITS ({expected_gb}U)', res.header_text)
            self.assertIn(f'WCPG Non-Overflow:  CERTIFIED_PASS (DF1, truncate, acc_guard={expected_gb}b,', res.header_text)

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

    def test_q31_2_62_partial_sum_accumulator_wraparound_is_caught_fail_closed(self):
        # Construct a Q31 section with postShift=0 (all |coeff| < 1) whose output stays < 0.96,
        # yet whose sequential 5-MAC partial sum |b0|+|b1|+|b2|+|a1|*|y|+|a2|*|y| exceeds 2.0
        # in Arm's 2.62 64-bit Q31 accumulator!
        # H(z) = (0.31 + 0.31 z^-1 + 0.31 z^-2) / (1 + 0.9 z^-1 + 0.5 z^-2)? Let's use an
        # exact low-output FIR/IIR where |y| <= 0.9 and |b0|+|b1|+|b2|+|a1|*y+|a2|*y >= 2.0:
        # b = (0.7, 0.7, 0.7), a = (1, 0, 0) at max_input=1.0 -> partial sum = 2.1 >= 2.0
        # Wait: make output < 0.95 via b=(0.6, 0.0, 0.0), a=(1, 0, 0) is safe;
        # For wraparound with output < 1.0:
        # H(z) = (0.3, 0.3, 0.3) / (1 - 0.6 z^-1 + 0.5 z^-2) -> let's pick exact:
        # b=(0.45, 0.0, 0.45), a=(1, 0.0, 0.75) -> postShift=0, |H|<=0.9/0.25? No:
        # Take b=(0.35, -0.35, 0.35), a=(1, -0.95, 0.6): check partial sum!
        # Even simpler: override acc_guard_bits=0 (limit 1.0) on a filter with output < 0.9
        # and partial sum > 1.0, PLUS test real Q31 2.62 limit (2.0) with a 2-tap + feedback filter:
        # H(z) = (0.3, 0.3, 0.3) / (1 + 0.8 z^-1 + 0.8 z^-2) -> wait: ||h||_1 > 1.
        # Exact H(z) with ||h||_1 < 0.95 and (|b0|+|b1|+|b2|)*1 + (|a1|+|a2|)*||h||_1 > 2.0:
        # Take a1=0.95, a2=0.9 (Schur: |0.9|<1, 1+0.95+0.9>0, 1-0.95+0.9=0.95>0),
        # and b = (0.2, 0.2*0.95, 0.2*0.9) = (0.2, 0.19, 0.18) -> H(z) == 0.2 identically!
        # Then output peak == 0.2 < 1.0, postShift == 0, AND partial MAC sum is:
        # (0.2 + 0.19 + 0.18)*1.0 + (0.95 + 0.9)*0.2 = 0.57 + 0.37 = 0.94.
        # Scale b by 4.5 -> H(z) == 0.9 identically!
        # b = (0.9, 0.855, 0.81), a = (1, 0.95, 0.9) -> postShift == 0 (all |c| < 1),
        # exact output == 0.9 < 1.0, yet MAC partial sum = (0.9+0.855+0.81)*1.0 + (0.95+0.9)*0.9 = 4.23 > 2.0!
        wrap_risk = [Biquad.from_coefficients((0.9, 0.855, 0.81, 0.95, 0.9))]
        blocked = export_cmsis_c_header(
            wrap_risk,
            fmt='q31',
            symbol='q31_wrap',
            max_gain=1.0,
            verify_wcpg=True,
            wcpg_max_input=1.0,
        )
        self.assertFalse(blocked.verified)
        self.assertEqual(blocked.header_text, '')
        self.assertEqual(blocked.verification_status, 'wcpg_accumulator_wraparound_risk')

        # Reducing input headroom to 0.4 keeps partial sum = 4.23 * 0.4 = 1.692 < 2.0 -> PASS!
        safe_headroom = export_cmsis_c_header(
            wrap_risk,
            fmt='q31',
            symbol='q31_wrap_safe',
            max_gain=1.0,
            verify_wcpg=True,
            wcpg_max_input=0.4,
        )
        self.assertTrue(safe_headroom.verified)
        self.assertIn('#define Q31_WRAP_SAFE_WCPG_ACC_GUARD_BITS (1U)', safe_headroom.header_text)


if __name__ == '__main__':
    unittest.main()
