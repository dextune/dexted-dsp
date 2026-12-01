"""F03e: exact quotient reduction, independent recurrence and forgery checks."""
import copy
from fractions import Fraction as F
from math import comb
import random
import unittest

from dexted_dsp.experimental import (bound_quotient_matrix_polynomial,
                                    verify_quotient_matrix_certificate)
from dexted_dsp.experimental._matrix_exact import Q,ZERO,ONE,pack,pack_q,unpack,matrix_input,coefficient_input
from dexted_dsp.experimental.matrix_disk import _disk
from dexted_dsp.experimental.matrix_quotient import _characteristic,_quotient_coefficients
from dexted_dsp.experimental.matrix_quotient_verify import _reduce,_annihilates


class QuotientTests(unittest.TestCase):
    def test_cancellation_and_constant_identity(self):
        coeffs=[[[float(F(comb(8,k))*F(-3,4)**(8-k))]] for k in range(9)]
        for a in ([[.75]],[[.75,.125],[0.,.75]]):
            p=bound_quotient_matrix_polynomial(a,coeffs)
            self.assertTrue(verify_quotient_matrix_certificate(p,a,coeffs))
            self.assertEqual(p['reduced_degree'],0)
            self.assertEqual(unpack(p['norm_upper']),0)
            self.assertEqual(unpack(p['constant_upper']),1)
        a=[[.6875,0.],[0.,.8125]]
        p=bound_quotient_matrix_polynomial(a,coeffs)
        self.assertTrue(verify_quotient_matrix_certificate(p,a,coeffs))
        self.assertEqual(p['reduced_degree'],0)
        self.assertEqual(unpack(p['norm_upper']),F(1,16)**8)
        b=[[[.5,0.],[0.,.25]]]
        self.assertEqual(unpack(bound_quotient_matrix_polynomial(a,b)['norm_upper']),F(1,2))

    def test_independent_exact_remainders(self):
        rng=random.Random(29112026)
        for n in range(1,5):
            for m in (1,2,4):
                for degree in (0,1,4,8,16):
                    a,_=matrix_input([[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                                       for _ in range(n)] for _ in range(n)])
                    b,_=coefficient_input([[[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                                      for _ in range(m)] for _ in range(m)] for _ in range(degree+1)])
                    center,_=_disk(a)
                    scale,c,q=_characteristic(a,center)
                    rational=tuple(Q(F(x[0],scale**(n-j)),F(x[1],scale**(n-j))) for j,x in enumerate(q))
                    self.assertTrue(_annihilates(a,center,rational))
                    self.assertEqual(_quotient_coefficients(b,center,scale,c,q),_reduce(b,center,rational))

    def test_forgery(self):
        a=[[.75,.125],[0.,.75]]
        b=[[[.125]],[[.25]],[[.5]]]
        p=bound_quotient_matrix_polynomial(a,b)
        self.assertTrue(verify_quotient_matrix_certificate(p,a,b))
        self.assertGreater(p['reduced_degree'],0)
        for key,value in [('center',pack_q(ZERO)),('radius_upper',pack(F(0))),
                          ('constant_upper',pack(F(1))),('norm_upper',pack(F(0))),
                          ('symbol_upper',pack(F(0))),('theorem','complete-crouzeix-2'),
                          ('status','unknown'),('reduced_degree',True)]:
            bad=copy.deepcopy(p);bad[key]=value
            self.assertFalse(verify_quotient_matrix_certificate(bad,a,b),key)
        bad=copy.deepcopy(p);bad['annihilator'][0]=pack_q(ONE)
        self.assertFalse(verify_quotient_matrix_certificate(bad,a,b))
        bad=copy.deepcopy(p);bad['annihilator'][-1]=pack_q(ZERO)
        self.assertFalse(verify_quotient_matrix_certificate(bad,a,b))
        bad=copy.deepcopy(p);bad['coefficient_norm_uppers'][0]=pack(F(0))
        self.assertFalse(verify_quotient_matrix_certificate(bad,a,b))
        self.assertFalse(verify_quotient_matrix_certificate(p,[[.75,.125],[-0.,.75]],b))
        self.assertFalse(verify_quotient_matrix_certificate(p,a,list(reversed(b))))
        with self.assertRaises(ValueError):bound_quotient_matrix_polynomial(a,b,theorem='complete-crouzeix-2')

    def test_complex_and_odd_dimension(self):
        a=[[.125+.25j,.125,0.],[.25j,.5,.125],[.125,0.,.375]]
        b=[[[.5,.25j],[.125,-.25]],[[.125,0.],[.25,.125j]],[[.25,.5],[0.,.25]]]
        p=bound_quotient_matrix_polynomial(a,b)
        self.assertTrue(verify_quotient_matrix_certificate(p,a,b),p.get('reason'))
        self.assertLess(p['reduced_degree'],len(a))
