"""Consumer Jury signs preserve the independent rational input contract."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker


def literal_jury(rows):
    # This is the pre-optimization consumer expression. Do not call the
    # producer's integer Jury/scaling helpers to construct the oracle.
    jury = []
    for row in rows:
        a1, a2 = checker.F(row.a[1]), checker.F(row.a[2])
        jury.append((1-abs(a2), 1+a1+a2, 1-a1+a2))
    return jury


def signs(jury):
    return tuple(tuple((value > 0)-(value < 0) for value in row) for row in jury)


def section(a1=0., a2=0.):
    return Biquad((.5, 0., 0.), (1., a1, a2))


def outcome(function, rows):
    try:
        return 'value', signs(function(rows))
    except (TypeError, ValueError, ArithmeticError, AttributeError, IndexError) as exc:
        return 'error', type(exc), str(exc)


class HybridIntegerJuryTests(unittest.TestCase):
    def test_seeded_finite_binary64_and_extremes_match_fraction_oracle(self):
        # Public ABC registrations in other tests may correctly disable
        # native admission. Keep every native assertion in a clean process.
        if os.environ.get('DEXTED_JURY_SEEDED_CHILD') != '1':
            source = str(Path(__file__).resolve().parents[1]/'src')
            result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                'HybridIntegerJuryTests.test_seeded_finite_binary64_and_extremes_match_fraction_oracle'],
                env={**os.environ, 'PYTHONPATH': source, 'DEXTED_JURY_SEEDED_CHILD': '1'},
                capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            return
        rng = random.Random(2026113027)

        def finite_bits():
            while True:
                value = struct.unpack('!d', rng.getrandbits(64).to_bytes(8, 'big'))[0]
                if math.isfinite(value):
                    return value

        edges = (0., -0., math.ulp(0.), -math.ulp(0.),
                 float.fromhex('0x1.fffffffffffffp+1023'),
                 -float.fromhex('0x1.fffffffffffffp+1023'),
                 float.fromhex('0x1p-1022'), -float.fromhex('0x1p-1022'))
        rows = [section(a, b) for a in edges for b in edges]
        rows.extend(section(finite_bits(), finite_bits()) for _ in range(768))
        expected = signs(literal_jury(rows))
        with patch.object(checker, '_jury_fraction',
                          side_effect=AssertionError('native Jury fell back')):
            actual = checker._denominator_jury(rows)
        self.assertEqual(signs(actual), expected)
        self.assertTrue(all(type(value) is int for row in actual for value in row))

    def test_strict_boundaries_adjacent_values_and_signed_zero(self):
        rows = []
        for a2 in (-1., math.nextafter(-1., 0.), -.5, -0., 0., .5,
                   math.nextafter(1., 0.), 1., math.nextafter(1., 2.)):
            for boundary in (-(1+a2), 1+a2):
                for a1 in (math.nextafter(boundary, -math.inf), boundary,
                           math.nextafter(boundary, math.inf)):
                    rows.append(section(a1, a2))
        self.assertEqual(signs(checker._denominator_jury(rows)), signs(literal_jury(rows)))
        self.assertEqual(signs(checker._denominator_jury([section(0., 1.)])), ((0, 1, 1),))
        self.assertEqual(signs(checker._denominator_jury([section(0., -1.)])), ((0, 0, 0),))

    def test_all_rows_are_processed_after_an_earlier_unstable_denominator(self):
        calls = []

        class Observed(Biquad):
            def __getattribute__(self, name):
                if name == 'a':
                    calls.append('a')
                return super().__getattribute__(name)

        second = Observed((.5, 0., 0.), (1., 0., .25))
        rows = [section(0., 1.), second, section(.25, .5)]
        calls.clear()
        expected = outcome(literal_jury, rows)
        expected_calls = calls[:]
        calls.clear()
        self.assertEqual(outcome(checker._denominator_jury, rows), expected)
        self.assertEqual(calls, expected_calls)
        self.assertEqual(calls, ['a', 'a'])
        object.__setattr__(second, 'a', (1., 0., math.inf))
        self.assertEqual(outcome(checker._denominator_jury, rows), outcome(literal_jury, rows))

    def test_corrupt_native_slots_and_foreign_numeric_types_keep_literal_errors(self):
        class FloatSubclass(float):
            def as_integer_ratio(self):
                raise ValueError('instrumented float ratio')

        for denominator in ((), (1.,), (1., .5), [1., .25, .5],
                            (1., Fraction(1, 3), Fraction(1, 5)),
                            (1., Decimal('.25'), Decimal('.5')),
                            (1., True, False), (1., '1/3', '1/5'),
                            (1., FloatSubclass(.25), .5),
                            (1., math.inf, 0.), (1., 0., -math.inf),
                            (1., math.nan, 0.), (1., 0., math.nan)):
            row = section()
            object.__setattr__(row, 'a', denominator)
            expected = outcome(literal_jury, [row])
            with patch.object(checker, '_jury_fraction', wraps=checker._jury_fraction) as fallback:
                self.assertEqual(outcome(checker._denominator_jury, [row]), expected)
            fallback.assert_called_once_with(row)

    def test_custom_slot_container_preserves_index_order(self):
        reads = []

        class ObservedTuple(tuple):
            def __getitem__(self, index):
                reads.append(index)
                return super().__getitem__(index)

        row = section()
        object.__setattr__(row, 'a', ObservedTuple((1., .25, .5)))
        expected = outcome(literal_jury, [row])
        expected_reads = reads[:]
        reads.clear()
        self.assertEqual(outcome(checker._denominator_jury, [row]), expected)
        self.assertEqual(reads, expected_reads)
        self.assertEqual(reads, [1, 2])

    def test_fraction_binding_and_constructor_hooks_keep_original_calls(self):
        rows = [section(.25, .5), section(-.5, .25)]
        original_fraction = checker.F
        calls = []

        def observed(value):
            calls.append(value)
            return original_fraction(value)

        with patch.object(checker, 'F', observed):
            expected = outcome(literal_jury, rows)
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, rows), expected)
            self.assertEqual(calls, expected_calls)

        original_new = Fraction.__new__

        def observed_new(cls, *args, **kwargs):
            calls.append(args)
            return original_new(cls, *args, **kwargs)

        with patch.object(Fraction, '__new__', observed_new):
            calls.clear()
            expected = outcome(literal_jury, rows)
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, rows), expected)
            self.assertEqual(calls, expected_calls)

    def test_fraction_arithmetic_and_comparison_hooks_keep_literal_path(self):
        rows = [section(.25, .5), section(0., 1.)]
        for name in ('__abs__', '__radd__', '__add__', '__rsub__', '__gt__', '__lt__', '__le__'):
            original = getattr(Fraction, name)
            calls = []

            def observed(self, *args, _original=original):
                calls.append(args)
                return _original(self, *args)

            with patch.object(Fraction, name, observed):
                expected = outcome(literal_jury, rows)
                expected_calls = calls[:]
                calls.clear()
                with patch.object(checker, '_jury_fraction', wraps=checker._jury_fraction) as fallback:
                    self.assertEqual(outcome(checker._denominator_jury, rows), expected)
                self.assertEqual(fallback.call_count, len(rows))
                self.assertEqual(calls, expected_calls)

        calls = []

        def observed_init(value, *args, **kwargs):
            calls.append(args)

        with patch.object(Fraction, '__init__', observed_init):
            expected = outcome(literal_jury, rows)
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, rows), expected)
            self.assertEqual(calls, expected_calls)

    def test_an_earlier_accessor_can_change_the_later_fraction_protocol(self):
        original_fraction = checker.F
        calls = []
        active = [False]

        def replacement(value):
            calls.append(value)
            return original_fraction(value)

        class Mutator(Biquad):
            def __getattribute__(self, name):
                if name == 'a' and active[0]:
                    checker.F = replacement
                return super().__getattribute__(name)

        first = Mutator((.5, 0., 0.), (1., .25, .5))
        rows = [first, section(-.25, .5)]
        active[0] = True
        with patch.object(checker, 'F', original_fraction):
            expected = outcome(literal_jury, rows)
            expected_calls = calls[:]
            calls.clear()
            checker.F = original_fraction
            self.assertEqual(outcome(checker._denominator_jury, rows), expected)
            self.assertEqual(calls, expected_calls)

    def test_class_accessor_hooks_and_host_guard_keep_literal_order(self):
        row = section(.25, .5)
        descriptor = Biquad.a
        calls = []

        def observed_a(value):
            calls.append('a')
            return descriptor.__get__(value, Biquad)

        with patch.object(Biquad, 'a', property(observed_a)):
            expected = outcome(literal_jury, [row])
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, [row]), expected)
            self.assertEqual(calls, expected_calls)
        original_getattribute = Biquad.__getattribute__

        def observed_getattribute(value, name):
            if name == 'a':
                calls.append('a')
            return original_getattribute(value, name)

        with patch.object(Biquad, '__getattribute__', observed_getattribute):
            calls.clear()
            expected = outcome(literal_jury, [row])
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, [row]), expected)
            self.assertEqual(calls, expected_calls)
        for binding, value in (('_BINARY64_FLOATS', False),
                               ('isfinite', lambda _: False)):
            with patch.object(checker, binding, value):
                with patch.object(checker, '_jury_fraction', wraps=checker._jury_fraction) as fallback:
                    self.assertEqual(outcome(checker._denominator_jury, [row]),
                                     outcome(literal_jury, [row]))
                fallback.assert_called_once_with(row)

    def test_optional_integer_allocation_failure_uses_literal_path(self):
        rows = [section(.25, .5), section(-.25, .5)]
        expected = outcome(literal_jury, rows)
        with patch.object(checker, '_jury_integer', side_effect=MemoryError('optional allocation')):
            with patch.object(checker, '_jury_fraction', wraps=checker._jury_fraction) as fallback:
                self.assertEqual(outcome(checker._denominator_jury, rows), expected)
        self.assertEqual(fallback.call_count, 2)
        with patch.object(checker, '_jury_integer', side_effect=MemoryError('optional allocation')):
            with patch.object(checker, '_jury_fraction', side_effect=MemoryError('original allocation')):
                with self.assertRaisesRegex(MemoryError, 'original allocation'):
                    checker._denominator_jury(rows)

    def test_deleted_slot_getattr_hooks_keep_original_access_count(self):
        row = section()
        object.__delattr__(row, 'a')
        calls = []

        def restored_slot(value, name):
            if name == 'a':
                calls.append(name)
                return (1., .25, .5)
            raise AttributeError(name)

        with patch.object(Biquad, '__getattr__', restored_slot, create=True):
            expected = outcome(literal_jury, [row])
            expected_calls = calls[:]
            calls.clear()
            self.assertEqual(outcome(checker._denominator_jury, [row]), expected)
            self.assertEqual(calls, expected_calls)
            self.assertEqual(calls, ['a', 'a'])
        self.assertEqual(outcome(checker._denominator_jury, [row]),
                         outcome(literal_jury, [row]))

        def missing_fraction_slot(value, name):
            raise AttributeError(name)

        intact = section(.25, .5)
        with patch.object(Fraction, '__getattr__', missing_fraction_slot, create=True):
            with patch.object(checker, '_jury_fraction', wraps=checker._jury_fraction) as fallback:
                self.assertEqual(outcome(checker._denominator_jury, [intact]),
                                 outcome(literal_jury, [intact]))
            fallback.assert_called_once_with(intact)

    def test_original_public_corpus_budget_outcomes_and_wire_bytes(self):
        fixture = Path(__file__).resolve().parents[1]/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
        for case in json.loads(fixture.read_text())['cases']:
            rows = [Biquad.from_coefficients([float.fromhex(x) for x in values])
                    for values in case['sections_hex']]
            gamma = float.fromhex(case['max_gain_hex'])
            precision = case['precision']
            report = certify_hybrid_cascade(rows, gamma, precision=precision)
            before = json.dumps(report, sort_keys=True, separators=(',', ':'))
            verifier = (checker.verify_hybrid_cascade if report['status'] == 'certified'
                        else checker.verify_hybrid_rejection)
            for bits in (1, 64, 32768, 262144):
                actual = verifier(report, rows, gamma, precision=precision, max_integer_bits=bits)
                with patch.object(checker, '_jury_integer_rows', return_value=None):
                    expected = verifier(report, rows, gamma, precision=precision, max_integer_bits=bits)
                self.assertEqual(actual, expected, (case['id'], bits))
            self.assertEqual(json.dumps(report, sort_keys=True, separators=(',', ':')), before)
        unstable = [section(0., 1.), section(0., -1.)]
        proof = certify_hybrid_cascade(unstable)
        self.assertTrue(checker.verify_hybrid_rejection(proof, unstable))
        self.assertEqual(proof['proof']['section_index'], 0)
        for field, value in (('section_index', 1), ('condition_index', 1), ('sign', 1)):
            altered = deepcopy(proof)
            altered['proof'][field] = value
            self.assertFalse(checker.verify_hybrid_rejection(altered, unstable))

    def test_call_local_results_preserve_inputs_and_concurrent_reuse(self):
        rows = [section(.25, .5), section(-.25, .5), section(-0., 0.)]
        before = [row.hex_coefficients() for row in rows]
        expected = signs(literal_jury(rows))
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual = list(pool.map(lambda _: signs(checker._denominator_jury(rows)), range(24)))
        self.assertEqual(actual, [expected]*24)
        self.assertEqual([row.hex_coefficients() for row in rows], before)


if __name__ == '__main__':
    unittest.main()
