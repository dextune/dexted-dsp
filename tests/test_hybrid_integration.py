import contextlib
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dexted_dsp import (Biquad, prepare_cascade, check_hybrid_sos,
                       verify_serialized_certificate, verify_hybrid_rejection,
                       WorkerLimits, run_isolated)
from dexted_dsp.cli import main
from dexted_dsp import certify_cascade, verify_cascade


class HybridIntegrationTests(unittest.TestCase):
    def test_cli_never_emits_success_after_consumer_rejects(self):
        documents = [
            ({'type':'biquad','coefficients':[.5,0,0,0,0]}, 'legacy', 'dexted_dsp.gate.verify_biquad'),
            ({'type':'cascade','sections':[[.5,0,0,0,0]]}, 'legacy', 'dexted_dsp.gate.verify_cascade'),
            ({'type':'cascade','sections':[[.5,0,0,0,0]]}, 'hybrid', 'dexted_dsp.verify_hybrid.verify_hybrid_cascade'),
        ]
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory)/'input.json', Path(directory)/'proof.json'
            for document, engine, consumer in documents:
                source.write_text(json.dumps(document))
                with patch(consumer, return_value=False), contextlib.redirect_stdout(io.StringIO()):
                    code = main(['check',str(source),'--engine',engine,'--output',str(output)])
                self.assertEqual(code, 2)
                failure = json.loads(output.read_text())
                self.assertFalse(failure['certified'])
                self.assertEqual(failure['status'], 'verification_failed')

    def test_legacy_certificate_cannot_claim_runtime_safety(self):
        rows = (Biquad.from_coefficients([.5, 0, 0, 0, 0]),)
        proof = certify_cascade(rows)
        self.assertTrue(verify_cascade(proof, rows))
        proof['scope'] = 'all runtime arithmetic and arbitrary signal clipping are safe'
        self.assertFalse(verify_cascade(proof, rows))
        del proof['scope']
        self.assertFalse(verify_cascade(proof, rows))

    def test_prepared_serialized_pass_and_precision_binding(self):
        rows = (Biquad.from_coefficients([.5, 0, 0, 0, 0], precision='float32'),)*4
        prepared = prepare_cascade(rows, precision='float32')
        result = check_hybrid_sos(prepared)
        self.assertTrue(result.verified)
        with self.assertRaises(TypeError):
            bool(result)
        payload = json.dumps(result.proof).encode()
        self.assertTrue(verify_serialized_certificate(payload, rows, precision='float32'))
        self.assertFalse(verify_serialized_certificate(payload, rows, precision='float64'))
        self.assertFalse(check_hybrid_sos(prepared, max_proof_bytes=1).verified)

    def test_rejection_is_valid_evidence_but_never_approval(self):
        rows = tuple(Biquad.from_coefficients(row) for row in
                     [[-.625, 0, .625, -.625, -.25], [.125, .25, 1, .25, .125]])
        result = check_hybrid_sos(rows, max_depth=6)
        self.assertEqual(result.math_status, 'condition_failed')
        self.assertFalse(result.verified)
        self.assertTrue(verify_hybrid_rejection(result.proof, rows))
        self.assertFalse(verify_serialized_certificate(json.dumps(result.proof).encode(), rows))
        self.assertTrue(check_hybrid_sos(rows, math.nextafter(1., math.inf), max_depth=6).verified)

    def test_cli_hybrid_and_legacy_proofs_roundtrip(self):
        document = {'type': 'cascade', 'precision': 'float32', 'sections': [[.5, 0, 0, 0, 0]]}
        with tempfile.TemporaryDirectory() as directory:
            source, proof = Path(directory)/'input.json', Path(directory)/'proof.json'
            source.write_text(json.dumps(document))
            for engine, schema in [('legacy', 'v1'), ('hybrid', 'v2')]:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(['check', str(source), '--engine', engine, '--output', str(proof)]), 0)
                    self.assertEqual(main(['verify', str(source), str(proof)]), 0)
                self.assertEqual(json.loads(proof.read_text())['schema'], 'dexted-dsp/cascade/'+schema)

    def test_isolated_hybrid_verified_pipeline(self):
        document = {'type': 'cascade', 'precision': 'float64', 'sections': [[.5, 0, 0, 0, 0]]}
        result = run_isolated(json.dumps(document).encode(), WorkerLimits(
            wall_seconds=10, address_space_bytes=None, engine='hybrid'))
        self.assertTrue(result.verified, result.reason)
        self.assertEqual(result.decision.proof['schema'], 'dexted-dsp/cascade/v2')
        document['sections'][0][0] = 1
        result = run_isolated(json.dumps(document).encode(), WorkerLimits(
            wall_seconds=10, address_space_bytes=None, engine='hybrid'))
        self.assertFalse(result.verified)
        self.assertEqual(result.math_status, 'condition_failed')


if __name__ == '__main__':
    unittest.main()
