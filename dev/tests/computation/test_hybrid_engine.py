"""A02/A03/A04/A05: strict, immutable, bounded exact hybrid regressions."""
import copy
from dataclasses import FrozenInstanceError
from fractions import Fraction as F
import importlib.util
import json
import math
import random
import unittest

from dexted_dsp import Biquad, certify_cascade, verify_cascade
from dexted_dsp.cascade import gap_polynomial, prove_positive, split_scaled, to_bernstein_scaled
from dexted_dsp.certification.reference import bernstein
from dexted_dsp.hybrid import certify_hybrid_cascade, prove_positive_hybrid
from dexted_dsp.prepared import prepare_cascade
from dexted_dsp.verify_hybrid import verify_hybrid_cascade, verify_hybrid_rejection
from dexted_dsp._exact_poly import sturm_summary, ResourceLimitError


def section(values=(.5, 0., 0., 0., 0.)):
    return Biquad.from_coefficients(values)


def tangency_rows():
    # The first gap at gamma=1 is (6*c-5)^2; the second section is all-pass.
    return (section([-.625, 0., .625, -.625, -.25]),
            section([.125, .25, 1., .25, .125]))


def positive_scale_equal(a, b):
    size = max(len(a), len(b))
    a, b = list(a)+[0]*(size-len(a)), list(b)+[0]*(size-len(b))
    if not any(a) or not any(b):
        return a == b
    index = next(i for i, v in enumerate(b) if v)
    scale = F(a[index], b[index])
    return scale > 0 and all(F(x) == scale*y for x, y in zip(a, b))


class LegacyBernsteinTests(unittest.TestCase):
    def test_cached_basis_matches_exact_fraction_controls(self):
        rng = random.Random(20261203)
        for degree in (13, 0, 1, 2, 3, 7, 16, 32, 64, 128, 13):
            with self.subTest(degree=degree):
                polynomial = [rng.getrandbits(81) - (1 << 80) for _ in range(degree + 1)]
                scale = math.lcm(*(math.comb(degree, k) for k in range(degree + 1)))
                self.assertEqual(to_bernstein_scaled(polynomial),
                                 [scale * control for control in bernstein(list(map(F, polynomial)))])

    def test_subdivision_preserves_scaled_de_casteljau_controls(self):
        controls = [7, -12, 1 << 73, 0, -3, 29]
        degree = len(controls) - 1
        left, right = split_scaled(controls)
        # Each edge is an exact weighted sum of the original controls.
        for actual, source in ((left, controls), (right[::-1], controls[::-1])):
            expected = [
                (1 << (degree - row)) * sum(math.comb(row, k) * source[k] for k in range(row + 1))
                for row in range(degree + 1)
            ]
            self.assertEqual(actual, expected)


