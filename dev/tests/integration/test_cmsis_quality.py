"""Q31 stage selection, deployment identity and post-verification quality."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, measure_cmsis_quality
from dexted_dsp.io.cli import main
from dexted_dsp.runtime.fixed_point import replay_scalar_df1
from dexted_dsp.runtime.quality import _measured_stream

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT/'examples/cmsis-realtime'
PIN = '36646e2329302175251e68339c95f5d7881c851749e07085e8e83c631d473dc0'


class DeploymentQuality(unittest.TestCase):
    def test_stage_strategies_and_pinning(self):
        rows = [(.125, 0, 0, -.75, .125), (.25, 0, 0, -.25, .0625)]

        def export(**options):
            return export_cmsis_c_header(rows, diagnostics=False, **options)

        fixed = export(optimize_stages=False)
        self.assertTrue(fixed.deployment_approved)
        default = export_cmsis_c_header(rows)
        self.assertIsNone(default.peak_upper_db)
        self.assertEqual(default.deployment_bundle, fixed.deployment_bundle)
        self.assertEqual(export().stage_order, (0, 1))
        self.assertEqual(export(stage_strategy='radius').stage_order, (1, 0))
        self.assertEqual(export(expected_coefficients_sha256=fixed.coefficients_sha256).deployment_bundle,
                         fixed.deployment_bundle)
        for bad in (dict(stage_strategy='radius', expected_coefficients_sha256=fixed.coefficients_sha256),
                    dict(stage_strategy='peak', optimize_stages=False), dict(stage_strategy='other'),
                    dict(expected_coefficients_sha256='0'*64)):
            with self.assertRaises(ValueError):
                export(**bad)

    def test_floor_stream_agrees_with_sample_interpreter_and_witness(self):
        for fmt in ('q31', 'q15'):
            policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', max_input=.5)
            reference = [(.125, 0, 0, -.75, 0)]
            candidate = export_cmsis_c_header(reference, fmt=fmt, deployment_policy=policy, diagnostics=False)
            taps = candidate.raw_coefficients
            samples, period = _measured_stream(taps, 0, policy, [-24], 512)
            self.assertEqual((samples[-1], period), (-3, 1))
            self.assertEqual(tuple(samples), replay_scalar_df1(taps, 0, [-24]+[0]*512, policy).samples)
            active = [0, 35, -24, 123, -952]*17
            two = [*taps, *taps]
            samples, _ = _measured_stream(two, 0, policy, active, 330)
            self.assertEqual(tuple(samples), replay_scalar_df1(two, 0, active+[0]*330, policy).samples)
            report = measure_cmsis_quality(candidate.deployment_bundle, policy, reference, samples=512, points=32)
            self.assertEqual(report['response']['max_error_db'], 0)
            self.assertGreater(report['snr_ac']['db'], report['snr']['db'])
            self.assertIsNone(report['quality_passed'])

    def test_silence_and_invalid_arguments(self):
        reference = [(.5, 0, 0, 0, 0)]
        result = export_cmsis_c_header(reference, fmt='q31', diagnostics=False)

        def measure(**options):
            return measure_cmsis_quality(result.deployment_bundle, result.deployment_policy, reference, **options)

        quiet = measure(samples=64, points=2, max_silence_dbfs=-200)
        self.assertTrue(quiet['quality_passed'])
        self.assertEqual(quiet['silence']['peak_lsb'], 0)
        self.assertIsNone(quiet['silence']['nonzero_state_period'])
        self.assertIsNone(quiet['silence']['rms_dbfs'])
        json.dumps(quiet, allow_nan=False)
        for bad in (dict(samples=0), dict(points=1), dict(expected_coefficients_sha256='a'*64),
                    dict(max_response_error_db=float('nan')), dict(samples=800000)):
            with self.assertRaises(ValueError):
                measure(**bad)

    def test_cli_gate_and_failed_reverification_keep_bundle(self):
        def invoke(*args):
            buf = StringIO()
            with redirect_stdout(buf), redirect_stderr(buf):
                status = main(list(map(str, args)))
            return status, json.loads(buf.getvalue())

        with TemporaryDirectory() as tmp:
            bundle = Path(tmp)/'deployment.json'
            policy = EXAMPLE/'policy.json'
            source = EXAMPLE/'preset.txt'
            export = ('export-cmsis', source, '--policy', policy, '--manifest', bundle)
            pin = '--expected-coefficients-sha256'
            self.assertEqual(invoke(*export, pin, PIN)[0], 0)
            original = bundle.read_bytes()
            self.assertEqual(invoke(*export, pin, '0'*64)[0], 2)
            self.assertEqual(bundle.read_bytes(), original)
            check = ('measure-quality', bundle, '--policy', policy, '--reference', source,
                     pin, PIN, '--samples', 1000, '--points', 256)
            code, good = invoke(*check, '--max-response-error-db', '0.2')
            self.assertEqual(code, 0, good)
            self.assertTrue(good['quality_passed'])
            code, poor = invoke(*check, '--min-snr-db', '300')
            self.assertEqual(code, 1)
            self.assertIn('snr', poor['failed_metrics'])
            with patch('dexted_dsp.runtime.quality.verify_cmsis_deployment', side_effect=MemoryError):
                self.assertEqual(invoke(*check)[0], 3)
            bundle.write_bytes(original+b' ')
            self.assertEqual(invoke(*check)[0], 2)
