"""F01: exact extrema and factorized consumer regressions."""
import copy
from fractions import Fraction as F
import math
import random
import unittest

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.verify_hybrid import (
    _Budget, _Limit, _quadratic_extreme, verify_hybrid_cascade,
)


def reference_extrema(p):
    c, b, a = p
    points = [F(-1), F(1)]
    if a and -1 < -b/(2*a) < 1:
        points.append(-b/(2*a))
    values = [(a*x+b)*x+c for x in points]
    return min(values), max(values)


class FactorizedExtremaTests(unittest.TestCase):
    def test_exact_rational_extrema(self):
        rng = random.Random(20261130)
        cases = [
            [F(1), F(0), F(0)], [F(0), F(1), F(0)],
            [F(4), F(-2), F(1)], [F(4), F(2), F(1)],
            [F(4), F(2), F(-1)], [F(4), F(-2), F(-1)],
            [F(1), F(1), F(3)], [F(1), F(1), F(-3)],
            [F(1, 2**2148), F(1, 2**1074), F(1 << 2048)],
            [F(1 << 2048), F(1, 2**2148), F(-1, 2**1074)],
        ]
        cases += [[F(rng.randint(-1000, 1000), rng.randint(1, 1000))
                   for _ in range(3)] for _ in range(1000)]
        for p in cases:
            expected = reference_extrema(p)
            self.assertEqual(
                tuple(_quadratic_extreme(p, _Budget(262_144, 100),
                                         upper=upper) for upper in (False, True)),
                expected, p)

    def test_checked_work_and_bit_limits(self):
        with self.assertRaises(_Limit):
            _quadratic_extreme([F(1), F(1), F(1)], _Budget(100, 0), upper=False)
        with self.assertRaises(_Limit):
            _quadratic_extreme([F(1 << 100), F(0), F(0)], _Budget(32, 100), upper=True)
        budget = _Budget(100, 100)
        self.assertEqual(_quadratic_extreme([F(0), F(1), F(1)], budget, upper=True), 2)
        self.assertEqual(budget.remaining, 97)  # three endpoint additions, no vertex

    def test_full_factorized_proof_binding_and_strictness(self):
        for precision in ('float32', 'float64'):
            for n in (2, 4, 8, 16, 32):
                rows = [Biquad.from_coefficients([.25, .0625, -.125, .125, .25],
                                                 precision=precision)]*n
                proof = certify_hybrid_cascade(rows, 1., precision=precision)
                self.assertEqual(proof['proof']['kind'], 'factorized')
                self.assertTrue(verify_hybrid_cascade(proof, rows, 1., precision=precision))
                self.assertFalse(verify_hybrid_cascade(proof, rows, .5, precision=precision))
                tamper = copy.deepcopy(proof)
                tamper['proof']['value'] = 0
                self.assertFalse(verify_hybrid_cascade(tamper, rows, 1., precision=precision))
                changed = list(rows)
                changed[0] = Biquad.from_coefficients([.25, .0625, -.125, -.125, .25],
                                                     precision=precision)
                self.assertFalse(verify_hybrid_cascade(proof, changed, 1., precision=precision))
        # Forging a factorized witness at strict equality cannot approve.
        rows = [Biquad.from_coefficients([1., 0., 0., 0., 0.])]*2
        proof = certify_hybrid_cascade(rows, 1.)
        proof.update(status='certified', certified=True, degree=None, proof={'kind': 'factorized'})
        self.assertFalse(verify_hybrid_cascade(proof, rows, 1.))
        # A valid small-coefficient proof cannot bypass a tiny checker cap.
        rows = [Biquad.from_coefficients([math.ldexp(1., -100), 0., 0., 0., 0.])]*2
        proof = certify_hybrid_cascade(rows, 1.)
        self.assertTrue(verify_hybrid_cascade(proof, rows, 1.))
        self.assertFalse(verify_hybrid_cascade(proof, rows, 1., max_integer_bits=32))
