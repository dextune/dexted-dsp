"""Cross-check the CLI, local composite action and both fixed-point quantizers."""
from contextlib import redirect_stdout, redirect_stderr
from fractions import Fraction
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from dexted_dsp import CmsisDeploymentPolicy, analyze_fixed_point, export_cmsis_c_header
from dexted_dsp.io.cli import main
from dexted_dsp.runtime.fixed_point import replay_scalar_df1

ROOT = Path(__file__).resolve().parents[3]


class ReleaseContract(unittest.TestCase):
    def invoke(self, *args):
        out = StringIO()
        with redirect_stdout(out), redirect_stderr(StringIO()):
            code = main(list(map(str, args)))
        return code, json.loads(out.getvalue()) if out.getvalue() else {}

    def test_rate_and_explicit_cap_precede_publication(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'eq.json'
            bundle = Path(tmp) / 'release.json'
            pol = Path(tmp) / 'policy.json'
            pol.write_bytes(CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar',
                                                   max_gain=2, max_input=Fraction(1, 2)).to_bytes())
            eq = {'type': 'biquad', 'coefficients': [.5, 0, 0, 0, 0]}
            path.write_text(json.dumps(eq))
            command = ('export-cmsis', path, '--manifest', bundle)
            self.assertEqual(self.invoke(*command, '--policy', pol)[0], 0)
            before = bundle.read_bytes()
            for fields in ({'sample_rate_hz': 96000}, {'max_gain': 1.0}, {'max_gain': .25}):
                path.write_text(json.dumps({**eq, **fields}))
                self.assertEqual(self.invoke(*command, '--policy', pol)[0], 2)
                self.assertEqual(bundle.read_bytes(), before)
            self.assertEqual(self.invoke('check', path)[0], 1)
            self.assertEqual(self.invoke('check', path, '--max-gain', '1')[0], 2)
            code, result = self.invoke(*command)
            self.assertEqual((code, result['max_gain'], result['deployment_approved']), (1, .25, False))
            self.assertEqual(self.invoke(*command, '--max-gain', '1')[0], 2)
            self.assertEqual(self.invoke(*command, '--max-gain', '.1')[0], 1)
            self.assertEqual(bundle.read_bytes(), before)

    def test_truncation_and_nearest_are_distinct(self):
        for fmt in ('q15', 'q31'):
            approved = export_cmsis_c_header([(.125, 0, 0, -.75, 0)], fmt=fmt, wcpg_max_input=.5)
            self.assertTrue(approved.deployment_approved)
            zero = replay_scalar_df1(approved.raw_coefficients, 0, [-24]+[0]*1000,
                                     approved.deployment_policy)
            self.assertEqual(zero.samples, (-3,)*1001)
            trunc = analyze_fixed_point(approved.quantized_sections, fmt=fmt)
            near = analyze_fixed_point(approved.quantized_sections, fmt=fmt, quantization='round')
            self.assertEqual((trunc.worst_limit_cycle_lsb, near.worst_limit_cycle_lsb), (3, 2))
            self.assertEqual(trunc.stages[0].rigorous_limit_cycle_lsb, 3)
            self.assertEqual(trunc.as_dict()['quantization'], 'truncate')
        with self.assertRaises(ValueError):
            analyze_fixed_point(approved.quantized_sections, quantization='invalid')

    @unittest.skipUnless(shutil.which('bash') and os.name == 'posix', 'requires the composite bash runner')
    def test_action_dispatches_real_modes(self):
        try:
            import yaml
        except ImportError:
            self.skipTest('PyYAML not installed')
        action = yaml.safe_load((ROOT / 'action.yml').read_text())
        step = action['runs']['steps'][-1]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'dexted-dsp'
            script.write_text('#!/bin/sh\nexec "$TEST_PYTHON" -m dexted_dsp "$@"\n')
            script.chmod(0o755)
            env = dict(os.environ, TEST_PYTHON=sys.executable, PATH=tmp+os.pathsep+os.environ['PATH'],
                       GITHUB_STEP_SUMMARY=str(root / 'summary'))
            for key, expr in step['env'].items():
                env[key] = str(action['inputs'][expr.split('inputs.')[1].split()[0]].get('default', ''))
            env.update(DEXTED_FILE=str(ROOT / 'examples/cmsis-scalar-release/preset.json'), DEXTED_SR='48000')

            def run(mode, **options):
                result = subprocess.run(['bash', '-eo', 'pipefail', '-c', step['run']],
                                        env=dict(env, DEXTED_MODE=mode, **options),
                                        capture_output=True, text=True)
                return result.returncode, result.stdout

            self.assertEqual(run('bogus')[0], 2)
            self.assertEqual(run('check-mask')[0], 2)
            self.assertEqual(run('check-phase-delay')[0], 2)
            self.assertEqual(run('check')[0], 0)
            phase_status, phase = run('check-phase-delay', DEXTED_MIN_PHASE='strict')
            self.assertEqual(phase_status, 0)
            self.assertIn('phase-delay/v1', phase)
            mask = root / 'mask.json'
            for value, status in ((1., 0), (.1, 1)):
                mask.write_text(json.dumps({'bands': [dict(low_hz=0., high_hz=20000., max_gain=value)]}))
                code, response = run('check-mask', DEXTED_MASK=str(mask))
                self.assertEqual(code, status, response)
                if not code:
                    self.assertIn('mask/v1', response)
