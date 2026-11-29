"""Independent binary64 integer witnesses retain the direct Fraction contract."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction as F
import json
import math
from pathlib import Path
import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker


def section(values=(.5, 0., 0., 0., 0.)):
    return Biquad.from_coefficients(values)


def outcome(function, row, gamma, *, bits=32768, steps=64):
    budget = checker._Budget(bits, steps)
    try:
        result = function(row, gamma, budget)
    except (TypeError, ValueError, ArithmeticError) as exc:
        return 'error', type(exc), str(exc), budget.remaining
    return 'value', result, budget.remaining


class HybridIntegerQuadraticTests(unittest.TestCase):
    def test_mixed_extremes_and_seeded_binary64_match_literal_fraction(self):
        largest = float.fromhex('0x1.fffffffffffffp+1023')
        tiny = math.ulp(0.)
        rows = [section(values) for values in (
            [largest, tiny, -largest, -.5, .25],
            [tiny, -largest, tiny, .5, -.25],
            [tiny, -tiny, tiny, 0., 0.],
            [largest, -largest, largest, 0., 0.],
            [0., 0., 0., -.5, .25],
            [tiny, largest, -largest, largest, -tiny],
            [largest, -tiny, largest, tiny, -largest],
        )]
        cases = [(row, gamma) for row in rows for gamma in (tiny, 1., largest)]
        rng = random.Random(2026112918)
        exponents = (-1073, -1022, -500, -1, 0, 1, 500, 1024)

        def value():
            return math.ldexp(.5+rng.random()/2, rng.choice(exponents))

        for _ in range(120):
            row = section([rng.choice((-1., 1.))*value() for _ in range(5)])
            cases.append((row, value()))
        for row, gamma in cases:
            expected = outcome(checker._direct_quadratic_fraction, row, gamma)
            with patch.object(checker, '_direct_quadratic_fraction',
                              side_effect=AssertionError('admitted integer route declined')):
                actual = outcome(checker._direct_quadratic, row, gamma)
            self.assertEqual(actual, expected)
            self.assertEqual(actual[-1], 0)

    def test_strict_tangency_endpoints_and_degree_cancellation(self):
        tangent = section([-.625, 0., .625, -.625, -.25])
        for gamma, status in ((math.nextafter(1., 0.), 'condition_failed'),
                              (1., 'condition_failed'),
                              (math.nextafter(1., 2.), 'certified')):
            result = outcome(checker._direct_quadratic, tangent, gamma)
            self.assertEqual(result, outcome(checker._direct_quadratic_fraction, tangent, gamma))
            self.assertEqual(result[1][2], status)
            self.assertTrue(result[1][1]['interior_required'])
        self.assertEqual(outcome(checker._direct_quadratic, tangent, 1.)[1][1],
                         {'kind': 'quadratic', 'endpoint_signs': [1, 1],
                          'interior_required': True, 'vertex_gap_sign': 0})
        endpoint = outcome(checker._direct_quadratic, section([.5, .5, 0., 0., 0.]), 1.)[1]
        self.assertEqual(endpoint, (1, {'kind': 'quadratic', 'endpoint_signs': [1, 0],
                                      'interior_required': False, 'vertex_gap_sign': None},
                                    'condition_failed'))
        for row, gamma, degree, signs, status in (
            (section(), .5, 0, [0, 0], 'condition_failed'),
            (section(), math.nextafter(.5, 0.), 0, [-1, -1], 'condition_failed'),
            (section(), math.nextafter(.5, 1.), 0, [1, 1], 'certified'),
            (section([0., 0., 0., 0., 0.]), math.ulp(0.), 0, [1, 1], 'certified'),
        ):
            expected = (degree, {'kind': 'quadratic', 'endpoint_signs': signs,
                                 'interior_required': False, 'vertex_gap_sign': None}, status)
            self.assertEqual(outcome(checker._direct_quadratic, row, gamma)[1], expected)
            self.assertEqual(outcome(checker._direct_quadratic_fraction, row, gamma)[1], expected)

    def test_original_bit_work_host_guards_preserve_budget(self):
        row = section([2.**-100, 0., 0., 0., 0.])
        original = checker._direct_quadratic_fraction
        for bits in (1, 32, 32767, 32768, 262144):
            for steps in (0, 1, 63, 64, 65, 1000):
                expected = outcome(original, row, 1., bits=bits, steps=steps)
                with patch.object(checker, '_direct_quadratic_fraction', wraps=original) as fallback:
                    actual = outcome(checker._direct_quadratic, row, 1., bits=bits, steps=steps)
                self.assertEqual(actual, expected)
                self.assertEqual(fallback.call_count, int(bits < 32768 or steps < 64))
        with patch.object(checker, '_BINARY64_FLOATS', False):
            expected = outcome(original, row, 1.)
            with patch.object(checker, '_direct_quadratic_fraction', wraps=original) as fallback:
                self.assertEqual(outcome(checker._direct_quadratic, row, 1.), expected)
            fallback.assert_called_once()
            self.assertEqual(expected, ('value', None, 64))

    def test_threshold_types_and_nonfinite_values_use_original_helper(self):
        class FloatSubclass(float):
            def as_integer_ratio(self):
                raise AssertionError('a float subclass entered integer arithmetic')

        row = section()
        original = checker._direct_quadratic_fraction
        for gamma in (1, True, F(1), Decimal('1'), FloatSubclass(1.), object(),
                      float('inf'), float('-inf'), float('nan')):
            expected = outcome(original, row, gamma)
            with patch.object(checker, '_direct_quadratic_fraction', wraps=original) as fallback:
                self.assertEqual(outcome(checker._direct_quadratic, row, gamma), expected)
            fallback.assert_called_once()
            self.assertEqual(expected, ('value', None, 64))
        # The private original helper squares finite zero/negative thresholds;
        # positivity remains the public request validator's responsibility.
        for gamma in (0., -0., -1., -math.ulp(0.)):
            self.assertEqual(outcome(checker._direct_quadratic, row, gamma),
                             outcome(original, row, gamma))

    def test_subclasses_and_private_coefficient_objects_keep_original_access(self):
        reads = []

        class ObservedBiquad(Biquad):
            @property
            def coefficients(self):
                reads.append('coefficients')
                return super().coefficients

        row = ObservedBiquad.from_coefficients([.5, 0., 0., 0., 0.])
        original = checker._direct_quadratic_fraction
        expected = outcome(original, row, 1.)
        self.assertEqual(reads, ['coefficients'])
        reads.clear()
        with patch.object(checker, '_direct_quadratic_fraction', wraps=original) as fallback:
            self.assertEqual(outcome(checker._direct_quadratic, row, 1.), expected)
        fallback.assert_called_once()
        self.assertEqual(reads, ['coefficients'])
        for values in ((.5, 0., 0., 0., 0.), (F(1, 2), 0., 0., 0., 0.),
                       (float('inf'), 0., 0., 0., 0.), (float('nan'), 0., 0., 0., 0.),
                       (.5, 0., 0., 0.)):
            private = SimpleNamespace(coefficients=values)
            expected = outcome(original, private, 1.)
            with patch.object(checker, '_direct_quadratic_fraction', wraps=original) as fallback:
                self.assertEqual(outcome(checker._direct_quadratic, private, 1.), expected)
            fallback.assert_called_once()

        class FailedRead:
            @property
            def coefficients(self):
                raise MemoryError('coefficient allocation')

        for function in (original, checker._direct_quadratic):
            budget = checker._Budget(32768, 70)
            with self.assertRaisesRegex(MemoryError, 'coefficient allocation'):
                function(FailedRead(), F(1), budget)
            self.assertEqual(budget.remaining, 70)

    def test_admitted_route_has_no_fraction_work_and_charges_before_errors(self):
        row = section([-.625, 0., .625, -.625, -.25])
        expected = outcome(checker._direct_quadratic_fraction, row, 1.)
        with patch.object(checker, 'F', side_effect=AssertionError('Fraction allocation')):
            with patch.object(checker, '_direct_quadratic_fraction',
                              side_effect=AssertionError('unexpected fallback')):
                self.assertEqual(outcome(checker._direct_quadratic, row, 1.), expected)

        class ObservedBudget(checker._Budget):
            def __init__(self):
                super().__init__(32768, 70)
                self.charges = []

            def charge(self, count=1):
                self.charges.append(count)
                super().charge(count)

        budget = ObservedBudget()
        with patch.object(checker, 'max', side_effect=MemoryError('ratio allocation'), create=True):
            with patch.object(checker, '_direct_quadratic_fraction',
                              side_effect=AssertionError('charged work must not retry')):
                with self.assertRaisesRegex(MemoryError, 'ratio allocation'):
                    checker._direct_quadratic(row, 1., budget)
        self.assertEqual((budget.remaining, budget.charges), (6, [64]))
        original_budget = ObservedBudget()
        with patch.object(checker, 'F', side_effect=MemoryError('Fraction allocation')):
            with self.assertRaisesRegex(MemoryError, 'Fraction allocation'):
                checker._direct_quadratic_fraction(row, 1., original_budget)
        self.assertEqual((original_budget.remaining, original_budget.charges), (6, [64]))

        class FailedCharge(ObservedBudget):
            def charge(self, count=1):
                self.charges.append(count)
                raise MemoryError('charge failure')

        budget = FailedCharge()
        with patch.object(checker, 'max', side_effect=AssertionError('arithmetic before charge'), create=True):
            with self.assertRaisesRegex(MemoryError, 'charge failure'):
                checker._direct_quadratic(row, 1., budget)
        self.assertEqual((budget.remaining, budget.charges), (70, [64]))

    def test_frozen_proofs_and_tampering_match_original_consumer(self):
        fixture = Path(__file__).resolve().parents[1]/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
        cases = json.loads(fixture.read_text())['cases']
        self.assertEqual(len(cases), 37)
        original = checker._direct_quadratic_fraction
        for case in cases:
            rows = [Biquad.from_coefficients([float.fromhex(x) for x in values],
                                             precision=case['precision'])
                    for values in case['sections_hex']]
            gamma = float.fromhex(case['max_gain_hex'])
            report = certify_hybrid_cascade(rows, gamma, precision=case['precision'])
            before = json.dumps(report, sort_keys=True, separators=(',', ':'))
            verify = checker.verify_hybrid_cascade if report['certified'] else checker.verify_hybrid_rejection
            for bits in (32, 32767, 32768, 262144):
                with patch.object(checker, '_direct_quadratic', original):
                    expected = verify(report, rows, gamma, precision=case['precision'], max_integer_bits=bits)
                self.assertEqual(verify(report, rows, gamma, precision=case['precision'],
                                        max_integer_bits=bits), expected, (case['id'], bits))
                if bits == 262144:
                    self.assertTrue(expected, case['id'])
            self.assertEqual(json.dumps(report, sort_keys=True, separators=(',', ':')), before)
        row = section()
        report = certify_hybrid_cascade([row])
        self.assertEqual(report['proof']['kind'], 'quadratic')
        for key, value in (('endpoint_signs', [False, 1]), ('endpoint_signs', [-1, 1]),
                           ('interior_required', 0), ('vertex_gap_sign', 1)):
            changed = deepcopy(report)
            changed['proof'][key] = value
            for bits in (32767, 32768):
                self.assertFalse(checker.verify_hybrid_cascade(changed, [row], max_integer_bits=bits))
        for degree in (True, 1, 2):
            changed = deepcopy(report)
            changed['degree'] = degree
            self.assertFalse(checker.verify_hybrid_cascade(changed, [row]))
        signed_zero = section([.5, -0., 0., 0., 0.])
        self.assertFalse(checker.verify_hybrid_cascade(report, [signed_zero]))
        self.assertFalse(checker.verify_hybrid_cascade(report, [row], .5))
        self.assertTrue(checker.verify_hybrid_cascade(report, [row], 1))

    def test_concurrent_calls_preserve_independent_budgets(self):
        rows = [section(), section([-.625, 0., .625, -.625, -.25]),
                section([math.ulp(0.), 0., 0., 0., 0.])]
        cases = [(row, gamma, bits, steps) for row in rows
                 for gamma in (math.ulp(0.), 1.)
                 for bits in (32767, 32768) for steps in (63, 64, 65)]

        def run(function, case):
            row, gamma, bits, steps = case
            return outcome(function, row, gamma, bits=bits, steps=steps)

        expected = [run(checker._direct_quadratic_fraction, case) for case in cases]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual = list(pool.map(lambda case: run(checker._direct_quadratic, case), cases))
        self.assertEqual(actual, expected)


if __name__ == '__main__':
    unittest.main()
