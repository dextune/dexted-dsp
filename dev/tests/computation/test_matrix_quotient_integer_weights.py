"""Exact and budget differential checks for independent binomial setup."""
from fractions import Fraction as F
from math import comb
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_quotient_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE


class IntegerBinomialWeightTests(unittest.TestCase):
    def test_general_rational_complex_transform_matches_original(self):
        rng=random.Random(2026112904)
        def value():
            return Q(F(rng.randint(-5,5),rng.choice((2,3,5,7))),
                     F(rng.randint(-5,5),rng.choice((2,3,5,7))))
        for n in (1,2,3,4):
            for degree in (1,2,4,8,16):
                center=value()
                if center==ZERO:center=Q(F(1,3),F(1,5))
                q=tuple(value() for _ in range(n))+(ONE,)
                expected=consumer._binomial_weights_fraction(center,q,degree)
                with patch.object(consumer,'_binomial_weights_fraction',
                                  side_effect=AssertionError('integer transform declined')):
                    self.assertEqual(consumer._binomial_weights(center,q,degree),expected)

    def test_linear_annihilator_closed_form(self):
        # Modulo w+a, (c+w)^k equals (c-a)^k, including complex signs.
        for center,a in ((Q(F(1,3),F(2,5)),Q(F(-1,7),F(1,11))),
                         (Q(F(2,7)),Q(F(2,7))),
                         (Q(F(0),F(1)),Q(F(0),F(-1)))):
            expected=[];power=ONE
            for _ in range(17):
                expected.append((power,));power=power*(center-a)
            self.assertEqual(consumer._binomial_weights(center,(a,ONE),16),tuple(expected))

    def test_zero_center_and_constant_use_original_without_compilation(self):
        for center,q,degree in ((ZERO,(ONE,ONE),16),
                                (ZERO,(ONE,ZERO,ZERO,ONE),8),
                                (Q(F(2,3),F(1,5)),(ONE,ZERO,ONE),0)):
            expected=consumer._binomial_weights_fraction(center,q,degree)
            with patch.object(consumer,'_integer_vector',
                              side_effect=AssertionError('unnecessary integer compilation')):
                self.assertEqual(consumer._binomial_weights(center,q,degree),expected)

    def test_binomial_term_exhaustion_survives_exact_final_cancellation(self):
        # (1+w)^k modulo w+1 is zero for k>0, but the old binomial
        # computation still checks every scaled center term before summing.
        with patch.object(exact,'MAX_BITS',8):
            for q in ((ONE,ONE),(ZERO,ONE)):
                # For q=w, all but l=0 vanish, but the old code first
                # checks even the scaled terms later multiplied by zero.
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights_fraction(ONE,q,12)
                with self.assertRaises(exact.MatrixBudgetError):
                    consumer._binomial_weights(ONE,q,12)

    def test_complex_product_budget_is_checked_before_final_cancellation(self):
        center=Q(F(1),F(1));q=(center,ONE);degree=8
        with patch.object(exact,'MAX_BITS',10):
            powers=[ONE]
            for _ in range(degree):powers.append(powers[-1]*center)
            # Every old scaled center term fits, but a complex product
            # later exceeds ten bits although (c+w)^k mod(w+c) is zero.
            for k in range(degree+1):
                for l in range(k+1):powers[k-l].scale(F(comb(k,l)))
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._binomial_weights_fraction(center,q,degree)
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._binomial_weights(center,q,degree)

    def test_common_scale_admission_and_fallback_preserve_original_transform(self):
        center=Q(F(1,17));q=(center,ONE)
        expected=((ONE,),(ZERO,))  # (c+w)^1 modulo w+c is exactly zero.
        with patch.object(exact,'MAX_BITS',8):
            # Every old Fraction prefix has denominator at most17 (five
            # bits). R04 declined after compiling separate17*17 scales;
            # R16's shared row denominator17 safely admits the same result.
            self.assertEqual(consumer._binomial_weights_fraction(center,q,1),expected)
            self.assertEqual(consumer._integer_binomial_weights(center,q,1),expected)
            with patch.object(consumer,'_binomial_weights_fraction',
                              side_effect=AssertionError('safe shared scale declined')):
                self.assertEqual(consumer._binomial_weights(center,q,1),expected)
        with patch.object(exact,'MAX_BITS',5):
            self.assertIsNone(consumer._integer_binomial_weights(center,q,1))
            self.assertEqual(consumer._binomial_weights_fraction(center,q,1),expected)
            with patch.object(consumer,'_binomial_weights_fraction',
                              wraps=consumer._binomial_weights_fraction) as fallback:
                self.assertEqual(consumer._binomial_weights(center,q,1),expected)
                self.assertEqual(fallback.call_count,1)
        with patch.object(exact,'MAX_BITS',4):
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._binomial_weights_fraction(center,q,1)
            with self.assertRaises(exact.MatrixBudgetError):
                consumer._binomial_weights(center,q,1)
        denominator=(1<<(exact.MAX_BITS-1))-1
        center=Q(F(1,denominator));q=(center,ONE)
        self.assertIsNone(consumer._integer_binomial_weights(center,q,1))
        self.assertEqual(consumer._binomial_weights_fraction(center,q,1),expected)
        self.assertEqual(consumer._binomial_weights(center,q,1),expected)

    def test_optimization_allocation_failure_preserves_fraction_path(self):
        center=Q(F(1,3),F(1,5));q=(ONE,Q(F(2,7)),ONE)
        expected=consumer._binomial_weights_fraction(center,q,4)
        with patch.object(consumer,'_integer_vector',side_effect=MemoryError):
            self.assertEqual(consumer._binomial_weights(center,q,4),expected)
        with patch.object(consumer,'_integer_binomial_weights',side_effect=ArithmeticError):
            self.assertEqual(consumer._binomial_weights(center,q,4),expected)

    def test_small_budget_sweep_preserves_every_old_outcome(self):
        # Cover term, complex-product and partial-sum Q checks separately
        # from the Fraction-prefix contract used by coefficient reduction.
        centers=(ONE,Q(F(-1)),Q(F(1),F(1)),Q(F(3,2)),Q(F(1,3)))
        annihilators=((ONE,ONE),(Q(F(-1)),ONE),
                      (ZERO,Q(F(1,2)),ONE),(Q(F(1),F(-1)),ZERO,ONE))
        def outcome(function,center,q,degree):
            try:return ('value',function(center,q,degree))
            except exact.MatrixBudgetError:return ('budget',)
        for limit in (2,3,4,6,8,12,16):
            with patch.object(exact,'MAX_BITS',limit):
                for center in centers:
                    for q in annihilators:
                        for degree in (0,1,2,4,6):
                            self.assertEqual(
                                outcome(consumer._binomial_weights,center,q,degree),
                                outcome(consumer._binomial_weights_fraction,center,q,degree),
                                (limit,center,q,degree))


if __name__=='__main__':unittest.main()
