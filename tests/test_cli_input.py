"""Public CLI regression tests; no numerical third-party packages required."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from dexted_dsp import cli


class CliInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.source = self.directory / 'filter.json'
        self.proof = self.directory / 'proof.json'
        self.payload = {'type': 'biquad', 'coefficients': [0.37, 0, 0, 0, 0],
                        'max_gain': 1.0, 'precision': 'float32', 'sample_rate_hz': 48000}
        self.source.write_text(json.dumps(self.payload), encoding='utf-8')

    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli.main([str(arg) for arg in args])
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_invalid(self, args, error):
        code, stdout, stderr = self.invoke(*args)
        self.assertEqual(code, 2)
        self.assertEqual(stdout, '')
        message = json.loads(stderr)
        self.assertEqual(message['status'], 'invalid_input')
        self.assertIn(error, message['error'])

    def test_inspection_and_verification_read_each_file_once(self):
        with patch.object(cli, 'load_json', wraps=cli.load_json) as load:
            code, stdout, stderr = self.invoke('inspect', self.source, '--output', self.proof)
            self.assertEqual((code, stderr), (0, ''))
            self.assertEqual([call.args[0] for call in load.call_args_list], [self.source])
            report = json.loads(stdout)
            self.assertEqual(report['precision'], 'float32')
            self.assertEqual(report['sample_rate_hex'], 48000.0.hex())
            load.reset_mock()
            self.assertEqual(self.invoke('verify', self.source, self.proof),
                             (0, '{"verified": true}\n', ''))
            self.assertEqual([call.args[0] for call in load.call_args_list],
                             [self.source, self.proof])

        self.source.write_text(json.dumps(dict(self.payload, sample_rate_hz=44100)),
                               encoding='utf-8')
        self.assertEqual(self.invoke('verify', self.source, self.proof),
                         (1, '{"verified": false}\n', ''))

    def test_json_size_boundary(self):
        number_of_bytes = 1024 * 1024
        small = json.dumps(self.payload).encode('utf-8')
        at_cap = small + b' ' * (number_of_bytes - len(small))
        self.source.write_bytes(at_cap)
        self.assertEqual(self.invoke('check', self.source)[0], 0)
        self.source.write_bytes(at_cap + b' ')
        self.assert_invalid(('check', self.source), 'exceeds 1 MiB')

    def test_duplicate_fields_are_not_accepted(self):
        self.source.write_text(json.dumps(self.payload).replace(
            '"max_gain": 1.0', '"max_gain": 1.0, "max_gain": 0.1'), encoding='utf-8')
        self.assert_invalid(('check', self.source), "duplicate JSON key: 'max_gain'")

    def test_sections_must_be_arrays_within_limit(self):
        for sections, error in [
            ({}, 'sections must be a JSON array'),
            ([{}], 'section must be a JSON array'),
            ([], 'one to 32 sections are required'),
            ([[1, 0, 0, 0, 0]] * 33, 'one to 32 sections are required'),
        ]:
            with self.subTest(error=error):
                self.source.write_text(json.dumps({'type': 'cascade', 'sections': sections}),
                                       encoding='utf-8')
                self.assert_invalid(('check', self.source), error)

    def test_scipy_sos_json_shares_cascade_proof_binding(self):
        sos = {'type': 'sos', 'sections': [[.37, 0, 0, 1, -.5, 0], [.7, 0, 0, 1, 0, 0]],
               'precision': 'float32', 'max_gain': 0.6, 'sample_rate_hz': 48000}
        legacy = self.directory / 'legacy.json'
        legacy_payload = dict(sos, type='cascade',
                              sections=[row[:3] + row[4:] for row in sos['sections']])
        legacy.write_text(json.dumps(legacy_payload), encoding='utf-8')
        self.source.write_text(json.dumps(sos), encoding='utf-8')
        for command in ('check', 'inspect'):
            with self.subTest(command=command):
                code, stdout, stderr = self.invoke(command, self.source, '--output', self.proof)
                self.assertEqual((code, stderr), (0, ''))
                self.assertEqual(json.loads(stdout), json.loads(self.invoke(command, legacy)[1]))
                self.assertEqual(self.invoke('verify', self.source, self.proof)[0], 0)
                self.assertEqual(self.invoke('verify', legacy, self.proof)[0], 0)

    def test_scipy_sos_does_not_renormalize_a0(self):
        # Even an a0 which would round to 1 in binary32 must be checked first.
        for a0 in (0.5, 0, 1.0 + 2**-30):
            with self.subTest(a0=a0):
                sos = {'type': 'sos', 'precision': 'float32',
                       'sections': [[0.37, 0, 0, a0, 0, 0]]}
                self.source.write_text(json.dumps(sos), encoding='utf-8')
                self.assert_invalid(('check', self.source), 'with a0=1')


if __name__ == '__main__':
    unittest.main()
