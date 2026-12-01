"""Strict canonical-wire caching preserves the prepared parser contract."""
import copy
from dataclasses import FrozenInstanceError, replace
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
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE, pack, pack_q


def legacy_witness_matches(report,center,radius,q):
    """The original parse-then-compare rule, independent of cached strings."""
    try:
        if exact.unpack_q(report['center'])!=center:return False
        if exact.unpack(report['radius_upper'])!=radius:return False
        wire=report['annihilator']
        return (type(wire) is list and len(wire)==len(q) and
                tuple(exact.unpack_q(value) for value in wire)==q)
    except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
        return False


def wire_nodes(value,path):
    yield path,value
    if type(value) is list:
        for index,child in enumerate(value):yield from wire_nodes(child,path+(index,))


def replace_path(report,path,value):
    parent=report
    for key in path[:-1]:parent=parent[key]
    parent[path[-1]]=value


class EqualityTrap:
    def __eq__(self,other):raise AssertionError('untrusted equality was called')


class ListSubclass(list):
    def __eq__(self,other):raise AssertionError('list subclass equality was called')


class StringSubclass(str):
    def __eq__(self,other):raise AssertionError('str subclass equality was called')


class CanonicalWitnessTests(unittest.TestCase):
    def fixture(self):
        matrix=[[.25+.5j,0.],[0.,.5-.25j]]
        coefficients=[[[.5]],[[.25]],[[.125]]]
        report=bound_quotient_matrix_polynomial(matrix,coefficients)
        self.assertEqual(report['status'],'certified')
        return matrix,coefficients,report

    def test_prepared_cache_avoids_base_reparsing(self):
        matrix,coefficients,report=self.fixture()
        checker=prepare_quotient_verifier(matrix,report,2)
        with patch.object(consumer,'unpack_q',side_effect=AssertionError('base reparsed')):
            with patch.object(consumer,'unpack',wraps=consumer.unpack) as parse:
                self.assertTrue(checker.verify(copy.deepcopy(report),coefficients))
                # Norm witnesses still pass through the ordinary rational parser.
                self.assertGreaterEqual(parse.call_count,4)
        with patch.object(consumer,'_canonical_witness_matches',
                          side_effect=AssertionError('one-shot used prepared cache')):
            self.assertTrue(verify_quotient_matrix_certificate(report,matrix,coefficients))

    def test_cache_owns_only_immutable_canonical_values(self):
        matrix,coefficients,report=self.fixture()
        fresh=copy.deepcopy(report)
        checker=prepare_quotient_verifier(matrix,report,2)
        def immutable(value):
            if type(value) is tuple:
                for child in value:immutable(child)
            else:self.assertIn(type(value),(str,int))
        self.assertIsNotNone(checker._canonical_witness)
        immutable(checker._canonical_witness)
        report['center'][0][0]='0x999'
        report['radius_upper'][1]='0x999'
        report['annihilator'][0][0][0]='0x999'
        self.assertFalse(checker.verify(report,coefficients))
        self.assertTrue(checker.verify(fresh,coefficients))
        with self.assertRaises(FrozenInstanceError):checker._canonical_witness=None

    def test_setup_report_mutation_does_not_change_cached_checked_values(self):
        matrix,coefficients,report=self.fixture()
        fresh=copy.deepcopy(report)
        weights=consumer._binomial_weights
        def mutate_after_parse(center,q,degree):
            report['center']=pack_q(ZERO)
            report['radius_upper']=pack(F(0))
            report['annihilator']=[pack_q(ONE)]*3
            return weights(center,q,degree)
        with patch.object(consumer,'_binomial_weights',side_effect=mutate_after_parse):
            checker=prepare_quotient_verifier(matrix,report,2)
        self.assertTrue(checker.verify(fresh,coefficients))
        self.assertFalse(checker.verify(report,coefficients))

    def test_every_wire_node_rejects_subclasses_and_equality_impostors(self):
        matrix,coefficients,report=self.fixture()
        checker=prepare_quotient_verifier(matrix,report,2)
        for field in ('center','radius_upper','annihilator'):
            for path,value in wire_nodes(report[field],(field,)):
                replacements=(ListSubclass(value),tuple(value),[],value+[None],EqualityTrap()) \
                    if type(value) is list else (StringSubclass(value),EqualityTrap(),None)
                for replacement in replacements:
                    bad=copy.deepcopy(report);replace_path(bad,path,replacement)
                    with self.subTest(path=path,type=type(replacement).__name__):
                        self.assertFalse(checker.verify(bad,coefficients))
                        self.assertFalse(verify_quotient_matrix_certificate(bad,matrix,coefficients))

    def test_equivalent_noncanonical_rationals_and_oversized_strings_are_rejected(self):
        matrix,coefficients,report=self.fixture()
        checker=prepare_quotient_verifier(matrix,report,2)
        for field in ('center','radius_upper','annihilator'):
            for path,value in wire_nodes(report[field],(field,)):
                if type(value) is not list or len(value)!=2 or type(value[0]) is not str:
                    continue
                numerator,denominator=(int(part,16) for part in value)
                alternatives=([hex(2*numerator),hex(2*denominator)],
                              [value[0].upper(),value[1]],
                              [' '+value[0],value[1]],
                              [value[0],'0x0'],[value[0],'-'+value[1]],
                              ['0x'+'0'*(exact.MAX_BITS//4+8)+'1',value[1]])
                if numerator==0:alternatives+=([ '-0x0',value[1]],)
                for replacement in alternatives:
                    bad=copy.deepcopy(report);replace_path(bad,path,replacement)
                    self.assertFalse(checker.verify(bad,coefficients),(path,replacement[:1]))
                    self.assertFalse(verify_quotient_matrix_certificate(bad,matrix,coefficients))

    def test_dynamic_caps_match_the_original_canonical_parser(self):
        center=Q(F(-257,19),F(3,257));radius=F(511,17)
        q=(Q(F(1,263),F(-255,31)),ONE)
        report={'center':pack_q(center),'radius_upper':pack(radius),
                'annihilator':[pack_q(value) for value in q]}
        witness=consumer._canonical_witness(center,radius,q)
        for limit in (0,1,2,3,4,6,8,9,10,16,exact.MAX_BITS,exact.MAX_BITS+16):
            with patch.object(exact,'MAX_BITS',limit):
                self.assertEqual(consumer._canonical_witness_matches(report,witness),
                                 legacy_witness_matches(report,center,radius,q),limit)

    def test_prepared_dynamic_caps_match_uncached_verification(self):
        matrix,coefficients,report=self.fixture()
        checker=prepare_quotient_verifier(matrix,report,2)
        uncached=replace(checker,_canonical_witness=None)
        for limit in (0,1,2,4,8,16,32,64,128,exact.MAX_BITS,exact.MAX_BITS+16):
            with patch.object(exact,'MAX_BITS',limit):
                self.assertEqual(checker.verify(report,coefficients),
                                 uncached.verify(report,coefficients),limit)

    def test_distinct_valid_nondyadic_annihilator_remains_bound_to_its_context(self):
        matrix=[[.25+.5j,0.],[0.,.25+.5j]];coefficients=[[[1.]]]
        report=bound_quotient_matrix_polynomial(matrix,coefficients)
        checker=prepare_quotient_verifier(matrix,report,0)
        alternate=copy.deepcopy(report)
        # Both w^2 and w*(w-1/3-i/5) annihilate A-center*I=0.
        alternate['annihilator']=[pack_q(ZERO),pack_q(Q(F(-1,3),F(-1,5))),pack_q(ONE)]
        self.assertTrue(verify_quotient_matrix_certificate(alternate,matrix,coefficients))
        self.assertFalse(checker.verify(alternate,coefficients))
        other=prepare_quotient_verifier(matrix,alternate,0)
        self.assertTrue(other.verify(alternate,coefficients))
        self.assertFalse(other.verify(report,coefficients))

    def test_optional_cache_allocation_failure_uses_original_parser(self):
        matrix,coefficients,report=self.fixture()
        with patch.object(consumer,'_canonical_witness',side_effect=MemoryError):
            checker=prepare_quotient_verifier(matrix,report,2)
        self.assertIsNone(checker._canonical_witness)
        with patch.object(consumer,'unpack_q',wraps=consumer.unpack_q) as parse:
            self.assertTrue(checker.verify(report,coefficients))
            self.assertEqual(parse.call_count,len(report['annihilator'])+1)
        bad=copy.deepcopy(report);bad['center'][0][0]=bad['center'][0][0].upper()
        self.assertFalse(checker.verify(bad,coefficients))


if __name__=='__main__':unittest.main()
