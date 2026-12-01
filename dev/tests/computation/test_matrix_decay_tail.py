"""F03b: exact infinite-tail bounds and independently checked certificates."""
from fractions import Fraction as F
import copy
import json
import math
import random
import unittest

from dexted_dsp.experimental import certify_decay_tail, verify_decay_tail
from dexted_dsp.experimental._matrix_exact import pack, unpack
from dexted_dsp.experimental.matrix_tail import _power_upper
from dexted_dsp.experimental.matrix_tail_verify import _checked_power

METHODS=('numerical-range','block-contraction')


class DecayTailTests(unittest.TestCase):
    def test_outward_powers(self):
        rng=random.Random(20261129)
        for bits in (32,128,2048):
            for base in [F(0),F(1,2),F(999,1000),F(1,3)] + [
                    F(rng.randrange(0,1000),1000) for _ in range(10)]:
                for k in (0,1,2,3,9,31,100):
                    value=_power_upper(base,k,bits)
                    self.assertGreaterEqual(value,base**k)
                    self.assertEqual(value,_checked_power(base,k,bits))
                self.assertEqual(_power_upper(base,(1<<63)-1,bits),
                                 _checked_power(base,(1<<63)-1,bits))
        with self.assertRaises(ArithmeticError):
            _power_upper(F(1)-F(1,1<<40),1,32)
        with self.assertRaises(ValueError):
            _checked_power(F(1)-F(1,1<<40),1,32)

    def test_jordan_and_huge_horizon(self):
        a=[[.5,.9],[0.,.5]]
        for method in METHODS:
            proof=certify_decay_tail(a,64,.2,method=method)
            self.assertEqual(proof['status'],'certified',proof.get('reason'))
            self.assertTrue(verify_decay_tail(json.loads(json.dumps(proof)),a,64,.2))
            # Finite exact cross-check using the triangular closed form, not
            # the producer's power recurrence. Universal claim uses the proof.
            u=unpack(proof['bound_upper'])
            for k in (64,65,96,128):
                d=F(1,2)**k
                b=k*F(.9)*F(1,2)**(k-1)
                x=u*u-d*d
                y=u*u-d*d-b*b
                self.assertGreaterEqual(x,0)
                self.assertGreaterEqual(y,0)
                self.assertGreaterEqual(x*y-(d*b)**2,0)
        a=[[.5,4.],[0.,.5]]
        bad=certify_decay_tail(a,64,1e-6)
        self.assertEqual(bad['status'],'unknown')
        self.assertFalse(verify_decay_tail(bad,a,64,1e-6))
        proof=certify_decay_tail(a,64,1e-6,method='block-contraction')
        self.assertEqual(proof['status'],'certified')
        self.assertTrue(verify_decay_tail(proof,a,64,1e-6))
        for method in METHODS:
            a=[[.999999]]
            proof=certify_decay_tail(a,10**9,1e-20,method=method)
            self.assertEqual(proof['status'],'certified',proof.get('reason'))
            self.assertTrue(verify_decay_tail(proof,a,10**9,1e-20))

    def test_exact_boundary_zero_and_unsupported(self):
        for method in METHODS:
            for a in ([[0.]],[[0.,0.],[0.,0.]]):
                proof=certify_decay_tail(a,1,math.ulp(0.),method=method)
                self.assertTrue(verify_decay_tail(proof,a,1,math.ulp(0.)))
                self.assertEqual(unpack(proof['bound_upper']),0)
                self.assertFalse(verify_decay_tail(certify_decay_tail(a,0,1.,method=method),a,0,1.))
            for a in ([[1.]],[[1.125,0.],[0.,.5]]):
                proof=certify_decay_tail(a,1024,1e-6,method=method)
                self.assertEqual(proof['status'],'unknown')
                self.assertFalse(verify_decay_tail(proof,a,1024,1e-6))
        a=[[.5]]
        eq=certify_decay_tail(a,1,.5,method='block-contraction')
        self.assertEqual(eq['status'],'unknown')
        gamma=math.nextafter(.5,1.)
        proof=certify_decay_tail(a,1,gamma,method='block-contraction')
        self.assertTrue(verify_decay_tail(proof,a,1,gamma))
        nilpotent=[[0.,1.],[0.,0.]]
        proof=certify_decay_tail(nilpotent,2,math.ulp(0.),method='block-contraction')
        self.assertTrue(verify_decay_tail(proof,nilpotent,2,math.ulp(0.)))

    def test_complex_and_larger_direct_bounds(self):
        for a in ([[.25+.125j,.125j],[0.,.25-.125j]],
                  [[.25,.125,0.],[0.,.25,.125],[.125,0.,.25]],
                  [[.25 if i==j else .0625j for j in range(4)] for i in range(4)]):
            for method in METHODS:
                proof=certify_decay_tail(a,64,.01,method=method)
                self.assertTrue(verify_decay_tail(proof,a,64,.01),(a,method,proof.get('reason')))

    def test_binding_and_forged_witnesses(self):
        a=[[.5,.9],[0.,.5]]
        for method in METHODS:
            proof=certify_decay_tail(a,64,.2,method=method)
            self.assertTrue(verify_decay_tail(proof,a,64,.2))
            for bad_matrix in ([[.5,.8],[0.,.5]],[[.5,.9],[-0.,.5]]):
                self.assertFalse(verify_decay_tail(proof,bad_matrix,64,.2))
            self.assertFalse(verify_decay_tail(proof,a,63,.2))
            self.assertFalse(verify_decay_tail(proof,a,64,.21))
            for key,val in [('start',True),('power_bits',True),('bound_upper',pack(F(0))),
                            ('status','unknown'),('limit_hex',float(.21).hex()),('method','other')]:
                bad=copy.deepcopy(proof); bad[key]=val
                self.assertFalse(verify_decay_tail(bad,a,64,.2),key)
            bad=copy.deepcopy(proof)
            if method=='numerical-range':
                bad['witness']['constant_upper']=pack(F(2))
            else:
                bad['witness']['block_upper']=pack(F(0))
            self.assertFalse(verify_decay_tail(bad,a,64,.2))
        proof=certify_decay_tail(a,64,.2)
        bad=copy.deepcopy(proof);bad['witness']['theorem']='complete-crouzeix-2'
        self.assertFalse(verify_decay_tail(bad,a,64,.2))
        bad=copy.deepcopy(proof);bad['witness']['range']['radius_upper']=pack(F(0))
        self.assertFalse(verify_decay_tail(bad,a,64,.2))
        b=certify_decay_tail([[.5,4.],[0.,.5]],64,1e-6,method='block-contraction')
        bad=copy.deepcopy(b);bad['witness']['prefix_upper']=pack(F(1))
        self.assertFalse(verify_decay_tail(bad,[[.5,4.],[0.,.5]],64,1e-6))
        bad=copy.deepcopy(b);bad['witness']['block_length']=True
        self.assertFalse(verify_decay_tail(bad,[[.5,4.],[0.,.5]],64,1e-6))

    def test_validation_and_iterator_ownership(self):
        a=[[.5]]
        for k in (-1,True,1<<63):
            with self.assertRaises(ValueError):certify_decay_tail(a,k,1.)
        for kw in ({'power_bits':True},{'power_bits':31},{'max_block':33},
                   {'refinement_steps':33},{'method':'unapproved'}):
            with self.assertRaises(ValueError):certify_decay_tail(a,1,1.,**kw)
        for gamma in (0.,-1.,float('inf'),float('nan')):
            with self.assertRaises(ValueError):certify_decay_tail(a,1,gamma)
        a=[[.5,.9],[0.,.5]]
        proof=certify_decay_tail((iter(row) for row in a),64,.2)
        self.assertTrue(verify_decay_tail(proof,(iter(row) for row in a),64,.2))
        self.assertFalse(verify_decay_tail({},a,64,.2))
