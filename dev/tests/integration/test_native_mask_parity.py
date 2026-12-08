"""Bidirectional Python <-> C++20 cross-language verification tests for `dexted-dsp/mask/v1`."""
from __future__ import annotations

import json
import os
from pathlib import Path
import unittest

from dexted_dsp import BandSpec, certify_mask, verify_mask_certificate
from dexted_dsp.runtime.native import NativeMaskCertifier, NativeMaskVerifier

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


class NativeMaskParityTests(unittest.TestCase):
    def test_bidirectional_python_cpp_mask_v1_verification(self):
        lib = _find_native_lib()
        if lib is None:
            self.skipTest('native library not built; set DEXTED_DSP_LIBRARY or build ./build')

        ellip8_path = ROOT / 'examples' / 'filter-mask-verification' / 'elliptic8_48k_sos.json'
        sections = json.loads(ellip8_path.read_text(encoding='utf-8'))['sections']
        bands = [
            BandSpec.from_db(0.0, 4000.0, min_db=-0.5, max_db=0.05, label='passband'),
            BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label='stopband'),
        ]

        nat_prod = NativeMaskCertifier(lib, precision='float64')
        nat_ver = NativeMaskVerifier(lib, precision='float64')

        # 1. C++20 Producer -> Python Independent Consumer + C++20 Independent Consumer
        cpp_cert = nat_prod.certify(sections, bands, sample_rate_hz=48000.0)
        self.assertEqual(cpp_cert['status'], 'certified')
        self.assertTrue(verify_mask_certificate(cpp_cert, sections, bands, sample_rate_hz=48000.0))
        self.assertTrue(nat_ver.verify(cpp_cert, sections, bands, sample_rate_hz=48000.0))

        # 2. Python Producer -> C++20 Independent Consumer
        py_cert = certify_mask(sections, bands, sample_rate_hz=48000.0)
        self.assertEqual(py_cert['status'], 'certified')
        self.assertTrue(nat_ver.verify(py_cert, sections, bands, sample_rate_hz=48000.0))

        # 3. Sample-rate mismatch rejected by C++20 consumer
        self.assertFalse(nat_ver.verify(py_cert, sections, bands, sample_rate_hz=44100.0))


if __name__ == '__main__':
    unittest.main()
