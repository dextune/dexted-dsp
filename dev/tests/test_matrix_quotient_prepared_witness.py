"""Prepared fixed-base witness reuse, ownership, and dynamic budget equivalence."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial,
    prepare_quotient_matrix,
    verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import matrix_quotient as producer


def mutable_list_ids(value):
    if type(value) is list:
        return {id(value)}.union(*(mutable_list_ids(x) for x in value))
    if type(value) is dict:
        return set().union(*(mutable_list_ids(x) for x in value.values()))
    return set()


class PreparedQuotientWitnessTests(unittest.TestCase):
    def test_exact_proof_identity_across_dimensions_degrees_and_zero(self):
        rng=random.Random(2026112906)
        for n in (1,2,3,4):
            matrix=[[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                     for _ in range(n)] for _ in range(n)]
            for degree in (0,4,16):
                prepared=prepare_quotient_matrix(matrix,degree)
                self.assertIsNotNone(prepared._witness)
                with patch.object(producer,'_prepared_witness',return_value=None):
                    uncached=prepare_quotient_matrix(matrix,degree)
                for m in (1,2):
                    requests=[[[[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                                  for _ in range(m)] for _ in range(m)]
                                for _ in range(degree+1)],
                              [[[0.]] for _ in range(degree+1)]]
                    for coefficients in requests:
                        proof=prepared.bound(coefficients)
                        self.assertEqual(proof,uncached.bound(coefficients))
                        self.assertEqual(proof,bound_quotient_matrix_polynomial(
                            matrix,coefficients))
                        self.assertTrue(verify_quotient_matrix_certificate(
                            proof,matrix,coefficients))

    def test_reuses_checked_powers_and_canonical_fixed_fields(self):
        matrix=[[.25,.125j],[0.,.5]]
        coefficients=[[[.125]],[[.25]],[[.5]]]
        prepared=prepare_quotient_matrix(matrix,2)
        expected=bound_quotient_matrix_polynomial(matrix,coefficients)
        with patch.object(producer,'_powers',
                          side_effect=AssertionError('fixed powers recomputed')):
            with patch.object(producer,'pack_q',
                              side_effect=AssertionError('fixed complex field repacked')):
                self.assertEqual(prepared.bound(coefficients),expected)

    def test_reports_own_every_nested_mutable_list(self):
        matrix=[[.25,.125j],[0.,.5]]
        coefficients=[[[.125]],[[.25]],[[.5]]]
        prepared=prepare_quotient_matrix(matrix,2)
        first=prepared.bound(coefficients)
        second=prepared.bound(coefficients)
        expected=deepcopy(second)
        self.assertFalse(mutable_list_ids(first)&mutable_list_ids(second))

        def immutable(value):
            self.assertIn(type(value),(tuple,str,int))
            if type(value) is tuple:
                for item in value:immutable(item)
        immutable(prepared._witness)
        # Change nested leaves and replace nested lists in every cached field.
        first['center'][0][0]='0x7'
        first['center'][1][:]=['0x9','0x1']
        first['radius_upper'][:]=['0x0','0x1']
        first['annihilator'][0][0][0]='0x7'
        first['annihilator'][-1][1]=['0x7','0x1']
        first['annihilator'].append([['0x0','0x1'],['0x0','0x1']])
        first['matrix_hex'][0][0][0]=float(-0.).hex()
        first['coefficients_hex'][0][0][0][0]=float(-0.).hex()
        self.assertEqual(second,expected)
        self.assertEqual(prepared.bound(coefficients),expected)
        self.assertFalse(verify_quotient_matrix_certificate(first,matrix,coefficients))
        self.assertTrue(verify_quotient_matrix_certificate(second,matrix,coefficients))

    def test_integer_cap_changes_restore_original_powers_checks(self):
        matrix=[[1/256.]]
        coefficients=[[[0.]]]
        prepared=prepare_quotient_matrix(matrix,0)
        with patch.object(producer,'_prepared_witness',return_value=None):
            uncached=prepare_quotient_matrix(matrix,0)
        expected=prepared.bound(coefficients)
        for limit,status in ((8,'unknown'),(disk.MAX_BITS+1,'certified')):
            with patch.object(disk,'MAX_BITS',limit):
                with patch.object(producer,'_powers',wraps=producer._powers) as powers:
                    proof=prepared.bound(coefficients)
                    self.assertEqual(powers.call_count,1)
                self.assertEqual(proof,uncached.bound(coefficients))
                self.assertEqual(proof['status'],status)
                if status=='certified':self.assertEqual(proof,expected)
        self.assertEqual(prepared.bound(coefficients),expected)

    def test_rational_cap_changes_restore_Q_and_pack_checks(self):
        coefficients=[[[0.]]]
        for matrix in ([[1/256.]],[[0.,1/256.],[1/256.,0.]]):
            prepared=prepare_quotient_matrix(matrix,0)
            with patch.object(producer,'_prepared_witness',return_value=None):
                uncached=prepare_quotient_matrix(matrix,0)
            expected=prepared.bound(coefficients)
            for limit,status in ((8,'unknown'),(exact.MAX_BITS+1,'certified')):
                with patch.object(exact,'MAX_BITS',limit):
                    with patch.object(producer,'_powers',wraps=producer._powers) as powers:
                        proof=prepared.bound(coefficients)
                        self.assertEqual(powers.call_count,1)
                    self.assertEqual(proof,uncached.bound(coefficients))
                    self.assertEqual(proof['status'],status)
                    if status=='certified':self.assertEqual(proof,expected)
            self.assertEqual(prepared.bound(coefficients),expected)

    def test_optional_witness_failure_does_not_add_setup_refusal(self):
        matrix=[[.25,.125j],[0.,.5]]
        coefficients=[[[.125]],[[.25]],[[.5]]]
        expected=bound_quotient_matrix_polynomial(matrix,coefficients)
        for target,error in (('Q',exact.MatrixBudgetError('optional rational cap')),
                             ('pack_q',exact.MatrixBudgetError('optional packing cap')),
                             ('_prepared_witness',MemoryError('optional allocation'))):
            with patch.object(producer,target,side_effect=error):
                prepared=prepare_quotient_matrix(matrix,2)
                self.assertIsNone(prepared._witness)
            self.assertEqual(prepared.bound(coefficients),expected)

    def test_caller_mutation_and_signed_zero_binding_stay_distinct(self):
        matrix=[[.25,.0],[.125,.5]]
        original=deepcopy(matrix)
        coefficients=[[[.125]],[[.25]]]
        prepared=prepare_quotient_matrix(matrix,1)
        expected=bound_quotient_matrix_polynomial(original,coefficients)
        matrix[0][0]=.75
        matrix[1][:]=[.25,.75]
        self.assertEqual(prepared.bound(coefficients),expected)
        signed=deepcopy(original);signed[0][1]=-.0
        signed_proof=prepare_quotient_matrix(signed,1).bound(coefficients)
        self.assertNotEqual(signed_proof['matrix_hex'],expected['matrix_hex'])
        for field in ('center','radius_upper','annihilator'):
            self.assertEqual(signed_proof[field],expected[field])
        self.assertFalse(verify_quotient_matrix_certificate(expected,signed,coefficients))
        self.assertTrue(verify_quotient_matrix_certificate(signed_proof,signed,coefficients))

    def test_concurrent_reuse_keeps_distinct_owned_reports(self):
        matrix=[[.25,.125j],[0.,.5]]
        requests=[[[[t/16]],[[.25]],[[.5]]] for t in range(8)]
        prepared=prepare_quotient_matrix(matrix,2)
        witness=prepared._witness
        expected=[bound_quotient_matrix_polynomial(matrix,b) for b in requests]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(prepared.bound,requests))
        self.assertIs(prepared._witness,witness)
        self.assertEqual(actual,expected)
        for i,proof in enumerate(actual):
            for previous in actual[:i]:
                self.assertFalse(mutable_list_ids(proof)&mutable_list_ids(previous))


if __name__=='__main__':unittest.main()
