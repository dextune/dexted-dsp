"""Owned binary64 ratios preserve parsing, budgets and independent reduction."""
import copy
from fractions import Fraction as F
import json
import math
from pathlib import Path
import random
import subprocess
import sys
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
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE


def own_values(value):
    return exact._materialize_coefficient_ratios(value) if type(value) is exact._CoefficientRatios else value


def parse_outcome(function, coefficients):
    try:
        values, binding = function(coefficients)
        return 'value', own_values(values), binding
    except (ArithmeticError, ValueError, TypeError, OverflowError) as error:
        return 'error', type(error), str(error)


def arithmetic_outcome(function, *args):
    try:
        return 'value', function(*args)
    except ArithmeticError as error:
        return 'error', type(error), str(error)


def _constructor_hook_checks(case):
    """Run one invasive type-slot case in a disposable interpreter only."""
    checks = unittest.TestCase()
    if case in ('admission_q_new', 'admission_fraction_init'):
        coefficients = [[[.5]], [[.25]]]

        def reject_q_new(cls, *args, **kwargs):
            raise ValueError('instrumented Q allocation')

        def reject_fraction_init(self, *args, **kwargs):
            raise ValueError('instrumented Fraction initialization')

        cls, attribute, replacement = (
            (Q, '__new__', staticmethod(reject_q_new)) if case == 'admission_q_new'
            else (F, '__init__', reject_fraction_init)
        )
        with patch.object(cls, attribute, replacement):
            checks.assertEqual(parse_outcome(exact._quotient_coefficient_input, coefficients),
                               parse_outcome(exact.coefficient_input, coefficients))
    elif case == 'late_materialization':
        coefficients = [[[0.]], [[.5]]]
        expected, _ = exact.coefficient_input(coefficients)
        raw, _ = exact._quotient_coefficient_input(coefficients)

        def reject_new(cls, *args, **kwargs):
            raise AssertionError('late constructor allocation hook was invoked')

        def reject_init(self, *args, **kwargs):
            raise AssertionError('late constructor initialization hook was invoked')

        with patch.object(exact, 'MAX_BITS', 1):
            with patch.object(F, '__new__', staticmethod(reject_new)):
                with patch.object(F, '__init__', reject_init):
                    with patch.object(Q, '__new__', staticmethod(reject_new)):
                        with patch.object(Q, '__init__', reject_init):
                            restored = exact._materialize_coefficient_ratios(raw)
        checks.assertEqual(restored, expected)
        checks.assertIs(type(restored[1][0][0]), Q)
    else:
        raise AssertionError('unknown constructor hook case: ' + case)
    print('constructor invariant checked: ' + case)


class Once:
    def __init__(self, values):
        self.values = values
        self.used = False

    def __iter__(self):
        if self.used:
            raise AssertionError('caller iterator was restarted')
        self.used = True
        return iter(self.values)


class HeaderHook(str):
    def __new__(cls, value, action):
        result = super().__new__(cls, value)
        result.action = action
        return result

    def __eq__(self, other):
        self.action()
        return str.__eq__(self, other)

    def __ne__(self, other):
        return not self.__eq__(other)


