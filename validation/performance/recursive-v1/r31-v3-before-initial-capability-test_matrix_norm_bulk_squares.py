"""Larger producer norm batches retain the independent Fraction contract."""
from fractions import Fraction as F
import json
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    prepare_quotient_verifier, verify_quotient_matrix_certificate,
    certify_decay_tail, verify_decay_tail,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_tail as tail
from dexted_dsp.experimental import matrix_quotient as producer


def literal_large_norm(matrix):
    """Exact pre-candidate n>=3 path, without using new square helpers."""
    n = len(matrix)
    squares = []
    frobenius2 = F(0)
    for row in matrix:
        squared_row = []
        for value in row:
            squared = value.norm_squared()
            frobenius2 += squared
            squared_row.append(squared)
        squares.append(squared_row)
    frobenius2 = tail.bounded(frobenius2)
    absolute = [[tail.sqrt_upper(squared, tail._NORM_BITS) for squared in row] for row in squares]
    row_max = max(sum(row, F(0)) for row in absolute)
    col_max = max(sum((row[j] for row in absolute), F(0)) for j in range(n))
    return tail.sqrt_upper(min(frobenius2, tail.bounded(row_max*col_max)), tail._NORM_BITS)


def outcome(function, matrix):
    try:
        return 'value', function(matrix)
    except (ArithmeticError, ValueError, TypeError, IndexError, AttributeError) as error:
        return 'error', type(error), str(error)


def repeated(value, n=3):
    return tuple((value,)*n for _ in range(n))


