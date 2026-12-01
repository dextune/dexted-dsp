"""Prepared quotient contexts preserve the v1 independent proof contract."""
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import random
import unittest
from dataclasses import FrozenInstanceError

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, verify_quotient_matrix_certificate,
    prepare_quotient_matrix, prepare_quotient_verifier)
from dexted_dsp.experimental._matrix_exact import pack, pack_q, ZERO, ONE
from fractions import Fraction


class PreparedQuotientTests(unittest.TestCase):
    def test_canonical_equivalence_and_concurrent_reuse(self):
        rng = random.Random(20261129)
        def matrix(n):
            return [[complex(rng.randint(-4,4)/8, rng.randint(-4,4)/8)
                     for _ in range(n)] for _ in range(n)]
        for n, m, d in ((1,1,8),(2,2,8),(3,2,6),(4,2,16),(2,1,0)):
            a=matrix(n)
            polys=[[matrix(m) for _ in range(d+1)] for _ in range(4)]
            prod=prepare_quotient_matrix(a,d)
            first=prod.bound(polys[0])
            verifier=prepare_quotient_verifier(a,first,d)
            def check(b):
                p=json.loads(json.dumps(prod.bound(b),allow_nan=False))
                self.assertEqual(p,bound_quotient_matrix_polynomial(a,b))
                self.assertTrue(verifier.verify(p,b))
                self.assertTrue(verify_quotient_matrix_certificate(p,a,b))
                return p
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(len(list(pool.map(check,polys))),4)

    def test_owned_base_and_signed_zero(self):
        a=[[.75,.125],[-0.,.75]]
        b=[[[.125]],[[.25]],[[.5]]]
        original=copy.deepcopy(a)
        prod=prepare_quotient_matrix(a,2)
        p=prod.bound(b)
        ver=prepare_quotient_verifier(a,p,2)
        a[1][0]=0.
        self.assertFalse(verify_quotient_matrix_certificate(p,a,b))
        with self.assertRaises(ValueError):
            prepare_quotient_verifier(a,p,2)
        a[0][0]=.5
        p['matrix_hex'][0][0][0]='0x0.0p+0'
        self.assertFalse(ver.verify(p,b))
        fresh=prod.bound(b)
        self.assertEqual(fresh,bound_quotient_matrix_polynomial(original,b))
        self.assertTrue(ver.verify(fresh,b))
        with self.assertRaises(FrozenInstanceError):
            prod._degree=1
        with self.assertRaises(FrozenInstanceError):
            ver._degree=1

    def test_tampered_witness_and_request(self):
        a=[[.75,.125],[0.,.75]]
        b=[[[.125]],[[.25]],[[.5]]]
        prod=prepare_quotient_matrix(a,2); p=prod.bound(b)
        ver=prepare_quotient_verifier(a,p,2)
        for field,value in (
                ('center',pack_q(ZERO)),('radius_upper',pack(Fraction(0))),
                ('annihilator',[pack_q(ONE),pack_q(ZERO),pack_q(ONE)]),
                ('norm_upper',pack(Fraction(0))),
                ('symbol_upper',pack(Fraction(0))),
                ('constant_upper',pack(Fraction(1))),
                ('status','unknown'),('theorem','complete-crouzeix-2'),
                ('reduced_degree',True)):
            bad=copy.deepcopy(p); bad[field]=value
            self.assertFalse(ver.verify(bad,b),field)
        for field,value in [('radius_upper',pack(Fraction(0))),
                            ('annihilator',[pack_q(ONE),pack_q(ZERO),pack_q(ONE)])]:
            bad=copy.deepcopy(p);bad[field]=value
            with self.assertRaises(ValueError):
                prepare_quotient_verifier(a,bad,2)
        self.assertFalse(ver.verify(p,list(reversed(b))))
        self.assertFalse(ver.verify(p,b[:-1]))
        with self.assertRaises(ValueError):
            prod.bound(b[:-1])
        for d in (-1,17,True,1.0):
            with self.assertRaises(ValueError): prepare_quotient_matrix(a,d)
            with self.assertRaises(ValueError): prepare_quotient_verifier(a,p,d)
        # The setup validates only the base, not the proof of coefficients.
        forged=copy.deepcopy(p);forged['norm_upper']=pack(Fraction(0))
        self.assertFalse(prepare_quotient_verifier(a,forged,2).verify(forged,b))

