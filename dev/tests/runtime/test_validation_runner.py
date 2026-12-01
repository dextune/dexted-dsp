import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('validate_dsp', ROOT / 'dev/tools/validation/validate_dsp.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def result(key, oracle, producer, verified=None, error=None):
    return dict(id=key, oracle=oracle, producer=producer, verified=verified,
                producer_certified=producer == 'certified', error=error,
                oracle_ns=4, producer_ns=3, verifier_ns=None)


class ValidationRunnerTests(unittest.TestCase):
    def test_unknown_is_not_called_a_reject(self):
        summary = runner.summarize([
            result('sound-pass', 'certified', 'certified', True),
            result('sound-gain-reject', 'gain_limit_not_met', 'condition_failed'),
            result('sound-stability-reject', 'denominator_not_schur', 'denominator_not_schur'),
            result('unknown', 'certified', 'unknown'),
            result('bad-proof', 'certified', 'certified', False),
            result('false-pass', 'gain_limit_not_met', 'certified', True),
            result('false-reject', 'certified', 'condition_failed'),
            result('wrong-reject-cause', 'denominator_not_schur', 'condition_failed'),
            result('error', 'certified', None, error={'stage': 'producer'}),
        ])
        self.assertEqual(summary['cases'], 9)
        self.assertEqual(summary['verified_passes'], 2)
        self.assertEqual(summary['exception_case_ids'], {
            'errors': ['error'], 'unknown': ['unknown'], 'verification_mismatches': ['bad-proof'],
            'decision_mismatches': ['false-pass', 'false-reject', 'wrong-reject-cause'],
            'false_accepts': ['false-pass'], 'false_rejects': ['false-reject'],
        })
        self.assertEqual(summary['sum_case_ns']['oracle'], 36)

    def test_checkpoint_needs_the_exact_shard_and_provenance(self):
        cases = [{'id': 'a'}, {'id': 'b'}]
        rows = [{'id': case['id'], 'case_sha256': runner.digest(case)} for case in cases]
        payload = dict(fingerprint='key1', index=2, rows=rows, rows_sha256=runner.digest(rows))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            runner.write(path, payload)
            self.assertEqual(runner.load_batch(path, 'key1', 2, cases), rows)
            for key, index, requested in [('key2', 2, cases), ('key1', 3, cases),
                                          ('key1', 2, cases[::-1]), ('key1', 2, cases[:1])]:
                with self.subTest(key=key, index=index, requested=requested):
                    with self.assertRaisesRegex(ValueError, 'checkpoint'):
                        runner.load_batch(path, key, index, requested)
            payload['rows'][0]['extra'] = 'drift'
            runner.write(path, payload)
            with self.assertRaisesRegex(ValueError, 'checkpoint'):
                runner.load_batch(path, 'key1', 2, cases)

    def test_full_scope_really_selects_every_frozen_input(self):
        try:
            import sympy  # noqa: F401
        except ImportError:
            self.skipTest('Optional validation dependency: SymPy')
        # Script import ordinarily gets dev/tools/validation/ from the entry point's Python path.
        with patch('sys.path', [str(ROOT / 'dev/tools/validation'), *runner.sys.path]):
            all_cases = runner.inputs('full')
            baseline = runner.inputs('baseline')
        self.assertEqual(len(all_cases), 1200)
        self.assertEqual(len(baseline), 64)
        self.assertEqual({x['id'] for x in baseline},
                         set(runner.read(ROOT / runner.HOLDOUT)['verdicts']))
        self.assertTrue(all(x['split'] == 'holdout' for x in baseline))
        self.assertEqual({x['id'] for x in all_cases},
                         {x['id'] for x in runner.generate()['cases']})


if __name__ == '__main__':
    unittest.main()
