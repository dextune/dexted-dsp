"""Fixed-scale modular/center powers preserve independent weights and refusals."""
import copy
from fractions import Fraction as F
from math import comb
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_verifier,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, pack_q


def long_division_weights(center, q, degree):
    """Expand each (c+w)^k then divide it by q using Gaussian Fractions."""
    zero = (F(0), F(0))
    one = (F(1), F(0))
    def multiply(x, y):
        return x[0]*y[0]-x[1]*y[1], x[0]*y[1]+x[1]*y[0]
    def subtract(x, y):
        return x[0]-y[0], x[1]-y[1]
    n = len(q)-1
    c = (center.real, center.imag)
    rational_q = tuple((value.real, value.imag) for value in q)
    powers = [one]
    for _ in range(degree):
        powers.append(multiply(powers[-1], c))
    result = []
    for k in range(degree+1):
        polynomial = [zero]*max(n, k+1)
        for l in range(k+1):
            real, imag = powers[k-l]
            choose = comb(k, l)
            polynomial[l] = (real*choose, imag*choose)
        for exponent in range(k, n-1, -1):
            lead = polynomial[exponent]
            for j in range(n):
                index = exponent-n+j
                polynomial[index] = subtract(polynomial[index], multiply(lead, rational_q[j]))
            polynomial[exponent] = zero
        result.append(tuple(Q(real, imag) for real, imag in polynomial[:n]))
    return tuple(result)


def outcome(function, center, q, degree):
    try:
        return 'value', function(center, q, degree)
    except exact.MatrixBudgetError as error:
        return 'budget', str(error)


class Once:
    def __init__(self, values):
        self.values = values
        self.used = False

    def __iter__(self):
        if self.used:
            raise AssertionError('caller iterator was restarted after optional failure')
        self.used = True
        return iter(self.values)


def once_matrix(matrix):
    return Once([Once(row) for row in matrix])


