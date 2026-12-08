"""Integration tests for cos_to_hz_enclosure, C++20 phase-delay/Hz C ABI parity,
unified certificate envelope verification, and new CLI subcommands."""
from __future__ import annotations

import ctypes
from fractions import Fraction
import json
import math
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import (
    Biquad,
    certify_fdn,
    certify_rational_sos,
    certify_tv_svf_box,
    certify_tv_svf_trajectory,
    cos_to_hz_enclosure,
    localize_peak,
    verify_serialized_certificate,
)
from dexted_dsp.io.cli import main as cli_main


def _to_json_bytes(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


_ROOT = Path(__file__).resolve().parents[3]


def _find_native_library() -> Path | None:
    candidates = [
        _ROOT / 'build' / 'Release' / 'dexted_dsp.dll',
        _ROOT / 'build' / 'dexted_dsp.dll',
        _ROOT / 'build' / 'libdexted_dsp.so',
        _ROOT / 'build' / 'libdexted_dsp.dylib',
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


class _ProofInfo(ctypes.Structure):
    _fields_ = [
        ('struct_size', ctypes.c_uint32),
        ('abi_version', ctypes.c_uint32),
        ('math_status', ctypes.c_int32),
        ('flags', ctypes.c_uint32),
        ('degree', ctypes.c_uint32),
        ('nodes', ctypes.c_uint32),
        ('max_depth', ctypes.c_uint32),
        ('reserved', ctypes.c_uint32),
        ('required_leaves', ctypes.c_uint64),
    ]


class _DyadicLeaf(ctypes.Structure):
    _fields_ = [
        ('index_hi', ctypes.c_uint64),
        ('index_lo', ctypes.c_uint64),
        ('depth', ctypes.c_uint32),
        ('reserved', ctypes.c_uint32),
    ]


class _CosineQ64(ctypes.Structure):
    _fields_ = [
        ('lo_sign', ctypes.c_int32),
        ('hi_sign', ctypes.c_int32),
        ('lo_mag_hi', ctypes.c_uint64),
        ('lo_mag_lo', ctypes.c_uint64),
        ('hi_mag_hi', ctypes.c_uint64),
        ('hi_mag_lo', ctypes.c_uint64),
    ]


class _DelayBandSpec(ctypes.Structure):
    _fields_ = [
        ('low_hz', ctypes.c_double),
        ('high_hz', ctypes.c_double),
        ('sample_rate_hz', ctypes.c_double),
        ('min_delay_samples', ctypes.c_double),
        ('max_delay_samples', ctypes.c_double),
        ('max_ripple_samples', ctypes.c_double),
        ('has_min_delay', ctypes.c_uint32),
        ('has_max_delay', ctypes.c_uint32),
        ('has_max_ripple', ctypes.c_uint32),
    ]


class _HzEnclosure(ctypes.Structure):
    _fields_ = [
        ('low_hz', ctypes.c_double),
        ('high_hz', ctypes.c_double),
        ('status', ctypes.c_int32),
    ]


class TestCosToHzEnclosure(unittest.TestCase):
    def test_boundaries_and_interior_outward_enclosure(self) -> None:
        fs = 48_000.0
        # c = 1 -> 0 Hz (DC)
        lo, hi = cos_to_hz_enclosure(1, 1, fs)
        self.assertEqual(lo, Fraction(0))
        self.assertEqual(hi, Fraction(0))

        # c = -1 -> fs/2 (Nyquist)
        lo, hi = cos_to_hz_enclosure(-1, -1, fs)
        self.assertEqual(lo, Fraction(24_000))
        self.assertEqual(hi, Fraction(24_000))

        # c = 0 -> fs/4 = 12 kHz
        lo, hi = cos_to_hz_enclosure(0, 0, fs)
        self.assertLessEqual(lo, Fraction(12_000))
        self.assertGreaterEqual(hi, Fraction(12_000))
        self.assertLess(float(hi - lo), 1e-9)

        # Interior non-dyadic resonator peak c* = 41/80:
        # Exact 30-digit value of (48000 / (2*pi)) * arccos(41/80) is 7889.26700909494712769271067117 Hz
        # (note: naive IEEE-754 math.acos * 48000 / (2*pi) drifts by ~2 ULPs to ...949).
        c_star = Fraction(41, 80)
        true_hz_exact = Fraction('7889.26700909494712769271')
        lo, hi = cos_to_hz_enclosure(c_star, c_star, fs, bisection_bits=64)
        self.assertLessEqual(Fraction(*lo.as_integer_ratio()), true_hz_exact)
        self.assertGreaterEqual(Fraction(*hi.as_integer_ratio()), true_hz_exact)
        self.assertLess(hi - lo, 1e-8)

        # Combining localize_peak + cos_to_hz_enclosure
        resonator = Biquad.from_coefficients((0.25, 0.0, 0.0, -0.8, 0.64))
        region = localize_peak(resonator, isolation_bits=32, fs=fs)
        self.assertIsNotNone(region)
        assert region is not None
        self.assertEqual(len(region.cosine_intervals), 1)
        lo_str, hi_str = region.cosine_intervals[0]
        hz_lo, hz_hi = cos_to_hz_enclosure(lo_str, hi_str, fs)
        self.assertLessEqual(Fraction(*hz_lo.as_integer_ratio()), true_hz_exact)
        self.assertGreaterEqual(Fraction(*hz_hi.as_integer_ratio()), true_hz_exact)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            cos_to_hz_enclosure(-1.5, 0.0, 48_000.0)
        with self.assertRaises(ValueError):
            cos_to_hz_enclosure(0.5, 0.2, 48_000.0)
        with self.assertRaises(ValueError):
            cos_to_hz_enclosure(0.0, 0.5, 0.0)


class TestEnvelopeAndCliRoundtrips(unittest.TestCase):
    def test_verify_serialized_certificate_new_schemas(self) -> None:
        # 1. Rational SOS
        sos_sec = [Biquad.from_coefficients((0.25, 0.0, 0.0, -0.5, 0.0))]
        rsos_cert = certify_rational_sos(sos_sec, max_gain=1.0)
        self.assertEqual(rsos_cert['status'], 'certified')
        self.assertTrue(verify_serialized_certificate(_to_json_bytes(rsos_cert), sos_sec, max_gain=1.0))
        tampered = json.loads(json.dumps(rsos_cert))
        tampered['D0'][0] = '-1'
        self.assertFalse(verify_serialized_certificate(_to_json_bytes(tampered), sos_sec, max_gain=1.0))

        # 2. FDN
        hadamard = [
            [0.5, 0.5, 0.5, 0.5],
            [0.5, -0.5, 0.5, -0.5],
            [0.5, 0.5, -0.5, -0.5],
            [0.5, -0.5, -0.5, 0.5],
        ]
        channels = [[Biquad.from_coefficients((0.25, 0.0, 0.0, -0.5, 0.0))] for _ in range(4)]
        fdn_cert = certify_fdn(hadamard, channels)
        self.assertEqual(fdn_cert['status'], 'certified')
        self.assertTrue(
            verify_serialized_certificate(_to_json_bytes(fdn_cert), channels, mixing_matrix=hadamard)
        )
        bad_fdn = json.loads(json.dumps(fdn_cert))
        bad_fdn['ldl_d'][0] = '-1'
        self.assertFalse(
            verify_serialized_certificate(_to_json_bytes(bad_fdn), channels, mixing_matrix=hadamard)
        )

        # 3. TV-SVF trajectory + box
        traj = [(0.15, 1.0), (0.20, 0.9), (0.25, 1.1), (0.18, 1.0)]
        tv_traj = certify_tv_svf_trajectory(traj, horizon=2, max_contraction=0.99)
        self.assertEqual(tv_traj['status'], 'certified')
        self.assertTrue(
            verify_serialized_certificate(
                _to_json_bytes(tv_traj), traj, horizon=2, max_contraction=0.99
            )
        )

        tv_box = certify_tv_svf_box(g_min=0.1, g_max=0.4, k_min=0.5, k_max=1.5, contraction=0.99)
        self.assertEqual(tv_box['status'], 'certified')
        self.assertTrue(
            verify_serialized_certificate(
                _to_json_bytes(tv_box),
                {'g_min': 0.1, 'g_max': 0.4, 'k_min': 0.5, 'k_max': 1.5},
                contraction=0.99,
            )
        )

    def test_cli_check_and_verify_new_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)

            # 1. check-rational-sos -> verify
            sos_in = td / 'sos.json'
            sos_cert = td / 'rsos_cert.json'
            sos_in.write_text(
                json.dumps({
                    'type': 'cascade',
                    'precision': 'float64',
                    'max_gain': 1.0,
                    'sections': [[0.25, 0.0, 0.0, -0.5, 0.0]],
                }),
                encoding='utf-8',
            )
            self.assertEqual(cli_main(['check-rational-sos', str(sos_in), '--output', str(sos_cert)]), 0)
            self.assertEqual(cli_main(['verify', str(sos_in), str(sos_cert)]), 0)

            # 2. check-fdn -> verify
            fdn_in = td / 'fdn.json'
            fdn_cert = td / 'fdn_cert.json'
            fdn_in.write_text(
                json.dumps({
                    'type': 'fdn',
                    'precision': 'float64',
                    'mixing_matrix': [[0.5, 0.5], [0.5, -0.5]],
                    'absorption_channels': [
                        [[0.25, 0.0, 0.0, -0.5, 0.0]],
                        [[0.25, 0.0, 0.0, -0.5, 0.0]],
                    ],
                }),
                encoding='utf-8',
            )
            self.assertEqual(cli_main(['check-fdn', str(fdn_in), '--output', str(fdn_cert)]), 0)
            self.assertEqual(cli_main(['verify', str(fdn_in), str(fdn_cert)]), 0)

            # 3. check-tv-svf (box) -> verify
            svf_in = td / 'svf_box.json'
            svf_cert = td / 'svf_cert.json'
            svf_in.write_text(
                json.dumps({
                    'type': 'tv_svf',
                    'mode': 'parameter_box',
                    'g_min': 0.1,
                    'g_max': 0.4,
                    'k_min': 0.5,
                    'k_max': 1.5,
                    'contraction': 0.99,
                }),
                encoding='utf-8',
            )
            self.assertEqual(cli_main(['check-tv-svf', str(svf_in), '--output', str(svf_cert)]), 0)
            self.assertEqual(cli_main(['verify', str(svf_in), str(svf_cert)]), 0)

            # 4. export-cmsis --verify-wcpg fail-closed then pass
            ap_in = td / 'allpass.json'
            hdr_blocked = td / 'blocked.h'
            hdr_pass = td / 'passed.h'
            ap_in.write_text(
                json.dumps({
                    'type': 'cascade',
                    'precision': 'float64',
                    'max_gain': 1.0,
                    'sections': [[-0.54, 0.9, 0.0, -0.6, 0.0]],
                }),
                encoding='utf-8',
            )
            rc_blocked = cli_main([
                'export-cmsis', str(ap_in), '--fmt', 'q15', '--symbol', 'ap_cli',
                '--verify-wcpg', '--wcpg-max-input', '1.0', '--output', str(hdr_blocked),
            ])
            self.assertEqual(rc_blocked, 1)
            self.assertFalse(hdr_blocked.exists())

            rc_pass = cli_main([
                'export-cmsis', str(ap_in), '--fmt', 'q15', '--symbol', 'ap_cli',
                '--verify-wcpg', '--wcpg-max-input', '0.4', '--output', str(hdr_pass),
            ])
            self.assertEqual(rc_pass, 0)
            self.assertTrue(hdr_pass.is_file())
            self.assertIn('#define AP_CLI_WCPG_VERIFIED (1)', hdr_pass.read_text(encoding='utf-8'))

    def test_advanced_namespace_and_backwards_compat(self) -> None:
        import dexted_dsp
        from dexted_dsp import advanced

        self.assertIs(dexted_dsp.advanced, advanced)
        for sym in (
            'check_phase_delay',
            'check_minimum_phase',
            'check_wcpg',
            'synthesize_fixed_point_witness',
            'check_fdn',
            'check_tv_svf_box',
            'check_tv_svf_trajectory',
            'check_rational_sos',
            'cos_to_hz_enclosure',
            'localize_peak',
        ):
            self.assertIs(getattr(advanced, sym), getattr(dexted_dsp, sym))
            self.assertIn(sym, advanced.__all__)
        for core_sym in (
            'check_filter',
            'check_mask',
            'pair_and_scale_sos',
            'analyze_fixed_point',
            'export_cmsis_c_header',
            'compute_headroom',
            'advanced',
        ):
            self.assertIn(core_sym, dexted_dsp.__all__)


class TestNativePhaseDelayAndHzParity(unittest.TestCase):
    def test_native_hz_and_delay_proof_roundtrip(self) -> None:
        lib_path = _find_native_library()
        if lib_path is None:
            self.skipTest('Native dexted_dsp shared library not built in build/')

        lib = ctypes.CDLL(str(lib_path))

        # 1. dexted_dsp_cos_to_hz_enclosure parity
        fn_cos_hz = lib.dexted_dsp_cos_to_hz_enclosure
        fn_cos_hz.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.POINTER(_HzEnclosure)]
        fn_cos_hz.restype = ctypes.c_int

        enc = _HzEnclosure()
        fs = 48_000.0
        c_val = 41.0 / 80.0
        rc = fn_cos_hz(c_val, c_val, fs, ctypes.byref(enc))
        self.assertEqual(rc, 1)
        self.assertEqual(enc.status, 1)
        true_hz_exact = Fraction('7889.26700909494712769271')
        self.assertLessEqual(Fraction(*enc.low_hz.as_integer_ratio()), true_hz_exact)
        self.assertGreaterEqual(Fraction(*enc.high_hz.as_integer_ratio()), true_hz_exact)

        py_lo, py_hi = cos_to_hz_enclosure(c_val, c_val, fs)
        # Native and Python outward intervals must overlap around true_hz_exact
        self.assertLessEqual(enc.low_hz, py_hi)
        self.assertGreaterEqual(enc.high_hz, py_lo)

        # 2. dexted_dsp_biquad_peak_hz_f64
        fn_peak_hz = lib.dexted_dsp_biquad_peak_hz_f64
        fn_peak_hz.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_double,
            ctypes.c_uint,
            ctypes.POINTER(_HzEnclosure),
        ]
        fn_peak_hz.restype = ctypes.c_int
        coeffs = (ctypes.c_double * 5)(0.25, 0.0, 0.0, -0.8, 0.64)
        peak_enc = _HzEnclosure()
        rc_peak = fn_peak_hz(coeffs, fs, 24, ctypes.byref(peak_enc))
        self.assertEqual(rc_peak, 1)
        self.assertLessEqual(Fraction(*peak_enc.low_hz.as_integer_ratio()), true_hz_exact)
        self.assertGreaterEqual(Fraction(*peak_enc.high_hz.as_integer_ratio()), true_hz_exact)

        # 3. dexted_dsp_delay_band_proof_f64 -> dexted_dsp_verify_delay_band_cover_f64
        fn_proof = lib.dexted_dsp_delay_band_proof_f64
        fn_proof.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_size_t,
            ctypes.POINTER(_DelayBandSpec),
            ctypes.c_uint,
            ctypes.c_size_t,
            ctypes.POINTER(_ProofInfo),
            ctypes.POINTER(_CosineQ64),
            ctypes.POINTER(_DyadicLeaf),
            ctypes.c_size_t,
        ]
        fn_proof.restype = ctypes.c_int

        fn_verify = lib.dexted_dsp_verify_delay_band_cover_f64
        fn_verify.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_size_t,
            ctypes.POINTER(_DelayBandSpec),
            ctypes.POINTER(_CosineQ64),
            ctypes.POINTER(_DyadicLeaf),
            ctypes.c_size_t,
            ctypes.c_size_t,
        ]
        fn_verify.restype = ctypes.c_int

        butter = (ctypes.c_double * 5)(
            0.04953299635725993,
            0.09906599271451986,
            0.04953299635725993,
            -1.3072850288491234,
            0.5054170142781631,
        )
        spec = _DelayBandSpec(0.0, 3000.0, fs, 1.0, 6.0, 2.0, 1, 1, 1)
        info = _ProofInfo()
        info.struct_size = ctypes.sizeof(_ProofInfo)
        info.abi_version = 1
        bracket = _CosineQ64()
        leaves = (_DyadicLeaf * 512)()
        rc_p = fn_proof(butter, 1, ctypes.byref(spec), 24, 1024, ctypes.byref(info), ctypes.byref(bracket), leaves, 512)
        self.assertEqual(rc_p, 1)
        self.assertGreater(info.required_leaves, 0)

        rc_v = fn_verify(butter, 1, ctypes.byref(spec), ctypes.byref(bracket), leaves, info.required_leaves, 100_000)
        self.assertEqual(rc_v, 1)

        # Tamper with max_delay_samples to an impossible bound -> consumer must reject
        bad_spec = _DelayBandSpec(0.0, 3000.0, fs, 1.0, 1.1, 2.0, 1, 1, 1)
        rc_bad = fn_verify(butter, 1, ctypes.byref(bad_spec), ctypes.byref(bracket), leaves, info.required_leaves, 100_000)
        self.assertEqual(rc_bad, 0)


if __name__ == '__main__':
    unittest.main()
