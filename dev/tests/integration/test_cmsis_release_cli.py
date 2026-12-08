from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import export_cmsis_c_header
from dexted_dsp.io.cli import main

EXAMPLE = Path(__file__).resolve().parents[3] / 'examples' / 'cmsis-scalar-release'


class CmsisCloseoutCliTests(unittest.TestCase):
    def invoke(self, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main([str(arg) for arg in args])
        return status, json.loads(stdout.getvalue())

    def test_installed_workflow_with_external_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, header = (Path(directory) / name for name in ('release.json', 'release.h'))
            policy = EXAMPLE / 'policy.json'
            status, export = self.invoke('export-cmsis', EXAMPLE / 'preset.json',
                                         '--policy', policy, '--manifest', manifest)
            self.assertEqual(status, 0)
            self.assertEqual(export['decision'], 'deployment_approved')
            self.assertIsNone(export['peak_upper_db'])
            expected = (EXAMPLE / 'expected-coefficients.sha256').read_text().strip()
            status, result = self.invoke('verify-deployment', manifest, '--policy', policy,
                                         '--expected-coefficients-sha256', expected, '--output', header)
            self.assertEqual(status, 0)
            self.assertTrue(result['deployment_approved'])
            status, result = self.invoke('verify-deployment', manifest, '--policy', policy,
                                         '--expected-coefficients-sha256', '0' * 64, '--output', header)
            self.assertEqual(status, 2)
            self.assertFalse(result['deployment_approved'])
            self.assertIn(expected.encode(), header.read_bytes())

    def test_diagnostic_mode_does_not_change_strict_bundle(self):
        sos = [(0.25, 0.0625, 0, -0.25, 0)]
        fast = export_cmsis_c_header(sos, diagnostics=False)
        full = export_cmsis_c_header(sos)
        self.assertTrue(fast.deployment_approved)
        self.assertEqual(fast.deployment_bundle, full.deployment_bundle)
        self.assertIsNone(fast.peak_upper_db)
        self.assertIsNotNone(full.peak_upper_db)

    def test_witnessed_overflow_is_reported_separately(self):
        sos = [(-.54, .9, 0., -.6, 0.)]
        result = export_cmsis_c_header(sos, fmt='q15', diagnostics=False)
        self.assertEqual(result.verification_status, 'wcpg_overflow_risk')
        self.assertEqual(result.decision, 'constraint_violated')
        self.assertEqual(result.hardware_witness['position'], 'output_register')
        self.assertFalse(result.deployment_approved)


if __name__ == '__main__':
    unittest.main()