class PreparedEngineTests(unittest.TestCase):
    def test_joint_scale_and_compensation(self):
        rows = (section([1., -.75, 0., -.125, 0.]),
                section([.75, -.09375, 0., -.75, 0.]))
        prepared = prepare_cascade(rows)
        for gamma in (.5, .75, math.nextafter(.75, 1.), 1., 8.):
            old, stable = gap_polynomial(rows, gamma)
            self.assertTrue(stable)
            self.assertTrue(positive_scale_equal(prepared.gap_polynomial(gamma), old))
            report = certify_hybrid_cascade(prepared, gamma)
            if gamma > .75:
                self.assertTrue(verify_hybrid_cascade(report, rows, gamma))
            else:
                self.assertTrue(verify_hybrid_rejection(report, rows, gamma))

    def test_random_prepared_matches_original_polynomial(self):
        rng = random.Random(20261129)
        for _ in range(80):
            rows = tuple(section([rng.randint(-12, 12)/16 for _ in range(3)]
                                 +[rng.randint(-3, 3)/8, rng.randint(-3, 3)/8])
                         for _ in range(rng.randrange(1, 9)))
            prepared = prepare_cascade(rows)
            for gamma in (.25, 1., 2.):
                old, _ = gap_polynomial(rows, gamma)
                self.assertTrue(positive_scale_equal(prepared.gap_polynomial(gamma), old))

    def test_incremental_updates_share_only_unchanged_subtrees(self):
        original = prepare_cascade([section([.5, 0., 0., -.25, 0.])]*8)
        changed = original.with_section(6, section([.25, .125, 0., -.125, 0.]))
        rebuilt = prepare_cascade(changed.sections)
        self.assertIs(original._tree.left, changed._tree.left)
        self.assertIs(original._tree.right.left, changed._tree.right.left)
        self.assertIsNot(original._tree.right.right, changed._tree.right.right)
        self.assertEqual(changed.stats.nodes_built, 4)
        self.assertEqual(rebuilt.stats.nodes_built, 15)
        self.assertEqual(changed.numerator, rebuilt.numerator)
        self.assertEqual(changed.denominator, rebuilt.denominator)
        self.assertNotEqual(original.input_digest, changed.input_digest)
        self.assertIs(original.with_section(6, original.sections[6]), original)
        old_proof = certify_hybrid_cascade(original)
        self.assertFalse(verify_hybrid_cascade(old_proof, changed.sections))

    def test_owning_copy_frozen_and_signed_zero_identity(self):
        values = [.5, 0., 0., 0., 0.]
        rows = [section(values)]
        prepared = prepare_cascade(rows)
        values[0] = 100.
        rows[0] = section([1., 0., 0., 0., 0.])
        self.assertEqual(prepared.sections[0].b[0], .5)
        with self.assertRaises(FrozenInstanceError):
            prepared.precision = 'float32'
        changed = prepared.with_section(0, section([.5, -0., 0., 0., 0.]))
        self.assertNotEqual(prepared.input_digest, changed.input_digest)
        self.assertEqual(prepared.numerator, changed.numerator)
        self.assertFalse(verify_hybrid_cascade(certify_hybrid_cascade(prepared), changed.sections))

    def test_precision_binding_without_implicit_rounding(self):
        with self.assertRaises(ValueError):
            prepare_cascade([section([.1, 0., 0., 0., 0.])], precision='float32')
        rows = [Biquad.from_coefficients([.1, 0., 0., 0., 0.], precision='float32')]
        prepared = prepare_cascade(rows, precision='float32')
        proof = certify_hybrid_cascade(prepared)
        self.assertTrue(verify_hybrid_cascade(proof, rows, precision='float32'))
        self.assertFalse(verify_hybrid_cascade(proof, rows, precision='float64'))
        with self.assertRaises(ValueError):
            certify_hybrid_cascade(prepared, precision='float64')

    def test_preparation_limits_and_generator_cap(self):
        visits = []
        def stream():
            while True:
                visits.append(None)
                yield section()
        with self.assertRaises(ValueError):
            prepare_cascade(stream())
        self.assertEqual(len(visits), 65)
        with self.assertRaises(ResourceLimitError):
            prepare_cascade([section([2.**-100, 0., 0., 0., 0.])], max_integer_bits=32)
        for value in [True, 0, 262145]:
            with self.assertRaises(ValueError):
                prepare_cascade([section()], max_integer_bits=value)
        prepared = prepare_cascade([section([2.**-100, 0., 0., 0., 0.])])
        self.assertEqual(certify_hybrid_cascade(prepared, max_integer_bits=32)['status'], 'unknown')
        self.assertEqual(certify_hybrid_cascade([section()], 2.**100,
                                              max_integer_bits=32)['status'], 'unknown')


