"""Exact producer contraction equivalence and checked-prefix budget boundaries."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial,
    prepare_quotient_matrix,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental._matrix_exact import (
    MatrixBudgetError, Q, ZERO, ONE, matrix_input, coefficient_input,
)
from dexted_dsp.experimental.matrix_quotient_verify import (
    _binomial_weights, _fraction_reduce,
)


def scalar_coefficients(values):
    return tuple(((value,),) for value in values)


def contraction_plan(weights,powers=None):
    """Supply a prechecked private plan to isolate contraction limit behavior."""
    weights=tuple(tuple(row) for row in weights)
    n=len(weights[0]);degree=len(weights)-1
    if powers is None:powers=(1,)*(max(degree,n)+1)
    return tuple(powers),weights,producer._quotient_columns(weights)


def reduce_with_plan(coefficients,plan):
    q=((0,0),)*len(plan[1][0])+((1,0),)
    return producer._quotient_coefficients(coefficients,ZERO,1,(0,0),q,plan)


def checked_plan(plan):
    return plan[0],plan[1],None


class IntegerQuotientProducerTests(unittest.TestCase):
    def test_exact_remainders_against_checked_and_fraction_reductions(self):
        rng=random.Random(2026112903)
        for n in (1,2,3,4):
            a,_=matrix_input([[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                               for _ in range(n)] for _ in range(n)])
            center,_=disk._disk(a)
            scale,c,q=producer._characteristic(a,center)
            rational=tuple(Q(F(x[0],scale**(n-j)),F(x[1],scale**(n-j)))
                           for j,x in enumerate(q))
            for degree in (0,1,4,8,16):
                plan=producer._quotient_weights(scale,c,q,degree)
                weights=_binomial_weights(center,rational,degree)
                for m in (1,2,4):
                    b,_=coefficient_input([[[complex(rng.randint(-4,4)/8,
                                                      rng.randint(-4,4)/8)
                                             for _ in range(m)] for _ in range(m)]
                                           for _ in range(degree+1)])
                    expected=producer._quotient_coefficients(
                        b,center,scale,c,q,checked_plan(plan))
                    self.assertEqual(expected,_fraction_reduce(b,weights))
                    if degree:
                        with patch.object(producer,'_product',
                                          side_effect=AssertionError('guard declined')):
                            actual=producer._quotient_coefficients(b,center,scale,c,q,plan)
                    else:
                        actual=producer._quotient_coefficients(b,center,scale,c,q,plan)
                    self.assertEqual(actual,expected,(n,degree,m))

    def test_guard_boundary_proves_all_original_checks_succeed(self):
        coefficients=scalar_coefficients((Q(F(3),F(-2)),Q(F(-1),F(3))))
        plan=contraction_plan((((2,-3),),((-3,-2),)))
        # Input bits 2 + weight bits 2 + ceil(log2(4)) 2 = 6.
        with patch.object(disk,'MAX_BITS',6):
            expected=reduce_with_plan(coefficients,checked_plan(plan))
            with patch.object(producer,'_product',
                              side_effect=AssertionError('unnecessary checked product')):
                self.assertEqual(reduce_with_plan(coefficients,plan),expected)
        # A conservative guard miss still uses the old cancellation behavior.
        with patch.object(disk,'MAX_BITS',5):
            with patch.object(producer,'_product',wraps=producer._product) as checked:
                self.assertEqual(reduce_with_plan(coefficients,plan),expected)
                self.assertEqual(checked.call_count,len(coefficients))

    def test_product_and_prefix_exhaustion_not_hidden_by_cancellation(self):
        cases=(
            # Individual scalar products exceed the old _mul precheck.
            ((Q(F(16)),Q(F(-16))),(((16,0),),((16,0),))),
            # Scalar products fit, but a complex component overflows _int.
            ((Q(F(16),F(16)),Q(F(-16),F(-16))),
             (((8,-8),),((8,-8),))),
            # Every complex product fits; a prefix overflows before final zero.
            (tuple(Q(F(x)) for x in (127,127,127,-127,-127,-127)),
             tuple(((1,0),) for _ in range(6))),
        )
        for values,weights in cases:
            coefficients=scalar_coefficients(values)
            plan=contraction_plan(weights)
            with patch.object(disk,'MAX_BITS',8):
                with self.assertRaises(MatrixBudgetError) as original:
                    reduce_with_plan(coefficients,checked_plan(plan))
                with self.assertRaises(MatrixBudgetError) as optimized:
                    reduce_with_plan(coefficients,plan)
                self.assertEqual(str(optimized.exception),str(original.exception))

    def test_guard_miss_keeps_successful_large_cancellation(self):
        coefficients=scalar_coefficients((Q(F(127)),Q(F(-127))))
        plan=contraction_plan((((1,0),),((1,0),)))
        with patch.object(disk,'MAX_BITS',8):
            with patch.object(producer,'_product',wraps=producer._product) as checked:
                self.assertEqual(reduce_with_plan(coefficients,plan),(((ZERO,),),))
                self.assertEqual(checked.call_count,2)
        coefficients=scalar_coefficients((Q(F(15),F(15)),Q(F(-15),F(-15))))
        plan=contraction_plan((((8,-8),),((8,-8),)))
        with patch.object(disk,'MAX_BITS',8):
            self.assertEqual(reduce_with_plan(coefficients,plan),(((ZERO,),),))

    def test_final_scaling_and_denominator_checks_remain(self):
        coefficients=scalar_coefficients((ZERO,ONE))
        plan=contraction_plan((((0,0),(0,0)),((0,0),(2,0))),
                              (1,128,16384))
        with patch.object(disk,'MAX_BITS',8):
            with self.assertRaises(MatrixBudgetError):
                reduce_with_plan(coefficients,checked_plan(plan))
            # The safe contraction is fused, but multiplying by scale^r fails.
            with patch.object(producer,'_product',
                              side_effect=AssertionError('guard declined')):
                with self.assertRaises(MatrixBudgetError):
                    reduce_with_plan(coefficients,plan)
        coefficients=scalar_coefficients((Q(F(1,128)),ZERO))
        plan=contraction_plan((((1,0),),((1,0),)),(1,128))
        with patch.object(disk,'MAX_BITS',8):
            for candidate in (plan,checked_plan(plan)):
                with self.assertRaises(MatrixBudgetError):
                    reduce_with_plan(coefficients,candidate)
        coefficients=scalar_coefficients((Q(F(16)),ZERO))
        plan=contraction_plan((((16,0),),((1,0),)))
        # Q has its own exact-rational cap, distinct from _mul's module cap.
        with patch.object(exact,'MAX_BITS',8):
            with self.assertRaises(MatrixBudgetError):
                reduce_with_plan(coefficients,checked_plan(plan))
            with patch.object(producer,'_product',
                              side_effect=AssertionError('wrong module budget used')):
                with self.assertRaises(MatrixBudgetError):
                    reduce_with_plan(coefficients,plan)

    def test_prepared_context_rechecks_current_integer_limit(self):
        matrix=[[1.]]
        for values,status in (((127,127,127,-127,-127,-127),'unknown'),
                              ((127,-127),'certified')):
            coefficients=[[[float(x)]] for x in values]
            fast=prepare_quotient_matrix(matrix,len(values)-1)
            with patch.object(producer,'_quotient_columns',return_value=None):
                checked=prepare_quotient_matrix(matrix,len(values)-1)
            with patch.object(disk,'MAX_BITS',8):
                report=fast.bound(coefficients)
                self.assertEqual(report,checked.bound(coefficients))
                self.assertEqual(report['status'],status)

    def test_optional_metadata_failure_and_constant_dispatch(self):
        q=((0,0),(0,0),(1,0))
        coefficients=scalar_coefficients((ONE,ZERO))
        with patch.object(producer,'_quotient_columns',side_effect=MemoryError):
            plan=producer._quotient_weights(1,(0,0),q,1)
            self.assertIsNone(plan[2])
            self.assertEqual(reduce_with_plan(coefficients,plan),(((ONE,),),))
        with patch.object(producer,'_quotient_columns',
                          side_effect=AssertionError('constant metadata compiled')):
            prepared=prepare_quotient_matrix([[.25,0.],[0.,.5]],0)
            report=prepared.bound([[[.75]]])
            self.assertEqual(report,bound_quotient_matrix_polynomial(
                [[.25,0.],[0.,.5]],[[[.75]]]))

    def test_public_proof_identity_and_immutable_prepared_reuse(self):
        matrix=[[.125+.25j,.125,0.],[.25j,.5,.125],[.125,0.,.375]]
        requests=[[[[.5+t/16,.25j],[.125,-.25]],
                   [[.125,0.],[.25,.125j]],[[.25,.5],[0.,.25]],
                   [[-.125,.25j],[.125,.0]],[[.0,-.125],[.25,-.0]]]
                  for t in range(8)]
        fast=prepare_quotient_matrix(matrix,4)
        snapshot=fast._weights
        with patch.object(producer,'_quotient_columns',return_value=None):
            checked=prepare_quotient_matrix(matrix,4)
            expected=[checked.bound(b) for b in requests]
            for b,proof in zip(requests,expected):
                self.assertEqual(proof,bound_quotient_matrix_polynomial(matrix,b))
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(fast.bound,requests))
        self.assertIs(fast._weights,snapshot)
        self.assertEqual(actual,expected)
        for b,proof in zip(requests,actual):
            self.assertEqual(proof,bound_quotient_matrix_polynomial(matrix,b))
            self.assertTrue(verify_quotient_matrix_certificate(proof,matrix,b))


if __name__=='__main__':unittest.main()
