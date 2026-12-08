"""Exhaustive unit, simulation, and tamper tests for FDN and time-varying TPT-SVF."""
from __future__ import annotations

import copy
from fractions import Fraction
import math
import random
import unittest

from dexted_dsp.certification.fdn import (
    SCHEMA as FDN_SCHEMA,
    certify_fdn,
    check_fdn,
)
from dexted_dsp.certification.tv_svf import (
    METHOD_BOX,
    SCHEMA as TV_SVF_SCHEMA,
    SCOPE_BOX,
    _box_digest,
    _build_q00_and_detq_polys,
    _quadtree_certify_p,
    certify_tv_svf_box,
    certify_tv_svf_trajectory,
    check_tv_svf_box,
    check_tv_svf_trajectory,
    svf_state_matrix,
)
from dexted_dsp.certification.verify_fdn import verify_fdn_certificate
from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate
from dexted_dsp.filters.model import Biquad


def _first_order_lowpass_biquad(alpha: float, gain: float) -> Biquad:
    """Stable 1-pole absorption filter H(z) = gain * (1 - alpha) / (1 - alpha * z^-1)."""
    b0 = gain * (1.0 - alpha)
    return Biquad((b0, 0.0, 0.0), (1.0, -alpha, 0.0))


def _hadamard_4x4() -> list[list[float]]:
    return [
        [0.5, 0.5, 0.5, 0.5],
        [0.5, -0.5, 0.5, -0.5],
        [0.5, 0.5, -0.5, -0.5],
        [0.5, -0.5, -0.5, 0.5],
    ]


def _householder_4x4() -> list[list[float]]:
    # H = I - 2 * v v^T / (v^T v) with v = [1, 1, 1, 1], exact binary64 entries (+/- 0.5)
    return [
        [0.5, -0.5, -0.5, -0.5],
        [-0.5, 0.5, -0.5, -0.5],
        [-0.5, -0.5, 0.5, -0.5],
        [-0.5, -0.5, -0.5, 0.5],
    ]


