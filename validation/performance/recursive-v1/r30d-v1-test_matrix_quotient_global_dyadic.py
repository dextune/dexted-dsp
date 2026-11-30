"""Request-wide integer scaling preserves exact values and bounded refusal."""
import copy
from contextlib import nullcontext
from fractions import Fraction as F
import importlib.util
import json
import math
import random
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    prepare_quotient_verifier, verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental import matrix_quotient_verify as consumer
from dexted_dsp.experimental._matrix_exact import Q


def outcome(function, *args):
    try:
        return 'value', function(*args)
    except (ArithmeticError, ValueError, TypeError, IndexError) as error:
        return 'error', type(error), str(error)


def inputs(coefficients):
    parsed, _ = exact.coefficient_input(coefficients)
    raw, _ = exact._quotient_coefficient_input(coefficients)
    if type(raw) is not exact._CoefficientRatios:
        raise AssertionError('test requires an owned raw snapshot')
    return parsed, raw


def setup(matrix, degree):
    a, _ = exact.matrix_input(matrix)
    center, _ = disk._disk(a)
    scale, c, q = producer._characteristic(a, center)
    prepared = producer._quotient_weights(scale, c, q, degree)
    rational_q = tuple(Q(F(re, scale**(len(q)-1-k)),
                         F(im, scale**(len(q)-1-k)))
                       for k, (re, im) in enumerate(q))
    weights = consumer._binomial_weights_fraction(center, rational_q, degree)
    columns = consumer._integer_columns(weights)
    return center, scale, c, q, prepared, rational_q, weights, columns


COEFFICIENTS = [
    [[.5, -.25j], [0., .125]], [[-.25, .5j], [1/1024, 0.]],
    [[.75, .125], [.25j, -.5]], [[.125, -.25j], [0., 0.]],
]
BASE = [[.5, .125, 0.], [0., .75, .25], [0., 0., .125]]


def coefficient_fixture(m, degree):
    return [[[complex(((k+2*i+3*j) % 9-4)/2**(i+2),
                       ((2*k+i+j) % 7-3)/2**(j+3))
              for j in range(m)] for i in range(m)] for k in range(degree+1)]


LARGE_COEFFICIENTS = coefficient_fixture(4, 8)


