"""Differential checks for exact norm-square reuse in larger coefficient blocks."""
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    verify_quotient_matrix_certificate, certify_decay_tail, verify_decay_tail,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental import matrix_tail as tail
from dexted_dsp.experimental._matrix_exact import Q, ZERO, MatrixBudgetError


def original_norm_upper(matrix):
    """Literal previous norm expression, including all old check positions."""
    n=len(matrix)
    if n==1:
        return tail.sqrt_upper(matrix[0][0].norm_squared(),tail._NORM_BITS)
    if n==2:
        x=tail.bounded(sum((row[0].norm_squared() for row in matrix),F(0)))
        y=tail.bounded(sum((row[1].norm_squared() for row in matrix),F(0)))
        w=matrix[0][0].conj()*matrix[0][1]+matrix[1][0].conj()*matrix[1][1]
        radicand=tail.bounded(((x-y)/2)**2+w.norm_squared())
        eigen_upper=tail.bounded((x+y)/2+tail.sqrt_upper(radicand,tail._NORM_BITS))
        return tail.sqrt_upper(eigen_upper,tail._NORM_BITS)
    frobenius2=tail.bounded(sum((v.norm_squared() for row in matrix for v in row),F(0)))
    absolute=[[tail.sqrt_upper(v.norm_squared(),tail._NORM_BITS) for v in row]
              for row in matrix]
    row_max=max(sum(row,F(0)) for row in absolute)
    col_max=max(sum((row[j] for row in absolute),F(0)) for j in range(n))
    return tail.sqrt_upper(min(frobenius2,tail.bounded(row_max*col_max)),tail._NORM_BITS)


def outcome(function,matrix):
    try:return 'value',function(matrix)
    except MatrixBudgetError as exc:return 'limit',str(exc)


