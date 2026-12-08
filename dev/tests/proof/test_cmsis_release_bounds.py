"""Regression checks for exact scalar DF1 tail bounds."""
from fractions import Fraction
import random
import unittest

from dexted_dsp.certification.cmsis_bounds import prove_cmsis_bounds
from dexted_dsp.certification.verify_cmsis_bounds import _homogeneous_tail, _impulse
from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy


class CmsisReleaseBoundsTests(unittest.TestCase):
    def test_repeated_slow_pole_at_full_scale(self):
        r = Fraction(255, 256)
        divisor = 1 << 30
        row = tuple(map(int, ((1-r)**2 * divisor / 2, 0, 0,
                              2*r*divisor, -r*r*divisor)))
        policy = CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar')
        status, witness, bounds = prove_cmsis_bounds([row], 1, policy)
        self.assertEqual(status, 'certified')
        self.assertIsNotNone(witness)
        self.assertLess(Fraction(bounds[0][5], 1 << 31), Fraction(500032, 1000000))
        self.assertLess(Fraction(max(bounds[0][:5]), 1 << 62), Fraction(746147, 1000000))

    def test_rational_real_poles_bound_actual_homogeneous_prefix(self):
        for p, q in [(Fraction(255, 256), Fraction(255, 256)),
                     (Fraction(254, 256), Fraction(255, 256)),
                     (Fraction(-7, 8), Fraction(3, 4)),
                     (Fraction(0), Fraction(0))]:
            for y0, y1 in [(Fraction(1), Fraction(-1)), (Fraction(3, 2), Fraction(2, 3))]:
                with self.subTest(p=p, q=q, y0=y0, y1=y1):
                    f1, f2 = p + q, -p*q
                    radius = (1 + max(abs(p), abs(q))) / 2
                    bound = _homogeneous_tail(y0, y1, f1, f2, radius)
                    total, a, b = Fraction(0), y0, y1
                    for _ in range(500):
                        total += abs(a)
                        a, b = b, f1*b + f2*a
                    self.assertLessEqual(total, bound)

    def test_exact_dyadic_prefix_against_fraction_reference(self):
        samples = 16
        rng = random.Random(1817)
        for scale in (1, 1 << 14, 1 << 30):
            rows = [tuple(Fraction(rng.randint(-scale // 3, scale // 3), scale) for _ in range(5))
                    for _ in range(4)]
            for first, error in [(0, False), *((i, True) for i in range(len(rows)))]:
                history = [(0, 0, 0, 0) for _ in rows]
                expected = [[0] * 6 for _ in rows]
                for n in range(samples):
                    x = int(n == 0 and not error)
                    for k in range(first, len(rows)):
                        terms = [c * v for c, v in zip(rows[k], (x, *history[k]))]
                        for j in range(5):
                            expected[k][j] += abs(sum(terms[:j+1]))
                        y = sum(terms) + int(n == 0 and error and k == first)
                        expected[k][5] += abs(y)
                        history[k] = x, history[k][0], y, history[k][2]
                        x = y
                self.assertEqual(_impulse(rows, samples, first, error), (expected, history))

    def test_unsafe_accumulator_is_not_certified(self):
        policy = CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar')
        # Three nonnegative full-scale products can exceed the 64-bit accumulator.
        row = ((1 << 31) - 1,) * 3 + (0, 0)
        status, witness, _ = prove_cmsis_bounds([row], 0, policy)
        self.assertEqual(status, 'accumulator_bound_exceeded')
        self.assertIsNone(witness)

    def test_irrational_and_complex_pole_envelopes(self):
        for f1, f2 in [(Fraction(5, 4), Fraction(-1, 3)),
                       (Fraction(19, 10), Fraction(-91, 100)),
                       (Fraction(0), Fraction(-1, 4))]:
            for y0, y1 in [(Fraction(1), Fraction(-1)), (Fraction(2, 3), Fraction(7, 8))]:
                with self.subTest(f1=f1, f2=f2, y0=y0, y1=y1):
                    bound = _homogeneous_tail(y0, y1, f1, f2, Fraction(999, 1000))
                    total, a, b = Fraction(0), y0, y1
                    for _ in range(400):
                        total += abs(a)
                        a, b = b, f1*b + f2*a
                    self.assertLessEqual(total, bound)


if __name__ == '__main__':
    unittest.main()