class GlobalDyadicTests(unittest.TestCase):
    def test_independent_fraction_reduction_and_non_dyadic_scale_powers(self):
        rng = random.Random(2026113030)
        for n in (1, 2, 3, 4):
            matrix = [[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/16)
                       for _ in range(n)] for _ in range(n)]
            for m, degree in ((2, 2), (2, 16), (3, 4), (4, 8)):
                coefficients = [[[complex(rng.randint(-7, 7)/2**(i+2),
                                           rng.randint(-7, 7)/2**(j+3))
                                  for j in range(m)] for i in range(m)]
                                for _ in range(degree+1)]
                parsed, raw = inputs(coefficients)
                center, scale, c, q, prepared, rational_q, weights, columns = setup(matrix, degree)
                expected = consumer._fraction_reduce(parsed, weights)
                self.assertEqual(producer._quotient_coefficients(parsed, center, scale, c, q, prepared),
                                 expected)
                self.assertEqual(producer._quotient_coefficients(raw, center, scale, c, q, prepared),
                                 expected)
                self.assertEqual(consumer._reduce(raw, center, rational_q, weights, columns), expected)
                self.assertIsNotNone(producer._global_dyadic_inputs(
                    raw._parts, degree+1, m, prepared[0], prepared[2], n))
                self.assertIsNotNone(consumer._global_dyadic_vectors(raw._parts, degree+1, m, columns))

    def test_global_denominator_differs_from_column_denominators_but_values_match(self):
        parsed, raw = inputs(COEFFICIENTS)
        center, scale, c, q, prepared, rational_q, weights, columns = setup(BASE, 3)
        self.assertEqual(scale % 3, 0)
        global_inputs = producer._global_dyadic_inputs(raw._parts, 4, 2, prepared[0], prepared[2], 3)
        vectors = consumer._global_dyadic_vectors(raw._parts, 4, 2, columns)
        self.assertEqual(len({vector[0] for vector in vectors}), 1)
        original_vectors = [consumer._integer_ratio_vector(raw._parts, range(entry, 16, 4))
                            for entry in range(4)]
        self.assertGreater(len({vector[0] for vector in original_vectors}), 1)
        for (denominator, entries, _), (old_denominator, old_entries, _) in zip(vectors, original_vectors):
            self.assertEqual(tuple((F(re, denominator), F(im, denominator)) for re, im in entries),
                             tuple((F(re, old_denominator), F(im, old_denominator))
                                   for re, im in old_entries))
        final_den, flat, zero = global_inputs
        self.assertFalse(zero)
        for k in range(4):
            for entry in range(4):
                expected = parsed[k][entry//2][entry % 2].scale(F(1, scale**k))
                re, im = flat[k*4+entry]
                self.assertEqual(Q(F(re, final_den), F(im, final_den)), expected)

    def test_cap_sweep_preserves_first_error_and_reduced_values(self):
        parsed, raw = inputs(LARGE_COEFFICIENTS)
        center, scale, c, q, prepared, rational_q, weights, columns = setup(BASE, 8)
        for module in (disk, exact):
            for cap in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 48,
                        64, 128, 256, 32768):
                with patch.object(module, 'MAX_BITS', cap):
                    self.assertEqual(outcome(producer._quotient_coefficients,
                                             raw, center, scale, c, q, prepared),
                                     outcome(producer._quotient_coefficients,
                                             parsed, center, scale, c, q, prepared),
                                     (module.__name__, cap))
                    with patch.object(consumer, '_global_dyadic_vectors', return_value=None):
                        expected = outcome(consumer._reduce, raw, center, rational_q, weights, columns)
                    self.assertEqual(outcome(consumer._reduce, raw, center, rational_q, weights, columns),
                                     expected, (module.__name__, cap))

    def test_binary64_extremes_and_global_growth_misses_use_checked_path(self):
        coefficients = copy.deepcopy(LARGE_COEFFICIENTS)
        coefficients[0][0][0] = float.fromhex('0x1.fffffffffffffp+1023')
        coefficients[-1][1][1] = math.ldexp(1., -1074)
        parsed, raw = inputs(coefficients)
        center, scale, c, q, prepared, rational_q, weights, columns = setup(BASE, 8)
        for cap in (64, 1024, 1075, 2097, 2098, 2100, 8192, 32768):
            with patch.object(disk, 'MAX_BITS', cap):
                self.assertEqual(outcome(producer._quotient_coefficients,
                                         raw, center, scale, c, q, prepared),
                                 outcome(producer._quotient_coefficients,
                                         parsed, center, scale, c, q, prepared), cap)
            with patch.object(exact, 'MAX_BITS', cap):
                with patch.object(consumer, '_global_dyadic_vectors', return_value=None):
                    expected = outcome(consumer._reduce, raw, center, rational_q, weights, columns)
                self.assertEqual(outcome(consumer._reduce, raw, center, rational_q, weights, columns),
                                 expected, cap)

    def test_zero_identity_retains_setup_and_unused_power_refusals(self):
        coefficients = [[[0j]*2 for _ in range(2)] for _ in range(5)]
        parsed, raw = inputs(coefficients)
        center, scale, c, q, prepared, _, _, _ = setup(BASE, 4)
        compiled = producer._global_dyadic_inputs(raw._parts, 5, 2, prepared[0], prepared[2], 3)
        self.assertIsNotNone(compiled)
        self.assertTrue(compiled[2])
        for cap in (0, 1, 2, 4, 8, 16, 32, 64, 32768):
            with patch.object(disk, 'MAX_BITS', cap):
                for candidate_plan in (None, prepared):
                    self.assertEqual(outcome(producer._quotient_coefficients,
                                             raw, center, scale, c, q, candidate_plan),
                                     outcome(producer._quotient_coefficients,
                                             parsed, center, scale, c, q, candidate_plan), cap)
        with patch.object(producer, '_quotient_weights', wraps=producer._quotient_weights) as prepare:
            producer._quotient_coefficients(raw, center, scale, c, q)
            self.assertEqual(prepare.call_count, 1)

    def test_small_dispatch_bypasses_compilers_protocols_and_extra_receipt_access(self):
        for m, degree in ((1, 8), (2, 2), (2, 16), (3, 8), (3, 16),
                          (4, 0), (4, 1), (4, 2), (4, 7)):
            coefficients = coefficient_fixture(m, degree)
            with self.subTest(dimension=m, degree=degree):
                with patch.object(producer, '_global_dyadic_inputs', side_effect=AssertionError('small compiler')), \
                     patch.object(producer, '_global_dyadic_protocol', side_effect=AssertionError('small protocol')):
                    report = bound_quotient_matrix_polynomial(BASE, coefficients)
                    prepared = prepare_quotient_matrix(BASE, degree).bound(coefficients)
                self.assertEqual(report, prepared)
                with patch.object(consumer, '_global_dyadic_vectors', side_effect=AssertionError('small compiler')), \
                     patch.object(consumer, '_global_dyadic_protocol', side_effect=AssertionError('small protocol')), \
                     patch.object(consumer, '_global_ratio_access_supported', side_effect=AssertionError('small access guard')):
                    self.assertTrue(verify_quotient_matrix_certificate(report, BASE, coefficients))
                    self.assertTrue(prepare_quotient_verifier(BASE, report, degree).verify(report, coefficients))

    def test_large_dispatch_admits_degree_eight_and_sixteen_and_matches_literal_proof(self):
        for degree in (8, 16):
            coefficients = coefficient_fixture(4, degree)
            context = prepare_quotient_matrix(BASE, degree)
            with patch.object(producer, '_global_dyadic_inputs', return_value=None):
                expected = context.bound(coefficients)
            compiled = []
            original = producer._global_dyadic_inputs
            def produce(*args):
                result = original(*args)
                compiled.append(result)
                return result
            with patch.object(producer, '_global_dyadic_inputs', side_effect=produce):
                actual = context.bound(coefficients)
                cold = bound_quotient_matrix_polynomial(BASE, coefficients)
            self.assertEqual(len(compiled), 2)
            self.assertTrue(all(value is not None for value in compiled))
            self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(expected, sort_keys=True))
            self.assertEqual(actual, cold)
            verifier = prepare_quotient_verifier(BASE, actual, degree)
            compiled = []
            original = consumer._global_dyadic_vectors
            def consume(*args):
                result = original(*args)
                compiled.append(result)
                return result
            with patch.object(consumer, '_global_dyadic_vectors', side_effect=consume):
                self.assertTrue(verify_quotient_matrix_certificate(actual, BASE, coefficients))
                self.assertTrue(verifier.verify(actual, coefficients))
            self.assertEqual(len(compiled), 2)
            self.assertTrue(all(value is not None for value in compiled))

    def test_forged_receipt_shapes_denominators_and_column_metadata_decline(self):
        _, raw = inputs(COEFFICIENTS)
        _, _, _, _, prepared, _, _, columns = setup(BASE, 3)
        class Integer(int):
            pass
        mutations = []
        for part, index, value in ((0, 0, True), (0, 0, Integer(1)), (1, 0, 3),
                                   (1, 0, 0), (3, 0, -2)):
            values = [list(column) for column in raw._parts]
            values[part][index] = value
            mutations.append(tuple(tuple(column) for column in values))
        mutations += [tuple(list(column) for column in raw._parts), raw._parts[:3]]
        for parts in mutations:
            self.assertIsNone(producer._global_dyadic_inputs(parts, 4, 2, prepared[0], prepared[2], 3))
            self.assertIsNone(consumer._global_dyadic_vectors(parts, 4, 2, columns))
        for bad_columns in (None, (), list(prepared[2]), ((prepared[2][0][0], -1),)*3):
            self.assertIsNone(producer._global_dyadic_inputs(raw._parts, 4, 2, prepared[0], bad_columns, 3))
        for bad_columns in (None, (), list(columns), ((0, columns[0][1], columns[0][2]),)):
            self.assertIsNone(consumer._global_dyadic_vectors(raw._parts, 4, 2, bad_columns))

    def test_instrumented_helpers_and_output_constructors_preserve_call_order(self):
        parsed, raw = inputs(LARGE_COEFFICIENTS)
        center, scale, c, q, prepared, rational_q, weights, columns = setup(BASE, 8)
        for module, name in ((producer, '_int'), (producer, '_mul'), (producer, '_scale'),
                             (producer, 'lcm'), (disk, '_int'), (disk, '_mul'), (producer, 'Q')):
            original = getattr(module, name)
            with patch.object(module, name, wraps=original) as instrument:
                self.assertIsNone(producer._global_dyadic_inputs(
                    raw._parts, 9, 4, prepared[0], prepared[2], 3))
                expected = producer._quotient_coefficients(parsed, center, scale, c, q, prepared)
                calls = instrument.call_args_list[:]
                instrument.reset_mock()
                self.assertEqual(producer._quotient_coefficients(raw, center, scale, c, q, prepared), expected)
                self.assertEqual(instrument.call_args_list, calls, (module.__name__, name))
        for name in ('gcd', '_integer_ratio_vector', '_integer_reduce_vectors'):
            original = getattr(consumer, name)
            with patch.object(consumer, name, wraps=original) as instrument:
                self.assertIsNone(consumer._global_dyadic_vectors(raw._parts, 9, 4, columns))
                with patch.object(consumer, '_global_dyadic_vectors', return_value=None):
                    expected = consumer._reduce(raw, center, rational_q, weights, columns)
                calls = instrument.call_args_list[:]
                instrument.reset_mock()
                self.assertEqual(consumer._reduce(raw, center, rational_q, weights, columns), expected)
                self.assertEqual(instrument.call_args_list, calls, name)

    def test_optional_allocation_fallback_and_mandatory_arithmetic_refusal(self):
        expected = bound_quotient_matrix_polynomial(BASE, LARGE_COEFFICIENTS)
        with patch.object(producer, '_global_dyadic_inputs', side_effect=MemoryError):
            self.assertEqual(bound_quotient_matrix_polynomial(BASE, LARGE_COEFFICIENTS), expected)
        with patch.object(consumer, '_global_dyadic_vectors', side_effect=MemoryError):
            self.assertTrue(verify_quotient_matrix_certificate(expected, BASE, LARGE_COEFFICIENTS))
        context = prepare_quotient_matrix(BASE, 8)
        with patch.object(producer, '_mul', side_effect=exact.MatrixBudgetError('mandatory refusal')):
            self.assertEqual(context.bound(LARGE_COEFFICIENTS)['status'], 'unknown')

    def test_report_hook_cap_change_and_owned_snapshot_match_original_route(self):
        context = prepare_quotient_matrix(BASE, 8)
        original = producer._report
        for cap in (0, 1, 4, 8, 16, 32, 64, 32768):
            results = []
            for optimized in (False, True):
                coefficients = copy.deepcopy(LARGE_COEFFICIENTS)
                def report(binding, bb):
                    coefficients[0][0][0] = 999.0
                    disk.MAX_BITS = exact.MAX_BITS = cap
                    return original(binding, bb)
                with patch.object(disk, 'MAX_BITS', 32768), patch.object(exact, 'MAX_BITS', 32768):
                    with patch.object(producer, '_report', side_effect=report):
                        if optimized:
                            results.append(outcome(context.bound, coefficients))
                        else:
                            with patch.object(producer, '_global_dyadic_inputs', return_value=None):
                                results.append(outcome(context.bound, coefficients))
            self.assertEqual(results[0], results[1], cap)

    def test_output_callback_cap_changes_do_not_admit_global_speculation(self):
        parsed, raw = inputs(LARGE_COEFFICIENTS)
        center, scale, c, q, prepared, _, _, _ = setup(BASE, 8)
        original = producer.Q
        for cap in (1, 8, 32):
            results = []
            for coefficients in (parsed, raw):
                calls = []
                def callback(real=F(0), imag=F(0)):
                    result = original(real, imag)
                    calls.append((real, imag))
                    disk.MAX_BITS = cap
                    return result
                with patch.object(disk, 'MAX_BITS', 32768), patch.object(producer, 'Q', side_effect=callback):
                    results.append((outcome(producer._quotient_coefficients,
                                            coefficients, center, scale, c, q, prepared), calls))
            self.assertEqual(results[0], results[1], cap)

    def test_zero_identity_preserves_instrumented_final_equality(self):
        _, raw = inputs([[[0j]*4 for _ in range(4)] for _ in range(9)])
        center, scale, c, q, prepared, _, _, _ = setup(BASE, 8)
        original = Q.__eq__
        results = []
        for optimized in (False, True):
            calls = []
            def equal(left, right):
                calls.append((left.real, left.imag, right.real, right.imag))
                return original(left, right)
            with patch.object(Q, '__eq__', equal):
                if optimized:
                    self.assertIsNotNone(producer._global_dyadic_inputs(
                        raw._parts, 9, 4, prepared[0], prepared[2], 3))
                    result = producer._quotient_coefficients(raw, center, scale, c, q, prepared)
                else:
                    with patch.object(producer, '_global_dyadic_inputs', return_value=None):
                        result = producer._quotient_coefficients(raw, center, scale, c, q, prepared)
                results.append((result, calls[:]))
        self.assertTrue(results[0][1])
        self.assertEqual(results[0], results[1])

    def test_consumer_fraction_constructor_observes_original_unnormalized_arguments(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        center, _, _, _, _, rational_q, weights, columns = setup(BASE, 8)
        results = []
        for optimized in (False, True):
            calls = []
            def fraction(*args):
                calls.append(args)
                return F(*args)
            with patch.object(consumer, 'F', side_effect=fraction):
                if optimized:
                    result = consumer._reduce(raw, center, rational_q, weights, columns)
                else:
                    with patch.object(consumer, '_global_dyadic_vectors', return_value=None):
                        result = consumer._reduce(raw, center, rational_q, weights, columns)
            results.append((result, calls))
        self.assertTrue(results[0][1])
        self.assertEqual(results[0], results[1])

    def test_native_accessors_lowering_caps_preserve_checked_order(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        center, scale, c, q, prepared, _, _, _ = setup(BASE, 8)
        for cls, observed in ((F, 'numerator'), (Q, 'real'),
                              (exact._CoefficientRatios, '_count')):
            original = cls.__getattribute__
            results = []
            for optimized in (False, True):
                calls = []
                def read(value, name):
                    result = original(value, name)
                    if name == observed:
                        calls.append(name)
                        disk.MAX_BITS = 8
                    return result
                with patch.object(disk, 'MAX_BITS', 32768), patch.object(cls, '__getattribute__', read):
                    if optimized:
                        result = outcome(producer._quotient_coefficients, raw, center, scale, c, q, prepared)
                    else:
                        with patch.object(producer, '_global_dyadic_inputs', return_value=None):
                            result = outcome(producer._quotient_coefficients, raw, center, scale, c, q, prepared)
                    results.append((result, calls[:]))
            self.assertEqual(results[0], results[1], cls)

    def test_fraction_properties_and_consumer_receipt_accessors_keep_original_route(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        center, _, _, _, _, rational_q, weights, columns = setup(BASE, 8)
        original_property = F.numerator
        original_read = exact._CoefficientRatios.__getattribute__
        for kind in ('fraction-property', 'receipt-getattribute'):
            results = []
            for optimized in (False, True):
                calls = []
                def numerator(value):
                    calls.append('numerator')
                    exact.MAX_BITS = 32
                    return original_property.__get__(value, F)
                def read(value, name):
                    result = original_read(value, name)
                    if name == '_parts':
                        calls.append(name)
                        exact.MAX_BITS = 32
                    return result
                hook = (patch.object(F, 'numerator', property(numerator)) if kind == 'fraction-property'
                        else patch.object(exact._CoefficientRatios, '__getattribute__', read))
                with patch.object(exact, 'MAX_BITS', 32768), hook:
                    if optimized:
                        result = outcome(consumer._reduce, raw, center, rational_q, weights, columns)
                    else:
                        with patch.object(consumer, '_global_dyadic_vectors', return_value=None):
                            result = outcome(consumer._reduce, raw, center, rational_q, weights, columns)
                    results.append((result, calls[:]))
            self.assertEqual(results[0], results[1], kind)

    def test_changed_class_descriptors_never_run_during_optional_admission(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared)),
                 (consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
                  (raw, columns)))
        for cls, name in ((F, 'numerator'), (F, 'denominator'), (F, '_numerator'),
                           (F, '_denominator'), (Q, 'real'), (Q, 'imag'),
                           (Q, '__post_init__'), (Q, '__init__'),
                           (exact._CoefficientRatios, '_parts'),
                           (exact._CoefficientRatios, '_count'),
                           (exact._CoefficientRatios, '_dimension')):
            descriptor = cls.__dict__[name]
            for module, helper, function, args in lanes:
                observations = []
                for optimized in (False, True):
                    calls = []
                    class ObservedDescriptor:
                        def __get__(self, instance, owner=None):
                            if instance is None:
                                calls.append('class')
                                raise ValueError('speculative class descriptor')
                            calls.append('instance')
                            return descriptor.__get__(instance, owner)

                        def __set__(self, instance, value):
                            calls.append('set')
                            return descriptor.__set__(instance, value)
                    with patch.object(cls, name, ObservedDescriptor()):
                        if optimized:
                            result = outcome(function, *args)
                        else:
                            with patch.object(module, helper, return_value=None):
                                result = outcome(function, *args)
                    observations.append((result, calls[:]))
                self.assertTrue(observations[0][1], (cls, name, module))
                self.assertNotIn('class', observations[0][1])
                self.assertEqual(observations[0], observations[1], (cls, name, module))

    def test_descriptor_instance_callbacks_keep_original_cap_refusal_order(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared), disk),
                 (consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
                  (raw, columns), exact))
        for cls, name in ((F, 'numerator'), (Q, 'real'),
                           (exact._CoefficientRatios, '_parts')):
            descriptor = cls.__dict__[name]
            for module, helper, function, args, budget_module in lanes:
                for cap in (1, 8, 32):
                    observations = []
                    for optimized in (False, True):
                        calls = []
                        class ObservedDescriptor:
                            def __get__(self, instance, owner=None):
                                if instance is None:
                                    calls.append(('class', budget_module.MAX_BITS))
                                    raise ValueError('speculative cap callback')
                                calls.append(('instance', budget_module.MAX_BITS))
                                budget_module.MAX_BITS = cap
                                return descriptor.__get__(instance, owner)

                            def __set__(self, instance, value):
                                return descriptor.__set__(instance, value)
                        with patch.object(budget_module, 'MAX_BITS', 32768):
                            with patch.object(cls, name, ObservedDescriptor()):
                                if optimized:
                                    result = outcome(function, *args)
                                else:
                                    with patch.object(module, helper, return_value=None):
                                        result = outcome(function, *args)
                        observations.append((result, calls[:]))
                    self.assertTrue(observations[0][1], (cls, name, module, cap))
                    self.assertEqual(observations[0], observations[1], (cls, name, module, cap))

    def test_primitive_helper_hooks_preserve_the_checked_scalar_sequence(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared)),
                 (consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
                  (raw, columns)))
        for module, helper, function, args in lanes:
            primitives = [(module, 'abs', abs), (module, 'max', max),
                          (exact, 'abs', abs), (exact, 'max', max)]
            if module is producer:
                primitives.append((disk, 'abs', abs))
            for target, name, original in primitives:
                observations = []
                for optimized in (False, True):
                    calls = []
                    def observed(*values):
                        # max receives a generator in the literal producer;
                        # record calls without consuming or retaining it.
                        calls.append(tuple(value if type(value) is int else type(value)
                                           for value in values))
                        return original(*values)
                    with patch.object(target, name, observed, create=True):
                        if optimized:
                            result = outcome(function, *args)
                        else:
                            with patch.object(module, helper, return_value=None):
                                result = outcome(function, *args)
                    observations.append((result, calls[:]))
                self.assertTrue(observations[0][1], (target, name, module))
                self.assertEqual(observations[0], observations[1], (target, name, module))

    def test_fraction_metaclass_hooks_keep_constructor_arguments_and_cap_order(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared), disk),
                 (consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
                  (raw, columns), exact))
        meta = type(F)
        for kind, lower_cap in (('__call__', False), ('__call__', True),
                                 ('__getattribute__', False), ('__getattr__', False),
                                 ('__instancecheck__', False)):
            original = (None if kind == '__getattr__'
                        else type.__getattribute__(meta, kind))
            for module, helper, function, args, budget_module in lanes:
                observations = []
                for optimized in (False, True):
                    calls = []
                    if kind == '__call__':
                        def instrument(cls, *values, **kwargs):
                            if cls is F:
                                calls.append((values, budget_module.MAX_BITS))
                                if lower_cap:
                                    budget_module.MAX_BITS = 8
                            return original(cls, *values, **kwargs)
                    elif kind == '__getattribute__':
                        def instrument(cls, name):
                            if cls is F and name in ('__mro__', '__dict__'):
                                calls.append((name, budget_module.MAX_BITS))
                                raise ValueError('metaclass metadata hook')
                            return original(cls, name)
                    elif kind == '__getattr__':
                        def instrument(cls, name):
                            calls.append((name, budget_module.MAX_BITS))
                            raise AttributeError(name)
                    else:
                        def instrument(cls, value):
                            if cls is F:
                                calls.append(('instancecheck', budget_module.MAX_BITS))
                            return original(cls, value)
                    with patch.object(budget_module, 'MAX_BITS', 32768):
                        with patch.object(meta, kind, instrument, create=True):
                            self.assertFalse(module._global_dyadic_protocol())
                            if optimized:
                                result = outcome(function, *args)
                            else:
                                with patch.object(module, helper, return_value=None):
                                    result = outcome(function, *args)
                    observations.append((result, calls[:]))
                self.assertEqual(observations[0], observations[1], (kind, lower_cap, module))

    def test_hooks_present_before_module_load_keep_literal_raw_argument_sequences(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        cases = [(type(F), '__call__'), (F, '__new__'), (F, 'numerator'),
                 (Q, '__init__'), (exact, 'bounded'), (math, 'gcd'),
                 (math, 'lcm'), (disk, '_int'),
                 (exact._CoefficientRatios, '_parts'),
                 (exact._CoefficientRatios, '__getattribute__')]
        for index, (owner, name) in enumerate(cases):
            for source in (producer, consumer):
                if source is consumer and (owner is disk or name == 'lcm'):
                    continue
                original = getattr(owner, name)
                calls = []
                if name == 'numerator':
                    descriptor = type.__getattribute__(F, '__dict__')['numerator']
                    def numerator(value):
                        calls.append(('numerator',))
                        return descriptor.__get__(value, F)
                    replacement = property(numerator)
                elif name == '_parts':
                    descriptor = type.__getattribute__(owner, '__dict__')[name]
                    class Parts:
                        def __get__(self, instance, cls=None):
                            if instance is None:
                                return self
                            calls.append(('parts',))
                            return descriptor.__get__(instance, cls)
                    replacement = Parts()
                else:
                    def instrument(*args, **kwargs):
                        # The meta hook also sees test-harness ExitStack
                        # construction; observe Fraction calls only.
                        if name != '__call__' or args[0] is F:
                            calls.append(args)
                        return original(*args, **kwargs)
                    replacement = instrument
                module_name = 'dexted_dsp.experimental._global_preexisting_hook_'+str(index)
                spec = importlib.util.spec_from_file_location(module_name, source.__file__)
                isolated = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = isolated
                try:
                    with patch.object(owner, name, replacement):
                        spec.loader.exec_module(isolated)
                        self.assertFalse(isolated._GLOBAL_NATIVE_CAPABILITY, (name, source))
                        if source is producer:
                            function, helper = isolated._quotient_coefficients_ratios, '_global_dyadic_inputs'
                            args = (raw, scale, c, q, prepared)
                        else:
                            function, helper = isolated._integer_reduce_ratios, '_global_dyadic_vectors'
                            args = (raw, columns)
                        observations = []
                        for optimized in (False, True):
                            calls.clear()
                            if optimized:
                                result = outcome(function, *args)
                            elif source is consumer:
                                # Bypass the optional pre-read as well as the
                                # compiler to retain the literal old loop.
                                with patch.object(isolated, '_global_ratio_access_supported', return_value=False):
                                    result = outcome(function, *args)
                            else:
                                with patch.object(isolated, helper, return_value=None):
                                    result = outcome(function, *args)
                            observations.append((result, calls[:]))
                    self.assertEqual(observations[0], observations[1], (name, source))
                    self.assertTrue(observations[0][1], (name, source))
                finally:
                    sys.modules.pop(module_name, None)

    def test_foreign_fraction_math_preserves_literal_calls_and_tight_cap(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared), disk, '_global_dyadic_inputs', None),
                 (consumer, consumer._integer_reduce_ratios,
                  (raw, columns), exact, '_global_ratio_access_supported', False))
        for source, function, args, budget, helper, declined in lanes:
            for cap in (32768, 1):
                for raises in (False, True):
                    observations = []
                    for optimized in (False, True):
                        calls = []
                        class ForeignMath:
                            def __getattr__(self, name):
                                calls.append(name)
                                if raises:
                                    raise ValueError('foreign math lookup')
                                return getattr(math, name)
                        literal = (nullcontext() if optimized else
                                   patch.object(source, helper, return_value=declined))
                        with patch.object(budget, 'MAX_BITS', cap), literal:
                            with patch.object(source._fractions, 'math', ForeignMath()):
                                observations.append((outcome(function, *args), calls[:]))
                    self.assertEqual(observations[0], observations[1], (source, cap, raises))
                    if cap == 1:
                        self.assertEqual(observations[0][1], [])
                        if source is producer:
                            self.assertIs(observations[0][0][1], exact.MatrixBudgetError)
                        else:
                            self.assertEqual(observations[0][0], ('value', None))
                    else:
                        self.assertTrue(observations[0][1])

    def test_module_replacement_and_subclass_preserve_literal_dependency_reads(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        lanes = ((producer, producer._quotient_coefficients_ratios,
                  (raw, scale, c, q, prepared), disk, '_global_dyadic_inputs', None,
                  ('_fractions', '_math', '_exact', '_disk_arithmetic')),
                 (consumer, consumer._integer_reduce_ratios,
                  (raw, columns), exact, '_global_ratio_access_supported', False,
                  ('_fractions', '_math', '_exact')))
        watched = {'__dict__', 'Fraction', 'math', 'gcd', 'bounded', 'MAX_BITS', '_int', '_mul'}
        for source, function, args, budget, helper, declined, aliases in lanes:
            for alias in aliases:
                target = getattr(source, alias)
                for subclass in (False, True):
                    for cap, raises in ((32768, False), (32768, True), (1, False), (1, True)):
                        observations = []
                        for optimized in (False, True):
                            calls = []
                            def observe(name):
                                if name in watched:
                                    calls.append(name)
                                    if raises:
                                        raise ValueError('module dependency lookup: '+name)
                            class ForeignModule:
                                def __getattribute__(self, name):
                                    observe(name)
                                    return getattr(target, name)
                            class ObservedModule(ModuleType):
                                def __getattribute__(self, name):
                                    observe(name)
                                    return ModuleType.__getattribute__(self, name)
                            literal = (nullcontext() if optimized else
                                       patch.object(source, helper, return_value=declined))
                            with patch.object(budget, 'MAX_BITS', cap), literal:
                                if subclass:
                                    original_class = type(target)
                                    target.__class__ = ObservedModule
                                    try:
                                        observations.append((outcome(function, *args), calls[:]))
                                    finally:
                                        target.__class__ = original_class
                                else:
                                    with patch.object(source, alias, ForeignModule()):
                                        observations.append((outcome(function, *args), calls[:]))
                        self.assertEqual(observations[0], observations[1],
                                         (source, alias, subclass, cap, raises))

    def test_foreign_module_dependencies_disable_cold_capability_without_speculative_lookup(self):
        _, raw = inputs(LARGE_COEFFICIENTS)
        _, scale, c, q, prepared, _, _, columns = setup(BASE, 8)
        for source in (producer, consumer):
            aliases = ('_fractions', '_math', '_exact')
            if source is producer:
                aliases += ('_disk_arithmetic',)
            for alias in ('foreign_fraction_math',)+aliases:
                for raises in (False, True):
                    calls = []
                    class ForeignMath:
                        def __getattr__(self, name):
                            calls.append(name)
                            if raises:
                                raise ValueError('cold foreign math lookup')
                            return getattr(math, name)
                    class ObservedModule(ModuleType):
                        def __getattribute__(self, name):
                            # Imports retain their ordinary required attribute
                            # reads. Only the new namespace inspection is watched.
                            if name == '__dict__':
                                calls.append(name)
                                if raises:
                                    raise ValueError('cold module namespace lookup')
                            return ModuleType.__getattribute__(self, name)
                    module_name = 'dexted_dsp.experimental._global_cold_module_guard'
                    spec = importlib.util.spec_from_file_location(module_name, source.__file__)
                    isolated = importlib.util.module_from_spec(spec)
                    sys.modules[module_name] = isolated
                    target = None if alias == 'foreign_fraction_math' else getattr(source, alias)
                    replacement = (patch.object(source._fractions, 'math', ForeignMath())
                                   if target is None else nullcontext())
                    original_class = type(target)
                    try:
                        with replacement:
                            if target is not None:
                                target.__class__ = ObservedModule
                            try:
                                spec.loader.exec_module(isolated)
                                self.assertFalse(isolated._GLOBAL_NATIVE_CAPABILITY, (source, alias))
                                self.assertEqual(calls, [], (source, alias, raises))
                                if source is producer:
                                    function = isolated._quotient_coefficients_ratios
                                    args = (raw, scale, c, q, prepared)
                                    helper, declined = '_global_dyadic_inputs', None
                                else:
                                    function = isolated._integer_reduce_ratios
                                    args = (raw, columns)
                                    helper, declined = '_global_ratio_access_supported', False
                                observations = []
                                for optimized in (False, True):
                                    calls.clear()
                                    literal = (nullcontext() if optimized else
                                               patch.object(isolated, helper, return_value=declined))
                                    with literal:
                                        observations.append((outcome(function, *args), calls[:]))
                                self.assertEqual(observations[0], observations[1],
                                                 (source, alias, raises))
                            finally:
                                if target is not None:
                                    target.__class__ = original_class
                    finally:
                        sys.modules.pop(module_name, None)

    def test_public_canonical_proof_prepared_verification_and_signed_zero(self):
        coefficients = copy.deepcopy(LARGE_COEFFICIENTS)
        coefficients[0][1][0] = complex(-0., 0.)
        with patch.object(producer, '_global_dyadic_inputs', return_value=None):
            expected = bound_quotient_matrix_polynomial(BASE, coefficients)
        actual = bound_quotient_matrix_polynomial(BASE, coefficients)
        self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(expected, sort_keys=True))
        self.assertEqual(actual, prepare_quotient_matrix(BASE, 8).bound(coefficients))
        verifier = prepare_quotient_verifier(BASE, actual, 8)
        self.assertTrue(verify_quotient_matrix_certificate(actual, BASE, coefficients))
        self.assertTrue(verifier.verify(actual, coefficients))
        changed = copy.deepcopy(coefficients)
        changed[0][1][0] = 0j
        self.assertFalse(verifier.verify(actual, changed))


if __name__ == '__main__':
    unittest.main()
