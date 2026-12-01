"""Portable native v1 certificates, canonical bytes and independent consumers."""
import copy
import json
import math
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad, parse_certificate_json, verify_cascade
from dexted_dsp.native import NativeCascade, NativeCascadeVerifier

LIBRARY = os.environ.get('DEXTED_DSP_NATIVE_LIBRARY')


@unittest.skipUnless(LIBRARY, 'set DEXTED_DSP_NATIVE_LIBRARY to test a built shared library')
class NativeProof(unittest.TestCase):
    def test_f32_and_f64_export_are_valid_legacy_proofs(self):
        for precision in ('float32', 'float64'):
            engine = NativeCascade(Path(LIBRARY).resolve(), precision=precision)
            checker = NativeCascadeVerifier(Path(LIBRARY).resolve(), precision=precision)
            for values, gamma in [([.5, 0, 0, 0, 0], 1.),
                                  ([.1, -.05, 0, -.2, .01], 1.),
                                  ([2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375], 1.)]:
                rows = [Biquad.from_coefficients(values, precision=precision)]
                payload = engine.certify_bytes(rows, gamma)
                proof = parse_certificate_json(payload)
                self.assertTrue(proof['certified'])
                self.assertTrue(checker.verify(proof, rows, gamma))
                self.assertTrue(verify_cascade(proof, rows, gamma))
                self.assertEqual(payload, json.dumps(proof, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())
                self.assertEqual(payload, engine.certify_bytes(rows, gamma))

    def test_capacity_retry_keeps_same_input_snapshot(self):
        rows = [Biquad.from_coefficients([2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375])]
        engine = NativeCascade(Path(LIBRARY).resolve(), precision='float64')
        ordinary = engine.certify_bytes(rows)
        with patch('dexted_dsp.native._NATIVE_INLINE_LEAVES', 1):
            retried = engine.certify_bytes(iter(rows))
        self.assertEqual(ordinary, retried)
        self.assertTrue(verify_cascade(json.loads(retried), rows))

    def test_does_not_call_python_producer(self):
        rows = [Biquad.from_coefficients([.5, 0, 0, 0, 0])]
        engine = NativeCascade(Path(LIBRARY).resolve(), precision='float64')
        with patch('dexted_dsp.cascade.certify_cascade', side_effect=AssertionError('Python producer called')), \
             patch('dexted_dsp.cascade.gap_polynomial', side_effect=AssertionError('Python producer called')):
            proof = engine.certify(rows)
        self.assertTrue(verify_cascade(proof, rows))

    def test_failure_and_unknown_never_export_partial_covers(self):
        engine = NativeCascade(Path(LIBRARY).resolve(), precision='float64')
        cases = [([1, 0, 0, 0, 0], {}, 'condition_failed'),
                 ([1, -2, 1, -2, 1], {}, 'denominator_not_schur'),
                 ([2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375], {'max_depth': 0}, 'unknown')]
        for values, kwargs, status in cases:
            rows = [Biquad.from_coefficients(values)]
            proof = engine.certify(rows, **kwargs)
            self.assertEqual(proof['status'], status)
            self.assertFalse(proof['certified'])
            self.assertNotIn('cover', proof)
            self.assertFalse(verify_cascade(proof, rows))

    def test_extreme_scales_and_binding(self):
        engine = NativeCascade(Path(LIBRARY).resolve(), precision='float64')
        checker = NativeCascadeVerifier(Path(LIBRARY).resolve())
        tiny = math.ulp(0.)
        for values, gamma in [([tiny, 0, 0, 0, 0], 2*tiny),
                              ([.5, -0., 0, 0, 0], float.fromhex('0x1.fffffffffffffp+1023'))]:
            rows = [Biquad.from_coefficients(values)]
            proof = engine.certify(rows, gamma)
            self.assertTrue(checker.verify(proof, rows, gamma))
            self.assertTrue(verify_cascade(proof, rows, gamma))
            changed = copy.deepcopy(proof)
            changed['max_gain_hex'] = float(gamma*.5).hex()
            self.assertFalse(checker.verify(changed, rows, gamma))
        rows = [Biquad.from_coefficients([.5, 0, 0, 0, 0])] * 32
        self.assertTrue(verify_cascade(engine.certify(rows), rows))

    def test_caps_and_precision_errors(self):
        engine = NativeCascade(Path(LIBRARY).resolve())
        with self.assertRaises(ValueError):
            engine.certify([Biquad.from_coefficients([.1, 0, 0, 0, 0])])
        rows = [Biquad.from_coefficients([.5, 0, 0, 0, 0])]
        for kwargs in [{'max_depth': True}, {'max_depth': 129}, {'max_nodes': 0}, {'max_nodes': 100001}]:
            with self.assertRaises(ValueError):
                engine.certify(rows, **kwargs)
        for cap in (0, 1, True, 4_194_305):
            with self.assertRaises(ValueError):
                engine.certify_bytes(rows, max_proof_bytes=cap)


if __name__ == '__main__':
    unittest.main()
