"""F03c: exact cancellation, independent translation, disk and identity checks."""
import copy
from fractions import Fraction as F
from math import comb
import random
import unittest

from dexted_dsp.experimental import (bound_centered_matrix_polynomial,
    verify_centered_matrix_certificate,bound_matrix_polynomial,verify_matrix_certificate)
from dexted_dsp.experimental._matrix_exact import Q,ZERO,ONE,pack,pack_q,unpack
from dexted_dsp.experimental.matrix_centered import _translate
from dexted_dsp.experimental.matrix_centered_verify import _translated_coefficients


def shifted(center,degree):
    return [[[float(F(comb(degree,k))*(-F(center))**(degree-k))]] for k in range(degree+1)]


class CenteredPolynomialTests(unittest.TestCase):
    def test_exact_shift_and_cancellation(self):
        coefficients=shifted(.75,8)
        for a in ([[.75]],[[.6875,0.],[0.,.8125]],[[.75,.125],[0.,.75]]):
            old=bound_matrix_polynomial(a,coefficients)
            new=bound_centered_matrix_polynomial(a,coefficients)
            self.assertTrue(verify_matrix_certificate(old,a,coefficients))
            self.assertTrue(verify_centered_matrix_certificate(new,a,coefficients))
            self.assertLess(unpack(new['norm_upper']),unpack(old['norm_upper']))
            if len(a)==1:
                self.assertEqual(unpack(new['norm_upper']),0)
            else:
                self.assertGreater(unpack(new['norm_upper']),0)
        a=[[.6875,0.],[0.,.8125]]
        new=bound_centered_matrix_polynomial(a,coefficients)
        self.assertGreaterEqual(unpack(new['norm_upper']),F(1,16)**8)

    def test_independent_translation_and_point_evaluation(self):
        rng=random.Random(20261129)
        for n in (1,2,4):
            for degree in (0,1,4,8,16):
                coefficients=tuple(tuple(tuple(Q(F(rng.randint(-8,8),16),F(rng.randint(-8,8),16))
                    for _ in range(n)) for _ in range(n)) for _ in range(degree+1))
                center=Q(F(3,7),F(-2,9))
                translated=_translate(coefficients,center)
                self.assertEqual(translated,_translated_coefficients(coefficients,center))
                w=Q(F(1,11),F(-2,13))
                for i in range(n):
                    for j in range(n):
                        def evaluate(values,z):
                            s=ZERO
                            for v in reversed(values):s=s*z+v
                            return s
                        self.assertEqual(evaluate([b[i][j] for b in coefficients],center+w),
                                         evaluate([b[i][j] for b in translated],w))

    def test_complex_matrix_coefficients_and_generator(self):
        a=[[.5+.25j,.125j],[.0625,.5+.25j]]
        b=[[[.25,.125j],[-.25,.5]],[[.125,.5],[.25j,-.5]],[[.5j,0.],[.125,.25]]]
        proof=bound_centered_matrix_polynomial((iter(r) for r in a),
                                               ((iter(r) for r in c) for c in b))
        self.assertTrue(verify_centered_matrix_certificate(proof,(iter(r) for r in a),
                         ((iter(r) for r in c) for c in b)))
        self.assertFalse(verify_centered_matrix_certificate(proof,a,list(reversed(b))))
        self.assertFalse(verify_matrix_certificate(proof,a,b))
        self.assertFalse(verify_centered_matrix_certificate(bound_matrix_polynomial(a,b),a,b))

    def test_tampering_and_boundaries(self):
        a=[[.75,.125],[0.,.75]]
        b=shifted(.75,8)
        proof=bound_centered_matrix_polynomial(a,b)
        self.assertTrue(verify_centered_matrix_certificate(proof,a,b))
        for key,value in [('center',pack_q(ZERO)),('radius_upper',pack(F(0))),
                          ('constant_upper',pack(F(2))),('norm_upper',pack(F(0))),
                          ('symbol_upper',pack(F(0))),('theorem','complete-crouzeix-2'),
                          ('status','unknown')]:
            bad=copy.deepcopy(proof);bad[key]=value
            self.assertFalse(verify_centered_matrix_certificate(bad,a,b),key)
        bad=copy.deepcopy(proof);bad['entry_magnitude_uppers'][-1][0][0]=pack(F(0))
        self.assertFalse(verify_centered_matrix_certificate(bad,a,b))
        bad=copy.deepcopy(proof);bad['coefficient_norm_uppers'][-1]=pack(F(0))
        self.assertFalse(verify_centered_matrix_certificate(bad,a,b))
        bad=copy.deepcopy(proof);bad['numerical_range']['vertices'].pop()
        self.assertFalse(verify_centered_matrix_certificate(bad,a,b))
        self.assertFalse(verify_centered_matrix_certificate(proof,[[.75,.125],[-0.,.75]],b))
        self.assertFalse(verify_centered_matrix_certificate(proof,a,b[:-1]))
        with self.assertRaises(ValueError):bound_centered_matrix_polynomial(a,b,theorem='complete-crouzeix-2')
        self.assertFalse(verify_centered_matrix_certificate({},a,b))
        zero=bound_centered_matrix_polynomial(a,[[[0.]],[[0.]]])
        self.assertTrue(verify_centered_matrix_certificate(zero,a,[[[0.]],[[0.]]]))
        self.assertEqual(unpack(zero['norm_upper']),0)
