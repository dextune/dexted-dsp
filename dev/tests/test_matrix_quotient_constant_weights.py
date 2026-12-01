"""The degree-zero basis shortcut retains the old checked one-bit floor."""
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial,
    prepare_quotient_verifier,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE


def outcome(function,center,q):
    try:return ('value',function(center,q,0))
    except exact.MatrixBudgetError:return ('budget',)


class ConstantWeightTests(unittest.TestCase):
    def test_basis_matches_original_for_every_supported_dimension(self):
        center=Q(F(2,3),F(-1,5))
        for n in (1,2,3,4):
            q=(Q(F(1,7),F(2,11)),)*n+(ONE,)
            expected=consumer._binomial_weights_fraction(center,q,0)
            with patch.object(consumer,'_binomial_weights_fraction',
                              side_effect=AssertionError('constant transform repeated')):
                actual=consumer._binomial_weights(center,q,0)
            self.assertEqual(actual,expected)
            self.assertEqual(actual,((ONE,)+(ZERO,)*(n-1),))

    def test_one_bit_budget_and_unused_center_coefficient_semantics(self):
        class UnusedCenter:
            def __eq__(self,other):raise AssertionError('degree-zero center was compared')
        huge_denominator=(1<<(exact.MAX_BITS-1))-1
        coefficient=Q(F(1,huge_denominator))
        for n in (0,1,2,3,4):
            q=(coefficient,)*n+(ONE,)
            for limit in (-1,0,1,2,8,exact.MAX_BITS):
                with patch.object(exact,'MAX_BITS',limit):
                    self.assertEqual(outcome(consumer._binomial_weights,UnusedCenter(),q),
                                     outcome(consumer._binomial_weights_fraction,UnusedCenter(),q),
                                     (n,limit))
        # Retain the old private helper's empty-row behavior as well.
        self.assertEqual(consumer._binomial_weights(UnusedCenter(),(),0),
                         consumer._binomial_weights_fraction(UnusedCenter(),(),0))

    def test_zero_constant_still_performs_the_checked_basis_construction(self):
        coefficients=(((ZERO,),),);q=(ZERO,ZERO,ONE)
        with patch.object(exact,'MAX_BITS',0):
            with self.assertRaises(exact.MatrixBudgetError):consumer._reduce(coefficients,ZERO,q)
            with patch.object(consumer,'_binomial_weights',consumer._binomial_weights_fraction):
                with self.assertRaises(exact.MatrixBudgetError):consumer._reduce(coefficients,ZERO,q)

    def test_nonconstant_binomial_transform_is_unchanged(self):
        for n in (1,2,3,4):
            q=(Q(F(1,7),F(-1,5)),)*n+(ONE,)
            for center in (ZERO,Q(F(1,3),F(1,11))):
                for degree in (1,4,16):
                    self.assertEqual(consumer._binomial_weights(center,q,degree),
                                     consumer._binomial_weights_fraction(center,q,degree))

    def test_public_constant_one_shot_and_prepared_keep_the_same_certificate(self):
        for n in (1,2,3,4):
            matrix=[[complex((i+j+1)/16.,(i-j)/16.) for j in range(n)] for i in range(n)]
            for m in (1,2,4):
                coefficients=[[[complex((i+j+1)/8.,(i-j)/16.) for j in range(m)] for i in range(m)]]
                report=bound_quotient_matrix_polynomial(matrix,coefficients)
                self.assertEqual(report['status'],'certified')
                with patch.object(consumer,'_binomial_weights',consumer._binomial_weights_fraction):
                    self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
                    checked=prepare_quotient_verifier(matrix,report,0)
                    self.assertTrue(checked.verify(report,coefficients))
                self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))
                shortcut=prepare_quotient_verifier(matrix,report,0)
                self.assertEqual(shortcut._weights,checked._weights)
                self.assertTrue(shortcut.verify(report,coefficients))


if __name__=='__main__':unittest.main()