class BulkNormSquareTests(unittest.TestCase):
    def test_seeded_general_rationals_match_literal_square_and_norm_expressions(self):
        rng = random.Random(2026113031)
        for n in (3, 4):
            matrices = [repeated(exact.ZERO, n)]
            matrices += [tuple(tuple(exact.Q(F(rng.randint(-31, 31), rng.choice((1, 2, 3, 5, 7, 32))),
                                            F(rng.randint(-31, 31), rng.choice((1, 2, 3, 5, 11, 64))))
                                     for _ in range(n)) for _ in range(n)) for _ in range(40)]
            for matrix in matrices:
                parts = tail._native_norm_parts(matrix)
                self.assertIsNotNone(parts)
                squares, frobenius2 = tail._native_norm_squares(parts, n)
                expected_squares = [[value.norm_squared() for value in row] for row in matrix]
                self.assertEqual(squares, expected_squares)
                self.assertEqual(frobenius2, sum((value for row in expected_squares for value in row), F(0)))
                with patch.object(tail, '_native_norm_squares', wraps=tail._native_norm_squares) as bulk:
                    self.assertEqual(tail._norm_upper(matrix), literal_large_norm(matrix))
                    bulk.assert_called_once()

    def test_one_and_two_dimensional_controls_do_not_enter_admission(self):
        for n in (1, 2):
            matrix = repeated(exact.Q(F(3, 7), F(5, 11)), n)
            expected = tail._norm_upper(matrix)
            with patch.object(tail, '_native_norm_parts', side_effect=AssertionError('small norm preflighted')):
                self.assertEqual(tail._norm_upper(matrix), expected)

    def test_caps_extremes_and_non_normalized_private_fractions_match_old_outcomes(self):
        huge = F(float.fromhex('0x1.fffffffffffffp+1023'))
        tiny = F(float.fromhex('0x0.0000000000001p-1022'))
        malformed_canonical = F(1, 3)
        object.__setattr__(malformed_canonical, '_numerator', 2)
        object.__setattr__(malformed_canonical, '_denominator', 6)
        values = (exact.ZERO, exact.Q(F(3, 7), F(5, 7)), exact.Q(F(3, 7), F(5, 11)),
                  exact.Q(huge, tiny), exact.Q(tiny, tiny),
                  exact.Q(malformed_canonical, F(2, 7)))
        for n in (3, 4):
            for value in values:
                matrix = repeated(value, n)
                for cap in (0, 1, 2, 4, 8, 16, 64, 128, 255, 256, 1024, 2048, 4096, 32768):
                    with patch.object(exact, 'MAX_BITS', cap):
                        self.assertEqual(outcome(tail._norm_upper, matrix),
                                         outcome(literal_large_norm, matrix), (n, cap, value))

    def test_instrumented_arithmetic_and_cell_checks_keep_full_literal_event_order(self):
        matrix = repeated(exact.Q(F(3, 7), F(5, 11)))
        multiply, add, square = F.__mul__, F.__add__, exact.Q.norm_squared
        bound = exact.bounded
        traces = []
        for function in (literal_large_norm, tail._norm_upper):
            events = []
            def checked_square(value):
                events.append(('square', value))
                return square(value)
            def product(left, right):
                events.append(('multiply', left, right))
                return multiply(left, right)
            def addition(left, right):
                events.append(('add', left, right))
                return add(left, right)
            def checked(value):
                events.append(('cell_bound', value))
                return bound(value)
            with patch.object(exact.Q, 'norm_squared', checked_square):
                with patch.object(F, '__mul__', product), patch.object(F, '__add__', addition):
                    with patch.object(exact, 'bounded', checked):
                        result = function(matrix)
            traces.append((result, events))
        self.assertEqual(traces[0], traces[1])

    def test_constructor_and_subclass_protocols_decline_the_entire_batch(self):
        matrix = repeated(exact.Q(F(3, 7), F(5, 11)))
        original_new = F.__new__
        traces = []
        for function in (literal_large_norm, tail._norm_upper):
            events = []
            def construct(cls, *args, **kwargs):
                events.append((args, kwargs))
                return original_new(cls, *args, **kwargs)
            with patch.object(F, '__new__', construct):
                result = function(matrix)
            traces.append((result, events))
        self.assertEqual(traces[0], traces[1])
        class FractionChild(F):
            def __mul__(self, other):
                return F(42)
        class QChild(exact.Q):
            pass
        for value in (exact.Q(FractionChild(3, 7), F(5, 11)),
                      QChild(F(3, 7), F(5, 11))):
            other = repeated(value)
            self.assertIsNone(tail._native_norm_parts(other))
            self.assertEqual(outcome(tail._norm_upper, other), outcome(literal_large_norm, other))

    def test_earlier_custom_square_retains_later_cap_and_protocol_changes(self):
        calls = []
        original_square = exact.Q.norm_squared
        class CapMutator(exact.Q):
            def norm_squared(self):
                result = original_square(self)
                calls.append('custom square')
                exact.MAX_BITS = 1
                return result
        first = CapMutator(F(0))
        ordinary = exact.Q(F(3, 7), F(5, 11))
        matrix = ((first, ordinary, ordinary), (ordinary, ordinary, ordinary),
                  (ordinary, ordinary, ordinary))
        traces = []
        for function in (literal_large_norm, tail._norm_upper):
            calls.clear()
            with patch.object(exact, 'MAX_BITS', 32768):
                result = outcome(function, matrix)
            traces.append((result, calls[:]))
        self.assertEqual(traces[0], traces[1])
        self.assertEqual(traces[0][1], ['custom square'])
        self.assertEqual(traces[0][0][0], 'error')

    def test_deleted_slot_getattr_hook_keeps_original_access_order(self):
        value = exact.Q(F(3, 7), F(5, 11))
        object.__delattr__(value, 'real')
        matrix = repeated(value)
        traces = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def missing(instance, name):
                calls.append(name)
                if name == 'real':
                    return F(3, 7)
                raise AttributeError(name)
            with patch.object(exact.Q, '__getattr__', missing, create=True):
                result = function(matrix)
            traces.append((result, calls))
        self.assertEqual(traces[0], traces[1])
        self.assertEqual(traces[0][1], ['real']*18)

    def test_explicit_none_getattr_keeps_earlier_budget_refusal(self):
        leading = exact.Q(F(16))
        for owner in (exact.Q, F):
            trailing = exact.Q(F(3, 7), F(5, 11))
            if owner is exact.Q:
                object.__delattr__(trailing, 'real')
            else:
                object.__delattr__(trailing.real, '_numerator')
            matrix = ((leading, exact.ZERO, exact.ZERO),
                      (exact.ZERO, exact.ZERO, exact.ZERO),
                      (exact.ZERO, exact.ZERO, trailing))
            # Defining __getattr__=None differs from not defining the name:
            # missing slots would call None and raise TypeError. Admission
            # must not reach that later object before the old first refusal.
            with patch.object(owner, '__getattr__', None, create=True):
                with patch.object(exact, 'MAX_BITS', 1):
                    self.assertIsNone(tail._native_norm_parts(matrix))
                    expected = outcome(literal_large_norm, matrix)
                    self.assertEqual(outcome(tail._norm_upper, matrix), expected)
            self.assertEqual(expected[1], exact.MatrixBudgetError)

    def test_mutable_custom_and_invalid_topologies_keep_the_literal_path(self):
        class Row(tuple):
            pass
        matrix = repeated(exact.Q(F(3, 7), F(5, 11)))
        candidates = ([list(row) for row in matrix],
                      tuple(Row(row) for row in matrix),
                      matrix[:2]+((matrix[0][0],),), repeated(exact.ONE, 5))
        for other in candidates:
            self.assertIsNone(tail._native_norm_parts(other))
            self.assertEqual(outcome(tail._norm_upper, other), outcome(literal_large_norm, other))

    def test_optional_admission_failure_falls_back_and_arithmetic_failure_does_not_retry(self):
        matrix = repeated(exact.Q(F(3, 7), F(5, 11)))
        expected = literal_large_norm(matrix)
        with patch.object(tail, '_native_norm_parts', side_effect=MemoryError('optional admission')):
            self.assertEqual(tail._norm_upper(matrix), expected)
        parts = tail._native_norm_parts(matrix)
        for failure in (MemoryError('mandatory allocation'), exact.MatrixBudgetError('mandatory arithmetic')):
            with patch.object(tail, '_native_norm_parts', return_value=parts):
                with patch.object(tail, '_native_norm_squares', side_effect=failure):
                    with patch.object(exact.Q, 'norm_squared', side_effect=AssertionError('arithmetic retried')):
                        with self.assertRaisesRegex(type(failure), str(failure)):
                            tail._norm_upper(matrix)

    def test_final_sum_and_induced_product_checks_remain_required(self):
        matrix = repeated(exact.Q(F(1, 3)))
        for cap in (128, 255):
            with patch.object(exact, 'MAX_BITS', cap):
                expected = outcome(literal_large_norm, matrix)
                with patch.object(tail, '_native_norm_squares', wraps=tail._native_norm_squares) as bulk:
                    self.assertEqual(outcome(tail._norm_upper, matrix), expected)
                    bulk.assert_called_once()
            self.assertEqual(expected[0], 'error' if cap == 128 else 'value')
        # Instrumenting the final checks must keep the old check positions too.
        for function in (literal_large_norm, tail._norm_upper):
            with patch.object(exact, 'MAX_BITS', 128):
                with patch.object(tail, 'bounded', wraps=tail.bounded) as checked:
                    with self.assertRaises(exact.MatrixBudgetError):
                        function(matrix)
                self.assertEqual(checked.call_count, 2)
                self.assertEqual(checked.call_args_list[0].args[0], F(1))

    def test_public_proof_bytes_prepared_and_independent_consumers(self):
        rng = random.Random(20261130311)
        for n in (1, 2, 3, 4):
            matrix = [[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                       for _ in range(n)] for _ in range(n)]
            for m in (3, 4):
                for degree in (0, 4, 16):
                    coefficients = [[[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                                      for _ in range(m)] for _ in range(m)] for _ in range(degree+1)]
                    actual = bound_quotient_matrix_polynomial(matrix, coefficients)
                    with patch.object(producer, '_norm_upper', literal_large_norm):
                        expected = bound_quotient_matrix_polynomial(matrix, coefficients)
                    self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(expected, sort_keys=True))
                    self.assertEqual(actual, prepare_quotient_matrix(matrix, degree).bound(coefficients))
                    self.assertTrue(verify_quotient_matrix_certificate(actual, matrix, coefficients))
                    self.assertTrue(prepare_quotient_verifier(matrix, actual, degree).verify(actual, coefficients))

    def test_block_contraction_proofs_match_unchanged_consumer(self):
        for n in (3, 4):
            matrix = [[.25 if i == j else .0625j for j in range(n)] for i in range(n)]
            actual = certify_decay_tail(matrix, 16, .1, method='block-contraction', max_block=4)
            with patch.object(tail, '_norm_upper', literal_large_norm):
                expected = certify_decay_tail(matrix, 16, .1, method='block-contraction', max_block=4)
            self.assertEqual(actual, expected)
            self.assertTrue(verify_decay_tail(actual, matrix, 16, .1))

    def test_class_only_fraction_descriptor_uses_literal_lookup_order(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        original = F.__dict__['numerator']
        class Descriptor:
            def __get__(self, value, owner=None):
                if value is None:
                    raise ValueError('class descriptor hook')
                return original.__get__(value, owner)
        with patch.object(F, 'numerator', Descriptor()):
            self.assertIsNone(tail._native_norm_parts(matrix))
            self.assertEqual(outcome(tail._norm_upper, matrix), outcome(literal_large_norm, matrix))

    def test_coprime_constructor_instrumentation_preserves_calls(self):
        if '_from_coprime_ints' not in F.__dict__:
            self.skipTest('this stdlib Fraction has no coprime constructor helper')
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        original = F._from_coprime_ints
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def instrument(cls, numerator, denominator):
                calls.append((numerator, denominator))
                return original(numerator, denominator)
            with patch.object(F, '_from_coprime_ints', classmethod(instrument)):
                observations.append((outcome(function, matrix), calls))
        self.assertEqual(observations[0], observations[1])
        self.assertGreater(len(observations[0][1]), 0)

    def test_fraction_slot_assignment_preserves_constructor_events(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        original = F.__setattr__
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def instrument(value, name, part):
                calls.append((name, part))
                return original(value, name, part)
            with patch.object(F, '__setattr__', instrument):
                observations.append((outcome(function, matrix), calls))
        self.assertEqual(observations[0], observations[1])
        self.assertGreater(len(observations[0][1]), 0)

    def test_fraction_finalizer_keeps_literal_temporary_lifetimes(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def finalize(value):
                calls.append((value._numerator, value._denominator))
            with patch.object(F, '__del__', finalize, create=True):
                observed = outcome(function, matrix)
            observations.append((observed, tuple(calls)))
        self.assertEqual(observations[0], observations[1])
        self.assertGreater(len(observations[0][1]), 0)

    def test_fraction_gcd_instrumentation_preserves_arithmetic_events(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        import fractions
        original = fractions.math.gcd
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def instrument(*values):
                calls.append(values)
                return original(*values)
            with patch.object(fractions.math, 'gcd', instrument):
                observations.append((outcome(function, matrix), calls))
        self.assertEqual(observations[0], observations[1])
        self.assertGreater(len(observations[0][1]), 0)

    def test_transitive_bound_helpers_cannot_change_later_operators(self):
        matrix = tuple((exact.Q(F(1)),)*3 for _ in range(3))
        original = F.__mul__
        for name, builtin in (('abs', abs), ('max', max)):
            observations = []
            for function in (literal_large_norm, tail._norm_upper):
                events = []
                def multiply(left, right):
                    events.append(('late-multiply',))
                    raise ValueError('operator installed by bounded helper')
                def instrument(*values):
                    events.append(('bounded', values))
                    F.__mul__ = multiply
                    return builtin(*values)
                with patch.object(F, '__mul__', original):
                    with patch.object(exact, name, instrument, create=True):
                        observations.append((outcome(function, matrix), events))
            self.assertEqual(observations[0], observations[1], name)
            self.assertEqual(observations[0][0][0], 'error')

    def test_non_native_bound_cap_uses_literal_order(self):
        matrix = tuple((exact.Q(F(1)),)*3 for _ in range(3))
        original = F.__mul__
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            events = []
            def multiply(left, right):
                events.append(('late-multiply',))
                raise ValueError('operator installed by cap')
            class Cap(int):
                def __lt__(self, other):
                    events.append(('cap', other))
                    F.__mul__ = multiply
                    return int.__lt__(self, other)
            with patch.object(F, '__mul__', original), patch.object(exact, 'MAX_BITS', Cap(32768)):
                observations.append((outcome(function, matrix), events))
        self.assertEqual(observations[0], observations[1])
        self.assertEqual(observations[0][0][0], 'error')

    def test_fraction_metaclass_constructor_preserves_arguments(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        meta = type(F)
        original = meta.__call__
        observations = []
        for function in (literal_large_norm, tail._norm_upper):
            calls = []
            def instrument(cls, *args, **kwargs):
                if cls is F:
                    calls.append(args)
                return original(cls, *args, **kwargs)
            with patch.object(meta, '__call__', instrument):
                observations.append((outcome(function, matrix), calls))
        self.assertEqual(observations[0], observations[1])
        self.assertGreater(len(observations[0][1]), 0)

    def test_fraction_metaclass_metadata_does_not_run_during_admission(self):
        matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))
                             for j in range(3)) for i in range(3))
        meta = type(F)
        original = type.__getattribute__
        def instrument(cls, name):
            if cls is F and name in ('__mro__', '__dict__'):
                raise ValueError('metadata hook')
            return original(cls, name)
        with patch.object(meta, '__getattribute__', instrument):
            self.assertIsNone(tail._native_norm_parts(matrix))
            self.assertEqual(outcome(tail._norm_upper, matrix), outcome(literal_large_norm, matrix))


if __name__ == '__main__':
    unittest.main()