class IntegerPowerWeightTests(unittest.TestCase):
    def test_general_rational_complex_weights_match_independent_long_division(self):
        rng = random.Random(2026112916)
        def value():
            return Q(F(rng.randint(-5, 5), rng.choice((2, 3, 5, 7))),
                     F(rng.randint(-5, 5), rng.choice((2, 3, 5, 7))))
        for n in (1, 2, 3, 4):
            for degree in (1, 2, 4, 8, 16):
                center = value()
                if center == ZERO:
                    center = Q(F(1, 3), F(1, 5))
                q = tuple(value() for _ in range(n))+(ONE,)
                expected = long_division_weights(center, q, degree)
                self.assertEqual(consumer._binomial_weights_fraction(center, q, degree), expected)
                with patch.object(consumer, '_binomial_weights_fraction',
                                  side_effect=AssertionError('ordinary rational guard declined')):
                    with patch.object(Q, '__mul__',
                                      side_effect=AssertionError('Fraction power multiplication retained')):
                        with patch.object(Q, '__sub__',
                                          side_effect=AssertionError('Fraction modular subtraction retained')):
                            self.assertEqual(consumer._binomial_weights(center, q, degree), expected)

    def test_linear_quotient_closed_form_and_owned_immutable_outputs(self):
        for center, a in ((Q(F(1, 3), F(2, 5)), Q(F(-1, 7), F(1, 11))),
                          (Q(F(2, 7)), Q(F(2, 7))),
                          (Q(F(0), F(1)), Q(F(0), F(-1)))):
            expected = []
            power = ONE
            for _ in range(17):
                expected.append((power,))
                power = power*(center-a)
            with patch.object(consumer, '_times',
                              side_effect=AssertionError('Fraction recurrence was used')):
                weights = consumer._binomial_weights(center, (a, ONE), 16)
                self.assertEqual(consumer._binomial_weights(center, [a, ONE], 16), weights)
            self.assertEqual(weights, tuple(expected))
            self.assertIs(type(weights), tuple)
            self.assertTrue(all(type(row) is tuple and type(row[0]) is Q for row in weights))
            with self.assertRaises(TypeError):
                weights[0][0] = ZERO
            with self.assertRaises(AttributeError):
                weights[0][0].real = F(0)

    def test_degree_zero_zero_center_and_private_empty_rows_keep_original_routes(self):
        fixtures = ((Q(F(1, 3), F(1, 5)), (ONE, ZERO, ONE), 0),
                    (ZERO, (ONE, ONE), 16),
                    (ZERO, (ONE, ZERO, ZERO, ONE), 8))
        for center, q, degree in fixtures:
            expected = consumer._binomial_weights_fraction(center, q, degree)
            with patch.object(consumer, '_integer_binomial_weights',
                              side_effect=AssertionError('protected dispatch changed')):
                self.assertEqual(consumer._binomial_weights(center, q, degree), expected)
        for q in ((), (ONE,)):
            self.assertIsNone(consumer._integer_binomial_weights(ONE, q, 1))
            self.assertEqual(consumer._binomial_weights(ONE, q, 1),
                             consumer._binomial_weights_fraction(ONE, q, 1))

    def test_modular_product_subtraction_and_center_power_refusals_are_preserved(self):
        fixtures = ((Q(F(16)), (Q(F(16)), ONE), 2, 8),
                    (ONE, (Q(F(-7)), Q(F(11)), ONE), 3, 7),
                    (Q(F(16)), (ZERO, ONE), 2, 8))
        for center, q, degree, limit in fixtures:
            with patch.object(exact, 'MAX_BITS', limit):
                self.assertIsNone(consumer._integer_binomial_weights(center, q, degree))
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights_fraction(center, q, degree)
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights(center, q, degree)

    def test_complex_center_scalar_cancellation_preserves_successful_fallback(self):
        center = Q(F(12), F(5))
        q = (ZERO, ONE)
        with patch.object(exact, 'MAX_BITS', 7):
            # The raw scalar12*12 needs eight bits, while the checked
            # complex square119+120i and all old final weights fit seven.
            self.assertIsNone(consumer._integer_binomial_weights(center, q, 2))
            expected = consumer._binomial_weights_fraction(center, q, 2)
            self.assertEqual(expected, ((ONE,), (center,), (Q(F(119), F(120)),)))
            self.assertEqual(consumer._binomial_weights(center, q, 2), expected)

    def test_scaled_zero_terms_and_complex_products_still_refuse_before_cancellation(self):
        fixtures = ((ONE, (ZERO, ONE), 12, 8),
                    (Q(F(1), F(1)), (Q(F(1), F(1)), ONE), 8, 10))
        for center, q, degree, limit in fixtures:
            with patch.object(exact, 'MAX_BITS', limit):
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights_fraction(center, q, degree)
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights(center, q, degree)

    def test_unused_near_cap_general_q_and_center_denominators_remain_valid(self):
        first = (1 << (exact.MAX_BITS-1))-1
        second = first-2
        q = (ZERO, Q(F(1, first)), Q(F(1, second)), ZERO, ONE)
        fixtures = ((ONE, q, 1),
                    (Q(F(1, first)), (Q(F(1, first)), ONE), 1))
        for center, polynomial, degree in fixtures:
            self.assertIsNone(consumer._integer_binomial_weights(center, polynomial, degree))
            expected = consumer._binomial_weights_fraction(center, polynomial, degree)
            self.assertEqual(consumer._binomial_weights(center, polynomial, degree), expected)

    def test_stage_guard_precedes_scale_shift_and_integer_products(self):
        class ProductTrap(int):
            def __mul__(self, other):
                raise AssertionError('stage guard ran after integer multiplication')
            def __rmul__(self, other):
                raise AssertionError('stage guard ran after integer multiplication')
        compiled = (ProductTrap(1), ((ProductTrap(1), 0), (ProductTrap(1), 0)), 1)
        with patch.object(exact, 'MAX_BITS', 2):
            with patch.object(consumer, '_integer_vector', return_value=compiled):
                self.assertIsNone(consumer._integer_binomial_weights(ONE, (ONE, ONE), 1))

    def test_dynamic_cap_sweep_matches_every_original_outcome(self):
        centers = (ONE, Q(F(1), F(1)), Q(F(1, 3)), Q(F(12), F(5)))
        polynomials = ((ZERO, ONE), (ONE, ONE),
                       (Q(F(-7)), Q(F(11)), ONE),
                       (Q(F(1, 3), F(1, 5)), ZERO, ONE))
        for center in centers:
            for q in polynomials:
                for degree in (1, 2, 3, 6):
                    for limit in (0, 1, 2, 4, 6, 7, 8, 10, 16, 32, 64, 128):
                        with patch.object(exact, 'MAX_BITS', limit):
                            self.assertEqual(outcome(consumer._binomial_weights, center, q, degree),
                                             outcome(consumer._binomial_weights_fraction, center, q, degree),
                                             (center, q, degree, limit))

    def test_optional_failure_does_not_restart_caller_inputs(self):
        matrix = [[.5, .125j], [.125, .75]]
        coefficients = [[[.25, .125j], [0., .5]], [[.125, 0.], [.25j, .125]]]
        report = bound_quotient_matrix_polynomial(matrix, coefficients)
        self.assertEqual(report['status'], 'certified')
        for helper, error in (('_integer_vector', MemoryError),
                              ('_integer_binomial_weights', MemoryError),
                              ('_integer_binomial_weights', ArithmeticError)):
            with patch.object(consumer, helper, side_effect=error('optional integer work')):
                self.assertTrue(verify_quotient_matrix_certificate(
                    report, once_matrix(matrix), Once([once_matrix(value) for value in coefficients])))

    def test_public_one_shot_prepared_and_coefficient_tampering(self):
        rng = random.Random(20261129161)
        for n in (1, 2, 3, 4):
            matrix = [[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                       for _ in range(n)] for _ in range(n)]
            # Keep the trace center nonzero so this actually exercises R16.
            matrix[0][0] += 2.
            for degree in (1, 4, 16):
                coefficients = [[[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                                  for _ in range(2)] for _ in range(2)]
                                for _ in range(degree+1)]
                report = bound_quotient_matrix_polynomial(matrix, coefficients)
                self.assertEqual(report['status'], 'certified')
                with patch.object(consumer, '_binomial_weights_fraction',
                                  side_effect=AssertionError('public integer powers declined')):
                    self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
                    checker = prepare_quotient_verifier(matrix, report, degree)
                    self.assertTrue(checker.verify(report, coefficients))
                with patch.object(consumer, '_integer_binomial_weights', return_value=None):
                    self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
                    self.assertTrue(checker.verify(report, coefficients))
                bad = copy.deepcopy(report)
                bad['coefficients_hex'][0][0][0][0] = '0X0.0P+0'
                changed = copy.deepcopy(coefficients)
                changed[0][0][0] += 1.
                self.assertFalse(verify_quotient_matrix_certificate(report, matrix, changed))
                self.assertFalse(checker.verify(report, changed))
                self.assertFalse(verify_quotient_matrix_certificate(bad, matrix, coefficients))
                self.assertFalse(checker.verify(bad, coefficients))

    def test_public_noncharacteristic_general_q_unused_at_low_degree(self):
        n = 4
        matrix = [[1. if i == j else 0. for j in range(n)] for i in range(n)]
        coefficients = [[[.5, .125j], [.25, .5]], [[.125, 0.], [.25j, .125]]]
        report = bound_quotient_matrix_polynomial(matrix, coefficients)
        self.assertEqual(report['status'], 'certified')
        first = (1 << (exact.MAX_BITS-1))-1
        second = first-2
        q = (ZERO, Q(F(1, first)), Q(F(1, second)), ZERO, ONE)
        report['annihilator'] = [pack_q(value) for value in q]
        self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
        checker = prepare_quotient_verifier(matrix, report, 1)
        self.assertTrue(checker.verify(report, coefficients))
        bad = copy.deepcopy(report)
        bad['annihilator'][1][0][0] = '0X1'
        self.assertFalse(verify_quotient_matrix_certificate(bad, matrix, coefficients))
        self.assertFalse(checker.verify(bad, coefficients))


if __name__ == '__main__':
    unittest.main()
