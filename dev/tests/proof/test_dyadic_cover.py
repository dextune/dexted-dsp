"""Exact differential and public contract checks for the v1 SOS consumer."""
import copy
from fractions import Fraction as F
from math import comb
import random
import math
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad, certify_cascade, check_sos, from_sos, verify_cascade
from dexted_dsp.certification import reference
from dexted_dsp.certification._dyadic_cover import (
    _halves,
    _root_controls,
    _use_shared_cover,
)


class DyadicCoverTests(unittest.TestCase):
    def test_exact_controls_against_direct_rational_interval_transform(self):
        rng = random.Random(202612010907)
        for _ in range(120):
            n, depth = rng.randrange(9), rng.randrange(5)
            index = rng.randrange(1 << depth)
            p = [
                F(rng.randrange(-24, 25), 1 << rng.randrange(5))
                for _ in range(n + 1)
            ]
            controls = _root_controls(p)
            for bit in reversed(range(depth)):
                controls = _halves(controls)[(index >> bit) & 1]
            lo, hi = F(index, 1 << depth), F(index + 1, 1 << depth)
            h, m = hi - lo, hi + lo - 1
            exact = reference.bernstein([
                sum(
                    p[j] * comb(j, k) * h**k * m**(j-k)
                    for j in range(k, n + 1)
                )
                for k in range(n + 1)
            ])
            first = next((i for i, x in enumerate(exact) if x), None)
            if first is None:
                self.assertEqual(controls, (0,) * (n + 1))
            else:
                scale = F(controls[first]) / exact[first]
                self.assertGreater(scale, 0)
                self.assertEqual(list(controls), [scale * x for x in exact])

    def test_dyadic_reconstruction_matches_fraction_reference(self):
        rng = random.Random(620512)
        for count in (1, 2, 5, 10, 32):
            for trial in range(12):
                rows = []
                for i in range(count):
                    values = [math.ldexp(rng.randint(-100, 100), -rng.randint(7, 20)) for _ in range(3)]
                    values.extend([rng.choice((-.75, -.25, .25)), rng.choice((0., .125, -.125))])
                    if trial % 3 == 0 and i == 0:
                        values = [1., *values[3:], *values[3:]]  # Exact pole-zero cancellation.
                    rows.append(Biquad.from_coefficients(values))
                cap = rng.choice((.5, 1., math.nextafter(1., math.inf), 2.))
                p, stable = reference._bounded_dyadic_gap(rows, cap, 8192)
                exact, exact_stable = reference.polynomial(rows, cap)
                self.assertEqual(stable, exact_stable)
                self.assertEqual(len(p), len(exact))
                idx = next((i for i, coefficient in enumerate(exact) if coefficient), None)
                if idx is None:
                    self.assertEqual(p, [0])
                else:
                    scale = F(p[idx]) / exact[idx]
                    self.assertGreater(scale, 0)
                    self.assertEqual(p, [c * scale for c in exact])
        edge = Biquad.from_coefficients([1, 0, 0, -1, 0])
        self.assertEqual(reference._bounded_dyadic_gap([edge], 1., 8192), ([], False))
        tiny = float.fromhex('0x0.0000000000001p-1022')
        extreme = Biquad.from_coefficients([tiny, 0, 0, 0, 0])
        self.assertIsNone(reference._bounded_dyadic_gap([extreme] * 8, 1., 8192))

    def test_maximum_degree_and_depth_with_strict_cap(self):
        rows = from_sos([[3/8, 0, 0, 1, 0, 1/4]] * 32, precision="float64")
        cap, tie = 2.**-31, 2.**-32  # Peak amplitude is exactly 2^-32.
        r = certify_cascade(rows, cap)
        self.assertTrue(r["certified"])
        self.assertEqual(r["degree"], 64)
        r.update(
            cover=[[1, d] for d in range(1, 128)] + [[0, 128], [1, 128]],
            max_depth=128,
            nodes=257,
        )
        with patch.object(reference, "bernstein", side_effect=AssertionError("unexpected fallback")):
            self.assertTrue(verify_cascade(r, rows, cap))
            rev = copy.deepcopy(r)
            rev["cover"].reverse()
            self.assertTrue(verify_cascade(rev, rows, cap))
            equal = copy.deepcopy(r)
            equal["max_gain_hex"] = tie.hex()
            self.assertFalse(verify_cascade(equal, rows, tie))
            overlap = copy.deepcopy(r)
            overlap["cover"][-1] = [0, 128]
            self.assertFalse(verify_cascade(overlap, rows, cap))

    def test_guard_width_and_cover_boundaries_preserve_fraction_path(self):
        rows = from_sos([[.5, 0, 0, 1, 0, 0]])
        certificate = certify_cascade(rows)
        certificate.update(cover=[[i, 8] for i in range(256)], nodes=511, max_depth=8)
        with patch.object(reference, "bernstein", wraps=reference.bernstein) as original:
            self.assertTrue(verify_cascade(certificate, rows))
            original.assert_not_called()
            wider = copy.deepcopy(certificate)
            wider.update(cover=[[0, 9], [1, 9]] + wider["cover"][1:], nodes=513, max_depth=9)
            self.assertTrue(verify_cascade(wider, rows))
            self.assertEqual(original.call_count, 257)
        self.assertTrue(_use_shared_cover([F(1 << 8191)], 1, 0))
        self.assertFalse(_use_shared_cover([F(1 << 8192)], 1, 0))
        self.assertFalse(_use_shared_cover([F(1, 3)], 1, 0))
        tiny = float.fromhex("0x0.0000000000001p-1022")
        rows = from_sos([[tiny, 0, 0, 1, 0, 0]] * 8)
        r = certify_cascade(rows)
        with patch.object(reference, "bernstein", wraps=reference.bernstein) as original:
            self.assertTrue(verify_cascade(r, rows))
            original.assert_called_once()

    def test_public_check_retains_bytes_and_fail_closed_limits(self):
        rows = from_sos([[.25, .125, .0625, 1, -.125, .0625]])
        fast = check_sos(rows)
        with patch.object(reference, "_bounded_dyadic_gap", return_value=None), patch(
            "dexted_dsp.certification.verify._use_shared_cover", return_value=False
        ):
            slow = check_sos(rows)
        self.assertTrue(fast.verified)
        self.assertEqual(fast, slow)
        self.assertFalse(fast.deployment_allowed)
        limited = check_sos(rows, max_proof_bytes=1)
        self.assertEqual(limited.execution_status, "resource_limited")
        self.assertFalse(limited.verified)