class RawCoefficientInputTests(unittest.TestCase):
    def _check_constructor_hooks_in_child(self, case):
        # Restoring an inherited Q.__new__ via patch.object can leave CPython's
        # allocation slot changed although every visible binding is restored.
        # Each mutation case therefore runs alone, using this candidate's exact
        # source directory and this test file, with checked child assertions.
        script = """
from pathlib import Path
import runpy
import sys

source = Path(sys.argv[1]).resolve()
package = next(parent for parent in source.parents if parent.name == "dexted_dsp")
sys.path.insert(0, str(package.parent))
namespace = runpy.run_path(sys.argv[2], run_name='_r21_constructor_hook_child')
assert Path(namespace['exact'].__file__).resolve() == source
namespace['_constructor_hook_checks'](sys.argv[3])
"""
        result = subprocess.run(
            [sys.executable, '-I', '-c', script,
             str(Path(exact.__file__).resolve()), str(Path(__file__).resolve()), case],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0,
                         f'{case}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}')
        self.assertIn('constructor invariant checked: ' + case, result.stdout)
        self.assertEqual(Q(F(0)), ZERO)

    def test_exact_container_ratios_match_old_fraction_values_and_signed_hex(self):
        values = (0., -0., 1, -(1 << 53), (1 << 53)+2, .125,
                  math.ulp(0.), float.fromhex('0x1.fffffffffffffp+1023'),
                  complex(-0., -0.), complex(.25, -.5))
        for dimension in (1, 2, 3, 4):
            for degree in (1, 4, 16):
                coefficients = [[[values[(k+i*dimension+j) % len(values)]
                                  for j in range(dimension)] for i in range(dimension)]
                                for k in range(degree+1)]
                expected, binding = exact.coefficient_input(coefficients)
                raw, actual_binding = exact._quotient_coefficient_input(coefficients)
                self.assertIs(type(raw), exact._CoefficientRatios)
                self.assertEqual(own_values(raw), expected)
                self.assertEqual(actual_binding, binding)
                nested_tuple = tuple(tuple(tuple(row) for row in matrix) for matrix in coefficients)
                other, other_binding = exact._quotient_coefficient_input(nested_tuple)
                self.assertEqual(own_values(other), expected)
                self.assertEqual(other_binding, binding)

    def test_ratio_snapshot_and_binding_have_no_mutable_aliases(self):
        coefficients = [[[.5, -.0], [1j, .25]], [[.125, 0.], [0., .75]]]
        expected, expected_binding = exact.coefficient_input(coefficients)
        raw, binding = exact._quotient_coefficient_input(coefficients)
        coefficients[0][0][0] = float('nan')
        coefficients[1].clear()
        binding[0][0][0][0] = 'mutated'
        self.assertEqual(own_values(raw), expected)
        self.assertEqual(raw._parts[0][0], 1)
        self.assertEqual(raw._parts[1][0], 2)
        with self.assertRaises(TypeError):
            raw._parts[0][0] = 0
        with self.assertRaises(AttributeError):
            raw._dimension = 4
        _, another_binding = exact._quotient_coefficient_input([[[.5, -.0], [1j, .25]],
                                                               [[.125, 0.], [0., .75]]])
        self.assertEqual(another_binding, expected_binding)

    def test_degree_zero_and_custom_iterators_use_whole_original_parser(self):
        with patch.object(exact, '_owned_ratio_input',
                          side_effect=AssertionError('protected input was preflighted')):
            coefficients = [[[.5]]]
            self.assertEqual(exact._quotient_coefficient_input(coefficients),
                             exact.coefficient_input(coefficients))
            values, binding = exact._quotient_coefficient_input(Once([[[.5]], [[.25]]]))
            self.assertEqual((values, binding), exact.coefficient_input([[[.5]], [[.25]]]))
        nested = [Once([Once([.5])]), Once([Once([.25])])]
        self.assertEqual(exact._quotient_coefficient_input(nested),
                         exact.coefficient_input([[[.5]], [[.25]]]))

    def test_subclass_and_late_iterator_mutation_order_matches_original(self):
        def fixture():
            first = [[.5]]
            events = []
            class LaterRows(list):
                def __iter__(self):
                    events.append('later iterator')
                    first[0][0] = 9.
                    return super().__iter__()
            return [first, LaterRows([[.25]])], events
        old_input, old_events = fixture()
        new_input, new_events = fixture()
        expected = exact.coefficient_input(old_input)
        self.assertEqual(exact._quotient_coefficient_input(new_input), expected)
        self.assertEqual(new_events, old_events)
        self.assertEqual(expected[0][0][0][0].real, F(1, 2))
        class NumericSubclass(float):
            def __float__(self):
                raise AssertionError('numeric subclass conversion was invoked')
        value = [[[NumericSubclass(.5)]], [[.25]]]
        self.assertEqual(parse_outcome(exact._quotient_coefficient_input, value),
                         parse_outcome(exact.coefficient_input, value))

    def test_invalid_input_error_order_and_messages_are_unchanged(self):
        fixtures = [[], [[[0.]]]*18, [[], [[0.]]],
                    [[[1., 2.]], [[0.]]],
                    [[[float('nan')]], [[0., 0.], [0., 0.]]],
                    [[[0.]], [[0., 0.], [0., float('inf')]]],
                    [[[0.]], [[True]]], [[[0.]], [[F(1, 2)]]]]
        fixtures += [[[[value]], [[0.]]] for value in
                     (float('nan'), float('inf'), complex(0., float('inf')),
                      (1 << 53)+1, 1 << 1024, (1 << 1024)-1)]
        for coefficients in fixtures:
            self.assertEqual(parse_outcome(exact._quotient_coefficient_input, coefficients),
                             parse_outcome(exact.coefficient_input, coefficients))
        # Built-in, valid topology still preserves numeric rejection rather
        # than treating it as an optional representation miss and reparsing.
        with patch.object(exact, 'coefficient_input',
                          side_effect=AssertionError('required numeric error retried')):
            with self.assertRaisesRegex(ValueError, 'must be finite'):
                exact._quotient_coefficient_input([[[.5]], [[float('nan')]]])

    def test_caps_and_binary64_extremes_match_original_parser(self):
        fixtures = ([[[0.]], [[.5]]], [[[math.ulp(0.)]], [[1.]]],
                    [[[float.fromhex('0x1.fffffffffffffp+1023')]], [[0.]]],
                    [[[1 << 1023]], [[(1 << 53)+2]]])
        for coefficients in fixtures:
            for limit in (0, 1, 2, 52, 53, 54, 1024, 1074, 1075, 32768):
                with patch.object(exact, 'MAX_BITS', limit):
                    self.assertEqual(parse_outcome(exact._quotient_coefficient_input, coefficients),
                                     parse_outcome(exact.coefficient_input, coefficients), limit)

    def test_unsupported_profile_and_instrumented_constructors_use_original(self):
        coefficients = [[[.5]], [[.25]]]
        expected = exact.coefficient_input(coefficients)
        for attribute, value in (('_RATIO_BINARY64', False), ('MAX_DEGREE', 15),
                                 ('MAX_DIMENSION', 3)):
            with patch.object(exact, attribute, value):
                with patch.object(exact, '_owned_ratio_input',
                                  side_effect=AssertionError('unsupported profile admitted')):
                    self.assertEqual(exact._quotient_coefficient_input(coefficients), expected)
        original_fraction, original_q = exact.F, exact.Q
        for attribute, wrapped in (('F', original_fraction), ('Q', original_q)):
            with patch.object(exact, attribute, wraps=wrapped) as constructor:
                self.assertEqual(exact._quotient_coefficient_input(coefficients), expected)
                self.assertGreater(constructor.call_count, 0)
        with patch.object(exact, 'bounded', wraps=exact.bounded) as checks:
            self.assertEqual(exact._quotient_coefficient_input(coefficients), expected)
            self.assertGreater(checks.call_count, 0)
        with patch.object(exact, 'bounded', side_effect=exact.MatrixBudgetError('instrumented bound')):
            self.assertEqual(parse_outcome(exact._quotient_coefficient_input, coefficients),
                             parse_outcome(exact.coefficient_input, coefficients))
        for case in ('admission_q_new', 'admission_fraction_init'):
            self._check_constructor_hooks_in_child(case)

    def test_cap_change_after_validated_cell_checks_only_later_cells(self):
        original_workspaces = exact._ratio_workspaces
        def workspaces(*args):
            parts, binding, wire = original_workspaces(*args)
            class LowerCapAfterCell(list):
                def __setitem__(self, index, value):
                    super().__setitem__(index, value)
                    if index == 1:
                        exact.MAX_BITS = 1
            first = LowerCapAfterCell(wire[0])
            binding[0][0][0] = first
            return parts, binding, (first,)+wire[1:]
        for later in (0., .5, .25):
            coefficients = [[[.5]], [[later]]]
            expected = exact.coefficient_input(coefficients)
            with patch.object(exact, 'MAX_BITS', exact.MAX_BITS):
                with patch.object(exact, '_ratio_workspaces', side_effect=workspaces):
                    if later == 0.:
                        parsed, binding = exact._quotient_coefficient_input(coefficients)
                        self.assertIs(type(parsed), exact._CoefficientRatios)
                        self.assertEqual((own_values(parsed), binding), expected)
                        # The earlier half was already checked at the old
                        # cap; the later zero fits the new one-bit cap.
                        with self.assertRaises(exact.MatrixBudgetError):
                            Q(F(1, 2))
                        self.assertEqual(Q(), ZERO)
                    else:
                        with self.assertRaises(exact.MatrixBudgetError):
                            exact._quotient_coefficient_input(coefficients)
                        with self.assertRaises(exact.MatrixBudgetError):
                            Q(F(later))

    def test_optional_preallocation_failure_uses_owned_snapshot(self):
        coefficients = [[[0.]], [[.5]]]
        expected = exact.coefficient_input(coefficients)
        def fail_workspace(*args):
            coefficients[1][0][0] = float('nan')
            raise MemoryError('optional raw storage')
        with patch.object(exact, '_ratio_workspaces', side_effect=fail_workspace):
            self.assertEqual(exact._quotient_coefficient_input(coefficients), expected)
        with patch.object(exact, '_owned_ratio_input', side_effect=MemoryError('optional admission')):
            self.assertEqual(exact._quotient_coefficient_input([[[0.]], [[.5]]]), expected)

    def test_optional_freeze_failure_restores_validated_values_after_cap_decrease(self):
        coefficients = [[[0.]], [[.5]]]
        expected = exact.coefficient_input(coefficients)
        def fail_freeze(*args):
            exact.MAX_BITS = 1
            coefficients[1][0][0] = float('nan')
            raise MemoryError('optional immutable snapshot')
        with patch.object(exact, 'MAX_BITS', exact.MAX_BITS):
            with patch.object(exact, '_freeze_coefficient_ratios', side_effect=fail_freeze):
                with patch.object(exact, 'coefficient_input',
                                  side_effect=AssertionError('validated input was reparsed')):
                    actual = exact._quotient_coefficient_input(coefficients)
            self.assertEqual(actual, expected)
            with self.assertRaises(exact.MatrixBudgetError):
                Q(F(1, 2))

    def test_materialization_uses_captured_classes_and_no_current_input_cap(self):
        coefficients = [[[0.]], [[.5]]]
        expected, _ = exact.coefficient_input(coefficients)
        raw, _ = exact._quotient_coefficient_input(coefficients)
        with patch.object(exact, 'MAX_BITS', 1):
            with patch.object(exact, 'F', side_effect=AssertionError('new Fraction binding used')):
                with patch.object(exact, 'Q', side_effect=AssertionError('new Q binding used')):
                    restored = exact._materialize_coefficient_ratios(raw)
        self.assertEqual(restored, expected)
        self.assertIs(type(restored[1][0][0]), Q)

    def test_materialization_ignores_constructor_hooks_added_after_validation(self):
        self._check_constructor_hooks_in_child('late_materialization')

    def test_public_header_cap_and_caller_mutation_matches_old_owned_input(self):
        matrix = [[0.]]
        original_coefficients = [[[0.]], [[.5]]]
        report = bound_quotient_matrix_polynomial(matrix, original_coefficients)
        self.assertEqual(report['status'], 'certified')
        checker = prepare_quotient_verifier(matrix, report, 1)
        for prepared in (False, True):
            for raw in (False, True):
                coefficients = copy.deepcopy(original_coefficients)
                changed = copy.deepcopy(report)
                calls = []
                def action():
                    calls.append('header')
                    exact.MAX_BITS = 1
                    coefficients[1][0][0] = float('nan')
                changed['schema'] = HeaderHook(report['schema'], action)
                profile = exact._ratio_input_profile
                with patch.object(exact, 'MAX_BITS', exact.MAX_BITS):
                    with patch.object(exact, '_ratio_input_profile',
                                      side_effect=profile if raw else lambda: False):
                        valid = (checker.verify(changed, coefficients) if prepared else
                                 verify_quotient_matrix_certificate(changed, matrix, coefficients))
                    self.assertTrue(valid, (prepared, raw))
                    self.assertTrue(calls)

    def test_caller_supplied_private_receipts_are_rejected_by_public_apis(self):
        matrix = [[.5]]
        coefficients = [[[.25]], [[.125]]]
        raw, _ = exact._quotient_coefficient_input(coefficients)
        report = bound_quotient_matrix_polynomial(matrix, coefficients)
        with self.assertRaises(ValueError):
            bound_quotient_matrix_polynomial(matrix, raw)
        with self.assertRaises(ValueError):
            prepare_quotient_matrix(matrix, 1).bound(raw)
        self.assertFalse(verify_quotient_matrix_certificate(report, matrix, raw))
        self.assertFalse(prepare_quotient_verifier(matrix, report, 1).verify(report, raw))

    def test_consumer_ratio_scaling_matches_its_original_compiler(self):
        coefficients = [[[.5, -.25j], [0., .125]], [[-.25, .5j], [.125, 0.]],
                        [[.75, .125], [.25j, -.5]]]
        parsed, _ = exact.coefficient_input(coefficients)
        raw, _ = exact._quotient_coefficient_input(coefficients)
        for entry in range(4):
            values = tuple(matrix[entry//2][entry % 2] for matrix in parsed)
            for limit in (0, 1, 2, 3, 4, 8, 32, 32768):
                with patch.object(exact, 'MAX_BITS', limit):
                    self.assertEqual(consumer._integer_ratio_vector(raw._parts, range(entry, 12, 4)),
                                     consumer._integer_vector(values))

    def test_producer_disk_and_fraction_caps_match_original_scaling(self):
        matrix, _ = exact.matrix_input([[.5, .125], [0., .75]])
        center, _ = disk._disk(matrix)
        scale, c, q = producer._characteristic(matrix, center)
        coefficients = [[[.5, -.25j], [0., .125]], [[-.25, .5j], [.125, 0.]],
                        [[.75, .125], [.25j, -.5]]]
        parsed, _ = exact.coefficient_input(coefficients)
        raw, _ = exact._quotient_coefficient_input(coefficients)
        prepared = producer._quotient_weights(scale, c, q, 2)
        for module in (disk, exact):
            for limit in (0, 1, 2, 3, 4, 6, 8, 12, 16, 32, 128, 32768):
                with patch.object(module, 'MAX_BITS', limit):
                    self.assertEqual(
                        arithmetic_outcome(producer._quotient_coefficients, raw, center, scale, c, q, prepared),
                        arithmetic_outcome(producer._quotient_coefficients, parsed, center, scale, c, q, prepared),
                        (module.__name__, limit))

    def test_consumer_generic_rational_weights_and_caps_match_literal_inputs(self):
        coefficients = [[[.5, -.25j], [0., .125]], [[-.25, .5j], [.125, 0.]],
                        [[.75, .125], [.25j, -.5]], [[.125, 0.], [.25, -.125j]]]
        parsed, _ = exact.coefficient_input(coefficients)
        raw, _ = exact._quotient_coefficient_input(coefficients)
        center = Q(F(1, 3), F(1, 5))
        for q in ((ZERO, ONE), (Q(F(1, 7)), Q(F(-1, 11), F(1, 3)), ONE),
                  (Q(F(1, 5)), ZERO, Q(F(1, 7), F(-1, 3)), ONE)):
            weights = consumer._binomial_weights(center, q, 3)
            columns = consumer._integer_columns(weights)
            for limit in (0, 1, 2, 3, 4, 6, 8, 12, 16, 32, 128, 32768):
                with patch.object(exact, 'MAX_BITS', limit):
                    self.assertEqual(arithmetic_outcome(consumer._reduce, raw, center, q, weights, columns),
                                     arithmetic_outcome(consumer._reduce, parsed, center, q, weights, columns),
                                     (len(q), limit))

    def test_reducer_allocation_fallbacks_preserve_values_and_mandatory_refusals(self):
        matrix = [[.5, .125], [0., .75]]
        coefficients = [[[.25, .125j], [0., .5]], [[.125, 0.], [.25j, .125]]]
        report = bound_quotient_matrix_polynomial(matrix, coefficients)
        with patch.object(producer, '_quotient_coefficients_ratios', side_effect=MemoryError):
            self.assertEqual(bound_quotient_matrix_polynomial(matrix, coefficients), report)
        for helper, failure in (('_integer_ratio_vector', MemoryError),
                                ('_integer_reduce_ratios', MemoryError),
                                ('_integer_reduce_ratios', ArithmeticError)):
            with patch.object(consumer, helper, side_effect=failure):
                self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
        with patch.object(producer, '_quotient_coefficients_ratios',
                          side_effect=exact.MatrixBudgetError('mandatory arithmetic')):
            with patch.object(producer, '_materialize_coefficient_ratios',
                              side_effect=AssertionError('mandatory refusal was retried')):
                self.assertEqual(bound_quotient_matrix_polynomial(matrix, coefficients)['status'], 'unknown')

    def test_public_proof_bytes_prepared_results_and_tampering_match_old_input_route(self):
        rng = random.Random(2026112921)
        for dimension in (1, 2, 3, 4):
            matrix = [[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                       for _ in range(dimension)] for _ in range(dimension)]
            for degree in (1, 4, 16):
                coefficients = [[[complex(rng.randint(-3, 3)/8, rng.randint(-3, 3)/8)
                                  for _ in range(dimension)] for _ in range(dimension)]
                                for _ in range(degree+1)]
                with patch.object(exact, '_ratio_input_profile', return_value=False):
                    expected = bound_quotient_matrix_polynomial(matrix, coefficients)
                self.assertEqual(expected['status'], 'certified')
                with patch.object(producer, '_materialize_coefficient_ratios',
                                  side_effect=AssertionError('ordinary producer raw route declined')):
                    report = bound_quotient_matrix_polynomial(matrix, coefficients)
                    self.assertEqual(report, prepare_quotient_matrix(matrix, degree).bound(coefficients))
                self.assertEqual(json.dumps(report, sort_keys=True), json.dumps(expected, sort_keys=True))
                with patch.object(consumer, '_materialize_coefficient_ratios',
                                  side_effect=AssertionError('ordinary consumer raw route declined')):
                    self.assertTrue(verify_quotient_matrix_certificate(report, matrix, coefficients))
                    checker = prepare_quotient_verifier(matrix, report, degree)
                    self.assertTrue(checker.verify(report, coefficients))
                bad = copy.deepcopy(report)
                bad['coefficients_hex'][0][0][0][0] = '0X0.0P+0'
                self.assertFalse(verify_quotient_matrix_certificate(bad, matrix, coefficients))
                self.assertFalse(checker.verify(bad, coefficients))


if __name__ == '__main__':
    unittest.main()
