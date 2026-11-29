"""Independent rational checks for guarded integer consumer contractions."""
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
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, bounded, pack, pack_q


def fraction_reference(coefficients,weights):
    """The pre-optimization Fraction contract, including each checked prefix."""
    result=[]
    for column in zip(*weights):
        matrix=[]
        for row in range(len(coefficients[0])):
            entries=[]
            for col in range(len(coefficients[0])):
                real=imag=F(0)
                for coefficient,weight in zip(coefficients,column):
                    value=coefficient[row][col]
                    if value==ZERO or weight==ZERO:continue
                    real=bounded(real+value.real*weight.real-value.imag*weight.imag)
                    imag=bounded(imag+value.real*weight.imag+value.imag*weight.real)
                entries.append(Q(real,imag))
            matrix.append(tuple(entries))
        result.append(tuple(matrix))
    while len(result)>1 and all(x==ZERO for row in result[-1] for x in row):
        result.pop()
    return tuple(result)


def scalar_coefficients(values):
    return tuple(((value,),) for value in values)


class IntegerQuotientConsumerTests(unittest.TestCase):
    def test_nondyadic_complex_remainders_against_fraction_prefixes(self):
        rng=random.Random(2026112901)
        def value():
            return Q(F(rng.randint(-7,7),rng.choice((1,2,3,5,7))),
                     F(rng.randint(-7,7),rng.choice((1,2,3,5,7))))
        for n in (1,2,3,4):
            q=tuple(value() for _ in range(n))+(ONE,)
            center=value()
            for degree in (0,1,4,16):
                weights=consumer._binomial_weights(center,q,degree)
                columns=consumer._integer_columns(weights)
                self.assertIsNotNone(columns)
                for m in (1,2,4):
                    coefficients=tuple(tuple(tuple(value() for _ in range(m))
                                             for _ in range(m))
                                       for _ in range(degree+1))
                    expected=fraction_reference(coefficients,weights)
                    guard=(patch.object(consumer,'_fraction_reduce',
                                       side_effect=AssertionError('fast path declined'))
                           if degree else nullcontext())
                    with guard:
                        self.assertEqual(consumer._reduce(coefficients,center,q),expected)
                        self.assertEqual(consumer._reduce(coefficients,center,q,
                                                         weights,columns),expected)

    def test_complex_sign_and_zero_columns(self):
        coefficients=scalar_coefficients((Q(F(0),F(1)),Q(F(1),F(1))))
        weights=((Q(F(0),F(1)),ZERO),(Q(F(1),F(-1)),ZERO))
        # i*i + (1+i)*(1-i) = 1; the zero high column is trimmed.
        expected=(((ONE,),),)
        self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ZERO,ONE),weights),
                         expected)

    def test_conservative_scale_miss_preserves_successful_cancellation(self):
        coefficients=scalar_coefficients((Q(F(17)),Q(F(-19))))
        weights=((Q(F(1,17)),),(Q(F(1,19)),))
        with patch.object(exact,'MAX_BITS',8):
            self.assertIsNone(consumer._integer_columns(weights))
            self.assertEqual(fraction_reference(coefficients,weights),(((ZERO,),),))
            self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),weights),
                             (((ZERO,),),))
            # A failed compilation cached in a prepared context is not retried.
            with patch.object(consumer,'_integer_columns',
                              side_effect=AssertionError('unexpected recompile')):
                self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),
                                                 weights,None),(((ZERO,),),))

    def test_prefix_exhaustion_is_not_hidden_by_final_cancellation(self):
        coefficients=scalar_coefficients(tuple(Q(F(x)) for x in
                                               (127,127,127,-127,-127,-127)))
        weights=tuple((ONE,) for _ in coefficients)
        with patch.object(exact,'MAX_BITS',8):
            columns=consumer._integer_columns(weights)
            self.assertIsNone(consumer._integer_reduce(coefficients,columns))
            with self.assertRaises(exact.MatrixBudgetError):
                fraction_reference(coefficients,weights)
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._reduce(coefficients,ZERO,(ZERO,ONE),weights,columns)
        # The guard can decline even when every prefix fits; fallback keeps it valid.
        coefficients=scalar_coefficients((Q(F(127)),Q(F(-127))))
        with patch.object(exact,'MAX_BITS',8):
            self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),
                                             ((ONE,),(ONE,))),(((ZERO,),),))

    def test_actual_bit_budget_scale_fallback(self):
        first=(1<<(exact.MAX_BITS-1))-1
        second=(1<<(exact.MAX_BITS-1))-3
        coefficients=scalar_coefficients((Q(F(first)),Q(F(-second))))
        weights=((Q(F(1,first)),),(Q(F(1,second)),))
        self.assertIsNone(consumer._integer_columns(weights))
        self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),weights),
                         fraction_reference(coefficients,weights))

    def test_optimization_allocation_failure_uses_original_reducer(self):
        coefficients=scalar_coefficients((ONE,ZERO))
        weights=((ONE,),(ONE,))
        with patch.object(consumer,'_integer_vector',side_effect=MemoryError):
            self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),weights),
                             (((ONE,),),))
        with patch.object(consumer,'_integer_reduce',side_effect=MemoryError):
            self.assertEqual(consumer._reduce(coefficients,ZERO,(ZERO,ONE),weights),
                             (((ONE,),),))

    def test_constant_and_zero_dispatch_preserve_weight_budget(self):
        constant=scalar_coefficients((Q(F(3,7),F(2,5)),))
        zero=scalar_coefficients((ZERO,ZERO,ZERO))
        with patch.object(consumer,'_integer_columns',
                          side_effect=AssertionError('unnecessary integer compilation')):
            self.assertEqual(consumer._reduce(constant,ZERO,(ZERO,ZERO,ONE)),constant)
            self.assertEqual(consumer._reduce(zero,ZERO,(ZERO,ZERO,ONE)),(((ZERO,),),))
        with patch.object(consumer,'_binomial_weights',
                          side_effect=exact.MatrixBudgetError('weight exhaustion')):
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._reduce(zero,ZERO,(ZERO,ONE))
        # A real old-weight overflow must still fail on an all-zero request.
        large_center=Q(F(127))
        with patch.object(exact,'MAX_BITS',8):
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._reduce(zero,large_center,(ZERO,ONE))
        matrix=[[.25,0.],[0.,.5]]
        coefficients=[[[.75]]]
        report=bound_quotient_matrix_polynomial(matrix,coefficients)
        with patch.object(consumer,'_integer_columns',
                          side_effect=AssertionError('constant setup must not compile')):
            checker=prepare_quotient_verifier(matrix,report,0)
            self.assertTrue(checker.verify(report,coefficients))

    def test_constant_remainder_retains_original_component_caps(self):
        coefficients=(((Q(F(3,7),F(2,5)),ZERO),(ONE,Q(F(-5,3)))),)
        weights=((ONE,ZERO,ZERO),)
        q=(ZERO,ZERO,ZERO,ONE)
        expected=consumer._fraction_reduce(coefficients,weights)
        with patch.object(consumer,'_fraction_reduce',
                          side_effect=AssertionError('unnecessary constant contraction')):
            self.assertEqual(consumer._reduce(coefficients,ZERO,q,weights,None),expected)
        # Exercise cached weights with a subsequently lowered arithmetic cap.
        for limit,value in ((8,Q(F(257))),(8,Q(F(1,257))),(0,ZERO)):
            coefficients=scalar_coefficients((value,))
            with patch.object(exact,'MAX_BITS',limit):
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._fraction_reduce(coefficients,weights)
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._reduce(coefficients,ZERO,q,weights,None)

    def test_public_noncharacteristic_annihilator_and_tampering(self):
        matrix=[[0.,0.],[0.,0.]]
        coefficients=[[[0.]],[[0.]],[[1.]]]
        report=bound_quotient_matrix_polynomial(matrix,coefficients)
        # Any monic degree-n annihilator is allowed by v1. For the zero base,
        # w*(w-1/3) is valid and w^2 reduces to w/3, also zero on radius 0.
        report.update(annihilator=[pack_q(ZERO),pack_q(Q(F(-1,3))),pack_q(ONE)],
                      reduced_degree=1,coefficient_norm_uppers=[pack(F(0)),pack(F(1,3))],
                      constant_upper=pack(F(3)),symbol_upper=pack(F(0)),norm_upper=pack(F(0)))
        self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
        checker=prepare_quotient_verifier(matrix,report,2)
        self.assertTrue(checker.verify(report,coefficients))
        for field in ('center','annihilator'):
            bad=copy.deepcopy(report)
            if field=='center':bad[field][0][0]='0X0'
            else:bad[field][0][0][0]='0X0'
            self.assertFalse(checker.verify(bad,coefficients))
            self.assertFalse(verify_quotient_matrix_certificate(bad,matrix,coefficients))
        bad=copy.deepcopy(report)
        bad['coefficient_norm_uppers'][1]=pack(F(0))
        self.assertFalse(checker.verify(bad,coefficients))

    def test_public_binary64_extremes_and_zero_polynomial(self):
        matrix=[[0.]]
        huge=float.fromhex('0x1.fffffffffffffp+1023')
        tiny=float.fromhex('0x0.0000000000001p-1022')
        for coefficients in ([[[huge]],[[tiny]],[[-huge]]],
                             [[[0.]],[[0.]],[[0.]]],[[[tiny]]]):
            report=bound_quotient_matrix_polynomial(matrix,coefficients)
            self.assertEqual(report['status'],'certified')
            self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
            checker=prepare_quotient_verifier(matrix,report,len(coefficients)-1)
            self.assertTrue(checker.verify(report,coefficients))


if __name__=='__main__':unittest.main()