class MatrixNormSquareReuseTests(unittest.TestCase):
    def test_general_rational_complex_values_match_original_expression(self):
        rng=random.Random(2026112909)
        for n in (1,2,3,4):
            for _ in range(20):
                matrix=tuple(tuple(Q(F(rng.randint(-9,9),rng.choice((1,2,3,5,7,11))),
                                     F(rng.randint(-9,9),rng.choice((1,2,3,5,7,11))))
                                   for _ in range(n)) for _ in range(n))
                self.assertEqual(tail._norm_upper(matrix),original_norm_upper(matrix))
            zero=tuple((ZERO,)*n for _ in range(n))
            self.assertEqual(tail._norm_upper(zero),F(0))

    def test_one_square_per_entry_and_small_dimension_controls(self):
        original_square=Q.norm_squared
        for n in (1,2,3,4):
            matrix=tuple(tuple(Q(F(i+j+1,7),F(i-j,5)) for j in range(n))
                         for i in range(n))
            counts=[]
            results=[]
            for function in (original_norm_upper,tail._norm_upper):
                seen=[]
                def square(value):
                    seen.append(value)
                    return original_square(value)
                with patch.object(Q,'norm_squared',square):
                    results.append(function(matrix))
                counts.append(len(seen))
            self.assertEqual(results[0],results[1])
            # The separate guarded Gram path now handles the 2x2 case.
            expected={1:(1,1),2:(5,0),3:(18,9),4:(32,16)}[n]
            self.assertEqual(tuple(counts),expected)

    def test_first_pass_addition_order_and_final_sum_check_are_identical(self):
        class EndFirstPass(Exception):pass
        original_add=F.__add__
        original_square=Q.norm_squared
        for n in (3,4):
            matrix=tuple(tuple(Q(F(i+j+1,7),F(i-j,5)) for j in range(n))
                         for i in range(n))
            traces=[]
            for function in (original_norm_upper,tail._norm_upper):
                events=[]
                def add(left,right):
                    events.append(('add',left,right))
                    return original_add(left,right)
                def square(value):
                    events.append(('square',value))
                    return original_square(value)
                def sum_check(value):
                    events.append(('frobenius_check',value))
                    raise EndFirstPass
                with patch.object(F,'__add__',add),patch.object(Q,'norm_squared',square):
                    with patch.object(tail,'bounded',sum_check):
                        with self.assertRaises(EndFirstPass):function(matrix)
                traces.append(events)
            self.assertEqual(traces[0],traces[1])

    def test_bit_budget_outcomes_and_initial_failure_order(self):
        huge=F(float.fromhex('0x1.fffffffffffffp+1023'))
        tiny=F(float.fromhex('0x0.0000000000001p-1022'))
        original_square=Q.norm_squared
        for n in (3,4):
            matrices=[tuple(tuple(Q(F(15)) if i==j else ZERO for j in range(n))
                            for i in range(n)),
                      tuple(tuple(Q(F(1,3)) for _ in range(n)) for _ in range(n)),
                      tuple(tuple(Q(F(1,7),F(2,5)) for _ in range(n)) for _ in range(n)),
                      tuple(tuple(Q(huge,tiny) if i==j else ZERO for j in range(n))
                            for i in range(n))]
            for matrix in matrices:
                for bits in (1,4,8,9,10,16,32,64,128,255,256,4096,32768):
                    with patch.object(exact,'MAX_BITS',bits):
                        self.assertEqual(outcome(tail._norm_upper,matrix),
                                         outcome(original_norm_upper,matrix),(n,bits))
            matrix=tuple(tuple(Q(F(16)) if i==j==1 else ZERO for j in range(n))
                         for i in range(n))
            traces=[]
            for function in (original_norm_upper,tail._norm_upper):
                seen=[]
                def square(value):
                    seen.append(value)
                    return original_square(value)
                with patch.object(exact,'MAX_BITS',8),patch.object(Q,'norm_squared',square):
                    self.assertEqual(outcome(function,matrix)[0],'limit')
                traces.append(seen)
            self.assertEqual(traces[0],traces[1])

    def test_induced_product_cap_is_checked_even_when_frobenius_is_smaller(self):
        matrix=tuple((Q(F(1,3)),)*3 for _ in range(3))
        for function in (original_norm_upper,tail._norm_upper):
            # Each rounded absolute value fits 128 bits; their induced product
            # needs 255 bits, although the exact Frobenius squared bound is 1.
            with patch.object(exact,'MAX_BITS',128):
                with patch.object(tail,'bounded',wraps=tail.bounded) as bounded:
                    with self.assertRaises(MatrixBudgetError):function(matrix)
                    self.assertEqual(bounded.call_count,2)
                    self.assertEqual(bounded.call_args_list[0].args[0],F(1))
            with patch.object(exact,'MAX_BITS',255):
                self.assertEqual(function(matrix),F(1))

    def test_full_quotient_proofs_for_three_and_four_dimensional_coefficients(self):
        rng=random.Random(20261129091)
        for n in (1,2,3,4):
            matrix=[[complex(rng.randint(-3,3)/8,rng.randint(-3,3)/8)
                     for _ in range(n)] for _ in range(n)]
            for m in (3,4):
                for degree in (0,4,16):
                    coefficients=[[[complex(rng.randint(-3,3)/8,rng.randint(-3,3)/8)
                                    for _ in range(m)] for _ in range(m)]
                                  for _ in range(degree+1)]
                    prepared=prepare_quotient_matrix(matrix,degree)
                    proof=bound_quotient_matrix_polynomial(matrix,coefficients)
                    self.assertEqual(proof,prepared.bound(coefficients))
                    with patch.object(producer,'_norm_upper',original_norm_upper):
                        expected=bound_quotient_matrix_polynomial(matrix,coefficients)
                        self.assertEqual(expected,prepared.bound(coefficients))
                    self.assertEqual(proof,expected)
                    self.assertTrue(verify_quotient_matrix_certificate(proof,matrix,coefficients))

    def test_block_tail_proofs_remain_identical_for_larger_matrices(self):
        for n in (3,4):
            matrix=[[.25 if i==j else .0625j for j in range(n)] for i in range(n)]
            proof=certify_decay_tail(matrix,16,.1,method='block-contraction',max_block=4)
            with patch.object(tail,'_norm_upper',original_norm_upper):
                expected=certify_decay_tail(matrix,16,.1,method='block-contraction',max_block=4)
            self.assertEqual(proof,expected)
            self.assertTrue(verify_decay_tail(proof,matrix,16,.1))


if __name__=='__main__':unittest.main()
