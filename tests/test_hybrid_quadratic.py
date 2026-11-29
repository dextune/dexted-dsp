"""Direct quadratic strictness, retained v2 witnesses and bounded consumer work."""
import copy
from fractions import Fraction
import math
import random
from types import SimpleNamespace
import unittest

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.prepared import prepare_cascade
from dexted_dsp.reference import reference_decision
from dexted_dsp.verify_hybrid import (
    _Budget, _direct_quadratic, verify_hybrid_cascade, verify_hybrid_rejection,
)


def section(values=(.5, 0., 0., 0., 0.)):
    return Biquad.from_coefficients(values)


class DirectQuadraticTests(unittest.TestCase):
    def check_both_consumers(self, row, gamma):
        expected = reference_decision(row, gamma)
        report = certify_hybrid_cascade([row], gamma, max_depth=0, max_nodes=1,
                                        max_sturm_steps=0)
        self.assertEqual(report['certified'], expected)
        self.assertEqual(report['proof']['kind'], 'quadratic')
        self.assertEqual(report['status'], 'certified' if expected else 'condition_failed')
        checker = verify_hybrid_cascade if expected else verify_hybrid_rejection
        # The exact same witness must work on both sides of the static guard.
        self.assertTrue(checker(report, [row], gamma, max_integer_bits=32_768,
                                max_sturm_steps=0))
        self.assertTrue(checker(report, [row], gamma, max_integer_bits=32_767,
                                max_sturm_steps=0))
        self.assertEqual(verify_hybrid_cascade(report, [row], gamma), expected)
        prepared = certify_hybrid_cascade(prepare_cascade([row]), gamma,
                                          max_depth=0, max_nodes=1, max_sturm_steps=0)
        self.assertEqual(prepared['proof'], report['proof'])
        self.assertEqual(prepared['degree'], report['degree'])
        self.assertTrue(checker(prepared, [row], gamma))
        return report

    def test_strict_tangency_endpoint_constant_and_affine(self):
        tangent = section([-.625, 0., .625, -.625, -.25])
        for gamma in (math.nextafter(1., 0.), 1., math.nextafter(1., 2.)):
            report = self.check_both_consumers(tangent, gamma)
            self.assertTrue(report['proof']['interior_required'])
        equality = self.check_both_consumers(tangent, 1.)
        self.assertEqual(equality['proof']['vertex_gap_sign'], 0)
        for values, gamma in [([.5, .5, 0., 0., 0.], 1.),
                              ([.25, .125, 0., 0., 0.], 1.),
                              ([1., 0., 0., 0., 0.], 1.),
                              ([0., 0., 0., 0., 0.], math.ulp(0.)),
                              ([.5, 0., 0., 0., 0.], 1.)]:
            self.check_both_consumers(section(values), gamma)

    def test_mixed_extreme_binary64_and_thresholds(self):
        largest = float.fromhex('0x1.fffffffffffffp+1023')
        tiny = math.ulp(0.)
        for values in ([largest, tiny, -largest, -.5, .25],
                       [tiny, -largest, tiny, .5, -.25],
                       [tiny, -tiny, tiny, 0., 0.],
                       [largest, -largest, largest, 0., 0.],
                       [0., 0., 0., -.5, .25]):
            for gamma in (tiny, 1., largest):
                self.check_both_consumers(section(values), gamma)
        rng = random.Random(29720261129)
        exponents = (-1073, -1022, -500, -1, 0, 1, 500, 1024)
        def value():
            return math.ldexp(.5+rng.random()/2, rng.choice(exponents))
        for _ in range(120):
            values = [rng.choice((-1., 1.))*value() for _ in range(3)]
            values += [rng.choice((-.5, 0., .5)), rng.choice((-.25, 0., .5))]
            self.check_both_consumers(section(values), value())

    def test_small_caps_and_static_work_reservation(self):
        row = section([2.**-100, 0., 0., 0., 0.])
        prepared = prepare_cascade([row])
        for inputs in ([row], prepared):
            self.assertEqual(certify_hybrid_cascade(inputs, max_integer_bits=32)['status'], 'unknown')
        report = certify_hybrid_cascade([row])
        self.assertFalse(verify_hybrid_cascade(report, [row], max_integer_bits=32))
        budget = _Budget(32_768, 63)
        self.assertIsNone(_direct_quadratic(row, 1., budget))
        self.assertEqual(budget.remaining, 63)
        budget = _Budget(32_768, 64)
        self.assertIsNotNone(_direct_quadratic(row, 1., budget))
        self.assertEqual(budget.remaining, 0)
        self.assertIsNone(_direct_quadratic(row, 1., budget))
        for values in [(Fraction(1, 2), 0., 0., 0., 0.),
                       (float('inf'), 0., 0., 0., 0.),
                       (float('nan'), 0., 0., 0., 0.)]:
            self.assertIsNone(_direct_quadratic(SimpleNamespace(coefficients=values),
                                                 1., _Budget(32_768, 64)))

    def test_existing_v2_factorized_witness_and_tampering(self):
        row = section()
        report = certify_hybrid_cascade([row])
        prior = copy.deepcopy(report)
        prior.update(proof={'kind': 'factorized'}, degree=None,
                     reason='exact whole-interval factor upper bound')
        self.assertTrue(verify_hybrid_cascade(prior, [row]))
        for key, value in [('endpoint_signs', [False, 1]),
                           ('endpoint_signs', [-1, 1]),
                           ('interior_required', 0), ('vertex_gap_sign', 1)]:
            altered = copy.deepcopy(report)
            altered['proof'][key] = value
            for cap in (32_767, 32_768):
                self.assertFalse(verify_hybrid_cascade(altered, [row], max_integer_bits=cap))
        for degree in (True, 1, 2):
            altered = copy.deepcopy(report)
            altered['degree'] = degree
            self.assertFalse(verify_hybrid_cascade(altered, [row]))
        self.assertFalse(verify_hybrid_cascade(report, [row], .5))
        changed = section([.5, -0., 0., 0., 0.])
        self.assertFalse(verify_hybrid_cascade(report, [changed]))


if __name__ == '__main__':
    unittest.main()
