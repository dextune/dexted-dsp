"""Exact trace-centered disk geometry, translation and certificate binding."""
import copy
from fractions import Fraction as F
from math import comb
import random
import unittest

from dexted_dsp.experimental import bound_disk_matrix_polynomial,verify_disk_matrix_certificate
from dexted_dsp.experimental._matrix_exact import Q,ZERO,pack,pack_q,unpack
from dexted_dsp.experimental.matrix_disk import _disk,_translate_integer
from dexted_dsp.experimental.matrix_disk_verify import _disk_valid,_translated
from dexted_dsp.experimental._matrix_exact import matrix_input


class DiskPolynomialTests(unittest.TestCase):
    def test_exact_known_disks(self):
        for matrix,center,radius in [
            ([[.75]],Q(F(3,4)),F(0)),
            ([[.75,.125],[0.,.75]],Q(F(3,4)),F(1,16)),
            ([[.6875,0.],[0.,.8125]],Q(F(3,4)),F(1,16)),
            ([[0.,-.5],[.5,0.]],ZERO,F(1,2)),
            ([[0.,.5j],[-.5j,0.]],ZERO,F(1,2)),
        ]:
            a,_=matrix_input(matrix)
            c,r=_disk(a)
            self.assertEqual((c,r),(center,radius))
            self.assertTrue(_disk_valid(a,c,r))
            if r:
                self.assertFalse(_disk_valid(a,c,r/2))

    def test_exact_rayleigh_containment(self):
        rng=random.Random(7292026)
        for n in range(1,5):
            for _ in range(8):
                a,_=matrix_input([[complex(rng.randint(-8,8)/16,rng.randint(-8,8)/16)
                                   for _ in range(n)] for _ in range(n)])
                center,r=_disk(a)
                self.assertTrue(_disk_valid(a,center,r))
                for _ in range(8):
                    v=[Q(F(rng.randint(-4,4)),F(rng.randint(-4,4))) for _ in range(n)]
                    scale=sum((x.norm_squared() for x in v),F(0))
                    if not scale:continue
                    z=sum((v[i].conj()*a[i][j]*v[j] for i in range(n) for j in range(n)),ZERO)
                    self.assertLessEqual((z.scale(1/scale)-center).norm_squared(),r*r)

    def test_independent_translation(self):
        rng=random.Random(20261129)
        for n in (1,2,4):
            for degree in (0,1,4,8,16):
                b=tuple(tuple(tuple(Q(F(rng.randint(-9,9),32),F(rng.randint(-9,9),64))
                       for _ in range(n)) for _ in range(n)) for _ in range(degree+1))
                for c in (ZERO,Q(F(3,7),F(-2,9)),Q(F(3,4))):
                    self.assertEqual(_translate_integer(b,c),_translated(b,c))
        a=[[.75,.125],[0.,.75]]
        b=[[[float(F(comb(8,j))*F(-3,4)**(8-j))]] for j in range(9)]
        p=bound_disk_matrix_polynomial(a,b)
        self.assertTrue(verify_disk_matrix_certificate(p,a,b))
        self.assertLess(unpack(p['norm_upper']),F(1,10**8))

    def test_binding_tampering_and_zero(self):
        a=[[.75,.125],[0.,.75]]
        b=[[[.25]],[[.5]],[[1.]]]
        p=bound_disk_matrix_polynomial(a,b)
        self.assertTrue(verify_disk_matrix_certificate(p,a,b))
        for key,value in [('center',pack_q(ZERO)),('radius_upper',pack(F(0))),
                          ('constant_upper',pack(F(2))),('norm_upper',pack(F(0))),
                          ('symbol_upper',pack(F(0))),('theorem','complete-crouzeix-2'),
                          ('status','unknown')]:
            q=copy.deepcopy(p);q[key]=value
            self.assertFalse(verify_disk_matrix_certificate(q,a,b),key)
        q=copy.deepcopy(p);q['coefficient_norm_uppers'][-1]=pack(F(0))
        self.assertFalse(verify_disk_matrix_certificate(q,a,b))
        self.assertFalse(verify_disk_matrix_certificate(p,[[.75,.125],[-0.,.75]],b))
        self.assertFalse(verify_disk_matrix_certificate(p,a,list(reversed(b))))
        z=bound_disk_matrix_polynomial([[.75]],[[[.5625]],[[-1.5]],[[1.]]])
        self.assertTrue(verify_disk_matrix_certificate(z,[[.75]],[[[.5625]],[[-1.5]],[[1.]]]))
        self.assertEqual(unpack(z['norm_upper']),0)
        with self.assertRaises(ValueError):
            bound_disk_matrix_polynomial(a,b,theorem='complete-crouzeix-2')
