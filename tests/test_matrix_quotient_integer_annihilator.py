"""Independent exact and refusal checks for integer matrix Horner."""
import copy
from contextlib import nullcontext
from fractions import Fraction as F
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial,
    prepare_quotient_verifier,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, pack_q


def scalar_matrix(value,n):
    return tuple(tuple(value if i==j else ZERO for j in range(n)) for i in range(n))


def polynomial(roots):
    result=(ONE,)
    for root in roots:
        out=[ZERO]*(len(result)+1)
        for index,value in enumerate(result):
            out[index]=out[index]-value*root
            out[index+1]=out[index+1]+value
        result=tuple(out)
    return result


def fraction_horner(a,center,q):
    """Independent Gaussian-Fraction formula, with no optimized helper calls."""
    def add(x,y):return x[0]+y[0],x[1]+y[1]
    def multiply(x,y):return x[0]*y[0]-x[1]*y[1],x[0]*y[1]+x[1]*y[0]
    n=len(a);zero=(F(0),F(0));one=(F(1),F(0))
    h=tuple(tuple((value.real-center.real,value.imag-center.imag) if i==j
                  else (value.real,value.imag) for j,value in enumerate(row))
            for i,row in enumerate(a))
    v=tuple(tuple(one if i==j else zero for j in range(n)) for i in range(n))
    for coefficient in reversed(q[:-1]):
        rows=[]
        for i in range(n):
            row=[]
            for j in range(n):
                value=zero
                for k in range(n):value=add(value,multiply(h[i][k],v[k][j]))
                if i==j:value=add(value,(coefficient.real,coefficient.imag))
                row.append(value)
            rows.append(tuple(row))
        v=tuple(rows)
    return all(value==zero for row in v for value in row)


