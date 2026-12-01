import copy
from fractions import Fraction as F
import json
import math
import random
import unittest

from dexted_dsp.experimental._matrix_exact import Q, ZERO, pack, unpack
from dexted_dsp.experimental.matrix import (
    certify_numerical_range, bound_matrix_polynomial, bound_transient, _ldl_psd)
from dexted_dsp.experimental.matrix_verify import (
    verify_numerical_range, verify_matrix_certificate, verify_transient)


class ExperimentalMatrixTests(unittest.TestCase):
    def test_point_line_zero_and_complex_ranges(self):
        for matrix in ([[0.]], [[-.0]], [[.5+.25j]], [[.5, 0], [0, -.25]],
                       [[0, -.5], [.5, 0]], [[.5, .9], [0, .5]]):
            with self.subTest(matrix=matrix):
                proof = json.loads(json.dumps(certify_numerical_range(matrix)))
                self.assertTrue(verify_numerical_range(proof, matrix))
        self.assertEqual(len(certify_numerical_range([[0.]])['vertices']), 1)
        self.assertEqual(len(certify_numerical_range([[.5, 0], [0, -.25]])['vertices']), 2)

    def test_supports_contain_exact_rayleigh_quotients(self):
        rng = random.Random(20261129)
        for n in range(1, 5):
            matrix = [[complex(rng.randrange(-8, 9)/16, rng.randrange(-8, 9)/16)
                       for _ in range(n)] for _ in range(n)]
            proof = certify_numerical_range(matrix, refinement_steps=6)
            self.assertTrue(verify_numerical_range(proof, matrix))
            for _ in range(8):
                vector = [Q(F(rng.randrange(-4, 5)), F(rng.randrange(-4, 5))) for _ in range(n)]
                denominator = sum((v.norm_squared() for v in vector), F(0))
                if denominator == 0:
                    continue
                quadratic = ZERO
                for i in range(n):
                    for j in range(n):
                        a = Q(F(matrix[i][j].real), F(matrix[i][j].imag))
                        quadratic = quadratic + vector[i].conj()*a*vector[j]
                z = quadratic.scale(1/denominator)
                for support in proof['supports']:
                    nx, ny = support['normal']
                    self.assertLessEqual(nx*z.real + ny*z.imag, unpack(support['upper']))

    def test_zero_pivot_requires_zero_residual_row(self):
        self.assertIsNone(_ldl_psd(((ZERO, Q(F(1))), (Q(F(1)), Q(F(1))))))
        self.assertIsNotNone(_ldl_psd(((ZERO, ZERO), (ZERO, Q(F(1))))))

    def test_numerical_range_tampering(self):
        matrix = [[.5, .9], [0, .5]]
        proof = certify_numerical_range(matrix)
        variants = []
        p = copy.deepcopy(proof); p['supports'][0]['upper'] = pack(F(0)); variants.append(p)
        p = copy.deepcopy(proof); p['supports'][0]['diagonal'][0] = pack(F(-1)); variants.append(p)
        p = copy.deepcopy(proof); p['supports'][0]['normal'][0] = True; variants.append(p)
        p = copy.deepcopy(proof); p['supports'][0]['lower_factor'][0][1] = [["0x1", "0x1"], ["0x0", "0x1"]]; variants.append(p)
        p = copy.deepcopy(proof); p['vertices'].pop(); variants.append(p)
        p = copy.deepcopy(proof); p['radius_upper'] = pack(F(0)); variants.append(p)
        p = copy.deepcopy(proof); p['dimension'] = True; variants.append(p)
        p = copy.deepcopy(proof); p['schema'] += '-unknown'; variants.append(p)
        p = copy.deepcopy(proof); p['radius_upper'] = ['0x2', '0x2']; variants.append(p)
        p = copy.deepcopy(proof); p['radius_upper'] = ['0x1' + '0'*9000, '0x1']; variants.append(p)
        p = copy.deepcopy(proof); p['radius_upper'] = pack(F(1 << 32767)); variants.append(p)
        for altered in variants:
            self.assertFalse(verify_numerical_range(altered, matrix))
        self.assertFalse(verify_numerical_range(proof, [[.5, .8], [0, .5]]))

    def test_matrix_polynomial_bound_and_input_binding(self):
        matrix = [[.5, .9], [0, .5]]
        coefficients = [[[.25, 0], [0, .25]], [[0, 1j], [1, 0]], [[.125, 0], [0, -.125]]]
        proof = json.loads(json.dumps(bound_matrix_polynomial(matrix, coefficients)))
        self.assertTrue(verify_matrix_certificate(proof, matrix, coefficients))
        self.assertFalse(verify_matrix_certificate(proof, matrix, list(reversed(coefficients))))
        for field in ('constant_upper', 'symbol_upper', 'norm_upper'):
            altered = copy.deepcopy(proof)
            altered[field] = pack(F(0))
            self.assertFalse(verify_matrix_certificate(altered, matrix, coefficients))
        altered = copy.deepcopy(proof); altered['constant_upper'] = pack(F(2))
        self.assertFalse(verify_matrix_certificate(altered, matrix, coefficients))
        altered = copy.deepcopy(proof); altered['entry_magnitude_uppers'][1][0][1] = pack(F(0))
        self.assertFalse(verify_matrix_certificate(altered, matrix, coefficients))
        with self.assertRaises(ValueError):
            bound_matrix_polynomial(matrix, coefficients, theorem='complete-crouzeix-2')

    def test_constant_and_zero_polynomials(self):
        matrix = [[.5, 100], [0, .5]]
        for coefficients in ([[[0.]]], [[[2.]]]):
            proof = bound_matrix_polynomial(matrix, coefficients)
            self.assertTrue(verify_matrix_certificate(proof, matrix, coefficients))
            self.assertGreaterEqual(unpack(proof['norm_upper']), F(coefficients[0][0][0]))
        self.assertEqual(unpack(bound_matrix_polynomial(matrix, [[[0.]]])['norm_upper']), 0)

    def test_transient_scope_decay_and_tampering(self):
        matrix = [[.5, .9], [0, .5]]
        proof = bound_transient(matrix, 64)
        self.assertTrue(verify_transient(proof, matrix, 64))
        self.assertTrue(proof['sufficient_decay'])
        self.assertLess(unpack(proof['power_norm_uppers'][-1]), 1)
        self.assertFalse(verify_transient(proof, matrix, 63))
        altered = copy.deepcopy(proof); altered['power_norm_uppers'][1] = pack(F(0))
        self.assertFalse(verify_transient(altered, matrix, 64))
        # Schur stability alone does not put the numerical range inside a disk <1.
        other = bound_transient([[.5, 4], [0, .5]], 4)
        self.assertTrue(verify_transient(other, [[.5, 4], [0, .5]], 4))
        self.assertFalse(other['sufficient_decay'])
        zero = bound_transient([[0]], 0)
        self.assertTrue(verify_transient(zero, [[0]], 0))

    def test_signed_zero_and_single_use_iterators(self):
        p = certify_numerical_range([[-0.]])
        self.assertFalse(verify_numerical_range(p, [[0.]]))
        matrix = [[.5, .25], [0, .5]]
        coefficients = [[[0]], [[1]]]
        proof = bound_matrix_polynomial((iter(row) for row in matrix), (x for x in coefficients))
        self.assertTrue(verify_matrix_certificate(proof, (iter(row) for row in matrix),
                                                  (x for x in coefficients)))

    def test_profile_rejects_unsupported_inputs(self):
        for matrix in ([], [[True]], [[math.inf]], [[complex(0, math.nan)]],
                       [[2**53+1]], [[1, 0]], [[0]*5 for _ in range(5)]):
            with self.assertRaises((ValueError, TypeError)):
                certify_numerical_range(matrix)
        for steps in (True, -1, 33):
            with self.assertRaises(ValueError):
                certify_numerical_range([[1]], refinement_steps=steps)
        with self.assertRaises(ValueError):
            bound_matrix_polynomial([[1]], [[[1]]]*18)
        with self.assertRaises(ValueError):
            bound_matrix_polynomial([[1]], [[[1]], [[1, 0], [0, 1]]])


if __name__ == '__main__':
    unittest.main()
