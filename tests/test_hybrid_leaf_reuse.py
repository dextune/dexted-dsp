"""Call-local SOS leaf reuse keeps exact products and resource refusals."""
from concurrent.futures import ThreadPoolExecutor
import math
import random
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp import hybrid, prepared
from dexted_dsp._exact_poly import ResourceLimitError, WorkBudget
from dexted_dsp.verify_hybrid import verify_hybrid_cascade, verify_hybrid_rejection


def section(values=(.5, 0., 0., 0., 0.)):
    return Biquad.from_coefficients(values)


def compensated_rows(count=2):
    pair = (section([1., -.75, 0., -.125, 0.]),
            section([.75, -.09375, 0., -.75, 0.]))
    return pair*(count//2)


def rebuilt_gap(rows, gamma, leaves, *, max_integer_bits):
    """Public, uncached reference retains the original preparation path."""
    return prepared.prepare_cascade(rows, max_integer_bits=max_integer_bits).gap_polynomial(
        gamma, max_integer_bits=max_integer_bits)


class HybridLeafReuseTests(unittest.TestCase):
    def test_factor_bound_and_build_accounting_match_uncached_paths(self):
        rng = random.Random(202611291)
        cases = [compensated_rows(n) for n in (2, 4, 8, 16, 32)]
        cases += [tuple(section([rng.randint(-8, 8)/16 for _ in range(3)]
                                +[rng.randint(-2, 2)/8, rng.randint(-2, 2)/8])
                        for _ in range(n)) for n in range(2, 10)]
        for rows in cases:
            upper, original = prepared.factorized_upper(rows)
            cached_upper, observed, leaves = prepared._factorized_upper_with_leaves(rows)
            self.assertEqual(upper, cached_upper)
            for field in ('steps', 'products', 'peak_bits'):
                self.assertEqual(getattr(original, field), getattr(observed, field), field)
            uncached_budget, cached_budget = WorkBudget(), WorkBudget()
            expected = prepared._build(rows, 0, len(rows), uncached_budget)
            actual = prepared._build(rows, 0, len(rows), cached_budget, leaves)
            self.assertEqual(expected, actual)
            for field in ('steps', 'products', 'peak_bits'):
                self.assertEqual(getattr(uncached_budget, field),
                                 getattr(cached_budget, field), field)

    def test_work_cap_cannot_be_bypassed_by_reused_leaves(self):
        rows = compensated_rows(8)
        _, _, leaves = prepared._factorized_upper_with_leaves(rows)
        reference = WorkBudget()
        prepared._build(rows, 0, len(rows), reference)
        for limit in (0, 1, leaves[0][2]-1, leaves[0][2], reference.steps-1):
            for cached in ((), leaves):
                with self.subTest(limit=limit, cached=bool(cached)):
                    with self.assertRaises(ResourceLimitError):
                        prepared._build(rows, 0, len(rows),
                                        WorkBudget(max_steps=limit), cached)
        exact = WorkBudget(max_steps=reference.steps)
        prepared._build(rows, 0, len(rows), exact, leaves)
        self.assertEqual(exact.steps, reference.steps)

    def test_partial_cache_preserves_early_factor_exit_and_build(self):
        rows = (section(), section([1., 0., 0., 0., 1.]), section())
        upper, budget, leaves = prepared._factorized_upper_with_leaves(rows)
        self.assertIsNone(upper)
        self.assertEqual(len(leaves), 2)
        original_upper, original_budget = prepared.factorized_upper(rows)
        self.assertIsNone(original_upper)
        self.assertEqual(budget.steps, original_budget.steps)
        expected = prepared._build(rows, 0, len(rows), WorkBudget())
        self.assertEqual(prepared._build(rows, 0, len(rows), WorkBudget(), leaves), expected)

    def test_fallback_proofs_limits_and_independent_consumers(self):
        tangent = (section([-.625, 0., .625, -.625, -.25]),
                   section([.125, .25, 1., .25, .125]))
        cases = [(compensated_rows(n), g) for n in (2, 4, 8)
                 for g in (.5, .75, math.nextafter(.75, 1.), 1.)]
        cases += [(tangent, g) for g in (math.nextafter(1., 0.), 1.,
                                        math.nextafter(1., 2.))]
        cases += [((section([2.**-100, 0., 0., 0., 0.]),)*2, 1.)]
        for rows, gamma in cases:
            for bits in (32, 128, 262144):
                options = dict(max_depth=0, max_nodes=1, max_integer_bits=bits)
                observed = hybrid.certify_hybrid_cascade(rows, gamma, **options)
                with patch.object(hybrid, '_gap_from_leaves', rebuilt_gap):
                    expected = hybrid.certify_hybrid_cascade(rows, gamma, **options)
                self.assertEqual(observed, expected)
                if observed['status'] == 'certified':
                    self.assertTrue(verify_hybrid_cascade(observed, rows, gamma))
                elif observed['status'] == 'condition_failed':
                    self.assertTrue(verify_hybrid_rejection(observed, rows, gamma))

    def test_one_leaf_evaluation_per_distinct_section_and_no_eager_tree(self):
        rows = compensated_rows(8)
        with patch.object(prepared, '_leaf', wraps=prepared._leaf) as leaf:
            report = hybrid.certify_hybrid_cascade(rows, 1.)
        self.assertEqual(report['status'], 'certified')
        self.assertNotEqual(report['proof']['kind'], 'factorized')
        self.assertEqual(leaf.call_count, len({tuple(row.hex_coefficients()) for row in rows}))
        with patch.object(prepared, '_join', side_effect=AssertionError('eager tree')):
            easy = hybrid.certify_hybrid_cascade((section(),)*8)
        self.assertEqual(easy['proof']['kind'], 'factorized')

    def test_duplicate_factor_work_caps_and_signed_zero_identity(self):
        rows = (section(),)*16
        _, original = prepared.factorized_upper(rows)
        for limit in (0, 1, 40, original.steps-1, original.steps):
            outcomes = []
            for function in (prepared.factorized_upper, prepared._factorized_upper_with_leaves):
                with patch.object(prepared, 'WorkBudget',
                                  lambda bits: WorkBudget(bits, max_steps=limit)):
                    try:
                        result = function(rows)
                    except ResourceLimitError:
                        outcomes.append(None)
                    else:
                        upper, budget = result[:2]
                        outcomes.append((upper, budget.steps, budget.products, budget.peak_bits))
            self.assertEqual(outcomes[0], outcomes[1], limit)
        signed = (section(), section([.5, -0., 0., 0., 0.]))*4
        with patch.object(prepared, '_leaf', wraps=prepared._leaf) as leaf:
            _, _, leaves = prepared._factorized_upper_with_leaves(signed)
        self.assertEqual(leaf.call_count, 2)
        self.assertEqual([receipt[0].start for receipt in leaves], list(range(8)))
        self.assertEqual([receipt[0].stop for receipt in leaves], list(range(1, 9)))

    def test_call_local_reuse_preserves_identity_and_concurrent_calls(self):
        rows = compensated_rows(4)
        expected = hybrid.certify_hybrid_cascade(rows, 1.)
        with ThreadPoolExecutor(max_workers=4) as pool:
            reports = list(pool.map(lambda _: hybrid.certify_hybrid_cascade(rows, 1.), range(8)))
        self.assertEqual(reports, [expected]*8)
        changed = list(rows)
        values = list(changed[0].coefficients)
        values[2] = -0.
        changed[0] = section(values)
        self.assertFalse(verify_hybrid_cascade(expected, changed, 1.))
        self.assertTrue(verify_hybrid_cascade(hybrid.certify_hybrid_cascade(changed), changed))

    def test_subclasses_keep_original_leaf_and_fallback_sequence(self):
        class Derived(Biquad):
            pass
        base = compensated_rows(2)
        rows = tuple(Derived(row.b, row.a) for row in base)*2
        expected_upper, expected_budget = prepared.factorized_upper(rows)
        with patch.object(prepared, '_leaf', wraps=prepared._leaf) as leaf:
            upper, budget, leaves = prepared._factorized_upper_with_leaves(rows)
        self.assertIsNone(leaves)
        self.assertEqual(leaf.call_count, len(rows))
        self.assertEqual(upper, expected_upper)
        for field in ('steps', 'products', 'peak_bits'):
            self.assertEqual(getattr(budget, field), getattr(expected_budget, field))
        with patch.object(hybrid, '_gap_from_leaves', side_effect=AssertionError('subclass reuse')):
            report = hybrid.certify_hybrid_cascade(rows, 1.)
        self.assertEqual(report, hybrid.certify_hybrid_cascade(prepared.prepare_cascade(rows), 1.))


if __name__ == '__main__':
    unittest.main()
