"""Native independent rational cover consumer and metadata binding regressions."""
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad, certify_cascade, verify_cascade
from dexted_dsp.native import NativeCascadeVerifier

LIBRARY = os.environ.get('DEXTED_DSP_NATIVE_LIBRARY')


@unittest.skipUnless(LIBRARY, 'set DEXTED_DSP_NATIVE_LIBRARY to test a built shared library')
class NativeVerifier(unittest.TestCase):
    def setUp(self):
        self.native = NativeCascadeVerifier(Path(LIBRARY).resolve())
        self.rows = (Biquad.from_coefficients([2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375]),)
        self.proof = certify_cascade(self.rows)
        self.assertTrue(self.proof['certified'])

    def test_independently_reconstructs_valid_cover(self):
        self.assertTrue(verify_cascade(self.proof, self.rows))
        self.assertTrue(self.native.verify(self.proof, self.rows))
        self.proof['cover'].reverse()
        self.assertTrue(self.native.verify(self.proof, self.rows))
        with patch('dexted_dsp.cascade.gap_polynomial', side_effect=AssertionError('producer called')), \
             patch('dexted_dsp.cascade.to_bernstein_scaled', side_effect=AssertionError('producer called')), \
             patch('dexted_dsp.reference.polynomial', side_effect=AssertionError('Python oracle called')):
            self.assertTrue(self.native.verify(self.proof, self.rows))

    def test_binding_and_strict_equality(self):
        self.assertFalse(self.native.verify(self.proof, self.rows, 2.))
        changed = [Biquad.from_coefficients([.25, 0, 0, 0, 0])]
        self.assertFalse(self.native.verify(self.proof, changed))
        for field, value in [('method', 'future'), ('schema', 'dexted-dsp/cascade/v9'),
                             ('degree', True), ('degree', 1), ('strict', 1),
                             ('certified', 1), ('max_depth', 129), ('nodes', 0),
                             ('scope', 'time-varying runtime-roundoff-safe'), ('scope', None)]:
            bad = copy.deepcopy(self.proof)
            bad[field] = value
            self.assertFalse(self.native.verify(bad, self.rows), field)

    def test_missing_scope_is_rejected(self):
        self.proof.pop('scope')
        self.assertFalse(self.native.verify(self.proof, self.rows))

    def test_invalid_covers(self):
        for cover in [[], [[0, 0]], [[0, 1]], [[0, 0], [0, 0]], [[1, 1], [1, 1]],
                      [[0, 1], [1, 2]], [[1 << 900000, 0]], [[0, 129]], [[True, 0]]]:
            bad = copy.deepcopy(self.proof)
            bad['cover'] = cover
            self.assertFalse(self.native.verify(bad, self.rows))

    def test_resource_failure_is_not_acceptance(self):
        for budget in [0, 1, True, 20000001]:
            self.assertFalse(self.native.verify(self.proof, self.rows, max_operations=budget))
        self.assertTrue(self.native.verify(self.proof, self.rows, max_operations=2_000_000))
        for code in [-3, -2, -1, 0, 2, 99]:
            self.native._call = lambda *_args, code=code: code
            self.assertFalse(self.native.verify(self.proof, self.rows))

    def test_f32_and_f64_native_consumers(self):
        for precision in ('float32', 'float64'):
            engine = NativeCascadeVerifier(Path(LIBRARY).resolve(), precision=precision)
            self.assertTrue(engine.verify(self.proof, self.rows))
        row = Biquad.from_coefficients([.1, 0, 0, 0, 0])
        proof = certify_cascade([row])
        self.assertFalse(NativeCascadeVerifier(Path(LIBRARY).resolve(), precision='float32').verify(proof, [row]))
        self.assertTrue(self.native.verify(proof, [row]))

    def test_zero_sign_binding(self):
        row = Biquad.from_coefficients([.5, -0., 0, 0, 0])
        proof = certify_cascade([row])
        different = Biquad.from_coefficients([.5, 0., 0, 0, 0])
        self.assertFalse(self.native.verify(proof, [different]))
        self.assertTrue(self.native.verify(proof, [row]))


if __name__ == '__main__':
    unittest.main()
