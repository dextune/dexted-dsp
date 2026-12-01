"""F02: caller-bound, reusable factorized certificate consumer."""
import copy
from dataclasses import FrozenInstanceError
import math
import unittest

from dexted_dsp import Biquad, prepare_factor_verifier
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.verify_hybrid import verify_hybrid_cascade


def rows(n, precision='float64'):
    return [Biquad.from_coefficients([.25, .0625, -.125, .125, .25],
                                     precision=precision)]*n


class PreparedFactorVerifierTests(unittest.TestCase):
    def test_sweep_and_frozen_snapshot(self):
        for precision in ('float32', 'float64'):
            for n in (2, 4, 8, 16, 32):
                original = rows(n, precision)
                prepared = prepare_factor_verifier(iter(original), precision=precision)
                snapshot = list(original)
                original[0] = Biquad.from_coefficients([0.,0.,0.,0.,0.])
                for gamma in (1., 1.125, 1.25, 1.5, 2.):
                    proof = certify_hybrid_cascade(snapshot, gamma, precision=precision)
                    self.assertEqual(proof['proof']['kind'], 'factorized')
                    self.assertTrue(verify_hybrid_cascade(proof, snapshot, gamma, precision=precision))
                    self.assertTrue(prepared.verify(proof, gamma))
                    self.assertFalse(prepared.verify(proof, math.nextafter(gamma, 0.)))
                    wrong = certify_hybrid_cascade(original, gamma, precision=precision)
                    self.assertFalse(prepared.verify(wrong, gamma))
                with self.assertRaises(FrozenInstanceError):
                    prepared.precision = 'float64'

    def test_shape_and_binding_tampering(self):
        original = rows(2)
        prepared = prepare_factor_verifier(original)
        proof = certify_hybrid_cascade(original)
        self.assertTrue(prepared.verify(proof))
        for key, value in [
            ('strict', False), ('certified', 1), ('denominator_stable', 1),
            ('degree', 0), ('status', 'unknown'), ('precision', 'float32'),
            ('input_digest', '0'*64), ('scope', 'runtime'),
            ('method', 'fake'), ('schema', 'dexted-dsp/cascade/v1'),
            ('proof', {'kind': 'factorized', 'forged': True}),
            ('resources', {'bernstein_nodes': True}), ('reason', 1),
        ]:
            bad = copy.deepcopy(proof)
            bad[key] = value
            self.assertFalse(prepared.verify(bad), key)
            self.assertFalse(verify_hybrid_cascade(bad, original), key)
        bad = copy.deepcopy(proof)
        bad['sections_hex'][0][0] = '-0x0.0p+0'
        self.assertFalse(prepared.verify(bad))
        zeros = [Biquad.from_coefficients([.25, 0., 0., 0., 0.])]*2
        zero_proof = certify_hybrid_cascade(zeros)
        signed = [Biquad.from_coefficients([.25, -0., 0., 0., 0.])]*2
        self.assertFalse(prepare_factor_verifier(signed).verify(zero_proof))

    def test_strict_equality_and_budgets(self):
        original = [Biquad.from_coefficients([.5,0.,0.,0.,0.])]*2
        prepared = prepare_factor_verifier(original)
        proof = certify_hybrid_cascade(original, 1.)
        for gamma in (.25, math.nextafter(.25, 0.), math.nextafter(.25, 1.)):
            altered = copy.deepcopy(proof)
            altered['max_gain_hex'] = gamma.hex()
            self.assertEqual(prepared.verify(altered, gamma), gamma > .25)
            self.assertEqual(prepared.verify(altered, gamma),
                             verify_hybrid_cascade(altered, original, gamma))
        # Coefficient preparation fits, but the new threshold need not.
        limited = prepare_factor_verifier(original, max_integer_bits=32)
        self.assertFalse(limited.verify(proof, float('inf')))
        huge = copy.deepcopy(proof)
        huge['max_gain_hex'] = (2.**100).hex()
        self.assertFalse(limited.verify(huge, 2.**100))
        tiny = [Biquad.from_coefficients([2.**-100,0.,0.,0.,0.])]*2
        with self.assertRaises(ArithmeticError):
            prepare_factor_verifier(tiny, max_integer_bits=32)
        for bits in (True, 0, 262145):
            with self.assertRaises(ValueError):
                prepare_factor_verifier(original, max_integer_bits=bits)

    def test_invalid_and_other_proof_kinds(self):
        unstable = Biquad.from_coefficients([.5,0.,0.,0.,1.])
        for invalid in ([], [unstable], rows(33), [None]):
            with self.assertRaises(ValueError):
                prepare_factor_verifier(invalid)
        with self.assertRaises(ValueError):
            prepare_factor_verifier([Biquad.from_coefficients([.1,0.,0.,0.,0.])],
                                    precision='float32')
        with self.assertRaises(ValueError):
            prepare_factor_verifier(rows(2), precision='float16')
        seen = []
        def excess():
            while True:
                seen.append(None)
                yield rows(1)[0]
        with self.assertRaises(ValueError):
            prepare_factor_verifier(excess())
        self.assertEqual(len(seen),33)
        single = rows(1)
        proof = certify_hybrid_cascade(single)
        self.assertEqual(proof['proof']['kind'],'quadratic')
        self.assertTrue(verify_hybrid_cascade(proof,single))
        self.assertFalse(prepare_factor_verifier(single).verify(proof))