class TestFDNCertification(unittest.TestCase):
    def test_hadamard_4x4_exact_orthogonal(self) -> None:
        u = _hadamard_4x4()
        channels = [
            [_first_order_lowpass_biquad(0.2, 0.92)],
            [_first_order_lowpass_biquad(0.35, 0.90)],
            [_first_order_lowpass_biquad(0.5, 0.88)],
            [_first_order_lowpass_biquad(0.6, 0.85)],
        ]
        res = check_fdn(u, channels)
        self.assertTrue(res.verified, res.summary())
        self.assertEqual(res.math_status, 'certified')
        self.assertEqual(res.proof_status, 'valid')
        self.assertFalse(res.deployment_allowed)
        cert = res.proof
        assert cert is not None
        self.assertEqual(cert['schema'], FDN_SCHEMA)
        self.assertEqual(cert['gamma_u_rational'], '1/1')
        self.assertEqual(cert['ldl_d'], ['0/1', '0/1', '0/1', '0/1'])
        self.assertEqual(
            cert['ldl_l'],
            [
                ['1/1', '0/1', '0/1', '0/1'],
                ['0/1', '1/1', '0/1', '0/1'],
                ['0/1', '0/1', '1/1', '0/1'],
                ['0/1', '0/1', '0/1', '1/1'],
            ],
        )
        self.assertTrue(verify_fdn_certificate(cert, u, channels))

    def test_householder_and_permutation_exact_orthogonal(self) -> None:
        h = _householder_4x4()
        ch = [[_first_order_lowpass_biquad(0.3, 0.95)] for _ in range(4)]
        res = check_fdn(h, ch)
        self.assertTrue(res.verified, res.summary())
        assert res.proof is not None
        self.assertEqual(res.proof['gamma_u_rational'], '1/1')
        self.assertEqual(res.proof['ldl_d'], ['0/1', '0/1', '0/1', '0/1'])

        perm = [
            [0.0, 1.0, 0.0],
            [0.0, 0.0, -1.0],
            [1.0, 0.0, 0.0],
        ]
        ch3 = [[_first_order_lowpass_biquad(0.25, 0.9)] for _ in range(3)]
        res_p = check_fdn(perm, ch3)
        self.assertTrue(res_p.verified, res_p.summary())
        assert res_p.proof is not None
        self.assertEqual(res_p.proof['gamma_u_rational'], '1/1')
        self.assertEqual(res_p.proof['ldl_d'], ['0/1', '0/1', '0/1'])

    def test_perturbed_non_orthogonal_fdn_compensated_by_absorption(self) -> None:
        # Perturb Hadamard so ||U||_2 > 1 (around ~1.14), compensated by absorption gain ~0.82 < 1/1.14
        u = [
            [0.56, 0.52, 0.49, 0.51],
            [0.48, -0.53, 0.50, -0.47],
            [0.51, 0.49, -0.54, -0.48],
            [0.52, -0.48, -0.51, 0.55],
        ]
        channels = [
            [_first_order_lowpass_biquad(0.25, 0.80)],
            [_first_order_lowpass_biquad(0.40, 0.78), _first_order_lowpass_biquad(0.15, 0.95)],
            [_first_order_lowpass_biquad(0.30, 0.81)],
            [_first_order_lowpass_biquad(0.50, 0.79)],
        ]
        res = check_fdn(u, channels)
        self.assertTrue(res.verified, res.summary())
        assert res.proof is not None
        gamma_u = Fraction(res.proof['gamma_u_rational'])
        self.assertGreater(gamma_u, Fraction(1, 1))
        self.assertLess(gamma_u, Fraction(6, 5))
        # Verify strictly nonnegative D entries and exact small-gain product <= 1
        for d_tok in res.proof['ldl_d']:
            self.assertGreaterEqual(Fraction(d_tok), 0)
        for ch_entry in res.proof['channels']:
            gi = float.fromhex(ch_entry['max_gain_hex'])
            self.assertLessEqual(gamma_u * Fraction(*gi.as_integer_ratio()), 1)

    def test_unstable_fdn_rejected_small_gain_and_non_schur(self) -> None:
        u = _hadamard_4x4()
        # Channel 2 has DC gain 1.02 >= 1 / gamma_U = 1
        channels_hot = [
            [_first_order_lowpass_biquad(0.2, 0.9)],
            [_first_order_lowpass_biquad(0.2, 0.9)],
            [_first_order_lowpass_biquad(0.2, 1.02)],
            [_first_order_lowpass_biquad(0.2, 0.9)],
        ]
        res_hot = check_fdn(u, channels_hot)
        self.assertFalse(res_hot.verified)
        self.assertEqual(res_hot.math_status, 'condition_failed')
        self.assertEqual(res_hot.proof['failed_channel'], 2)

        # Perturbed U with ||U||_2 > 1.05 and channel gain 0.98 -> ||U||_2 * 0.98 > 1
        u_hot = [[1.1 * v for v in row] for row in u]
        channels_border = [[_first_order_lowpass_biquad(0.2, 0.95)] for _ in range(4)]
        res_b = check_fdn(u_hot, channels_border)
        self.assertFalse(res_b.verified)
        self.assertEqual(res_b.math_status, 'condition_failed')

        # Non-Schur denominator (pole at z = 1.05) on channel 1
        unstable_bq = Biquad((0.1, 0.0, 0.0), (1.0, -1.05, 0.0))
        channels_bad = [
            [_first_order_lowpass_biquad(0.2, 0.8)],
            [unstable_bq],
            [_first_order_lowpass_biquad(0.2, 0.8)],
            [_first_order_lowpass_biquad(0.2, 0.8)],
        ]
        res_bad = check_fdn(u, channels_bad)
        self.assertFalse(res_bad.verified)
        self.assertEqual(res_bad.math_status, 'denominator_not_schur')
        self.assertEqual(res_bad.proof['failed_channel'], 1)

    def test_zero_matrix_and_float32_and_budget_fail_closed(self) -> None:
        # Zero mixing matrix with high-gain stable channel still certifies (loop gain = 0)
        u_zero = [[0.0, 0.0], [0.0, 0.0]]
        ch_high = [
            [_first_order_lowpass_biquad(0.2, 5.0)],
            [_first_order_lowpass_biquad(0.3, 2000.0)],
        ]
        res_z = check_fdn(u_zero, ch_high)
        self.assertTrue(res_z.verified, res_z.summary())

        # float32 precision with raw SOS rows
        u2 = [[0.5, 0.5], [0.5, -0.5]]
        raw_sos = [
            [[0.5, 0.0, 0.0, 1.0, -0.25, 0.0]],
            [[0.5, 0.0, 0.0, 1.0, -0.25, 0.0]],
        ]
        res_f32 = check_fdn(u2, raw_sos, precision='float32')
        self.assertTrue(res_f32.verified, res_f32.summary())

        # Exhausting max_depth=0 on a resonant filter whose Bernstein root bound is loose -> unknown
        resonant = Biquad((0.05, 0.0, -0.05), (1.0, -1.6, 0.9))
        res_unk = check_fdn(u2, [[resonant], [resonant]], max_depth=0, max_nodes=1)
        self.assertFalse(res_unk.verified)
        self.assertEqual(res_unk.math_status, 'unknown')

    def test_fdn_16x16_hadamard_and_8x8_perturbed(self) -> None:
        def sylvester(size: int) -> list[list[float]]:
            if size == 1:
                return [[1.0]]
            half = sylvester(size // 2)
            return [r + r for r in half] + [r + [-x for x in r] for r in half]

        h16 = [[x * 0.25 for x in row] for row in sylvester(16)]
        ch16 = [[_first_order_lowpass_biquad(0.5, 0.9)] for _ in range(16)]
        res16 = check_fdn(h16, ch16)
        self.assertTrue(res16.verified, res16.summary())
        assert res16.proof is not None
        self.assertEqual(res16.proof['gamma_u_rational'], '1/1')
        self.assertEqual(res16.proof['ldl_d'], ['0/1'] * 16)

        h8 = [[x / math.sqrt(8.0) for x in row] for row in sylvester(8)]
        h8[0][1] += 0.03
        h8[3][5] -= 0.02
        ch8 = [[_first_order_lowpass_biquad(0.5, 0.8)] for _ in range(8)]
        res8 = check_fdn(h8, ch8)
        self.assertTrue(res8.verified, res8.summary())
        assert res8.proof is not None
        self.assertGreater(Fraction(res8.proof['gamma_u_rational']), 1)

    def test_fdn_tamper_resistance(self) -> None:
        u = [
            [0.52, 0.48, 0.49, 0.50],
            [0.49, -0.51, 0.50, -0.49],
            [0.50, 0.49, -0.52, -0.48],
            [0.48, -0.50, -0.49, 0.51],
        ]
        channels = [[_first_order_lowpass_biquad(0.25, 0.85)] for _ in range(4)]
        cert = certify_fdn(u, channels)
        self.assertEqual(cert['status'], 'certified')
        self.assertTrue(verify_fdn_certificate(cert, u, channels))

        # 1. Tamper L lower entry
        t = copy.deepcopy(cert)
        t['ldl_l'][1][0] = '1/2'
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 2. Tamper L diagonal away from 1
        t = copy.deepcopy(cert)
        t['ldl_l'][0][0] = '2/1'
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 3. Tamper L upper triangle non-zero
        t = copy.deepcopy(cert)
        t['ldl_l'][0][1] = '1/100'
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 4. Tamper D negative
        t = copy.deepcopy(cert)
        t['ldl_d'][0] = '-1/100'
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 5. Tamper gamma_u_rational
        t = copy.deepcopy(cert)
        t['gamma_u_rational'] = '1/1'
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 6. Tamper embedded channel proof (drop a cover leaf or swap max_gain_hex)
        t = copy.deepcopy(cert)
        t['channels'][0]['proof']['cover'] = []
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        t = copy.deepcopy(cert)
        t['channels'][0]['max_gain_hex'] = (2.0).hex()
        self.assertFalse(verify_fdn_certificate(t, u, channels))

        # 7. Signed-zero hex binding (-0.0 vs +0.0) in mixing_matrix
        u_pos0 = [[0.0, 1.0], [1.0, 0.0]]
        u_neg0 = [[-0.0, 1.0], [1.0, 0.0]]
        ch2 = [[_first_order_lowpass_biquad(0.2, 0.8)] for _ in range(2)]
        cert_pos0 = certify_fdn(u_pos0, ch2)
        self.assertTrue(verify_fdn_certificate(cert_pos0, u_pos0, ch2))
        self.assertFalse(verify_fdn_certificate(cert_pos0, u_neg0, ch2))

        t_neg = copy.deepcopy(cert_pos0)
        t_neg['mixing_matrix_hex'][0][0] = (-0.0).hex()
        self.assertFalse(verify_fdn_certificate(t_neg, u_pos0, ch2))


class TestTVSVFCertification(unittest.TestCase):
    def test_cytomic_svf_passivity_identity_and_horizon1_vs_horizon2(self) -> None:
        # Exact rank-1 passivity identity: I - A^T A == (4 g k / d^2) [1, -g]^T [1, -g]
        for g_val, k_val in ((0.25, 0.75), (0.5, 0.5), (1.25, 0.25), (0.125, 1.5)):
            g = Fraction(g_val)
            k = Fraction(k_val)
            a = svf_state_matrix(g, k, exact=True)
            d = 1 + g * g + g * k
            # Compute I - A^T A
            r00 = 1 - (a[0][0] * a[0][0] + a[1][0] * a[1][0])
            r01 = -(a[0][0] * a[0][1] + a[1][0] * a[1][1])
            r11 = 1 - (a[0][1] * a[0][1] + a[1][1] * a[1][1])
            factor = (4 * g * k) / (d * d)
            self.assertEqual(r00, factor)
            self.assertEqual(r01, -factor * g)
            self.assertEqual(r11, factor * g * g)
            # Rank-1 determinant is identically zero => ||A||_2 == 1
            self.assertEqual(r00 * r11 - r01 * r01, 0)

        # Because ||A(g, k)||_2 == 1, horizon=1 MUST fail for any max_contraction < 1,
        # while horizon=2 PASSES!
        traj = [(0.3, 0.7), (0.35, 0.7), (0.4, 0.7), (0.35, 0.7)]
        res1 = check_tv_svf_trajectory(traj, horizon=1, max_contraction=0.999999)
        self.assertFalse(res1.verified)
        self.assertEqual(res1.math_status, 'condition_failed')
        self.assertEqual(res1.proof['failed_window'], 0)

        res2 = check_tv_svf_trajectory(traj, horizon=2, max_contraction=0.999999)
        self.assertTrue(res2.verified, res2.summary())
        assert res2.proof is not None
        self.assertEqual(res2.proof['schema'], TV_SVF_SCHEMA)
        self.assertEqual(res2.proof['mode'], 'trajectory')

    def test_modulated_lfo_cutoff_sweep_trajectory(self) -> None:
        fs = 48_000.0
        n_steps = 96
        k_val = 0.7071067811865476  # Butterworth Q = 1/sqrt(2)
        trajectory = []
        for n in range(n_steps):
            fc = 2000.0 + 1500.0 * math.sin(2.0 * math.pi * n / 32.0)
            g = math.tan(math.pi * fc / fs)
            trajectory.append((g, k_val))

        res = check_tv_svf_trajectory(trajectory, horizon=2, max_contraction=0.9999)
        self.assertTrue(res.verified, res.summary())
        assert res.proof is not None
        self.assertEqual(res.proof['step_count'], n_steps)
        self.assertEqual(res.proof['window_count'], n_steps - 1)
        self.assertTrue(
            verify_tv_svf_certificate(res.proof, trajectory, horizon=2, max_contraction=0.9999)
        )

    def test_explicit_matrix_trajectory_stable_unstable_and_tamper(self) -> None:
        stable_mats = [
            [[0.6, 0.1], [-0.1, 0.6]],
            [[0.5, -0.2], [0.2, 0.5]],
            [[0.4, 0.0], [0.0, 0.4]],
            [[0.5, 0.1], [-0.1, 0.5]],
        ]
        res = check_tv_svf_trajectory(
            stable_mats, horizon=2, max_contraction=0.9, input_kind='matrices'
        )
        self.assertTrue(res.verified, res.summary())
        assert res.proof is not None
        self.assertTrue(
            verify_tv_svf_certificate(
                res.proof, stable_mats, horizon=2, max_contraction=0.9, input_kind='matrices'
            )
        )

        # Signed-zero tamper on explicit matrices
        mats_neg0 = copy.deepcopy(stable_mats)
        mats_neg0[2][0][1] = -0.0
        self.assertFalse(
            verify_tv_svf_certificate(
                res.proof, mats_neg0, horizon=2, max_contraction=0.9, input_kind='matrices'
            )
        )

        # Inject unstable matrix at index 2 -> windows containing index 2 fail
        unstable_mats = copy.deepcopy(stable_mats)
        unstable_mats[2] = [[2.0, 0.0], [0.0, 2.0]]
        res_bad = check_tv_svf_trajectory(
            unstable_mats, horizon=2, max_contraction=0.9, input_kind='matrices'
        )
        self.assertFalse(res_bad.verified)
        self.assertEqual(res_bad.math_status, 'condition_failed')
        self.assertEqual(res_bad.proof['failed_window'], 1)

    def test_parameter_box_common_lyapunov_and_500_step_simulation(self) -> None:
        g_min, g_max = 0.1, 0.6
        k_min, k_max = 0.5, 1.4
        rho = 0.999

        res = check_tv_svf_box(
            g_min, g_max, k_min, k_max, contraction=rho, max_depth=8, max_nodes=4096
        )
        self.assertTrue(res.verified, res.summary())
        cert = res.proof
        assert cert is not None
        self.assertEqual(cert['schema'], TV_SVF_SCHEMA)
        self.assertEqual(cert['mode'], 'parameter_box')
        self.assertTrue(
            verify_tv_svf_certificate(
                cert, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # Extract certified rational Lyapunov matrix P and run 500-step arbitrary-rate simulation
        p11 = Fraction(cert['lyapunov_p']['p11'])
        p12 = Fraction(cert['lyapunov_p']['p12'])
        p22 = Fraction(cert['lyapunov_p']['p22'])
        self.assertGreater(p11, 0)
        self.assertGreater(p11 * p22 - p12 * p12, 0)

        p11_f, p12_f, p22_f = float(p11), float(p12), float(p22)
        rho2_f = rho * rho
        rng = random.Random(20261208)
        x0, x1 = 1.0, -0.75
        v_prev = p11_f * x0 * x0 + 2.0 * p12_f * x0 * x1 + p22_f * x1 * x1

        for _ in range(500):
            # Arbitrarily jump to corners or random interior points each sample
            if rng.random() < 0.35:
                g = rng.choice((g_min, g_max))
                k = rng.choice((k_min, k_max))
            else:
                g = rng.uniform(g_min, g_max)
                k = rng.uniform(k_min, k_max)
            a = svf_state_matrix(g, k)
            nx0 = a[0][0] * x0 + a[0][1] * x1
            nx1 = a[1][0] * x0 + a[1][1] * x1
            v_next = p11_f * nx0 * nx0 + 2.0 * p12_f * nx0 * nx1 + p22_f * nx1 * nx1
            self.assertLessEqual(v_next, rho2_f * v_prev + 1e-15 * v_prev)
            x0, x1 = nx0, nx1
            v_prev = v_next

        # State energy must have decayed exponentially over 500 arbitrary steps
        self.assertLess(v_prev, 0.5)

    def test_parameter_box_edge_cases_and_tamper_resistance(self) -> None:
        # Degenerate point box (g_min == g_max, k_min == k_max)
        res_pt = check_tv_svf_box(0.3, 0.3, 0.8, 0.8, contraction=0.95)
        self.assertTrue(res_pt.verified, res_pt.summary())

        # Impossible contraction tighter than spectral radius -> condition_failed
        res_fail = check_tv_svf_box(0.1, 0.5, 0.2, 0.4, contraction=0.5)
        self.assertFalse(res_fail.verified)
        self.assertEqual(res_fail.math_status, 'condition_failed')

        # Tight uncertifiable box returns fail-closed unknown (never false pass)
        res_unk = check_tv_svf_box(0.05, 4.0, 0.2, 1.5, contraction=0.9902, max_depth=4, max_nodes=256)
        self.assertFalse(res_unk.verified)
        self.assertEqual(res_unk.math_status, 'unknown')

        # Exercise genuine mixed-depth multi-leaf quadtree subdivision (depth=0 fails, depth=6 passes with 7 leaves)
        g0_f, g1_f, k0_f, k1_f, rho_f = 0.05, 5.0, 0.2, 2.0, 0.9999
        g0_r, g1_r, k0_r, k1_r, rho_r = (
            Fraction(*x.as_integer_ratio()) for x in (g0_f, g1_f, k0_f, k1_f, rho_f)
        )
        p12_q, p22_q = Fraction(1, 10), Fraction(23, 20)
        q00_p, detq_p = _build_q00_and_detq_polys(Fraction(1), p12_q, p22_q, rho_r)
        st0, _ = _quadtree_certify_p(
            q00_p, detq_p, g0_r, g1_r - g0_r, k0_r, k1_r - k0_r, max_depth=0, max_nodes=1
        )
        self.assertEqual(st0, 'unknown')
        st6, info6 = _quadtree_certify_p(
            q00_p, detq_p, g0_r, g1_r - g0_r, k0_r, k1_r - k0_r, max_depth=6, max_nodes=4096
        )
        self.assertEqual(st6, 'certified')
        self.assertGreater(len(info6['cover']), 4)
        self.assertGreaterEqual(info6['max_depth'], 2)
        multi_cert = {
            'schema': TV_SVF_SCHEMA,
            'method': METHOD_BOX,
            'mode': 'parameter_box',
            'status': 'certified',
            'certified': True,
            'strict': True,
            'box_hex': {
                'g_min': g0_f.hex(),
                'g_max': g1_f.hex(),
                'k_min': k0_f.hex(),
                'k_max': k1_f.hex(),
            },
            'contraction_hex': rho_f.hex(),
            'lyapunov_p': {
                'p11': '1/1',
                'p12': f'{p12_q.numerator}/{p12_q.denominator}',
                'p22': f'{p22_q.numerator}/{p22_q.denominator}',
            },
            'nodes': info6['nodes'],
            'max_depth': info6['max_depth'],
            'cover': info6['cover'],
            'input_digest': _box_digest(g0_f, g1_f, k0_f, k1_f, rho_f),
            'scope': SCOPE_BOX,
        }
        self.assertTrue(
            verify_tv_svf_certificate(
                multi_cert, g_min=g0_f, g_max=g1_f, k_min=k0_f, k_max=k1_f, contraction=rho_f
            )
        )

        # Dropping any leaf from the mixed-depth quadtree must fail verification
        t_drop = copy.deepcopy(multi_cert)
        t_drop['cover'].pop()
        self.assertFalse(
            verify_tv_svf_certificate(
                t_drop, g_min=g0_f, g_max=g1_f, k_min=k0_f, k_max=k1_f, contraction=rho_f
            )
        )

        # Build a standard certified box for remaining tamper tests
        g_min, g_max, k_min, k_max, rho = 0.08, 0.9, 0.4, 1.6, 0.999
        cert = certify_tv_svf_box(g_min, g_max, k_min, k_max, contraction=rho, max_depth=8, max_nodes=4096)
        self.assertEqual(cert['status'], 'certified')
        self.assertTrue(
            verify_tv_svf_certificate(
                cert, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 1. Drop a quadtree leaf -> area incomplete
        t = copy.deepcopy(cert)
        if len(t['cover']) == 1:
            # Force a split certificate to test dropping a leaf cleanly
            t['cover'] = [[0, 0, 1], [1, 0, 1], [0, 1, 1]]
            t['max_depth'] = 1
            t['nodes'] = 4
        else:
            t['cover'].pop()
        self.assertFalse(
            verify_tv_svf_certificate(
                t, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 2. Overlap ancestor + child
        t = copy.deepcopy(cert)
        t['cover'] = [[0, 0, 0], [0, 0, 1]]
        self.assertFalse(
            verify_tv_svf_certificate(
                t, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 3. Falsify P (not positive definite: det P <= 0)
        t = copy.deepcopy(cert)
        t['lyapunov_p'] = {'p11': '1/1', 'p12': '2/1', 'p22': '1/1'}
        self.assertFalse(
            verify_tv_svf_certificate(
                t, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 4. Falsify P to I_2 (PD, but fails Q > 0 because I - A^T A is rank-1!)
        t = copy.deepcopy(cert)
        t['lyapunov_p'] = {'p11': '1/1', 'p12': '0/1', 'p22': '1/1'}
        self.assertFalse(
            verify_tv_svf_certificate(
                t, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 5. Caller passes wider/shrunk box mismatching certificate
        self.assertFalse(
            verify_tv_svf_certificate(
                cert, g_min=0.05, g_max=g_max, k_min=k_min, k_max=k_max, contraction=rho
            )
        )
        self.assertFalse(
            verify_tv_svf_certificate(
                cert, g_min=g_min, g_max=0.5, k_min=k_min, k_max=k_max, contraction=rho
            )
        )

        # 6. Caller passes tighter contraction mismatching certificate
        self.assertFalse(
            verify_tv_svf_certificate(
                cert, g_min=g_min, g_max=g_max, k_min=k_min, k_max=k_max, contraction=0.99
            )
        )


if __name__ == '__main__':
    unittest.main()
