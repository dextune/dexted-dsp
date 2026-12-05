"""Cross-language Python <-> C++20 verification tests for 1..64 section partitioned proofs and peak bounds."""
from __future__ import annotations

import os
from pathlib import Path
import unittest

from dexted_dsp import (
    Biquad,
    bound_peak_gain,
    bound_sos_peak_gain,
    certify_partitioned_cascade,
    parse_autoeq_txt,
    verify_partitioned_cascade,
)
from dexted_dsp.runtime.native import (
    NativePartitionedCascade,
    NativePartitionedVerifier,
    NativePeakBounder,
)

ROOT = Path(__file__).resolve().parents[3]


def _find_native_lib() -> Path | None:
    env = os.environ.get('DEXTED_DSP_LIBRARY')
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    candidates = [
        ROOT / 'build' / 'Release' / 'dexted_dsp.dll',
        ROOT / 'build' / 'libdexted_dsp.so',
        ROOT / 'build' / 'libdexted_dsp.dylib',
        ROOT / 'build-cpp' / 'Release' / 'dexted_dsp.dll',
        ROOT / 'build-cpp' / 'libdexted_dsp.so',
        ROOT / 'build-cpp' / 'libdexted_dsp.dylib',
    ]
    for c in candidates:
        if c.is_file():
            return c.resolve()
    return None


class NativePartitionedAndPeakTests(unittest.TestCase):
    def test_cross_language_48_section_proof_and_peak_parity(self):
        lib = _find_native_lib()
        if lib is None:
            self.skipTest('native library not built; set DEXTED_DSP_LIBRARY or build ./build')

        rew48 = (ROOT / 'examples' / 'high-order-room-eq' / 'room_crossover_48_rew.txt').read_text(encoding='utf-8')
        parsed = parse_autoeq_txt(rew48, sample_rate_hz=48000.0, precision='float64')
        self.assertEqual(len(parsed.sections), 48)

        nat_prod = NativePartitionedCascade(lib, precision='float64')
        nat_ver = NativePartitionedVerifier(lib, precision='float64')
        nat_peak = NativePeakBounder(lib, precision='float64')

        # 1. C++ producer -> Python independent verifier + C++ independent verifier
        cpp_cert = nat_prod.certify(parsed.sections, max_gain=1.0)
        self.assertEqual(cpp_cert['status'], 'certified')
        self.assertTrue(verify_partitioned_cascade(cpp_cert, parsed.sections, max_gain=1.0, precision='float64'))
        self.assertTrue(nat_ver.verify(cpp_cert, parsed.sections, max_gain=1.0))

        # 2. Python producer -> C++ independent verifier
        py_cert = certify_partitioned_cascade(parsed.sections, max_gain=1.0, precision='float64')
        self.assertTrue(nat_ver.verify(py_cert, parsed.sections, max_gain=1.0))
        self.assertFalse(nat_ver.verify(py_cert, parsed.sections, max_gain=0.9))

        # 3. Peak-gain bounds parity on single biquad and 48-section cascade
        hidden = Biquad.from_coefficients([1.0, 0.0, 0.0, 0.0, 0.5], precision='float64')
        nb_bq = nat_peak.bound_biquad(hidden, precision_bits=24)
        py_bq = bound_peak_gain(hidden, precision_bits=24)
        self.assertIsNotNone(nb_bq)
        self.assertLessEqual(nb_bq['lower_bound'], 2.0)
        self.assertGreaterEqual(nb_bq['upper_bound'], 2.0)
        self.assertAlmostEqual(nb_bq['upper_bound'], py_bq.upper_bound, places=5)

        nb_48 = nat_peak.bound_cascade(parsed.sections, precision_bits=12)
        py_48 = bound_sos_peak_gain(parsed.sections, precision_bits=12)
        self.assertIsNotNone(nb_48)
        self.assertAlmostEqual(nb_48['upper_bound'], py_48.upper_bound, places=3)


if __name__ == '__main__':
    unittest.main()
