"""F03a: old exact LDL bisection versus small Hermitian principal minors."""
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import matrix as engine
from dexted_dsp.experimental.matrix_verify import verify_numerical_range
from dexted_dsp.experimental._matrix_exact import matrix_input, DIRECTIONS

def baseline_support_certificate(matrix, direction, refinements):
    h = engine._support_matrix(matrix, *direction)
    lower = max(h[i][i].real for i in range(len(h)))
    upper = max(h[i][i].real + sum((abs(h[i][j].real) + abs(h[i][j].imag)
                    for j in range(len(h)) if j != i), F(0)) for i in range(len(h)))
    factor = engine._ldl_psd(engine._shift(h, upper))
    if factor is None:
        raise ArithmeticError('Gershgorin upper bound failed exact PSD check')
    for _ in range(refinements):
        middle = (lower + upper) / 2
        trial = engine._ldl_psd(engine._shift(h, middle))
        if trial is None:
            lower = middle
        else:
            upper, factor = middle, trial
    l, d = factor
    return {'normal': list(direction), 'upper': engine.pack(upper),
            'lower_factor': [[engine.pack_q(x) for x in row] for row in l],
            'diagonal': [engine.pack(x) for x in d]}



class ExactSmallSupportTests(unittest.TestCase):
    def test_identical_support_witnesses(self):
        cases = [[[0.]], [[-.0]], [[.5+.25j]],
                 [[.5, 0], [0, -.25]], [[.5, .9], [0, .5]],
                 [[0., 1j], [-1j, 0.]],
                 [[0., .5j], [.5j, 0.]],
                 [[.5, 2.**-40], [0., .5+2.**-42]],
                 [[2.**500, 2.**-500], [0., -2.**500]],
                 [[2.**-500, 2.**-501j], [0., -2.**-500]]]
        rng = random.Random(20261130)
        for n in (1, 2):
            for _ in range(20):
                cases.append([[complex(rng.randint(-16,16)/16, rng.randint(-16,16)/16)
                              for _ in range(n)] for _ in range(n)])
        for matrix in cases:
            exact, _ = matrix_input(matrix)
            for refinement in (0, 1, 6, 12, 32):
                for direction in DIRECTIONS:
                    self.assertEqual(engine._support_certificate(exact, direction, refinement),
                                     baseline_support_certificate(exact, direction, refinement),
                                     (matrix, direction, refinement))

    def test_full_polygon_and_final_factorization(self):
        for a in ([[.5, .9], [0., .5]], [[0., .5j], [-.5j, 0.]],
                  [[-.0]], [[.25, .125, 0.], [0., .5, .25], [.125, 0., .25]]):
            proof = engine.certify_numerical_range(a, refinement_steps=12)
            with patch.object(engine, '_support_certificate', baseline_support_certificate):
                legacy = engine.certify_numerical_range(a, refinement_steps=12)
            self.assertEqual(proof, legacy)
            self.assertTrue(verify_numerical_range(proof, a))
        a = [[.25, .5j], [0., .5]]
        exact, _ = matrix_input(a)
        with patch.object(engine, '_ldl_psd', wraps=engine._ldl_psd) as factor:
            engine._support_certificate(exact, (1, 0), 12)
        self.assertEqual(factor.call_count, 1)