class HybridDecisionTests(unittest.TestCase):
    def test_nondyadic_tangency_and_one_ulp_neighbors(self):
        rows = tangency_rows()
        self.assertEqual(certify_cascade(rows, 1., max_depth=6)['status'], 'unknown')
        for gamma, status, roots in [(math.nextafter(1., 0.), 'condition_failed', 2),
                                      (1., 'condition_failed', 1),
                                      (math.nextafter(1., 2.), 'certified', 0)]:
            report = certify_hybrid_cascade(rows, gamma, max_depth=2, max_nodes=7)
            self.assertEqual(report['status'], status)
            self.assertEqual(report['proof']['kind'], 'sturm')
            self.assertEqual(report['proof']['roots_open_interval'], roots)
            self.assertEqual(verify_hybrid_cascade(report, rows, gamma), status == 'certified')
            self.assertEqual(verify_hybrid_rejection(report, rows, gamma), status != 'certified')

    def test_zero_constant_endpoint_and_vertex(self):
        cases = [([0], 'condition_failed'), ([1], 'certified'), ([-1], 'condition_failed'),
                 ([1, 1], 'condition_failed'), ([1, 0, -1], 'condition_failed'),
                 ([1, -6, 9], 'condition_failed'), ([2, -6, 9], 'certified'),
                 ([1, 0, 1], 'certified'), ([1, 0, 0, 0, -1], 'condition_failed')]
        for p, expected in cases:
            with self.subTest(p=p):
                self.assertEqual(prove_positive_hybrid(p)['status'], expected)

    def test_repeated_roots_and_negative_sturm_leading_coefficients(self):
        for p, roots in [([1, -6, 10, -6, 9], 1), ([-1, 6, -10, 6, -9], 1),
                         ([1, 0, -8, 0, 16], 2), ([2, -6, 10, -6, 9], 0),
                         ([1, 0, 0, 0, 1], 0)]:
            summary, _ = sturm_summary(p)
            self.assertEqual(summary['roots_open_interval'], roots)

    def test_budget_exhaustion_is_not_approval(self):
        p = [1, -6, 10, -6, 9]
        self.assertEqual(prove_positive_hybrid(p, max_depth=0, max_nodes=1,
                                               max_sturm_steps=0)['status'], 'unknown')
        self.assertEqual(prove_positive_hybrid(p, max_depth=0, max_nodes=1,
                                               max_sturm_steps=1)['status'], 'unknown')
        self.assertEqual(prove_positive_hybrid([1 << 262145])['status'], 'unknown')
        report = certify_hybrid_cascade(tangency_rows(), max_depth=0, max_nodes=1,
                                        max_sturm_steps=1)
        self.assertFalse(verify_hybrid_cascade(report, tangency_rows()))
        self.assertFalse(verify_hybrid_rejection(report, tangency_rows()))
        good = certify_hybrid_cascade(tangency_rows(), math.nextafter(1., 2.),
                                      max_depth=0, max_nodes=1)
        self.assertFalse(verify_hybrid_cascade(good, tangency_rows(), math.nextafter(1., 2.),
                                               max_sturm_steps=1))
        # The new fallback does not change the explicit v1 budget contract.
        self.assertEqual(prove_positive([1, 0, 1], max_depth=0)['verdict'], 'unknown')
        simple = certify_hybrid_cascade([section()], max_sturm_steps=0)
        self.assertTrue(verify_hybrid_cascade(simple, [section()], max_sturm_steps=0))

    def test_canceled_unstable_denominator_still_rejected(self):
        rows = [section([1., 0., 1., 0., 1.]), section([0., 0., 0., 0., 0.])]
        report = certify_hybrid_cascade(rows)
        self.assertEqual(report['status'], 'denominator_not_schur')
        self.assertTrue(verify_hybrid_rejection(report, rows))
        self.assertFalse(verify_hybrid_cascade(report, rows))

    def test_section_profiles_and_extreme_finite_coefficients(self):
        for count in [1, 2, 4, 8, 16, 32]:
            rows = [section([.5, 0., 0., -.25, 0.])]*count
            proof = certify_hybrid_cascade(rows)
            self.assertTrue(verify_hybrid_cascade(proof, rows), count)
        for b0 in [0., math.ulp(0.), 2.**-500, 2.**500, float.fromhex('0x1.fffffffffffffp+1023')]:
            rows = [section([b0, 0., 0., 0., 0.])]
            proof = certify_hybrid_cascade(rows)
            self.assertTrue((verify_hybrid_cascade if b0 < 1 else verify_hybrid_rejection)(proof, rows))
        rows = [section([0., 0., 0., 0., 0.])]*32
        proof = certify_hybrid_cascade(rows, math.ulp(0.))
        self.assertTrue(verify_hybrid_cascade(proof, rows, math.ulp(0.)))

    def test_validation_and_legacy_proofs(self):
        for kwargs in [{'max_depth': True}, {'max_nodes': 0}, {'max_sturm_steps': True},
                       {'max_sturm_steps': 1000001}, {'max_integer_bits': False}]:
            with self.assertRaises(ValueError):
                certify_hybrid_cascade([section()], **kwargs)
        for p in [[], [True], [0]*66]:
            with self.assertRaises(ValueError):
                prove_positive_hybrid(p)
        rows = [section()]
        old = certify_cascade(rows)
        self.assertTrue(verify_cascade(old, rows))
        self.assertFalse(verify_hybrid_cascade(old, rows))
        self.assertFalse(verify_cascade(certify_hybrid_cascade(rows), rows))


