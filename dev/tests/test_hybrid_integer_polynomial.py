"""Independent integer products preserve Fraction polynomials and refusal work."""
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


def outcome(function, rows, gamma=1., *, bits=262144, steps=1000000):
    budget = checker._Budget(bits, steps)
    try:
        result = function(rows, gamma, budget)
    except (TypeError, ValueError, ArithmeticError, AttributeError) as exc:
        return 'error', type(exc), str(exc), budget.remaining
    return 'value', result, budget.remaining


def rational_oracle(rows, gamma):
    """Expand each coefficient by power, with no checker helpers or budget."""
    def trim(values):
        while len(values) > 1 and values[-1] == 0:
            values.pop()
        return values

    def factor(x, y, z):
        return [x*x+y*y+z*z-2*x*z, 2*x*y+2*y*z, 4*x*z]

    def product(left, right):
        return trim([sum((left[i]*right[k-i] for i in range(len(left))
                          if 0 <= k-i < len(right)), F(0))
                     for k in range(len(left)+len(right)-1)])

    numerator, denominator, jury = [F(1)], [F(1)], []
    for row in rows:
        b0, b1, b2, a1, a2 = map(F, row.coefficients)
        numerator = product(numerator, factor(b0, b1, b2))
        denominator = product(denominator, factor(F(1), a1, a2))
        jury.append((1-abs(a2), 1+a1+a2, 1-a1+a2))
    gamma2 = F(gamma)**2
    length = max(len(numerator), len(denominator))
    return trim([gamma2*(denominator[i] if i < len(denominator) else 0)
                 -(numerator[i] if i < len(numerator) else 0)
                 for i in range(length)]), jury


def compensating_rows():
    return [section([1., -.75, 0., -.125, 0.]),
            section([.75, -.09375, 0., -.75, 0.])]*2