class IntegerAnnihilatorTests(unittest.TestCase):
    def test_general_rational_dense_rank_one_shifts_match_fraction_formula(self):
        rng=random.Random(2026112911)
        def value():
            return Q(F(rng.randint(-5,5),rng.choice((2,3,5,7))),
                     F(rng.randint(-5,5),rng.choice((2,3,5,7))))
        for n in (1,2,3,4):
            for _ in range(6):
                center,alpha=value(),value()
                u=tuple(value() for _ in range(n));v=tuple(value() for _ in range(n))
                trace=sum((v[i]*u[i] for i in range(n)),ZERO)
                # H=alpha*I+u*v^T has characteristic roots alpha (n-1 times)
                # and alpha+v^T*u. This gives fully dense exact valid fixtures.
                q=polynomial((alpha,)*(n-1)+(alpha+trace,))
                a=tuple(tuple(u[i]*v[j]+(alpha+center if i==j else ZERO)
                              for j in range(n)) for i in range(n))
                bad=(q[0]+ONE,)+q[1:]
                self.assertTrue(fraction_horner(a,center,q))
                self.assertFalse(fraction_horner(a,center,bad))
                self.assertTrue(consumer._annihilates_fraction(a,center,q))
                guard=patch.object(consumer,'_annihilates_fraction',
                                   side_effect=AssertionError('integer Horner declined')) if n>1 else nullcontext()
                with guard:
                    self.assertTrue(consumer._annihilates(a,center,q))
                    self.assertFalse(consumer._annihilates(a,center,bad))

    def test_nonannihilation_false_is_not_an_optimization_miss(self):
        h=((ONE,ONE),(ZERO,ONE));q=(ZERO,ZERO,ONE)
        self.assertIs(consumer._integer_annihilates(h,q),False)
        with patch.object(consumer,'_annihilates_fraction',side_effect=AssertionError('false retried')):
            self.assertFalse(consumer._annihilates(h,ZERO,q))

    def test_scalar_path_and_upfront_shape_monic_checks_remain_original(self):
        scalar=Q(F(2,3),F(1,5));center=Q(F(1,7),F(-1,11))
        q=polynomial((scalar-center,))
        with patch.object(consumer,'_integer_annihilates',side_effect=AssertionError('scalar compiled')):
            self.assertTrue(consumer._annihilates(((scalar,),),center,q))
        h=scalar_matrix(ZERO,2)
        with patch.object(consumer,'_integer_annihilates',side_effect=AssertionError('invalid q compiled')):
            with patch.object(consumer,'_annihilates_fraction',side_effect=AssertionError('invalid q retried')):
                for bad in ((),(ONE,),(ZERO,ONE),(ZERO,ZERO,Q(F(2)))):
                    self.assertFalse(consumer._annihilates(h,ZERO,bad))

    def test_checked_center_subtraction_precedes_integer_compilation(self):
        a=scalar_matrix(Q(F(127)),2);center=Q(F(-127));q=(ZERO,ZERO,ONE)
        with patch.object(exact,'MAX_BITS',7):
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._annihilates_fraction(a,center,q)
            with patch.object(consumer,'_integer_annihilates',side_effect=AssertionError('unbounded H compiled')):
                with self.assertRaises(exact.MatrixBudgetError):consumer._annihilates(a,center,q)

    def test_guard_precedes_any_raw_stage_product(self):
        class ProductTrap(int):
            def __mul__(self,other):raise AssertionError('guard ran after integer product')
            def __rmul__(self,other):raise AssertionError('guard ran after integer product')
        compiled_h=(1,tuple((ProductTrap(1),0) for _ in range(4)),exact.MAX_BITS)
        compiled_q=(1,((0,0),(0,0),(1,0)),1)
        with patch.object(consumer,'_integer_vector',side_effect=(compiled_h,compiled_q)):
            self.assertIsNone(consumer._integer_annihilates(scalar_matrix(ZERO,2),(ZERO,ZERO,ONE)))

    def test_overlarge_product_cancellation_retains_original_refusal(self):
        h=((Q(F(16)),Q(F(16))),(Q(F(-16)),Q(F(-16))));q=(ZERO,ZERO,ONE)
        self.assertTrue(fraction_horner(h,ZERO,q))
        with patch.object(exact,'MAX_BITS',8):
            self.assertIsNone(consumer._integer_annihilates(h,q))
            with self.assertRaises(exact.MatrixBudgetError):consumer._annihilates_fraction(h,ZERO,q)
            with self.assertRaises(exact.MatrixBudgetError):consumer._annihilates(h,ZERO,q)

    def test_overlarge_prefix_with_bounded_products_retains_original_refusal(self):
        row=tuple(Q(F(value)) for value in (8,8,-8,-8));h=(row,)*4
        q=(ZERO,ZERO,ZERO,ZERO,ONE)
        self.assertTrue(fraction_horner(h,ZERO,q))
        with patch.object(exact,'MAX_BITS',7):
            for left in row:
                for right in row:left*right  # Every individual product fits.
            with self.assertRaises(exact.MatrixBudgetError):consumer._annihilates_fraction(h,ZERO,q)
            with self.assertRaises(exact.MatrixBudgetError):consumer._annihilates(h,ZERO,q)

    def test_complex_scalar_product_cancellation_retains_original_success(self):
        value=Q(F(12),F(5));h=scalar_matrix(value,2)
        q=(value*value,value.scale(F(-2)),ONE)
        with patch.object(exact,'MAX_BITS',7):
            # 12*12 itself takes eight bits, but (12+5i)^2 has components
            # 119 and120, both allowed by the original complex Q product.
            self.assertIsNone(consumer._integer_annihilates(h,q))
            self.assertTrue(consumer._annihilates_fraction(h,ZERO,q))
            self.assertTrue(consumer._annihilates(h,ZERO,q))

    def test_near_cap_denominator_and_lcm_misses_preserve_valid_annihilators(self):
        first=(1<<(exact.MAX_BITS-1))-1;second=first-2
        fixtures=((2,(ZERO,Q(F(-1,first)),ONE)),
                  (3,(ZERO,Q(F(1,first)),Q(F(1,second)),ONE)))
        for n,q in fixtures:
            h=scalar_matrix(ZERO,n)
            self.assertIsNone(consumer._integer_annihilates(h,q))
            self.assertTrue(consumer._annihilates_fraction(h,ZERO,q))
            self.assertTrue(consumer._annihilates(h,ZERO,q))

    def test_optional_compiler_and_transform_failures_use_original_horner(self):
        h=((ONE,ONE),(ONE,ONE));q=(ZERO,Q(F(-2)),ONE)
        expected=consumer._annihilates_fraction(h,ZERO,q)
        for helper,error in (('_integer_vector',MemoryError),('_integer_annihilates',MemoryError),
                             ('_integer_annihilates',ArithmeticError)):
            with patch.object(consumer,helper,side_effect=error):
                self.assertEqual(consumer._annihilates(h,ZERO,q),expected)

    def test_small_budget_sweep_matches_every_original_outcome(self):
        matrices=(((ONE,ONE),(ONE,ONE)),
                  ((Q(F(1,3)),Q(F(2,5))),(Q(F(-1,7)),Q(F(3,2)))),
                  scalar_matrix(Q(F(1),F(1)),3))
        def outcome(function,a,center,q):
            try:return ('value',function(a,center,q))
            except exact.MatrixBudgetError:return ('budget',)
        for a in matrices:
            n=len(a)
            for center in (ZERO,Q(F(1,3),F(1,5))):
                for q in ((ZERO,)*n+(ONE,),polynomial((Q(F(1)),)*n),
                          (Q(F(1,7)),)+(ZERO,)*(n-1)+(ONE,)):
                    for limit in (1,2,3,4,6,8,12,16,32,64):
                        with patch.object(exact,'MAX_BITS',limit):
                            self.assertEqual(outcome(consumer._annihilates,a,center,q),
                                             outcome(consumer._annihilates_fraction,a,center,q),
                                             (n,center,q,limit))

    def test_public_one_shot_prepared_and_noncanonical_annihilator_refusal(self):
        rng=random.Random(2026112911)
        for n in (2,3,4):
            matrix=[[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                     for _ in range(n)] for _ in range(n)]
            coefficients=[[[.25]],[[.5]],[[.125]],[[.75]]]
            report=bound_quotient_matrix_polynomial(matrix,coefficients)
            self.assertEqual(report['status'],'certified')
            with patch.object(consumer,'_annihilates_fraction',side_effect=AssertionError('public fast path declined')):
                self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
                checker=prepare_quotient_verifier(matrix,report,3)
                self.assertTrue(checker.verify(report,coefficients))
            bad=copy.deepcopy(report);bad['annihilator'][0][0][0]='0X0'
            self.assertFalse(verify_quotient_matrix_certificate(bad,matrix,coefficients))
            self.assertFalse(checker.verify(bad,coefficients))

    def test_public_near_cap_nondyadic_noncharacteristic_annihilator(self):
        matrix=[[.25+.5j if i==j else 0. for j in range(3)] for i in range(3)]
        coefficients=[[[1.]]]
        report=bound_quotient_matrix_polynomial(matrix,coefficients)
        first=(1<<(exact.MAX_BITS-1))-1;second=first-2
        report['annihilator']=[pack_q(value) for value in
                               (ZERO,Q(F(1,first)),Q(F(1,second)),ONE)]
        self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
        checker=prepare_quotient_verifier(matrix,report,0)
        self.assertTrue(checker.verify(report,coefficients))


if __name__=='__main__':unittest.main()
