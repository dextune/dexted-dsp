import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

from dexted_dsp import (ArtifactPolicy, approve_artifact, certify_hybrid_cascade,
                        decode_coefficient_artifact)
from dexted_dsp.artifact import _publication_supported
from dexted_dsp.cli import main


class ArtifactCLI(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)
        self.policy = ArtifactPolicy('cli-filter', 1, 'float64', 'little', ('gain',), .75)
        self.payload = struct.pack('<5d', .5, 0, 0, 0, 0)
        self.pin = hashlib.sha256(self.payload).hexdigest()
        self.coefficients = self.folder/'coefficients.bin'
        self.coefficients.write_bytes(self.payload)
        self.policy_path = self.folder/'policy.json'
        self.policy_path.write_bytes(self.policy.to_bytes())
        rows = decode_coefficient_artifact(self.payload, self.policy)
        self.proof = self.folder/'proof.json'
        self.proof.write_text(json.dumps(certify_hybrid_cascade(rows, .75)), encoding='utf-8')

    def call(self, command, path, *options):
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = main([command, str(path), '--policy', str(self.policy_path),
                         '--expected-sha256', self.pin, *map(str, options)])
        return code, json.loads(output.getvalue() or error.getvalue())

    def test_check_and_external_bundle_pins(self):
        code, report = self.call('artifact-check', self.coefficients, '--proof', self.proof)
        self.assertEqual(code, 0)
        self.assertTrue(report['artifact_release_allowed'])
        self.assertFalse(report['deployment_allowed'])
        approved = approve_artifact(self.payload, self.proof.read_bytes(), self.policy,
                                    expected_artifact_sha256=self.pin)
        bundle = self.folder/'bundle.json'
        bundle.write_bytes(approved.artifact.bundle_bytes)
        self.assertEqual(self.call('artifact-verify', bundle)[0], 0)
        self.pin = '0'*64
        code, report = self.call('artifact-verify', bundle)
        self.assertNotEqual(code, 0)
        self.assertFalse(report['artifact_release_allowed'])

    def test_policy_and_proof_cannot_weaken_threshold(self):
        # The proof itself is mathematically valid for a weaker threshold.
        rows = decode_coefficient_artifact(self.payload, self.policy)
        self.proof.write_text(json.dumps(certify_hybrid_cascade(rows, 2.0)), encoding='utf-8')
        output = self.folder/'not-created.bundle'
        code, report = self.call('artifact-check', self.coefficients, '--proof', self.proof,
                                  '--output', output)
        self.assertNotEqual(code, 0)
        self.assertFalse(report['artifact_release_allowed'])
        self.assertFalse(output.exists())

    @unittest.skipUnless(_publication_supported(), 'POSIX atomic publication profile')
    def test_atomic_cli_publish_and_existing_file_conflict(self):
        output = self.folder/'approved.bundle'
        code, report = self.call('artifact-check', self.coefficients, '--proof', self.proof,
                                  '--output', output)
        self.assertEqual(code, 0)
        self.assertTrue(report['published'])
        self.assertEqual(self.call('artifact-verify', output)[0], 0)
        before = output.read_bytes()
        code, report = self.call('artifact-check', self.coefficients, '--proof', self.proof,
                                  '--output', output)
        self.assertEqual(code, 2)
        self.assertEqual(report['publication_status'], 'conflict')
        self.assertEqual(output.read_bytes(), before)

    def test_duplicate_policy_and_changed_coefficients_fail_closed(self):
        before = self.policy_path.read_bytes()
        self.policy_path.write_bytes(before[:-1] + b',"policy_version":2}')
        self.assertEqual(self.call('artifact-check', self.coefficients, '--proof', self.proof)[0], 2)
        self.policy_path.write_bytes(before)
        self.coefficients.write_bytes(struct.pack('<5d', .25, 0, 0, 0, 0))
        code, report = self.call('artifact-check', self.coefficients, '--proof', self.proof)
        self.assertNotEqual(code, 0)
        self.assertFalse(report['artifact_release_allowed'])


if __name__ == '__main__':
    unittest.main()