class HybridIntegerPolynomialTests(unittest.TestCase):
    def test_general_dyadic_products_match_independent_oracle(self):
        rng = random.Random(2026112919)
        for count in (2, 3, 4, 8, 16, 32):
            for _ in range(3):
                rows = [section([rng.randint(-6, 6)/8 for _ in range(5)])
                        for _ in range(count)]
                gamma = rng.choice((0., .5, 1., 2., -1.))
                expected = outcome(checker._polynomial_fraction, rows, gamma)
                self.assertEqual(expected[1], rational_oracle(rows, gamma))
                with patch.object(checker, '_polynomial_fraction',
                                  side_effect=AssertionError('admitted product declined')):
                    actual = outcome(checker._polynomial, rows, gamma)
                self.assertEqual(actual, expected)

    def test_static_cap_and_work_guards_are_inclusive_and_conservative(self):
        original = checker._polynomial_fraction
        integer = checker._polynomial_integer
        for count in (2, 4, 8, 16, 32):
            rows = [section()]*count
            cap = 4296*count+2149
            upper = 12*count*count+22*count+3
            for bits in (cap-1, cap, cap+1):
                for steps in (upper-1, upper, upper+1):
                    expected = outcome(original, rows, bits=bits, steps=steps)
                    with patch.object(checker, '_polynomial_integer', wraps=integer) as compiled:
                        actual = outcome(checker._polynomial, rows, bits=bits, steps=steps)
                    self.assertEqual(actual, expected)
                    self.assertEqual(compiled.call_count, int(bits >= cap and steps >= upper))
                    # These constants need only 30*m+3 units; conservative
                    # misses must retain the original successful result.
                    self.assertEqual(actual[0], 'value')
        with patch.object(checker, '_BINARY64_FLOATS', False):
            with patch.object(checker, '_polynomial_integer',
                              side_effect=AssertionError('unsupported host compiled')):
                self.assertEqual(outcome(checker._polynomial, [section()]*2),
                                 outcome(original, [section()]*2))

    def test_zero_terms_trims_and_final_cancellation_keep_exact_charges(self):
        zero = section([0., 0., 0., 0., 0.])
        full = section([.5, .125, .25, .25, .125])
        identity = section([1., .5, .25, .5, .25])
        linear = section([.5, .25, 0., .0625, 0.])
        cases = [([section()]*4, 1., 1, 123),
                 ([zero]+[section()]*3, 1., 1, 123),
                 ([identity]*2, 1., 1, 95),
                 ([linear]*2, 1., 3, 79),
                 (compensating_rows(), 1., 5, 203),
                 ([zero, full, full], 1., 5, 113),
                 ([zero, full, full], 0., 1, 113)]
        for rows, gamma, length, work in cases:
            expected = outcome(checker._polynomial_fraction, rows, gamma)
            self.assertEqual(expected[0], 'value')
            self.assertEqual(len(expected[1][0]), length)
            self.assertEqual(expected[-1], 1000000-work)
            actual = outcome(checker._polynomial, rows, gamma)
            self.assertEqual(actual, expected)
            self.assertEqual(actual[1], rational_oracle(rows, gamma))

    def test_every_tight_work_boundary_and_partial_cap_failure_is_preserved(self):
        identity = section([1., .5, .25, .5, .25])
        cases = [[section()]*2, [identity]*2,
                 [section([0., 0., 0., 0., 0.]), section([.5, .125, .25, .25, .125])]]
        cap = 4296*2+2149
        for rows in cases:
            for steps in range(97):
                expected = outcome(checker._polynomial_fraction, rows, bits=cap, steps=steps)
                self.assertEqual(outcome(checker._polynomial, rows, bits=cap, steps=steps),
                                 expected, steps)
        # An equal numerator/denominator eventually cancels completely, but
        # the old intermediate product estimate still refuses at this cap.
        cancelling = [section([1., .75, 0., .75, 0.])]*2
        self.assertEqual(rational_oracle(cancelling, 1.)[0], [F(0)])
        self.assertEqual(outcome(checker._polynomial_fraction, cancelling, bits=8)[0], 'error')
        # x-z would cancel to zero, but the original operand-denominator
        # estimate must refuse before that cancellation becomes available.
        denominator_miss = [section([1/16, 0., 1/16, 0., 0.]), section()]
        result = outcome(checker._polynomial_fraction, denominator_miss, bits=8)
        self.assertEqual(result[2], 'checker sum estimate exceeds bit budget')
        for rows in (cancelling, denominator_miss):
            for steps in range(97):
                expected = outcome(checker._polynomial_fraction, rows, bits=8, steps=steps)
                self.assertEqual(outcome(checker._polynomial, rows, bits=8, steps=steps), expected)
        late_input = [section(), section([math.ulp(0.), 0., 0., 0., 0.])]
        expected = outcome(checker._polynomial_fraction, late_input, bits=8)
        self.assertEqual(expected[-1], 1000000-30)
        self.assertEqual(outcome(checker._polynomial, late_input, bits=8), expected)

    def test_mixed_extreme_denominators_and_scalars_fit_the_proved_cap(self):
        largest = float.fromhex('0x1.fffffffffffffp+1023')
        tiny = math.ulp(0.)
        cases = [[section([largest, tiny, -largest, largest, -tiny]),
                  section([tiny, -largest, tiny, tiny, -largest])],
                 [section([tiny, -tiny, tiny, 0., 0.]),
                  section([largest, largest, -largest, -.5, .25])]]
        cap = 4296*2+2149
        for rows in cases:
            for gamma in (tiny, 1., largest, -largest):
                expected = outcome(checker._polynomial_fraction, rows, gamma, bits=cap)
                self.assertEqual(expected[0], 'value')
                with patch.object(checker, '_polynomial_fraction',
                                  side_effect=AssertionError('proved extreme declined')):
                    actual = outcome(checker._polynomial, rows, gamma, bits=cap)
                self.assertTrue(actual == expected, 'extreme polynomial or work differs')
                self.assertTrue(actual[1] == rational_oracle(rows, gamma), 'extreme oracle differs')

    def test_private_types_iterators_and_overridden_budgets_use_original_body(self):
        original = checker._polynomial_fraction
        rows = [section()]*2
        for gamma in (1, True, F(1, 3), Decimal('1.25'), float('inf'), float('nan')):
            with patch.object(checker, '_polynomial_integer',
                              side_effect=AssertionError('private scalar compiled')):
                self.assertEqual(outcome(checker._polynomial, rows, gamma),
                                 outcome(original, rows, gamma))
        for factory in (lambda: iter(rows), lambda: rows[:1], lambda: [], lambda: rows*17):
            with patch.object(checker, '_polynomial_integer',
                              side_effect=AssertionError('unsupported container compiled')):
                self.assertEqual(outcome(checker._polynomial, factory()),
                                 outcome(original, factory()))
        reads = []

        class ObservedBiquad(Biquad):
            @property
            def coefficients(self):
                reads.append('coefficients')
                return super().coefficients

        subclass = ObservedBiquad.from_coefficients([.5, 0., 0., 0., 0.])
        expected = outcome(original, [section(), subclass])
        self.assertEqual(reads, ['coefficients'])
        reads.clear()
        self.assertEqual(outcome(checker._polynomial, [section(), subclass]), expected)
        self.assertEqual(reads, ['coefficients'])
        for values in ((.5, 0., 0., 0., 0.), (F(1, 3), 0., 0., 0., 0.)):
            private = [section(), SimpleNamespace(coefficients=values)]
            self.assertEqual(outcome(checker._polynomial, private), outcome(original, private))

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

        expected_budget, actual_budget = ObservedBudget(), ObservedBudget()
        expected = original(rows, 1., expected_budget)
        with patch.object(checker, '_polynomial_integer',
                          side_effect=AssertionError('overridden budget compiled')):
            actual = checker._polynomial(rows, 1., actual_budget)
        self.assertEqual((actual, actual_budget.remaining, actual_budget.operations),
                         (expected, expected_budget.remaining, expected_budget.operations))
        for name, value in (('remaining', 1e20), ('bits', 262144.)):
            left, right = checker._Budget(262144, 1000), checker._Budget(262144, 1000)
            setattr(left, name, value)
            setattr(right, name, value)
            expected = original(rows, 1., left)
            with patch.object(checker, '_polynomial_integer',
                              side_effect=AssertionError('noninteger budget field compiled')):
                actual = checker._polynomial(rows, 1., right)
            self.assertEqual((actual, right.remaining), (expected, left.remaining))

    def test_optional_allocation_failures_keep_original_state_and_no_charged_retry(self):
        rows = compensating_rows()
        original = checker._polynomial_fraction
        expected = outcome(original, rows)
        entered = []

        def fallback(values, gamma, budget):
            entered.append(budget.remaining)
            return original(values, gamma, budget)

        with patch.object(checker, '_polynomial_integer', side_effect=MemoryError('optional expansion')):
            with patch.object(checker, '_polynomial_fraction', fallback):
                self.assertEqual(outcome(checker._polynomial, rows), expected)
        self.assertEqual(entered, [1000000])
        entered.clear()
        original_new = F.__new__
        failed = []

        def allocating_new(cls, *args, **kwargs):
            if not failed:
                failed.append(True)
                raise MemoryError('optional result allocation')
            return original_new(cls, *args, **kwargs)

        with patch.object(F, '__new__', allocating_new):
            with patch.object(checker, '_polynomial_fraction', fallback):
                self.assertEqual(outcome(checker._polynomial, rows), expected)
        self.assertEqual(entered, [1000000])
        budget = checker._Budget(262144, 1000)
        debit = checker._Budget.charge
        charges = []

        def charged_failure(self, count=1):
            charges.append(count)
            debit(self, count)
            raise MemoryError('charged failure')

        with patch.object(checker._Budget, 'charge', charged_failure):
            with patch.object(checker, '_polynomial_fraction',
                              side_effect=AssertionError('charged result retried')):
                with self.assertRaisesRegex(MemoryError, 'charged failure'):
                    checker._polynomial(rows, 1., budget)
        self.assertEqual((budget.remaining, charges), (797, [203]))
        budget = checker._Budget(262144, 1000)
        attempts = []

        def failed_original(values, gamma, state):
            attempts.append(True)
            state.charge()
            raise MemoryError('original failure')

        with patch.object(checker, '_polynomial_integer', side_effect=MemoryError('optional expansion')):
            with patch.object(checker, '_polynomial_fraction', failed_original):
                with self.assertRaisesRegex(MemoryError, 'original failure'):
                    checker._polynomial(rows, 1., budget)
        self.assertEqual((budget.remaining, attempts), (999, [True]))

    def test_frozen_proof_roundtrips_and_bindings_match_original_consumer(self):
        fixture = Path(__file__).resolve().parents[2]/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
        cases = json.loads(fixture.read_text())['cases']
        self.assertEqual(len(cases), 37)
        original = checker._polynomial_fraction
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
                with patch.object(checker, '_polynomial', original):
                    expected = verify(report, rows, gamma, **options)
                self.assertEqual(verify(report, rows, gamma, **options), expected, case['id'])
                if bits == 262144:
                    self.assertTrue(expected, case['id'])
            self.assertEqual(json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False), wire)
        rows = compensating_rows()
        report = certify_hybrid_cascade(rows)
        changed = deepcopy(report)
        changed['degree'] = True
        self.assertFalse(checker.verify_hybrid_cascade(changed, rows))
        changed_rows = rows[:]
        changed_rows[0] = section([1., -.75, -0., -.125, 0.])
        self.assertFalse(checker.verify_hybrid_cascade(report, changed_rows))
        self.assertFalse(checker.verify_hybrid_cascade(report, rows, .5))


if __name__ == '__main__':
    unittest.main()