class HybridTamperTests(unittest.TestCase):
    def test_metadata_and_root_counts(self):
        rows = tangency_rows()
        gamma = math.nextafter(1., 2.)
        good = certify_hybrid_cascade(rows, gamma, max_depth=0, max_nodes=1)
        self.assertTrue(verify_hybrid_cascade(json.loads(json.dumps(good)), rows, gamma))
        for key, value in [('degree', True), ('strict', 1), ('denominator_stable', 1),
                           ('schema', 'dexted-dsp/cascade/v1'), ('method', 'changed'),
                           ('input_digest', '0'*64), ('precision', 'float32'),
                           ('certified', 1), ('scope', 'device safety')]:
            bad = copy.deepcopy(good)
            bad[key] = value
            self.assertFalse(verify_hybrid_cascade(bad, rows, gamma), key)
        for key in ['variations_minus', 'variations_plus', 'roots_open_interval', 'sign_at_zero']:
            bad = copy.deepcopy(good)
            bad['proof'][key] += 1
            self.assertFalse(verify_hybrid_cascade(bad, rows, gamma), key)
        bad = copy.deepcopy(good)
        bad['proof']['roots_open_interval'] = False
        self.assertFalse(verify_hybrid_cascade(bad, rows, gamma))
        self.assertFalse(verify_hybrid_cascade(good, rows, 1.))
        self.assertFalse(verify_hybrid_cascade(good, rows[::-1], gamma))

    def test_shared_cover_gaps_overlaps_reordering_and_nonpositive_leaf(self):
        rows = [section([1., -.75, 0., -.125, 0.]),
                section([.75, -.09375, 0., -.75, 0.])]*2
        good = certify_hybrid_cascade(rows)
        self.assertEqual(good['proof']['kind'], 'bernstein')
        for cover in [[[0, 1]], [[0, 1], [0, 1]], [[1, 1], [0, 1]],
                      [[0, 0], [0, 0]], [[True, 0]], [[1 << 100000, 0]], [[0, 129]]]:
            bad = copy.deepcopy(good)
            bad['proof']['cover'] = cover
            self.assertFalse(verify_hybrid_cascade(bad, rows))
        bad = copy.deepcopy(good)
        bad['resources']['bernstein_nodes'] = 2
        self.assertFalse(verify_hybrid_cascade(bad, rows))

    def test_rejection_is_never_a_pass_and_tampering_rejected(self):
        rows = tangency_rows()
        rejection = certify_hybrid_cascade(rows, max_depth=0, max_nodes=1)
        self.assertTrue(verify_hybrid_rejection(rejection, rows))
        self.assertFalse(verify_hybrid_cascade(rejection, rows))
        rejection['status'], rejection['certified'] = 'certified', True
        self.assertFalse(verify_hybrid_cascade(rejection, rows))
        rows = [section([1., 0., 0., 0., 0.])]
        rejection = certify_hybrid_cascade(rows)
        rejection['proof']['endpoint_signs'][0] = False
        self.assertFalse(verify_hybrid_rejection(rejection, rows))


@unittest.skipUnless(importlib.util.find_spec('sympy'), 'optional exact symbolic oracle')
class HybridSymbolicDifferential(unittest.TestCase):
    def test_300_primitive_sturm_counts_against_sympy(self):
        from sympy import Poly, symbols
        x = symbols('x')
        rng = random.Random(41120261129)
        tested = 0
        while tested < 300:
            p = [rng.randint(-20, 20) for _ in range(rng.randint(2, 11))]
            if not p[-1] or sum(p) == 0 or sum(v*(-1)**i for i, v in enumerate(p)) == 0:
                continue
            polynomial = Poly(sum(value*x**i for i, value in enumerate(p)), x)
            expected = int(polynomial.sqf_part().count_roots(-1, 1))
            actual, _ = sturm_summary(p)
            self.assertEqual(actual['roots_open_interval'], expected, p)
            tested += 1

    def test_80_sos_decisions_against_symbolic_polynomial(self):
        from sympy import Poly, Rational, symbols
        from dexted_dsp.reference import polynomial
        x = symbols('x')
        rng = random.Random(62020261129)
        for _ in range(80):
            rows = tuple(section([rng.randint(-8, 8)/8 for _ in range(3)]
                                 +[rng.randint(-3, 3)/8, rng.randint(-3, 3)/8])
                         for _ in range(rng.randint(1, 4)))
            gamma = rng.choice([.25, .5, 1., 2., 4.])
            coeffs, stable = polynomial(rows, gamma)
            poly = Poly(sum(Rational(v.numerator, v.denominator)*x**i for i, v in enumerate(coeffs)), x)
            positive = stable and not poly.is_zero and poly.eval(0) > 0 and poly.count_roots(-1, 1) == 0
            report = certify_hybrid_cascade(rows, gamma, max_depth=2, max_nodes=7)
            self.assertNotEqual(report['status'], 'unknown')
            self.assertEqual(report['certified'], bool(positive))
            checker = verify_hybrid_cascade if positive else verify_hybrid_rejection
            self.assertTrue(checker(report, rows, gamma))


if __name__ == '__main__':
    unittest.main()
