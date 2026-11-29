"""Independent factor ratio reuse retains exact checks, work, and identity."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import math
import random
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad, prepare_factor_verifier
from dexted_dsp import prepared as producer_prepared
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker


def section(values=(.25,.0625,-.125,.125,.25)):
    return Biquad.from_coefficients(values)


def outcome(function,rows,*,bits=262144,steps=1000000):
    budget=checker._Budget(bits,steps)
    try:
        value=function(rows,budget)
    except checker._Limit as exc:
        return 'limit',str(exc),budget.remaining
    return 'value',value,budget.remaining


class HybridConsumerLeafReuseTests(unittest.TestCase):
    def test_exact_ratios_and_remaining_work_for_repeated_and_distinct_rows(self):
        rng=random.Random(2026112907)
        basic=(section(),section([-.25,.125,.0625,-.125,.125]),
               section([.5,0.,0.,0.,0.]))
        cases=[(basic[0],)*n for n in (2,4,8,16,32)]
        cases+=[tuple(basic[i%3] for i in range(n)) for n in (2,4,8,16,32)]
        cases+=[tuple(section([rng.randint(-8,8)/16 for _ in range(3)]
                              +[rng.randint(-2,2)/8,rng.randint(-2,2)/8])
                       for _ in range(n)) for n in (2,4,8,16,32)]
        for rows in cases:
            self.assertEqual(outcome(checker._factorized_upper,rows),
                             outcome(checker._factorized_upper_uncached,rows))

    def test_every_small_work_boundary_preserves_refusal_and_remaining(self):
        a=section();b=section([.5,0.,0.,0.,0.])
        for rows in ((a,)*3,(a,b,a,b)):
            expected=outcome(checker._factorized_upper_uncached,rows)
            required=1000000-expected[-1]
            for steps in range(required+2):
                self.assertEqual(outcome(checker._factorized_upper,rows,steps=steps),
                                 outcome(checker._factorized_upper_uncached,rows,steps=steps),
                                 (len(rows),steps))

    def test_bit_caps_zero_numerator_early_none_and_running_product_overflow(self):
        huge=float.fromhex('0x1.fffffffffffffp+1023')
        tiny=float.fromhex('0x0.0000000000001p-1022')
        cases=[(section([.5,0.,0.,0.,0.]),)*32,
               (section([2.,0.,0.,0.,0.]),)*8,
               (section([0.,0.,0.,0.,0.]),section())*4,
               (section(),section([1.,0.,0.,0.,1.]),section()),
               (section([huge,tiny,-huge,0.,0.]),)*2,
               (section([tiny,0.,0.,0.,0.]),)*2]
        for rows in cases:
            for bits in (1,4,8,16,32,128,262144):
                self.assertEqual(outcome(checker._factorized_upper,rows,bits=bits),
                                 outcome(checker._factorized_upper_uncached,rows,bits=bits),
                                 (len(rows),bits))
        budget=checker._Budget(4,1000000)
        with self.assertRaises(checker._Limit):
            checker._factorized_upper(cases[0],budget)
        self.assertIsNone(outcome(checker._factorized_upper,cases[3])[1])

    def test_independent_leaf_work_is_done_once_per_distinct_numeric_section(self):
        a=section();b=section([.5,0.,0.,0.,0.])
        rows=(a,b,a,b,a,b)
        with patch.object(checker,'_square',wraps=checker._square) as square:
            observed=outcome(checker._factorized_upper,rows)
            self.assertEqual(square.call_count,4)
        self.assertEqual(observed,outcome(checker._factorized_upper_uncached,rows))
        signed=(b,section([.5,-0.,0.,0.,0.]))*4
        with patch.object(checker,'_square',wraps=checker._square) as square:
            observed=outcome(checker._factorized_upper,signed)
            self.assertEqual(square.call_count,2)
        self.assertEqual(observed,outcome(checker._factorized_upper_uncached,signed))
        proof=certify_hybrid_cascade(rows)
        with patch.object(producer_prepared,'factorized_upper',
                          side_effect=AssertionError('producer helper used')):
            with patch.object(producer_prepared,'_factorized_upper_with_leaves',
                              side_effect=AssertionError('producer receipt used')):
                self.assertTrue(checker.verify_hybrid_cascade(proof,rows))

    def test_subclasses_singletons_and_iterators_use_whole_original_function(self):
        accesses=[]
        class Derived(Biquad):
            @property
            def coefficients(self):
                accesses.append(self)
                return super().coefficients
            def __hash__(self):
                raise AssertionError('subclass used as cache key')
        a=section();derived=Derived(a.b,a.a)
        rows=(a,derived,a,derived)
        expected=outcome(checker._factorized_upper_uncached,rows)
        accesses.clear()
        with patch.object(checker,'_factorized_upper_uncached',
                          wraps=checker._factorized_upper_uncached) as original:
            self.assertEqual(outcome(checker._factorized_upper,rows),expected)
            self.assertEqual(original.call_count,1)
        self.assertEqual(len(accesses),2)
        for values in ((),(a,),iter((a,a))):
            with patch.object(checker,'_factorized_upper_uncached',
                              wraps=checker._factorized_upper_uncached) as original:
                result=outcome(checker._factorized_upper,values)
                self.assertEqual(original.call_count,1)
                self.assertEqual(result[0],'value')

    def test_optional_cache_hash_allocation_failure_keeps_checked_path(self):
        rows=(section(),)*4
        expected=outcome(checker._factorized_upper_uncached,rows)
        original_hash=Biquad.__hash__
        # Four hashes admit the request; later hashes enter the R07 cache.
        for fail_at in (1,2,3,4,5,6,7):
            calls=0
            def allocating_hash(row):
                nonlocal calls
                calls+=1
                if calls==fail_at:raise MemoryError('optional cache allocation')
                return original_hash(row)
            with patch.object(Biquad,'__hash__',allocating_hash):
                self.assertEqual(outcome(checker._factorized_upper,rows),expected)

    def test_distinct_rows_use_the_entire_original_arithmetic_path(self):
        a=section();b=section([.5,0.,0.,0.,0.])
        c=section([-.25,.125,.0625,-.125,.125])
        unavailable=section([1.,0.,0.,0.,1.])
        for rows in ((a,b,c),(unavailable,a,b)):
            for bits,steps in ((262144,1000000),(4,1000000),(262144,0),(262144,17)):
                expected=outcome(checker._factorized_upper_uncached,rows,bits=bits,steps=steps)
                with patch.object(checker,'_factorized_upper_uncached',
                                  wraps=checker._factorized_upper_uncached) as original:
                    self.assertEqual(outcome(checker._factorized_upper,rows,bits=bits,steps=steps),
                                     expected)
                    self.assertEqual(original.call_count,1)
        # Independently constructed equal values still select reuse.
        rows=tuple(section() for _ in range(4))
        expected=outcome(checker._factorized_upper_uncached,rows)
        with patch.object(checker,'_factorized_upper_uncached',
                          side_effect=AssertionError('equal values missed')):
            self.assertEqual(outcome(checker._factorized_upper,rows),expected)

    def test_optional_duplicate_prepass_failure_preserves_budget_and_single_fallback(self):
        a=section();b=section([.5,0.,0.,0.,0.])
        unavailable=section([1.,0.,0.,0.,1.])
        for rows in ((a,a),(a,b),(unavailable,a)):
            for steps in (0,17,1000000):
                expected=outcome(checker._factorized_upper_uncached,rows,steps=steps)
                with patch.object(checker,'set',side_effect=MemoryError,create=True):
                    with patch.object(checker,'_factorized_upper_uncached',
                                      wraps=checker._factorized_upper_uncached) as original:
                        self.assertEqual(outcome(checker._factorized_upper,rows,steps=steps),expected)
                        self.assertEqual(original.call_count,1)
        # An arithmetic allocation failure belongs to the original call;
        # the optional prepass handler must not retry partly consumed work.
        with patch.object(checker,'_factorized_upper_uncached',side_effect=MemoryError) as original:
            with self.assertRaises(MemoryError):
                checker._factorized_upper((a,b),checker._Budget(262144,1000000))
            self.assertEqual(original.call_count,1)

    def test_public_and_prepared_verifiers_keep_work_strictness_and_identity(self):
        for count in (2,8,32):
            rows=(section(),)*count
            proof=certify_hybrid_cascade(rows)
            prepared=prepare_factor_verifier(rows)
            with patch.object(checker,'_factorized_upper',checker._factorized_upper_uncached):
                original=prepare_factor_verifier(rows)
                expected=checker.verify_hybrid_cascade(proof,rows)
            self.assertEqual(prepared._upper,original._upper)
            self.assertEqual(prepared._remaining_steps,original._remaining_steps)
            self.assertEqual(prepared.verify(proof),original.verify(proof))
            self.assertEqual(checker.verify_hybrid_cascade(proof,rows),expected)
            self.assertTrue(expected)
        rows=(section([.5,0.,0.,0.,0.]),)*2
        proof=certify_hybrid_cascade(rows)
        prepared=prepare_factor_verifier(rows)
        for gamma in (math.nextafter(.25,0.),.25,math.nextafter(.25,1.)):
            adjusted=deepcopy(proof);adjusted['max_gain_hex']=gamma.hex()
            self.assertEqual(checker.verify_hybrid_cascade(adjusted,rows,gamma),gamma>.25)
            self.assertEqual(prepared.verify(adjusted,gamma),gamma>.25)
        signed=(section([.5,-0.,0.,0.,0.]),)*2
        self.assertFalse(checker.verify_hybrid_cascade(proof,signed))
        self.assertFalse(prepare_factor_verifier(signed).verify(proof))
        malformed=deepcopy(proof);malformed['proof']['unexpected']=True
        self.assertFalse(checker.verify_hybrid_cascade(malformed,rows))
        unknown=deepcopy(proof);unknown['status']='unknown'
        self.assertFalse(checker.verify_hybrid_cascade(unknown,rows))

    def test_call_local_cache_cannot_cross_requests_or_concurrent_budgets(self):
        a=section();b=section([.5,0.,0.,0.,0.])
        cases=[((a,)*8,262144),((b,)*8,8),((a,b)*4,128),((b,)*4,262144)]*3
        expected=[outcome(checker._factorized_upper_uncached,rows,bits=bits)
                  for rows,bits in cases]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(lambda case:outcome(checker._factorized_upper,
                                                     case[0],bits=case[1]),cases))
        self.assertEqual(actual,expected)


if __name__=='__main__':unittest.main()
