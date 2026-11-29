"""Independent integer midpoint triangles retain the Fraction checker's contract."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from fractions import Fraction as F
import json
from math import comb
from pathlib import Path
import random
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker


def outcome(function,coefficients,*,bits=262144,steps=1000000):
    budget=checker._Budget(bits,steps)
    try:
        result=function(coefficients,budget)
    except checker._Limit as exc:
        return 'limit',str(exc),budget.remaining
    return 'value',result,budget.remaining


def binomial_edges(coefficients):
    """Closed binomial edge formulas, independent of either triangle loop."""
    degree=len(coefficients)-1
    left=[sum((F(comb(k,j))*coefficients[j] for j in range(k+1)),F(0))/2**k
          for k in range(degree+1)]
    right=[sum((F(comb(degree-i,j))*coefficients[i+j]
                for j in range(degree-i+1)),F(0))/2**(degree-i)
           for i in range(degree+1)]
    return left,right


class HybridIntegerSplitTests(unittest.TestCase):
    def test_general_rational_edges_equal_original_and_binomial_formulas(self):
        rng=random.Random(2026112914)
        for degree in (2,3,4,8,12,32,64):
            cases=[[F(0)]*(degree+1),[F((-1)**i) for i in range(degree+1)]]
            cases += [[F(rng.randint(-9,9),rng.choice((1,2,3,5,7,11)))
                       for _ in range(degree+1)] for _ in range(2)]
            for coefficients in cases:
                work=degree*(degree+1)
                expected=outcome(checker._split_fraction,coefficients,steps=work)
                self.assertEqual(expected,('value',binomial_edges(coefficients),0))
                with patch.object(checker,'_split_fraction',
                                  side_effect=AssertionError('safe integer triangle declined')):
                    actual=outcome(checker._split,coefficients,steps=work)
                self.assertEqual(actual,expected)

    def test_bit_estimates_and_partial_sums_cannot_be_hidden_by_averaging(self):
        cases=[(2,[F(3),F(3)]),(2,[F(3),F(3),F(0)]),
               (8,[F(1,16),F(-1,16)]),(8,[F(1,16),F(-1,16),F(0)]),
               (1,[F(0),F(0)]),(1,[F(0),F(0),F(0)]),
               (6,[F(1,4),F(1,2),F(3,4)])]
        for bits,coefficients in cases:
            expected=outcome(checker._split_fraction,coefficients,bits=bits)
            self.assertEqual(expected[0],'limit')
            self.assertEqual(outcome(checker._split,coefficients,bits=bits),expected)
        # These misses are conservative; the old checked path must still succeed.
        for bits,coefficients in ((2,[F(3),F(-3),F(3)]),
                                  (3,[F(1,2)]*3),(4,[F(7)]*3)):
            self.assertIsNone(checker._split_integer(coefficients,bits))
            expected=outcome(checker._split_fraction,coefficients,bits=bits)
            self.assertEqual(expected[0],'value')
            self.assertEqual(outcome(checker._split,coefficients,bits=bits),expected)
        # Inclusive numerator and denominator-estimate guard boundaries.
        for bits,coefficients in ((5,[F(7)]*3),(7,[F(1,4),F(1,2),F(3,4)])):
            self.assertIsNotNone(checker._split_integer(coefficients,bits))
            self.assertEqual(outcome(checker._split,coefficients,bits=bits),
                             outcome(checker._split_fraction,coefficients,bits=bits))

    def test_every_work_boundary_preserves_remaining_and_failure_order(self):
        for degree in (2,4,8):
            coefficients=[F(i-degree//2,8) for i in range(degree+1)]
            work=degree*(degree+1)
            for steps in range(work+2):
                expected=outcome(checker._split_fraction,coefficients,steps=steps)
                if steps<work:
                    with patch.object(checker,'_split_integer',
                                      side_effect=AssertionError('insufficient work compiled')):
                        actual=outcome(checker._split,coefficients,steps=steps)
                else:actual=outcome(checker._split,coefficients,steps=steps)
                self.assertEqual(actual,expected,(degree,steps))
        for bits,coefficients in ((2,[F(3),F(3),F(0)]),
                                  (8,[F(1,16),F(-1,16),F(0)]),
                                  (3,[F(1,2)]*3)):
            for steps in range(8):
                self.assertEqual(outcome(checker._split,coefficients,bits=bits,steps=steps),
                                 outcome(checker._split_fraction,coefficients,bits=bits,steps=steps))

    def test_actual_integer_cap_guards_preserve_normalized_fallback_success(self):
        bits=262144;degree=2
        numerator_bits=bits-degree
        denominator_bits=min((bits+1)//2-degree+1,bits-degree)
        cases=[([F(1<<(numerator_bits-1))]*3,True),
               ([F(1<<numerator_bits)]*3,False),
               ([F(1,1<<(denominator_bits-1))]*3,True),
               ([F(1,1<<denominator_bits)]*3,False)]
        for coefficients,admitted in cases:
            self.assertEqual(checker._split_integer(coefficients,bits) is not None,admitted)
            # Avoid decimal formatting of deliberately enormous exact values.
            self.assertTrue(outcome(checker._split,coefficients,bits=bits)
                            ==outcome(checker._split_fraction,coefficients,bits=bits),
                            'actual-cap result or work changed')

    def test_original_small_and_unsupported_inputs_and_shared_endpoints(self):
        huge=F(1<<100)
        coefficients=[huge]
        result=checker._split(coefficients,checker._Budget(1,0))
        self.assertIs(result[0][0],huge)
        self.assertIs(result[1][0],huge)
        for coefficients in ([F(1),F(2)],[F(0),F(0)]):
            with patch.object(checker,'_split_integer',
                              side_effect=AssertionError('linear path compiled')):
                self.assertEqual(outcome(checker._split,coefficients),
                                 outcome(checker._split_fraction,coefficients))
        class DerivedFraction(F):pass
        coefficients=[F(1),DerivedFraction(2),F(3)]
        self.assertIsNone(checker._split_integer(coefficients,262144))
        self.assertEqual(outcome(checker._split,coefficients),
                         outcome(checker._split_fraction,coefficients))
        coefficients=[F(1,3),F(-2,5),F(7,11),F(2,7)]
        snapshot=list(coefficients)
        left,right=checker._split(coefficients,checker._Budget(262144,1000000))
        self.assertEqual(coefficients,snapshot)
        self.assertIs(left[0],coefficients[0])
        self.assertIs(right[-1],coefficients[-1])
        self.assertIs(left[-1],right[0])

    def test_optional_compilation_and_edge_allocations_do_not_debit_before_fallback(self):
        coefficients=[F(1),F(2),F(3)]
        expected=outcome(checker._split_fraction,coefficients,steps=20)
        for target in ('_split_integer','gcd'):
            with patch.object(checker,target,side_effect=MemoryError('optional allocation')):
                self.assertEqual(outcome(checker._split,coefficients,steps=20),expected)
        original_new=F.__new__
        original_split=checker._split_fraction
        attempted=[];remaining_at_fallback=[]
        def allocating_new(cls,*args,**kwargs):
            if not attempted:
                attempted.append(True)
                raise MemoryError('edge Fraction allocation')
            return original_new(cls,*args,**kwargs)
        def fallback(values,budget):
            remaining_at_fallback.append(budget.remaining)
            return original_split(values,budget)
        with patch.object(F,'__new__',allocating_new),patch.object(checker,'_split_fraction',fallback):
            actual=outcome(checker._split,coefficients,steps=20)
        self.assertTrue(attempted)
        self.assertEqual(remaining_at_fallback,[20])
        self.assertEqual(actual,expected)
        # A failed original calculation must propagate once, never be retried.
        budget=checker._Budget(2,20)
        calls=[]
        def failed_original(values,budget):
            calls.append(True);budget.charge()
            raise MemoryError('original arithmetic allocation')
        with patch.object(checker,'_split_fraction',failed_original):
            with self.assertRaises(MemoryError):checker._split(coefficients,budget)
        self.assertEqual(len(calls),1)
        self.assertEqual(budget.remaining,19)

    def test_all_frozen_sos_proofs_match_original_consumer_and_remain_unchanged(self):
        fixture=Path(__file__).resolve().parents[1]/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
        cases=json.loads(fixture.read_text())['cases']
        cover_example=None
        for case in cases:
            rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row])
                       for row in case['sections_hex'])
            gamma=float.fromhex(case['max_gain_hex'])
            proof=certify_hybrid_cascade(rows,gamma,precision=case['precision'])
            self.assertEqual(proof['status'],case['expected'])
            wire=json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False)
            proof=json.loads(wire)
            verify=checker.verify_hybrid_cascade if proof['certified'] else checker.verify_hybrid_rejection
            for bits in (32,128,262144):
                options=dict(precision=case['precision'],max_integer_bits=bits)
                with patch.object(checker,'_split',checker._split_fraction):
                    expected=verify(proof,rows,gamma,**options)
                self.assertEqual(verify(proof,rows,gamma,**options),expected,case['id'])
                if bits==262144:self.assertTrue(expected,case['id'])
            self.assertEqual(json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False),wire)
            if proof['proof'].get('kind')=='bernstein':
                cover_example=proof,rows,gamma,case['precision']
        self.assertIsNotNone(cover_example)
        proof,rows,gamma,precision=cover_example
        bad=deepcopy(proof);bad['resources']['bernstein_nodes']+=1
        self.assertFalse(checker.verify_hybrid_cascade(bad,rows,gamma,precision=precision))
        bad=deepcopy(proof);bad['proof']['cover'][0][1]+=1
        self.assertFalse(checker.verify_hybrid_cascade(bad,rows,gamma,precision=precision))

    def test_concurrent_calls_keep_independent_caps_and_work(self):
        coefficients=[F((-1)**i*(i+1),16) for i in range(9)]
        cases=[(8,72),(128,71),(128,72),(262144,1000)]*3
        expected=[outcome(checker._split_fraction,coefficients,bits=bits,steps=steps)
                  for bits,steps in cases]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(lambda case:outcome(checker._split,coefficients,
                                                     bits=case[0],steps=case[1]),cases))
        self.assertEqual(actual,expected)


if __name__=='__main__':unittest.main()
