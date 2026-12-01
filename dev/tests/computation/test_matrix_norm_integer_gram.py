"""Guarded Gaussian integer 2x2 Gram calculation versus the old Fraction path."""
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental import matrix_tail as tail
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, MatrixBudgetError


def fraction_gram(matrix):
    """The previous checked pre-root expression, including cancellation prefixes."""
    x=tail.bounded(sum((row[0].norm_squared() for row in matrix),F(0)))
    y=tail.bounded(sum((row[1].norm_squared() for row in matrix),F(0)))
    w=matrix[0][0].conj()*matrix[0][1]+matrix[1][0].conj()*matrix[1][1]
    radicand=tail.bounded(((x-y)/2)**2+w.norm_squared())
    return (x+y)/2,radicand


def fraction_norm(matrix):
    trace,radicand=fraction_gram(matrix)
    eigen_upper=tail.bounded(trace+tail.sqrt_upper(radicand,tail._NORM_BITS))
    return tail.sqrt_upper(eigen_upper,tail._NORM_BITS)


def outcome(function,matrix):
    try:return 'value',function(matrix)
    except MatrixBudgetError as exc:return 'limit',str(exc)


def diagonal(value):
    return ((value,ZERO),(ZERO,value))


class IntegerGramNormTests(unittest.TestCase):
    def test_general_rational_complex_gram_and_norm_equal_fraction_expression(self):
        rng=random.Random(2026112910)
        matrices=[((ZERO,ZERO),(ZERO,ZERO)),((ONE,ONE),(ONE,Q(F(-1)))),
                  ((Q(F(0),F(1)),Q(F(1),F(-1))),
                   (Q(F(1),F(1)),Q(F(0),F(-1))))]
        matrices += [tuple(tuple(Q(F(rng.randint(-17,17),rng.choice((1,2,3,5,7,11))),
                                     F(rng.randint(-17,17),rng.choice((1,2,3,5,7,11))))
                                   for _ in range(2)) for _ in range(2)) for _ in range(80)]
        for matrix in matrices:
            expected=fraction_norm(matrix)
            self.assertEqual(tail._integer_gram_2x2(matrix),fraction_gram(matrix))
            with patch.object(Q,'norm_squared',
                              side_effect=AssertionError('old squares used despite guard')):
                with patch.object(Q,'conj',
                                  side_effect=AssertionError('old complex products used despite guard')):
                    self.assertEqual(tail._norm_upper(matrix),expected)

    def test_guard_misses_preserve_successful_and_refused_cancellation(self):
        magnitude=1<<20
        z=Q(F(magnitude),F(magnitude))
        opposite=Q(F(-magnitude),F(-magnitude))
        matrix=((z,z),(z,opposite))
        for limit in (40,41,42,43,44,48):
            with patch.object(exact,'MAX_BITS',limit):
                self.assertIsNone(tail._integer_gram_2x2(matrix))
                self.assertEqual(outcome(tail._norm_upper,matrix),outcome(fraction_norm,matrix))
        with patch.object(exact,'MAX_BITS',48):
            self.assertEqual(tail._norm_upper(matrix),F(2*magnitude))
        rotation=((Q(F(3,5)),Q(F(4,5))),(Q(F(4,5)),Q(F(-3,5))))
        with patch.object(exact,'MAX_BITS',8):
            self.assertIsNone(tail._integer_gram_2x2(rotation))
            self.assertEqual(tail._norm_upper(rotation),F(1))
            self.assertEqual(fraction_norm(rotation),F(1))

    def test_extremes_and_dynamic_caps_match_every_fraction_refusal(self):
        huge=Q(F(float.fromhex('0x1.fffffffffffffp+1023')))
        tiny=Q(F(float.fromhex('0x0.0000000000001p-1022')))
        cases=[((huge,ZERO),(ZERO,tiny)),((huge,tiny),(tiny,huge)),
               ((Q(F(1,3),F(2,7)),Q(F(-3,5),F(4,11))),
                (Q(F(2,7),F(-1,5)),Q(F(3,11),F(2,3)))),
               ((ONE,ONE),(ZERO,ONE)),diagonal(ZERO)]
        for matrix in cases:
            for limit in (0,1,2,4,6,8,12,16,32,64,128,129,256,512,4096,32768):
                with patch.object(exact,'MAX_BITS',limit):
                    self.assertEqual(outcome(tail._norm_upper,matrix),
                                     outcome(fraction_norm,matrix),limit)

    def test_actual_cap_component_and_denominator_guard_boundaries(self):
        component_bits=(exact.MAX_BITS-8)//4
        denominator_bits=(exact.MAX_BITS-2)//4
        cases=[(diagonal(Q(F(1<<(component_bits-1)))),True),
               (diagonal(Q(F(1<<component_bits))),False),
               (diagonal(Q(F(1,1<<(denominator_bits-1)))),True),
               (diagonal(Q(F(1,1<<denominator_bits))),False)]
        for matrix,accepted in cases:
            self.assertEqual(tail._integer_gram_2x2(matrix) is not None,accepted)
            self.assertEqual(tail._norm_upper(matrix),fraction_norm(matrix))
        # Reject an impossible common scale before gcd or its multiplication.
        matrix=diagonal(Q(F(1,1<<1000)))
        with patch.object(exact,'MAX_BITS',64):
            with patch.object(tail,'gcd',side_effect=AssertionError('oversized scale explored')):
                self.assertIsNone(tail._integer_gram_2x2(matrix))

    def test_checked_roots_and_eigenvalue_addition_are_not_skipped(self):
        cases=[(((ONE,ONE),(ZERO,ONE)),12,1),
               (((ONE,ONE),(ONE,Q(F(-1)))),12,2),
               (((Q(F(1,3)),ZERO),(ZERO,Q(F(1,5)))),129,1)]
        for matrix,limit,root_calls in cases:
            with patch.object(exact,'MAX_BITS',limit):
                self.assertIsNotNone(tail._integer_gram_2x2(matrix))
                with self.assertRaises(MatrixBudgetError):fraction_norm(matrix)
                with patch.object(Q,'conj',side_effect=AssertionError('guard declined')):
                    with patch.object(tail,'sqrt_upper',wraps=tail.sqrt_upper) as roots:
                        with self.assertRaises(MatrixBudgetError):tail._norm_upper(matrix)
                        self.assertEqual(roots.call_count,root_calls)

    def test_optional_allocation_miss_and_independent_integer_cap(self):
        matrix=((ONE,ONE),(ZERO,ONE))
        expected=fraction_norm(matrix)
        with patch.object(tail,'_integer_gram_2x2',side_effect=MemoryError('optional allocation')):
            self.assertEqual(tail._norm_upper(matrix),expected)
        with patch.object(tail,'gcd',side_effect=MemoryError('optional scale allocation')):
            self.assertEqual(tail._norm_upper(matrix),expected)
        with patch.object(disk,'MAX_BITS',1):
            with patch.object(Q,'conj',side_effect=AssertionError('wrong module cap used')):
                self.assertEqual(tail._norm_upper(matrix),expected)

    def test_full_quotient_proofs_and_prepared_results_are_identical(self):
        rng=random.Random(20261129101)
        for n in (1,2,3,4):
            matrix=[[complex(rng.randint(-3,3)/8,rng.randint(-3,3)/8)
                     for _ in range(n)] for _ in range(n)]
            for degree in (0,4,16):
                coefficients=[[[complex(rng.randint(-3,3)/8,rng.randint(-3,3)/8)
                                for _ in range(2)] for _ in range(2)]
                              for _ in range(degree+1)]
                prepared=prepare_quotient_matrix(matrix,degree)
                proof=bound_quotient_matrix_polynomial(matrix,coefficients)
                self.assertEqual(proof,prepared.bound(coefficients))
                with patch.object(producer,'_norm_upper',fraction_norm):
                    expected=bound_quotient_matrix_polynomial(matrix,coefficients)
                    self.assertEqual(expected,prepared.bound(coefficients))
                self.assertEqual(proof,expected)
                self.assertTrue(verify_quotient_matrix_certificate(proof,matrix,coefficients))

    def test_other_dimensions_keep_r09_dispatch_and_square_counts(self):
        original_square=Q.norm_squared
        for n in (1,3,4):
            matrix=tuple(tuple(Q(F(i+j+1,7),F(i-j,5)) for j in range(n))
                         for i in range(n))
            expected=tail._norm_upper(matrix)
            calls=[]
            def square(value):
                calls.append(value)
                return original_square(value)
            with patch.object(tail,'_integer_gram_2x2',
                              side_effect=AssertionError('unrelated branch changed')):
                with patch.object(Q,'norm_squared',square):
                    self.assertEqual(tail._norm_upper(matrix),expected)
            self.assertEqual(len(calls),n*n)


if __name__=='__main__':unittest.main()
