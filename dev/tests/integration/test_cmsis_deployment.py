import copy
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from dexted_dsp import Biquad, CmsisDeploymentPolicy, export_cmsis_c_header, verify_cmsis_deployment
from dexted_dsp.certification.wcpg import _quantize_coeff_rows, certify_wcpg
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.cli import main
from dexted_dsp.io.cmsis_manifest import _digest
from dexted_dsp.io.formats import from_cmsis_q
from dexted_dsp.runtime.fixed_point import replay_scalar_df1


SAFE = [(.25, .0625, 0., -.25, 0.)]
CANCEL = [(.9, .855, .81, .95, .9)]
ALLPASS = [(-.54, .9, 0., -.6, 0.)]


def policy(fmt, **options):
    return CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', **options)


class CmsisDeploymentTests(unittest.TestCase):
    def test_int_min_feedback_and_off_grid(self):
        for fmt, bits in [('q15', 15), ('q31', 31)]:
            with self.subTest(fmt=fmt):
                full = 1 << bits
                raw = [full // 4, 0, 0, -full, -(full // 2)]
                if fmt == 'q15':
                    raw.insert(1, 0)
                accepted = from_cmsis_q([raw], fmt=fmt, post_shift=0)
                good = certify_wcpg(accepted, fmt=fmt, post_shift=0, prefix_samples=16)
                bad = certify_wcpg([Biquad.from_coefficients((.25, 0, 0, -1, .5))],
                                   fmt=fmt, post_shift=0, prefix_samples=16)
                self.assertTrue(good['coefficients_grid_aligned'])
                self.assertFalse(bad['coefficients_grid_aligned'])
                self.assertEqual(_quantize_coeff_rows(accepted, bits, 0)[0][3], full)
                self.assertEqual(certify_wcpg(accepted, fmt=fmt, prefix_samples=16)['post_shift'], 0)

    def test_exact_policy_and_tamper_rejection(self):
        trusted = policy('q15', max_input=Fraction(1, 2), symbol='safe')
        checked = export_cmsis_c_header(SAFE, fmt='q15', deployment_policy=trusted)
        self.assertTrue(checked.deployment_approved)
        self.assertIn('_DEPLOYMENT_APPROVED (1)', checked.header_text)
        snapshot = verify_cmsis_deployment(checked.deployment_bundle, trusted)
        self.assertEqual(snapshot.header, checked.header_text.encode())
        document = json.loads(checked.deployment_bundle)

        def injection(d):
            d['header'] += '#define UNREVIEWED_OUTPUT 1\n'
            d['digests']['header'] = _digest('header', d['header'].encode())

        edits = (
            injection, lambda d: d['input_limits'].__setitem__(1, 8192),
            lambda d: d['coefficients'][0].__setitem__(1, 1),
            lambda d: d['coefficients'][0].__setitem__(0, d['coefficients'][0][0] + 1),
            lambda d: d['policy'].__setitem__('sample_rate_hex', float(44100).hex()),
            lambda d: d['bounds_proof'].__setitem__('pole_radii', ['1/1']),
            lambda d: d['transfer_proof'].pop('cover'),
            lambda d: d.__setitem__('post_shift', True),
            lambda d: d.__setitem__('schema', 'dexted-dsp/deployment/v2'),
        )
        for edit in edits:
            changed = copy.deepcopy(document)
            edit(changed)
            self.assertFalse(verify_cmsis_deployment(canonical_json_bytes(changed), trusted).deployment_approved)
        self.assertFalse(verify_cmsis_deployment(checked.deployment_bundle, policy('q15')).deployment_approved)
        self.assertFalse(verify_cmsis_deployment(checked.deployment_bundle, trusted,
                                                 header=snapshot.header + b' ').deployment_approved)
        duplicate = b'{"schema":"dexted-dsp/deployment/v1",' + checked.deployment_bundle[1:]
        self.assertFalse(verify_cmsis_deployment(duplicate, trusted).deployment_approved)

    def test_strict_defaults_and_profiles(self):
        cautious = export_cmsis_c_header(ALLPASS, fmt='q15')
        self.assertTrue(cautious.transfer_verified)
        self.assertFalse(cautious.deployment_approved)
        self.assertEqual(cautious.header_text, '')
        transfer = export_cmsis_c_header(ALLPASS, fmt='q15', verification_level='transfer_only')
        self.assertTrue(transfer.verified)
        self.assertFalse(transfer.deployment_approved)
        self.assertNotIn('_DEPLOYMENT_APPROVED', transfer.header_text)
        self.assertIsNone(transfer.deployment_bundle)
        for invalid in ({'wcpg_quantization': 'round'}, {'wcpg_accumulator_guard_bits': 2},
                        {'post_shift': 31}, {'wcpg_max_input': True}, {'hardware_profile': 'mve'}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                export_cmsis_c_header(SAFE, fmt='q31', **invalid)
        full = policy('q31')
        limited = policy('q31', allow_int_min=False)
        self.assertEqual(full.input_limits, (-(1 << 31), (1 << 31) - 1))
        self.assertEqual(limited.input_limits, (-(1 << 31) + 1, (1 << 31) - 1))

    def test_scalar_integer_fault_categories(self):
        blocked = export_cmsis_c_header(CANCEL, fmt='q31', post_shift=0)
        self.assertFalse(blocked.deployment_approved)
        raw = blocked.raw_coefficients
        trace = replay_scalar_df1(raw, 0, [((1 << 31) - 1)] * 5, policy('q31'))
        self.assertEqual(trace.fault.position, 'mac_3')
        self.assertGreaterEqual(trace.fault.value, 1 << 63)
        state = ((-32768, 0, 0, 0),)
        narrowing = replay_scalar_df1([(-32768, 0, -32768, 0, 0, 0)], 15, [-32768],
                                      policy('q15'), state=state)
        self.assertEqual(narrowing.fault.position, 'int32_narrowing')
        self.assertEqual(narrowing.fault.value, 1 << 31)
        self.assertEqual(narrowing.states, state)

    def test_cli_bundle_policy_and_failed_update(self):
        def invoke(*args):
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                return main([str(arg) for arg in args])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = policy('q15', max_input=Fraction(1, 2))
            policy_path = root / 'policy.json'
            policy_path.write_bytes(expected.to_bytes())
            bundle_path = root / 'deployment.json'
            header_path = root / 'candidate.h'
            source = root / 'sos.json'
            source.write_text(json.dumps({'type': 'cascade', 'sections': SAFE}), encoding='ascii')
            self.assertEqual(invoke('export-cmsis', source, '--policy', policy_path, '--manifest', bundle_path), 0)
            self.assertEqual(invoke('verify-deployment', bundle_path, '--policy', policy_path, '--output', header_path), 0)
            before = bundle_path.read_bytes()
            self.assertEqual(invoke('verify-deployment', bundle_path, '--policy', policy_path, '--header', header_path), 0)
            source.write_text(json.dumps({'type': 'cascade', 'sections': [(.2, 0., 0., -1., 0.)]}), encoding='ascii')
            self.assertEqual(invoke('export-cmsis', source, '--policy', policy_path, '--manifest', bundle_path), 1)
            self.assertEqual(before, bundle_path.read_bytes())


if __name__ == '__main__':
    unittest.main()
