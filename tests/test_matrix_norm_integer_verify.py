"""Independent integer principal minors versus exact and checked old formulas."""
import copy
from fractions import Fraction as F
import json
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    prepare_quotient_verifier, verify_quotient_matrix_certificate,
    certify_decay_tail, verify_decay_tail,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_tail_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, pack


def diagonal(value):
    return ((value, ZERO), (ZERO, value))


def filled(value):
    return ((value, value), (value, value))


def fraction_principal_minors(matrix, upper):
    """Gaussian-Fraction formula with no Q arithmetic or optimized helpers."""
    if upper < 0:
        return False
    a, b = matrix[0]
    c, d = matrix[1]
    def square(value):
        return value.real*value.real+value.imag*value.imag
    d0 = upper*upper-square(a)-square(c)
    d1 = upper*upper-square(b)-square(d)
    wr = a.real*b.real+a.imag*b.imag+c.real*d.real+c.imag*d.imag
    wi = a.real*b.imag-a.imag*b.real+c.real*d.imag-c.imag*d.real
    return d0 >= 0 and d1 >= 0 and d0*d1 >= wr*wr+wi*wi


def checked_fraction_norm(matrix, upper):
    """Literal prior norm checker, preserving checked intermediate order."""
    if upper < 0:
        return False
    n = len(matrix)
    u2 = exact.bounded(upper*upper)
    if n == 1:
        return u2 >= matrix[0][0].norm_squared()
    if n == 2:
        d0 = exact.bounded(u2-matrix[0][0].norm_squared()-matrix[1][0].norm_squared())
        d1 = exact.bounded(u2-matrix[0][1].norm_squared()-matrix[1][1].norm_squared())
        cross = matrix[0][0].conj()*matrix[0][1]+matrix[1][0].conj()*matrix[1][1]
        return d0 >= 0 and d1 >= 0 and exact.bounded(d0*d1) >= cross.norm_squared()
    squares = [[value.norm_squared() for value in row] for row in matrix]
    if u2 >= exact.bounded(sum((v for row in squares for v in row), F(0))):
        return True
    rows = [F(0)]*n
    columns = [F(0)]*n
    for i in range(n):
        for j in range(n):
            magnitude = exact.sqrt_upper(squares[i][j], 128)
            rows[i] += magnitude
            columns[j] += magnitude
    return u2 >= exact.bounded(max(rows)*max(columns))


def outcome(function, matrix, upper):
    try:
        return 'value', function(matrix, upper)
    except exact.MatrixBudgetError as error:
        return 'budget', str(error)


