"""Standalone integer Bernstein conversion retains literal-prefix and hook behavior."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from fractions import Fraction as F
import importlib.util
import json
from math import comb
from pathlib import Path
import random
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker


def outcome(function, p, *, bits=262144, steps=1000000):
    budget = checker._Budget(bits, steps)
    try:
        result = function(p, budget)
    except (TypeError, ValueError, ArithmeticError, AttributeError) as exc:
        return 'error', type(exc), str(exc), budget.remaining
    return 'value', result, budget.remaining


class HybridIntegerBernsteinTests(unittest.TestCase):
    def test_general_rationals_match_old_triangles_and_independent_polynomial_identity(self):
        rng = random.Random(2026112923)
        for degree in (3, 4, 8, 12, 32, 64):
            work = 2*(degree+1)*(degree+2)
            for sample in range(3):
                p = [F(rng.randint(-9, 9), rng.choice((1, 2, 3, 5, 7, 11)))
                     for _ in range(degree+1)]
                expected = outcome(checker._bernstein_fraction, p, steps=work)
                with patch.object(checker, '_bernstein_fraction',
                                  side_effect=AssertionError('safe integer transform declined')):
                    actual = outcome(checker._bernstein, p, steps=work)
                self.assertEqual(actual, expected)
                self.assertEqual(actual[-1], 0)
                if sample == 0:
                    # n+1 distinct rational evaluations establish equality
                    # of these degree<=n polynomials without either transform.
                    for j in range(degree+1):
                        t = F(j, degree)
                        x = 2*t-1
                        power_value = sum((value*x**k for k, value in enumerate(p)), F(0))
                        bernstein_value = sum((value*comb(degree, k)*t**k*(1-t)**(degree-k)
                                               for k, value in enumerate(actual[1])), F(0))
                        self.assertEqual(bernstein_value, power_value)

    def test_zero_constant_and_elevated_degree_keep_output_length_and_all_work(self):
        for degree in (3, 4, 8, 64):
            work = 2*(degree+1)*(degree+2)
            for constant in (F(0), F(1), F(-7, 11)):
                p = [constant]+[F(0)]*degree
                before = p[:]
                actual = outcome(checker._bernstein, p, steps=work)
                self.assertEqual(actual, ('value', [constant]*(degree+1), 0))
                self.assertEqual(p, before)
                actual[1][0] = F(99)
                self.assertEqual(outcome(checker._bernstein, p, steps=work),
                                 ('value', [constant]*(degree+1), 0))
            monomial = [F(0)]*degree+[F(1)]
            self.assertEqual(outcome(checker._bernstein, monomial, steps=work),
                             ('value', [F((-1)**(degree-k)) for k in range(degree+1)], 0))

    def test_every_work_boundary_preserves_original_error_order(self):
        for degree in (3, 4, 8):
            work = 2*(degree+1)*(degree+2)
            p = [F((-1)**k*(k+1), 16) for k in range(degree+1)]
            for bits in (3, 262144):
                for steps in range(work+2):
                    expected = outcome(checker._bernstein_fraction, p, bits=bits, steps=steps)
                    if steps < work:
                        with patch.object(checker, '_bernstein_integer',
                                          side_effect=AssertionError('insufficient work compiled')):
                            actual = outcome(checker._bernstein, p, bits=bits, steps=steps)
                    else:
                        actual = outcome(checker._bernstein, p, bits=bits, steps=steps)
                    self.assertEqual(actual, expected, (degree, bits, steps))

    def test_zero_inputs_still_refuse_oversized_factors_and_second_stage_estimates(self):
        # Budget.multiply checks the multiplier even when p[j] is zero.
        for degree in (3, 4, 8):
            p = [F(0)]*(degree+1)
            factor_bits = max((comb(j, k)*(1 << k)).bit_length()
                              for k in range(degree+1) for j in range(k, degree+1))
            expected = outcome(checker._bernstein_fraction, p, bits=factor_bits-1)
            self.assertEqual(expected[0], 'error')
            self.assertEqual(expected[2], 'checker integer bit budget exhausted')
            self.assertEqual(outcome(checker._bernstein, p, bits=factor_bits-1), expected)
        result = outcome(checker._bernstein, [F(0)]*4, bits=3)
        self.assertEqual(result[-1], 1000000-17)
        self.assertEqual(outcome(checker._bernstein, [F(0)]*4, bits=4),
                         ('value', [F(0)]*4, 1000000-40))
        # The entire first triangle succeeds. The nonzero first powers then
        # expose distinct old product and sum estimates in the second phase.
        cases = [([F(0), F(1, 17), F(0), F(0)],
                  'checker product estimate exceeds bit budget', 25),
                 ([F(0), F(1, 16), F(0), F(0)],
                  'checker sum estimate exceeds bit budget', 26)]
        for p, message, spent in cases:
            expected = outcome(checker._bernstein_fraction, p, bits=5)
            self.assertEqual((expected[2], expected[-1]), (message, 1000000-spent))
            for steps in range(42):
                expected = outcome(checker._bernstein_fraction, p, bits=5, steps=steps)
                self.assertEqual(outcome(checker._bernstein, p, bits=5, steps=steps), expected)

    def test_inclusive_sublimits_and_actual_cap_lcm_misses_preserve_old_success(self):
        admitted = [(12, [F(0)]*4), (13, [F(1), F(0), F(0), F(0)]),
                    (15, [F(1, 32), F(0), F(0), F(0)]), (18, [F(0)]*5)]
        for bits, p in admitted:
            expected = outcome(checker._bernstein_fraction, p, bits=bits)
            self.assertEqual(expected[0], 'value')
            with patch.object(checker, '_bernstein_fraction',
                              side_effect=AssertionError('inclusive sublimit declined')):
                self.assertEqual(outcome(checker._bernstein, p, bits=bits), expected)
            expected = outcome(checker._bernstein_fraction, p, bits=bits-1)
            self.assertEqual(expected[0], 'value')
            self.assertIsNone(checker._bernstein_integer(p, bits-1))
            self.assertEqual(outcome(checker._bernstein, p, bits=bits-1), expected)
        bits = 262144
        numerator_bits = bits-12  # n=3, c=2, ell=bits(lcm(1,3,3,1))=2.
        denominator_bits = (bits+1)//2-2
        for extra in (0, 1):
            for value in (F(1 << (numerator_bits-1+extra)),
                          F(1, 1 << (denominator_bits-1+extra))):
                p = [value, F(0), F(0), F(0)]
                expected = outcome(checker._bernstein_fraction, p)
                self.assertEqual(expected[0], 'value')
                if extra == 0:
                    with patch.object(checker, '_bernstein_fraction',
                                      side_effect=AssertionError('inclusive large sublimit declined')):
                        actual = outcome(checker._bernstein, p)
                else:
                    self.assertIsNone(checker._bernstein_integer(p, bits))
                    actual = outcome(checker._bernstein, p)
                self.assertTrue(actual == expected, 'large exact coefficients or charge differ')
        # Both individual denominators fit; adjoining 3 makes their common
        # LCM exceed the compiler sublimit. Old prefix estimates still fit.
        p = [F(1, 1 << (denominator_bits-1)), F(1, 3), F(0), F(0)]
        self.assertIsNone(checker._bernstein_integer(p, bits))
        expected = outcome(checker._bernstein_fraction, p)
        self.assertEqual(expected[0], 'value')
        self.assertTrue(outcome(checker._bernstein, p) == expected, 'LCM fallback differs')

    def test_private_types_shapes_and_budget_overrides_use_literal_original(self):
        class FractionSubclass(F):
            pass

        class ListSubclass(list):
            pass

        cases = [[], [F(1)], [F(1), F(2)], [F(1), F(2), F(3)], [F(0)]*66,
                 [1, 0, 0, 0], [FractionSubclass(1), F(0), F(0), F(0)],
                 ListSubclass([F(1), F(0), F(0), F(0)])]
        for p in cases:
            self.assertEqual(outcome(checker._bernstein, p), outcome(checker._bernstein_fraction, p))
        self.assertEqual(outcome(checker._bernstein, iter([F(1)]*4)),
                         outcome(checker._bernstein_fraction, iter([F(1)]*4)))

        class ObservedBudget(checker._Budget):
            def __init__(self):
                super().__init__(262144, 1000)
                self.operations = []

            def add(self, a, b):
                self.operations.append('add')
                return super().add(a, b)

            def multiply(self, a, b):
                self.operations.append('multiply')
                return super().multiply(a, b)

        p = [F(0)]*4
        left, right = ObservedBudget(), ObservedBudget()
        expected = checker._bernstein_fraction(p, left)
        with patch.object(checker, '_bernstein_integer',
                          side_effect=AssertionError('overridden budget compiled')):
            actual = checker._bernstein(p, right)
        self.assertEqual((actual, right.remaining, right.operations),
                         (expected, left.remaining, left.operations))
        self.assertEqual(len(right.operations), 40)
        for field, value in (('remaining', 1e16), ('bits', 262144.)):
            left, right = checker._Budget(262144, 1000), checker._Budget(262144, 1000)
            setattr(left, field, value)
            setattr(right, field, value)
            expected = checker._bernstein_fraction(p, left)
            with patch.object(checker, '_bernstein_integer',
                              side_effect=AssertionError('noninteger budget field compiled')):
                actual = checker._bernstein(p, right)
            self.assertEqual((actual, right.remaining), (expected, left.remaining))

    def test_optional_allocation_and_final_debit_do_not_retry_charged_work(self):
        p = [F(1), F(-2), F(3), F(4)]
        original = checker._bernstein_fraction
        expected = outcome(original, p, steps=1000)
        entries = []

        def fallback(values, budget):
            entries.append(budget.remaining)
            return original(values, budget)

        for name in ('_bernstein_integer', 'gcd'):
            with patch.object(checker, name, side_effect=MemoryError('optional compiler')):
                with patch.object(checker, '_bernstein_fraction', fallback):
                    self.assertEqual(outcome(checker._bernstein, p, steps=1000), expected)
        self.assertEqual(entries, [1000, 1000])
        # Instrumented constructors and debit callbacks now retain the
        # literal accepted baseline, rather than the R23 bundle's speculative
        # output allocation or bulk-debit behavior.
        for function in (checker._bernstein_fraction, checker._bernstein):
            budget = checker._Budget(262144, 1000)
            calls = []
            def allocating_new(cls, *values, **kwargs):
                calls.append(values)
                raise MemoryError('original constructor failure')
            with patch.object(F, '__new__', allocating_new):
                with self.assertRaisesRegex(MemoryError, 'original constructor failure'):
                    function(p, budget)
            self.assertEqual((budget.remaining, calls), (1000, [(0,)]))
        debit = checker._Budget.charge
        for function in (checker._bernstein_fraction, checker._bernstein):
            budget = checker._Budget(262144, 1000)
            charges = []
            def charged_failure(self, count=1):
                charges.append(count)
                debit(self, count)
                raise MemoryError('charged failure')
            with patch.object(checker._Budget, 'charge', charged_failure):
                with self.assertRaisesRegex(MemoryError, 'charged failure'):
                    function(p, budget)
            self.assertEqual((budget.remaining, charges), (999, [1]))
        budget = checker._Budget(262144, 1000)
        calls = []

        def failed_original(values, state):
            calls.append(True)
            state.charge()
            raise MemoryError('original failure')

        with patch.object(checker, '_bernstein_integer', side_effect=MemoryError('optional compiler')):
            with patch.object(checker, '_bernstein_fraction', failed_original):
                with self.assertRaisesRegex(MemoryError, 'original failure'):
                    checker._bernstein(p, budget)
        self.assertEqual((budget.remaining, calls), (999, [True]))

    def test_class_and_instance_budget_hooks_keep_every_original_call(self):
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        for name in ('charge', 'check', 'multiply', 'add'):
            original = getattr(checker._Budget, name)
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                def instrument(state, *args):
                    calls.append(args)
                    return original(state, *args)
                with patch.object(checker._Budget, name, instrument):
                    result = function(p, budget)
                results.append((result, budget.remaining, calls))
            self.assertTrue(results[0][2], name)
            self.assertEqual(results[0], results[1], name)
        for name in ('charge', 'check', 'multiply', 'add'):
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                original = getattr(budget, name)
                calls = []
                def instrument(*args):
                    calls.append(args)
                    return original(*args)
                setattr(budget, name, instrument)
                result = function(p, budget)
                results.append((result, budget.remaining, calls))
            self.assertTrue(results[0][2], name)
            self.assertEqual(results[0], results[1], name)

    def test_fraction_arithmetic_and_comb_instrumentation_keep_literal_sequence(self):
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        for name in ('__add__', '__mul__'):
            original = getattr(F, name)
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                def instrument(left, right):
                    calls.append((left, right))
                    return original(left, right)
                with patch.object(F, name, instrument):
                    result = function(p, budget)
                results.append((result, budget.remaining, calls))
            self.assertTrue(results[0][2], name)
            self.assertEqual(results[0], results[1], name)
        for name, original in (('comb', checker.comb), ('max', max)):
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                calls = []
                def observed(*args):
                    calls.append(args)
                    return original(*args)
                with patch.object(checker, name, observed, create=True):
                    result = outcome(function, p)
                results.append((result, calls))
            self.assertEqual(results[0], results[1], name)

    def test_fraction_and_budget_accessors_preserve_callback_cap_changes(self):
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        for kind in ('fraction-getattribute', 'fraction-property', 'budget-getattribute'):
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                if kind == 'fraction-getattribute':
                    original = F.__getattribute__
                    def read(value, name):
                        result = original(value, name)
                        if name == 'numerator':
                            calls.append(name)
                            budget.bits = 5
                        return result
                    hook = patch.object(F, '__getattribute__', read)
                elif kind == 'fraction-property':
                    original = F.numerator
                    def numerator(value):
                        calls.append('numerator')
                        budget.bits = 5
                        return original.__get__(value, F)
                    hook = patch.object(F, 'numerator', property(numerator))
                else:
                    original = checker._Budget.__getattribute__
                    def read(value, name):
                        result = original(value, name)
                        if name in ('bits', 'remaining', 'charge', 'check', 'multiply', 'add'):
                            calls.append(name)
                        return result
                    hook = patch.object(checker._Budget, '__getattribute__', read)
                with hook:
                    try:
                        result = ('value', function(p, budget))
                    except (ArithmeticError, ValueError, TypeError) as error:
                        result = ('error', type(error), str(error))
                results.append((result, budget.remaining, calls))
            self.assertTrue(results[0][2], kind)
            self.assertEqual(results[0], results[1], kind)

    def test_forged_fraction_internal_scalars_are_not_treated_as_plain_integers(self):
        calls = []
        class Integer(int):
            def __abs__(self):
                calls.append('abs')
                return int.__abs__(self)
        for numerator, denominator in ((Integer(7), 2), (7, Integer(2)),
                                       (True, 2), (7, 0), (7, -2),
                                       (2, 4), (0, 2), (-6, 9)):
            forged = object.__new__(F)
            object.__setattr__(forged, '_numerator', numerator)
            object.__setattr__(forged, '_denominator', denominator)
            p = [forged, F(0), F(0), F(0)]
            self.assertIsNone(checker._bernstein_integer_coefficients(p, 100, 100))
            calls.clear()
            expected = outcome(checker._bernstein_fraction, p)
            original_calls = calls[:]
            calls.clear()
            actual = outcome(checker._bernstein, p)
            self.assertEqual((actual, calls), (expected, original_calls))
            if expected[0] == 'value':
                # Fraction equality alone cannot detect a changed internal
                # representation, such as normalization from 2/4 to 1/2.
                self.assertEqual([(x.numerator, x.denominator) for x in actual[1]],
                                 [(x.numerator, x.denominator) for x in expected[1]])
        # A malformed input already outside the compiler's scalar bound
        # must be declined before computing its potentially expensive gcd.
        for numerator, denominator in ((1 << 1000, 3), (1, 1 << 1000)):
            forged = object.__new__(F)
            object.__setattr__(forged, '_numerator', numerator)
            object.__setattr__(forged, '_denominator', denominator)
            with patch.object(checker, 'gcd', side_effect=AssertionError('unbounded gcd')):
                self.assertIsNone(checker._bernstein_integer_coefficients([forged], 100, 100))

    def test_deleted_fraction_slots_preserve_earlier_limit_and_work_prefix(self):
        for field in ('_numerator', '_denominator'):
            for position in (0, 2, 3):
                broken = F(0)
                object.__delattr__(broken, field)
                p = [F(1 << 200), F(0), F(0), F(0)]
                p[position] = broken
                for bits in (32, 262144):
                    for steps in (0, 1, 39, 40, 1000):
                        expected = outcome(checker._bernstein_fraction, p, bits=bits, steps=steps)
                        self.assertEqual(outcome(checker._bernstein, p, bits=bits, steps=steps),
                                         expected, (field, position, bits, steps))
                if position:
                    earlier = outcome(checker._bernstein, p, bits=32, steps=1000)
                    self.assertEqual((earlier[2], earlier[-1]),
                                     ('checker integer bit budget exhausted', 999))

    def test_raw_class_descriptor_guards_do_not_invoke_speculative_callbacks(self):
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        for owner, name in ((F, 'numerator'), (F, 'denominator'),
                            (checker._Budget, 'check')):
            descriptor = owner.__dict__[name]
            results = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                class ObservedDescriptor:
                    def __get__(self, instance, cls=None):
                        calls.append(('class' if instance is None else 'instance',
                                      budget.remaining))
                        return descriptor.__get__(instance, cls)
                with patch.object(owner, name, ObservedDescriptor()):
                    result = function(p, budget)
                results.append((result, budget.remaining, calls))
            self.assertTrue(results[0][2], name)
            self.assertFalse(any(kind == 'class' for kind, _ in results[0][2]))
            self.assertEqual(results[0], results[1], name)

    def test_fraction_finalizers_keep_literal_temporary_lifetimes(self):
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        retained = []
        for owner in (F, F.__mro__[1]):
            observations = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                def finalize(value):
                    calls.append((value.numerator, value.denominator))
                with patch.object(owner, '__del__', finalize, create=True):
                    self.assertFalse(checker._bernstein_native_protocol(budget))
                    result = function(p, budget)
                    retained.append(result)
                    observations.append(([(x.numerator, x.denominator) for x in result],
                                         budget.remaining, calls[:]))
            self.assertTrue(observations[0][2])
            self.assertEqual(observations[0], observations[1])

    def test_fraction_coprime_constructor_hooks_preserve_debits_and_cap_changes(self):
        descriptor = F.__dict__.get('_from_coprime_ints')
        if descriptor is None:
            self.skipTest('runtime Fraction has no coprime constructor')
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        for mode in ('raise', 'lower-cap'):
            observations = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                def construct(cls, numerator, denominator):
                    calls.append((numerator, denominator, budget.remaining))
                    if mode == 'raise':
                        raise ValueError('coprime constructor hook')
                    budget.bits = 5
                    return descriptor.__func__(cls, numerator, denominator)
                with patch.object(F, '_from_coprime_ints', classmethod(construct)):
                    try:
                        result = ('value', function(p, budget))
                    except (ArithmeticError, ValueError, TypeError) as exc:
                        result = ('error', type(exc), str(exc))
                observations.append((result, budget.remaining, calls))
            self.assertTrue(observations[0][2], mode)
            self.assertEqual(observations[0], observations[1], mode)
            if mode == 'raise':
                self.assertEqual(observations[1][:2],
                                 (('error', ValueError, 'coprime constructor hook'), 999))

    def test_mutable_fraction_metaclass_keeps_literal_callbacks_and_debit_order(self):
        p = [F(1), F(2), F(3), F(4)]
        meta = type(F)
        for kind, lower_cap in (('__call__', False), ('__call__', True),
                                 ('__getattribute__', False), ('__getattr__', False),
                                 ('__instancecheck__', False)):
            original = (None if kind == '__getattr__'
                        else type.__getattribute__(meta, kind))
            observations = []
            for function in (checker._bernstein_fraction, checker._bernstein):
                budget = checker._Budget(262144, 1000)
                calls = []
                if kind == '__call__':
                    def instrument(cls, *values, **kwargs):
                        if cls is F:
                            calls.append((values, budget.remaining))
                            if lower_cap:
                                budget.bits = 3
                        return original(cls, *values, **kwargs)
                elif kind == '__getattribute__':
                    def instrument(cls, name):
                        if cls is F and name in ('__mro__', '__dict__'):
                            calls.append((name, budget.remaining))
                            raise ValueError('metaclass metadata hook')
                        return original(cls, name)
                elif kind == '__getattr__':
                    def instrument(cls, name):
                        calls.append((name, budget.remaining))
                        raise AttributeError(name)
                else:
                    def instrument(cls, value):
                        if cls is F:
                            calls.append(('instancecheck', budget.remaining))
                        return original(cls, value)
                with patch.object(meta, kind, instrument, create=True):
                    self.assertFalse(checker._bernstein_native_protocol(budget))
                    try:
                        result = ('value', function(p, budget))
                    except (ArithmeticError, AttributeError, TypeError, ValueError) as exc:
                        result = ('error', type(exc), str(exc))
                observations.append((result, budget.remaining, calls))
            self.assertEqual(observations[0], observations[1], (kind, lower_cap))

    def test_preexisting_named_hooks_are_not_snapshotted_as_native_capability(self):
        p = [F(1), F(-2), F(3), F(4)]
        import math
        cases = [(type(F), '__call__'), (F, '__new__'), (F, '__mul__'),
                 (F, 'numerator'), (math, 'gcd')]
        if '_from_coprime_ints' in type.__getattribute__(F, '__dict__'):
            cases.append((F, '_from_coprime_ints'))
        for index, (owner, name) in enumerate(cases):
            original = getattr(owner, name)
            calls = []
            if name == 'numerator':
                descriptor = type.__getattribute__(F, '__dict__')['numerator']
                def numerator(value):
                    calls.append(('numerator',))
                    return descriptor.__get__(value, F)
                replacement = property(numerator)
            elif name == '_from_coprime_ints':
                def instrument(cls, *args, **kwargs):
                    calls.append(args)
                    return original(*args, **kwargs)
                replacement = classmethod(instrument)
            else:
                def instrument(*args, **kwargs):
                    if name != '__call__' or args[0] is F:
                        calls.append(args)
                    return original(*args, **kwargs)
                replacement = instrument
            module_name = checker.__package__ + '._bernstein_preexisting_hook_'+str(index)
            spec = importlib.util.spec_from_file_location(module_name, checker.__file__)
            isolated = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = isolated
            try:
                with patch.object(owner, name, replacement):
                    spec.loader.exec_module(isolated)
                    self.assertFalse(isolated._BERNSTEIN_NATIVE_CAPABILITY, name)
                    observations = []
                    for function in (isolated._bernstein_fraction, isolated._bernstein):
                        budget = isolated._Budget(262144, 1000)
                        calls.clear()
                        result = function(p, budget)
                        observations.append((result, budget.remaining, calls[:]))
                self.assertEqual(observations[0], observations[1], name)
                self.assertTrue(observations[0][2], name)
            finally:
                sys.modules.pop(module_name, None)

    def test_foreign_fraction_math_keeps_literal_lookup_trace_and_failure_prefix(self):
        import math
        native_gcd = math.gcd
        p = [F(1), F(2), F(3), F(4)]
        for kind in ('proxy', 'module', 'module-subclass'):
            for mode in ('observe', 'raise', 'lower-cap'):
                calls = []
                budget = None

                def lookup():
                    calls.append(('gcd', budget.remaining))
                    if mode == 'raise':
                        raise ValueError('foreign math lookup')
                    if mode == 'lower-cap':
                        budget.bits = 3
                    return native_gcd

                class Proxy:
                    gcd = property(lambda self: lookup())

                class ForeignModule(ModuleType):
                    gcd = property(lambda self: lookup())

                    @property
                    def __dict__(self):
                        raise AssertionError('foreign namespace inspected')

                if kind == 'proxy':
                    replacement = Proxy()
                elif kind == 'module-subclass':
                    replacement = ForeignModule('foreign_math')
                else:
                    replacement = ModuleType('foreign_math')

                    def missing(name):
                        if name == 'gcd':
                            return lookup()
                        raise AttributeError(name)

                    replacement.__getattr__ = missing
                observations = []
                with patch.object(checker._fractions, 'math', replacement):
                    budget = checker._Budget(262144, 1000)
                    self.assertFalse(checker._bernstein_native_protocol(budget))
                    self.assertEqual(calls, [], (kind, mode))
                    for function in (checker._bernstein_fraction, checker._bernstein):
                        budget = checker._Budget(262144, 1000)
                        calls.clear()
                        try:
                            result = ('value', function(p, budget))
                        except (ArithmeticError, AttributeError, TypeError, ValueError) as exc:
                            result = ('error', type(exc), str(exc))
                        observations.append((result, budget.remaining, calls[:]))
                self.assertTrue(observations[0][2], (kind, mode))
                self.assertEqual(observations[0], observations[1], (kind, mode))
                if mode == 'raise':
                    self.assertEqual(observations[1],
                                     (('error', ValueError, 'foreign math lookup'),
                                      999, [('gcd', 999)]))

    def test_math_module_class_change_declines_before_descriptors(self):
        import math
        native_gcd = math.gcd
        original_type = type(math)
        p = [F(1), F(2), F(3), F(4)]
        for failing in (False, True):
            calls = []
            budget = None

            class ObservedMath(ModuleType):
                @property
                def gcd(self):
                    calls.append(('gcd', budget.remaining))
                    if failing:
                        raise ValueError('math class lookup')
                    return native_gcd

                @property
                def __dict__(self):
                    raise AssertionError('mutable math namespace inspected')

            observations = []
            math.__class__ = ObservedMath
            try:
                budget = checker._Budget(262144, 1000)
                self.assertFalse(checker._bernstein_native_protocol(budget))
                self.assertEqual(calls, [])
                for function in (checker._bernstein_fraction, checker._bernstein):
                    budget = checker._Budget(262144, 1000)
                    calls.clear()
                    try:
                        result = ('value', function(p, budget))
                    except (ArithmeticError, AttributeError, TypeError, ValueError) as exc:
                        result = ('error', type(exc), str(exc))
                    observations.append((result, budget.remaining, calls[:]))
            finally:
                math.__class__ = original_type
            self.assertTrue(observations[0][2])
            self.assertEqual(observations[0], observations[1], failing)
            if failing:
                self.assertEqual(observations[1][1:], (999, [('gcd', 999)]))

    def test_fraction_module_class_change_does_not_probe_optional_metadata(self):
        module = checker._fractions
        original_type = type(module)
        p = [F(1), F(2), F(3), F(4)]
        expected = outcome(checker._bernstein_fraction, p, steps=1000)

        class ObservedFractions(ModuleType):
            @property
            def math(self):
                raise ValueError('fraction module math descriptor')

            @property
            def __dict__(self):
                raise ValueError('fraction module namespace descriptor')

        module.__class__ = ObservedFractions
        try:
            self.assertFalse(checker._bernstein_native_protocol(checker._Budget(262144, 1000)))
            actual = outcome(checker._bernstein, p, steps=1000)
        finally:
            module.__class__ = original_type
        self.assertEqual(actual, expected)

    def test_preimport_foreign_math_is_not_observed_or_saved_as_native(self):
        import math
        native_gcd = math.gcd
        p = [F(1), F(2), F(3), F(4)]
        for index, base in enumerate((object, ModuleType)):
            for failing in (False, True):
                calls = []
                budget = None

                class ForeignMath(base):
                    @property
                    def gcd(self):
                        calls.append(('gcd', None if budget is None else budget.remaining))
                        if failing:
                            raise ValueError('preimport math lookup')
                        return native_gcd

                    @property
                    def __dict__(self):
                        raise AssertionError('preimport foreign namespace inspected')

                replacement = ForeignMath() if base is object else ForeignMath('foreign_math')
                module_name = checker.__package__ + '._bernstein_foreign_math_'+str(index)+str(failing)
                spec = importlib.util.spec_from_file_location(module_name, checker.__file__)
                isolated = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = isolated
                try:
                    with patch.object(checker._fractions, 'math', replacement):
                        spec.loader.exec_module(isolated)
                        self.assertEqual(calls, [], (base, failing))
                        self.assertFalse(isolated._BERNSTEIN_NATIVE_CAPABILITY)
                        observations = []
                        for function in (isolated._bernstein_fraction, isolated._bernstein):
                            budget = isolated._Budget(262144, 1000)
                            calls.clear()
                            try:
                                result = ('value', function(p, budget))
                            except (ArithmeticError, AttributeError, TypeError, ValueError) as exc:
                                result = ('error', type(exc), str(exc))
                            observations.append((result, budget.remaining, calls[:]))
                    self.assertTrue(observations[0][2])
                    self.assertEqual(observations[0], observations[1], (base, failing))
                finally:
                    sys.modules.pop(module_name, None)

    def test_all_frozen_roundtrips_against_literal_bernstein_and_concurrent_ownership(self):
        fixture = Path(__file__).resolve().parents[3]/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
        cases = json.loads(fixture.read_text())['cases']
        self.assertEqual(len(cases), 37)
        cover_case = None
        for case in cases:
            rows = [Biquad.from_coefficients([float.fromhex(value) for value in values])
                    for values in case['sections_hex']]
            gamma = float.fromhex(case['max_gain_hex'])
            report = certify_hybrid_cascade(rows, gamma, precision=case['precision'])
            self.assertEqual(report['status'], case['expected'])
            wire = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
            report = json.loads(wire)
            verify = checker.verify_hybrid_cascade if report['certified'] else checker.verify_hybrid_rejection
            for bits in (32, 128, 32768, 262144):
                options = dict(precision=case['precision'], max_integer_bits=bits)
                with patch.object(checker, '_bernstein', checker._bernstein_fraction):
                    expected = verify(report, rows, gamma, **options)
                self.assertEqual(verify(report, rows, gamma, **options), expected, case['id'])
                if bits == 262144:
                    self.assertTrue(expected, case['id'])
            self.assertEqual(json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False), wire)
            if report['proof']['kind'] == 'bernstein':
                cover_case = report, rows, gamma, case['precision']
        self.assertIsNotNone(cover_case)
        report, rows, gamma, precision = cover_case
        changed = deepcopy(report)
        changed['proof']['cover'][0][1] += 1
        self.assertFalse(checker.verify_hybrid_cascade(changed, rows, gamma, precision=precision))
        changed = deepcopy(report)
        changed['resources']['bernstein_nodes'] += 1
        self.assertFalse(checker.verify_hybrid_cascade(changed, rows, gamma, precision=precision))
        p = [F(1, 3), F(-2, 5), F(3, 7), F(4, 11)]
        before = p[:]
        jobs = [(bits, steps) for bits in (5, 32, 262144) for steps in (39, 40, 1000)]
        expected = [outcome(checker._bernstein_fraction, p, bits=bits, steps=steps)
                    for bits, steps in jobs]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual = list(pool.map(lambda job: outcome(checker._bernstein, p,
                                                       bits=job[0], steps=job[1]), jobs))
        self.assertEqual(actual, expected)
        self.assertEqual(p, before)


if __name__ == '__main__':
    unittest.main()
