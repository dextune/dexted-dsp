"""Explicit binary32/binary64 ABI tests, enabled by DEXTED_DSP_NATIVE_LIBRARY."""
import ctypes
import math
import os
from pathlib import Path
import unittest

from dexted_dsp import Biquad, certify_cascade
from dexted_dsp.native import NativeBiquad, NativeCascade
from dexted_dsp.reference import reference_decision

LIBRARY = os.environ.get('DEXTED_DSP_NATIVE_LIBRARY')


@unittest.skipUnless(LIBRARY, 'set DEXTED_DSP_NATIVE_LIBRARY to test a built shared library')
class NativePrecision(unittest.TestCase):
    def test_exact_f64_representations(self):
        native = NativeBiquad(Path(LIBRARY).resolve(), precision='float64')
        tiny = math.ulp(0.0)
        for row, gamma in [
            ([.1, 0, 0, 0, 0], 1),
            ([tiny, 0, 0, 0, 0], tiny),
            ([tiny, 0, 0, 0, 0], 2*tiny),
            ([0, 0, 0, 0, math.nextafter(1., 0.)], tiny),
            ([1, 0, 0, 0, 0], math.nextafter(1., math.inf)),
            ([1, 0, 0, 0, 0], 1.),
            ([float.fromhex('0x1.fffffffffffffp+1023'), 0, 0, 0, 0], 1.),
        ]:
            with self.subTest(row=row, gamma=gamma):
                section = Biquad.from_coefficients(row)
                self.assertEqual(native.certify(section, gamma), reference_decision(section, gamma))

    def test_precision_requires_explicit_choice(self):
        path = Path(LIBRARY).resolve()
        section = Biquad.from_coefficients([.1, 0, 0, 0, 0])
        with self.assertRaises(ValueError):
            NativeBiquad(path).certify(section)
        with self.assertRaises(ValueError):
            NativeCascade(path).check([section])
        self.assertTrue(NativeBiquad(path, precision='float64').certify(section))
        self.assertEqual(NativeCascade(path, precision='float64').check([section]), 'certified')
        for constructor in [NativeBiquad, NativeCascade]:
            with self.assertRaises(ValueError):
                constructor(path, precision='float16')

    def test_cascade_f64_budget_and_binding(self):
        native = NativeCascade(Path(LIBRARY).resolve(), precision='float64')
        section = Biquad.from_coefficients([2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375])
        self.assertEqual(native.check([section], max_depth=0), 'unknown')
        self.assertEqual(native.check([section]), 'certified')
        self.assertTrue(certify_cascade([section])['certified'])
        for kwargs in [{'max_depth': True}, {'max_nodes': 0}, {'max_nodes': 100001}]:
            with self.assertRaises(ValueError):
                native.check([section], **kwargs)

    def test_invalid_tail_precedes_stability_rejection(self):
        library = ctypes.CDLL(str(Path(LIBRARY).resolve()))
        for suffix, ctype in [('f32', ctypes.c_float), ('f64', ctypes.c_double)]:
            call = getattr(library, 'dexted_dsp_cascade_' + suffix)
            call.argtypes = [ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double, ctypes.c_uint, ctypes.c_size_t]
            call.restype = ctypes.c_int
            packed = (ctype*10)(1, 0, 0, 0, 1, math.nan, 0, 0, 0, 0)
            self.assertEqual(call(packed, 2, 1., 48, 20000), -1)

    def test_signed_zero_preserved(self):
        for precision in ['float32', 'float64']:
            section = Biquad.from_coefficients([.5, -0., 0, -0., 0], precision=precision)
            native = NativeBiquad(Path(LIBRARY).resolve(), precision=precision)
            self.assertTrue(native.certify(section))
            self.assertEqual(section.hex_coefficients()[1], '-0x0.0p+0')


if __name__ == '__main__':
    unittest.main()