class IntegerNormVerifierTests(unittest.TestCase):
    def test_general_rational_complex_principal_minors_match_independent_formula(self):
        rng = random.Random(2026112915)
        matrices = [diagonal(ZERO), filled(ONE),
                    ((Q(F(0), F(1)), ONE), (Q(F(-1)), Q(F(0), F(1))))]
        matrices += [tuple(tuple(Q(F(rng.randint(-7, 7), rng.choice((1, 2, 3, 5, 7, 11))),
                                  F(rng.randint(-7, 7), rng.choice((1, 2, 3, 5, 7, 11))))
                                 for _ in range(2)) for _ in range(2)) for _ in range(60)]
        for matrix in matrices:
            for upper in (F(0), F(1, 3), F(2), F(11, 2), F(23)):
                expected = fraction_principal_minors(matrix, upper)
                self.assertEqual(checked_fraction_norm(matrix, upper), expected)
                self.assertIs(consumer._norm_valid_integer_2x2(matrix, upper), expected)
                with patch.object(consumer, '_norm_valid_fraction_2x2',
                                  side_effect=AssertionError('ordinary rational guard declined')):
                    self.assertIs(consumer._norm_valid(matrix, upper), expected)

    def test_exact_psd_boundaries_and_false_are_not_representation_misses(self):
        rotation = ((Q(F(3, 5)), Q(F(4, 5))), (Q(F(4, 5)), Q(F(-3, 5))))
        fixtures = ((diagonal(ONE), F(1)), (filled(ONE), F(2)),
                    (rotation, F(1)), (diagonal(Q(F(12), F(5))), F(13)))
        for matrix, upper in fixtures:
            with patch.object(consumer, '_norm_valid_fraction_2x2',
                              side_effect=AssertionError('boolean result retried')):
                self.assertTrue(consumer._norm_valid(matrix, upper))
                self.assertFalse(consumer._norm_valid(matrix, upper-F(1, 1000)))

    def test_negative_upper_and_checked_square_precede_optional_compilation(self):
        with patch.object(consumer, '_norm_valid_integer_2x2',
                          side_effect=AssertionError('compiled before original checks')):
            with patch.object(exact, 'MAX_BITS', 0):
                self.assertFalse(consumer._norm_valid(object(), F(-1)))
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._norm_valid(diagonal(ZERO), F(0))
            with patch.object(exact, 'MAX_BITS', 8):
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._norm_valid(diagonal(ZERO), F(16))

    def test_overflow_before_sign_short_circuit_and_final_comparison_is_preserved(self):
        # Respectively: cross prefix before negative deficits; determinant;
        # cross norm after a bounded determinant. A final-only test loses each.
        fixtures = ((filled(Q(F(3))), F(3), 4),
                    (diagonal(ZERO), F(3), 4),
                    (filled(Q(F(2))), F(3), 6))
        for matrix, upper, limit in fixtures:
            with patch.object(exact, 'MAX_BITS', limit):
                self.assertIsNone(consumer._norm_valid_integer_2x2(matrix, upper))
                with self.assertRaises(exact.MatrixBudgetError):
                    checked_fraction_norm(matrix, upper)
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._norm_valid(matrix, upper)

    def test_successful_cancellation_uses_literal_fraction_fallback(self):
        rotation = ((Q(F(3, 5)), Q(F(4, 5))), (Q(F(4, 5)), Q(F(-3, 5))))
        fixtures = ((rotation, F(1), 5),
                    (diagonal(Q(F(12), F(5))), F(13), 8))
        for matrix, upper, limit in fixtures:
            with patch.object(exact, 'MAX_BITS', limit):
                self.assertIsNone(consumer._norm_valid_integer_2x2(matrix, upper))
                self.assertTrue(checked_fraction_norm(matrix, upper))
                with patch.object(consumer, '_norm_valid_fraction_2x2',
                                  wraps=consumer._norm_valid_fraction_2x2) as fallback:
                    self.assertTrue(consumer._norm_valid(matrix, upper))
                    self.assertEqual(fallback.call_count, 1)

    def test_actual_cap_denominator_lcm_and_magnitude_misses_preserve_success(self):
        magnitude = 1 << (exact.MAX_BITS//2-1)
        first = (1 << (exact.MAX_BITS//4-1))+1
        second = first+2  # Odd and differing by two, so the denominators are coprime.
        fixtures = ((diagonal(Q(F(magnitude))), F(magnitude)),
                    (diagonal(Q(F(1, magnitude))), F(1, magnitude)),
                    (((Q(F(1, first)), ZERO), (ZERO, Q(F(1, second)))), F(1)))
        for matrix, upper in fixtures:
            self.assertIsNone(consumer._norm_valid_integer_2x2(matrix, upper))
            self.assertTrue(checked_fraction_norm(matrix, upper))
            self.assertTrue(consumer._norm_valid(matrix, upper))

    def test_actual_cap_guard_boundaries_and_oversized_scale_precheck(self):
        component_bits = (exact.MAX_BITS-8)//4
        denominator_bits = exact.MAX_BITS//4
        fixtures = ((F(1 << (component_bits-1)), True),
                    (F(1 << component_bits), False),
                    (F(1, 1 << (denominator_bits-1)), True),
                    (F(1, 1 << denominator_bits), False))
        for value, accepted in fixtures:
            matrix = diagonal(Q(value))
            self.assertEqual(consumer._norm_valid_integer_2x2(matrix, value) is not None, accepted)
            self.assertTrue(consumer._norm_valid(matrix, value))
            self.assertTrue(checked_fraction_norm(matrix, value))
        matrix = diagonal(Q(F(1, 1 << 1000)))
        with patch.object(exact, 'MAX_BITS', 64):
            with patch.object(consumer, 'gcd', side_effect=AssertionError('oversized scale explored')):
                self.assertIsNone(consumer._norm_valid_integer_2x2(matrix, F(1)))

    def test_dynamic_small_caps_match_every_original_outcome(self):
        matrices = (diagonal(ZERO), filled(Q(F(3))),
                    ((Q(F(1, 3), F(2, 7)), Q(F(-3, 5), F(4, 11))),
                     (Q(F(2, 7), F(-1, 5)), Q(F(3, 11), F(2, 3)))),
                    diagonal(Q(F(12), F(5))))
        for matrix in matrices:
            self.assertIsNotNone(consumer._norm_valid_integer_2x2(matrix, F(17)))
            for upper in (F(0), F(1, 3), F(1), F(3), F(17)):
                for limit in (0, 1, 2, 3, 4, 5, 6, 8, 12, 16, 32, 64, 128):
                    with patch.object(exact, 'MAX_BITS', limit):
                        self.assertEqual(outcome(consumer._norm_valid, matrix, upper),
                                         outcome(checked_fraction_norm, matrix, upper),
                                         (upper, limit))

    def test_optional_compiler_and_allocation_failures_use_original_checker(self):
        matrix = ((ONE, ONE), (ZERO, ONE))
        for upper in (F(1), F(2)):
            expected = checked_fraction_norm(matrix, upper)
            for helper, error in (('gcd', MemoryError),
                                  ('_norm_valid_integer_2x2', MemoryError),
                                  ('_norm_valid_integer_2x2', ArithmeticError)):
                with patch.object(consumer, helper, side_effect=error('optional integer work')):
                    self.assertEqual(consumer._norm_valid(matrix, upper), expected)

    def test_other_dimensions_retain_original_checked_paths(self):
        for n in (1, 3, 4):
            matrix = tuple(tuple(Q(F(i+j+1, 7), F(i-j, 5)) for j in range(n))
                           for i in range(n))
            for upper in (F(0), F(1), F(5)):
                for limit in (6, 32, exact.MAX_BITS):
                    with patch.object(exact, 'MAX_BITS', limit):
                        expected = outcome(checked_fraction_norm, matrix, upper)
                        with patch.object(consumer, '_norm_valid_integer_2x2',
                                          side_effect=AssertionError('other dimension compiled')):
                            self.assertEqual(outcome(consumer._norm_valid, matrix, upper), expected)

    def test_public_quotient_one_shot_prepared_proofs_and_norm_tampering(self):
        rng = random.Random(20261129151)
        for n in (1, 2, 3, 4):
            matrix = [[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                       for _ in range(n)] for _ in range(n)]
            for degree in (0, 4):
                coefficients = [[[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                                  for _ in range(2)] for _ in range(2)]
                                for _ in range(degree+1)]
                report = bound_quotient_matrix_polynomial(matrix, coefficients)
                self.assertEqual(report['status'], 'certified')
                self.assertEqual(report, prepare_quotient_matrix(matrix, degree).bound(coefficients))
                report = json.loads(json.dumps(report, sort_keys=True))
                with patch.object(consumer, '_norm_valid_fraction_2x2',
                                  side_effect=AssertionError('public guard declined')):
                    self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
                    checker = prepare_quotient_verifier(matrix, report, degree)
                    self.assertTrue(checker.verify(report, coefficients))
                with patch.object(consumer, '_norm_valid_integer_2x2', return_value=None):
                    self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
                    self.assertTrue(checker.verify(report, coefficients))
                for upper in (pack(F(-1)), pack(F(0)), ['0X0', '0x1']):
                    bad = copy.deepcopy(report)
                    bad['coefficient_norm_uppers'][0] = upper
                    self.assertFalse(verify_quotient_matrix_certificate(bad, matrix, coefficients))
                    self.assertFalse(checker.verify(bad, coefficients))

    def test_public_tail_norm_witness_and_canonical_tampering(self):
        matrix = [[.5, .125j], [0., .5]]
        report = certify_decay_tail(matrix, 16, .1, method='block-contraction')
        self.assertEqual(report['status'], 'certified')
        report = json.loads(json.dumps(report))
        with patch.object(consumer, '_norm_valid_fraction_2x2',
                          side_effect=AssertionError('tail guard declined')):
            self.assertTrue(verify_decay_tail(report, matrix, 16, .1))
        with patch.object(consumer, '_norm_valid_integer_2x2', return_value=None):
            self.assertTrue(verify_decay_tail(report, matrix, 16, .1))
        for value in (pack(F(-1)), pack(F(0)), ['0X0', '0x1']):
            bad = copy.deepcopy(report)
            bad['witness']['block_upper'] = value
            self.assertFalse(verify_decay_tail(bad, matrix, 16, .1))


if __name__ == '__main__':
    unittest.main()
