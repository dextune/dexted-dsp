"""Exhaustive tests for State-Space WCPG (`wcpg/v1`), independent consumer, and bit-true overflow/limit-cycle witnesses."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
from fractions import Fraction
import io
import json
from pathlib import Path
import random
import tempfile
import unittest

from dexted_dsp import (
    Biquad,
    check_sos,
    check_wcpg,
    from_cmsis_q,
    synthesize_fixed_point_witness,
    verify_serialized_certificate,
    verify_wcpg_certificate,
)
from dexted_dsp.certification.wcpg import _simulate_bit_true_sequence, _quantize_coeff_rows
from dexted_dsp.io.cli import main as cli_main


class WcpgAndWitnessTests(unittest.TestCase):
    def test_df1_passes_while_df2_overflows_internal_state_with_exact_witness(self):
        # High-Q notch / lowpass section with overall H-infinity peak < 1.0,
        # yet recursive 1/A(z) peak > 8.0 so DF2 overflows state_w in Q15 while DF1 passes!
        # Quantized exact Q15 coefficients (post_shift = 1 so |a1| = 1.75 fits in Q14):
        # Raw Q15 (shift=1 -> divide by 16384): b0=2048 (0.125), b1=-3584 (-0.21875), b2=2048 (0.125),
        # CMSIS +a1=28672 -> standard a1=-1.75, CMSIS +a2=-13926 -> standard a2=13926/16384=0.8499755859375
        raw_cmsis_q15 = [[2048, 0, -3584, 2048, 28672, -13926]]
        sections = from_cmsis_q(raw_cmsis_q15, fmt='q15', post_shift=1)

        # 1. Confirm transfer-function H-infinity gain is well below 1.0
        tf_res = check_sos(sections, max_gain=0.95)
        self.assertTrue(tf_res.verified)

        # 2. DF1 in Q15 with max_input=0.5 is certified overflow-free across all outputs!
        df1_res = check_wcpg(sections, fmt='q15', topology='df1', post_shift=1, max_input=0.5)
        self.assertTrue(df1_res.verified, df1_res.reason)
        self.assertTrue(df1_res.proof['coefficients_grid_aligned'])

        # 3. DF2 on the EXACT SAME FILTER & max_input=0.5 MUST FAIL because state_w blows up via 1/A(z)!
        df2_res = check_wcpg(sections, fmt='q15', topology='df2', post_shift=1, max_input=0.5)
        self.assertFalse(df2_res.verified)
        self.assertEqual(df2_res.math_status, 'condition_failed')
        self.assertEqual(df2_res.proof['failed_node'], 'state_w')

        # 4. Synthesize concrete bit-true Q15 input sequence witness for DF2 and verify actual overflow!
        wit_rep = synthesize_fixed_point_witness(
            sections, fmt='q15', topology='df2', post_shift=1, max_input=0.5, overflow_mode='saturate'
        )
        self.assertIsNotNone(wit_rep.overflow_witness)
        ov = wit_rep.overflow_witness
        self.assertEqual(ov.stage, 1)
        self.assertEqual(ov.node, 'state_w')
        self.assertTrue(ov.raw_integer_value < -32768 or ov.raw_integer_value > 32767)
        self.assertTrue(all(abs(x) <= 16384 for x in ov.input_samples_int))

        # Replay witness independently through bit-true kernel to confirm exact sample_index & raw value
        q_coeffs = _quantize_coeff_rows(sections, 15, 1)
        replay_ov, _, _ = _simulate_bit_true_sequence(
            q_coeffs,
            ov.input_samples_int,
            frac_bits=15,
            post_shift=1,
            topology='df2',
            quantization='round',
            overflow_mode='saturate',
        )
        self.assertIsNotNone(replay_ov)
        self.assertEqual(replay_ov.sample_index, ov.sample_index)
        self.assertEqual(replay_ov.raw_integer_value, ov.raw_integer_value)

    def test_empirical_soundness_across_df1_df2_df2t_and_error_bounds(self):
        # Certified 2-stage Q15 cascade (exact grid-aligned coefficients, post_shift=0)
        # Choose moderate gains so ALL three topologies (df1, df2, df2t) certify overflow-free at max_input=0.25
        s1 = Biquad.from_coefficients([8192 / 32768, -4096 / 32768, 2048 / 32768, -16384 / 32768, 8192 / 32768])
        s2 = Biquad.from_coefficients([12288 / 32768, 4096 / 32768, 2048 / 32768, 8192 / 32768, 4096 / 32768])
        cascade = (s1, s2)

        rng = random.Random(20261208)
        amp_q15 = 8192  # 0.25 in Q15

        for topo in ('df1', 'df2', 'df2t'):
            for quant in ('round', 'truncate'):
                res = check_wcpg(
                    cascade,
                    fmt='q15',
                    topology=topo,
                    quantization=quant,
                    post_shift=0,
                    max_input=0.25,
                )
                self.assertTrue(res.verified, f'{topo}/{quant} failed: {res.reason}')
                cert = res.proof
                out_node = [n for n in cert['nodes'] if n['stage'] == 2 and n['node'] == 'output'][0]
                certified_total_peak = float(Fraction(out_node['total_peak_rational']))
                certified_err_peak = out_node['error_peak_upper']

                q_coeffs = _quantize_coeff_rows(cascade, 15, 0)

                # Test 20 diverse adversarial & random input sequences of length 128
                for trial in range(20):
                    if trial == 0:
                        seq = [amp_q15] * 128
                    elif trial == 1:
                        seq = [amp_q15 if (i % 2 == 0) else -amp_q15 for i in range(128)]
                    else:
                        seq = [rng.randint(-amp_q15, amp_q15) for _ in range(128)]

                    ov, outs_int, _ = _simulate_bit_true_sequence(
                        q_coeffs,
                        seq,
                        frac_bits=15,
                        post_shift=0,
                        topology=topo,
                        quantization=quant,
                        overflow_mode='saturate',
                    )
                    self.assertIsNone(ov, f'unexpected overflow on certified {topo}/{quant}')

                    # Compare against exact infinite-precision Fraction trajectory!
                    st1_a, st1_b = Fraction(0), Fraction(0)
                    st2_a, st2_b = Fraction(0), Fraction(0)
                    b10, b11, b12, a11, a12 = (Fraction(*c.as_integer_ratio()) for c in s1.coefficients)
                    b20, b21, b22, a21, a22 = (Fraction(*c.as_integer_ratio()) for c in s2.coefficients)
                    for u_i, y_q_int in zip(seq, outs_int):
                        u_q = Fraction(u_i, 32768)
                        y1_id = b10 * u_q + st1_a
                        st1_a, st1_b = b11 * u_q - a11 * y1_id + st1_b, b12 * u_q - a12 * y1_id
                        y2_id = b20 * y1_id + st2_a
                        st2_a, st2_b = b21 * y1_id - a21 * y2_id + st2_b, b22 * y1_id - a22 * y2_id

                        y_fp = Fraction(y_q_int, 32768)
                        self.assertLessEqual(float(abs(y_fp)), certified_total_peak + 1e-15)
                        self.assertLessEqual(float(abs(y_fp - y2_id)), certified_err_peak + 1e-15)

    def test_zero_input_deadband_limit_cycle_witness(self):
        # High-pole-radius resonator in Q15 exhibits classic zero-input deadband limit cycle
        resonator = [[0.05, 0.0, 0.0, 1.0, -1.90, 0.95]]
        rep = synthesize_fixed_point_witness(resonator, fmt='q15', topology='df1', quantization='round')
        self.assertIsNotNone(rep.limit_cycle_witness)
        lc = rep.limit_cycle_witness
        self.assertGreaterEqual(lc.peak_lsb, 1)
        self.assertGreaterEqual(lc.period, 1)
        self.assertEqual(len(lc.cycle_outputs_int), lc.period)

    def test_wcpg_certificate_anti_tampering_and_cli(self):
        sos = [[0.25, -0.125, 0.0625, 1.0, -0.5, 0.125]]
        res = check_wcpg(sos, fmt='q31', topology='df2t', quantization='round', accumulator_guard_bits=4)
        self.assertTrue(res.verified)
        cert = res.proof

        self.assertTrue(
            verify_wcpg_certificate(
                cert, sos, fmt='q31', topology='df2t', quantization='round', accumulator_guard_bits=4
            )
        )
        # Wrong topology / format / quantization / guard bits must all reject
        self.assertFalse(
            verify_wcpg_certificate(
                cert, sos, fmt='q15', topology='df2t', quantization='round', accumulator_guard_bits=4
            )
        )
        self.assertFalse(
            verify_wcpg_certificate(
                cert, sos, fmt='q31', topology='df1', quantization='round', accumulator_guard_bits=4
            )
        )
        self.assertFalse(
            verify_wcpg_certificate(
                cert, sos, fmt='q31', topology='df2t', quantization='truncate', accumulator_guard_bits=4
            )
        )

        # Shrinking pole radius below actual pole modulus must reject
        bad_rad = copy.deepcopy(cert)
        bad_rad['pole_radii_rational'][0] = '1/16'
        self.assertFalse(
            verify_wcpg_certificate(
                bad_rad, sos, fmt='q31', topology='df2t', quantization='round', accumulator_guard_bits=4
            )
        )

        # Understating signal_wcpg_rational or total_peak_rational must reject
        bad_peak = copy.deepcopy(cert)
        bad_peak['nodes'][0]['total_peak_rational'] = '1/1048576'
        self.assertFalse(
            verify_wcpg_certificate(
                bad_peak, sos, fmt='q31', topology='df2t', quantization='round', accumulator_guard_bits=4
            )
        )

        # Serialized envelope verification
        raw = json.dumps(cert).encode('utf-8')
        self.assertTrue(
            verify_serialized_certificate(
                raw, sos, fmt='q31', topology='df2t', quantization='round', accumulator_guard_bits=4
            )
        )
        self.assertFalse(
            verify_serialized_certificate(
                raw, sos, fmt='q31', topology='df2', quantization='round', accumulator_guard_bits=4
            )
        )

        # CLI check-wcpg and verify roundtrip
        req = {'type': 'cascade', 'precision': 'float64', 'sections': [[0.25, -0.125, 0.0625, -0.5, 0.125]]}
        with tempfile.TemporaryDirectory() as tmp:
            in_p = Path(tmp) / 'f.json'
            out_p = Path(tmp) / 'wcpg.json'
            in_p.write_text(json.dumps(req), encoding='utf-8')

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([
                    'check-wcpg', str(in_p),
                    '--fmt', 'q15', '--topology', 'df2t', '--output', str(out_p),
                ])
            self.assertEqual(rc, 0, buf.getvalue())

            buf_v = io.StringIO()
            with redirect_stdout(buf_v):
                rc_v = cli_main([
                    'verify', str(in_p), str(out_p),
                    '--fmt', 'q15', '--topology', 'df2t',
                ])
            self.assertEqual(rc_v, 0, buf_v.getvalue())

            # Mismatched topology on CLI verify must exit 1
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc_bad = cli_main(['verify', str(in_p), str(out_p), '--fmt', 'q15', '--topology', 'df2'])
            self.assertEqual(rc_bad, 1)


if __name__ == '__main__':
    unittest.main()
