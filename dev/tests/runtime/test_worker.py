"""Supervisor integration/fault-injection tests: no timing failure can approve."""
import json
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.gate import check_biquad
from dexted_dsp.cli import main
from dexted_dsp.worker import WorkerLimits, run_isolated


def request(*, kind='biquad', coefficients=None):
    rows = [0.25, 0, 0, -0.5, 0] if coefficients is None else coefficients
    obj = {'type': kind, 'precision': 'float64',
           'coefficients' if kind == 'biquad' else 'sections': rows if kind == 'biquad' else [rows]}
    return json.dumps(obj).encode()


def limits(**kwargs):
    # Linux-specific AS tests below request a quota explicitly. Wall supervision
    # and the core decision path must remain testable on Windows/macOS as well.
    kwargs.setdefault('address_space_bytes', None)
    return WorkerLimits(**kwargs)


def injected(code):
    def command(request_path, response_path, policy_path):
        return [sys.executable, '-c', code, str(request_path), str(response_path), str(policy_path)]
    return patch('dexted_dsp.worker._command', side_effect=command)


class WorkerTests(unittest.TestCase):
    def test_complete_biquad_and_cascade_are_verified(self):
        for kind in ('biquad', 'cascade'):
            result = run_isolated(request(kind=kind), limits())
            self.assertTrue(result.verified, result.as_dict())
            self.assertEqual(result.proof_status, 'valid')
            self.assertEqual(result.exit_code, 0)
            self.assertEqual(result.memory_enforcement, 'none')
            self.assertFalse(result.deployment_allowed)
            with self.assertRaises(TypeError):
                bool(result)

    def test_typed_rejection_unknown_invalid_and_proof_cap(self):
        rejected = run_isolated(request(coefficients=[1,0,0,0,0]), limits())
        self.assertFalse(rejected.verified)
        self.assertEqual(rejected.math_status, 'gain_limit_not_met')
        unknown = run_isolated(request(kind='cascade', coefficients=[2.6702880859375e-05,
                              0,-2.6702880859375e-05,0,.99993896484375]), limits(max_depth=0))
        self.assertEqual(unknown.math_status, 'unknown')
        self.assertFalse(unknown.verified)
        invalid = run_isolated(b'{"type":"cascade","sections":[]}', limits())
        self.assertEqual(invalid.execution_status, 'invalid_input')
        self.assertIsNone(invalid.math_status)
        tiny = run_isolated(request(), limits(max_proof_bytes=1))
        self.assertEqual(tiny.execution_status, 'resource_limited')
        self.assertFalse(tiny.verified)

    def test_hard_rss_request_never_silently_falls_back(self):
        with patch('dexted_dsp.worker.subprocess.Popen') as launch:
            result = run_isolated(request(), limits(max_rss_bytes=256*1024*1024))
            launch.assert_not_called()
        self.assertEqual(result.execution_status, 'unsupported')
        self.assertFalse(result.verified)

    def test_arbitrary_objects_and_oversize_are_rejected_before_process_or_hash(self):
        class Hostile:
            def __bytes__(self):
                raise AssertionError('caller code executed')
            def __iter__(self):
                raise AssertionError('caller code executed')
        with self.assertRaises(TypeError):
            run_isolated(Hostile())
        with patch('dexted_dsp.worker.hashlib.sha256') as digest, \
                patch('dexted_dsp.worker.subprocess.Popen') as launch:
            result = run_isolated(b'1234', limits(max_input_bytes=3))
            digest.assert_not_called()
            launch.assert_not_called()
        self.assertEqual(result.execution_status, 'invalid_input')

    def test_limits_are_caller_owned_and_type_checked(self):
        for kwargs in ({'wall_seconds': True}, {'wall_seconds': 0}, {'wall_seconds': float('nan')},
                       {'wall_seconds': 31}, {'max_nodes': True}, {'max_depth': 129},
                       {'address_space_bytes': 1}, {'max_input_bytes': 131073}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                WorkerLimits(**kwargs)
        result = run_isolated(request()[:-1]+b',"max_nodes":100000}', limits(max_nodes=1))
        self.assertEqual(result.execution_status, 'invalid_input')

    def test_timeout_reaps_worker_and_next_request_succeeds(self):
        code = 'import time; time.sleep(60)'
        with injected(code):
            result = run_isolated(request(), limits(wall_seconds=0.3))
        self.assertEqual(result.execution_status, 'timeout')
        self.assertFalse(result.verified)
        self.assertIsNotNone(result.exit_code)
        self.assertLess(result.elapsed_seconds, 3)
        self.assertTrue(run_isolated(request(), limits()).verified)

    @unittest.skipUnless(os.name == 'posix', 'SIGTERM/SIGKILL are POSIX-specific')
    def test_worker_ignoring_soft_termination_is_killed(self):
        code = 'import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(60)'
        with injected(code):
            result = run_isolated(request(), limits(wall_seconds=0.5))
        self.assertEqual(result.execution_status, 'timeout')
        self.assertEqual(result.exit_code, -signal.SIGKILL)
        self.assertLess(result.elapsed_seconds, 3)

    def test_premature_valid_result_followed_by_hang_is_never_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp)/'completed'
            code = ('import sys,time,pathlib\nfrom dexted_dsp.worker import _child_main\n'
                    'assert _child_main(sys.argv[1:])==0\n'
                    f'pathlib.Path({str(marker)!r}).write_text("ready")\n'
                    'time.sleep(60)')
            with injected(code):
                result = run_isolated(request(), limits(wall_seconds=2))
            self.assertTrue(marker.exists(), 'the valid terminal result must precede the injected hang')
        self.assertEqual(result.execution_status, 'timeout')
        self.assertFalse(result.verified)

    def test_interrupt_reaps_child_before_propagating(self):
        original_popen = subprocess.Popen
        children = []
        def launch(*args, **kwargs):
            process = original_popen(*args, **kwargs)
            children.append(process)
            original_wait = process.wait
            calls = [0]
            def interrupted_wait(*wait_args, **wait_kwargs):
                calls[0] += 1
                if calls[0] == 1:
                    raise KeyboardInterrupt
                return original_wait(*wait_args, **wait_kwargs)
            process.wait = interrupted_wait
            return process
        with injected('import time; time.sleep(60)'), \
                patch('dexted_dsp.worker.subprocess.Popen', side_effect=launch), \
                self.assertRaises(KeyboardInterrupt):
            run_isolated(request(), limits())
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(run_isolated(request(), limits()).verified)

    def test_crash_zero_exit_without_result_and_transport_overrun_fail_closed(self):
        codes = ['import os; os._exit(7)', 'pass',
                 'import sys; open(sys.argv[2],"wb").write(b" "*4194305)',
                 'import sys; open(sys.argv[2],"wb").write(b"{\\"schema\\":1,\\"schema\\":2}")']
        for code in codes:
            with self.subTest(code=code), injected(code):
                result = run_isolated(request(), limits())
            self.assertEqual(result.execution_status, 'internal_error')
            self.assertFalse(result.verified)
        self.assertTrue(run_isolated(request(), limits()).verified)

    def test_invalid_independent_verifier_result_cannot_approve(self):
        code = ('import sys\nimport dexted_dsp.gate as gate\n'
                'from dexted_dsp.worker import _child_main\n'
                'gate.verify_biquad=lambda *args:False\n'
                'raise SystemExit(_child_main(sys.argv[1:]))')
        with injected(code):
            result = run_isolated(request(), limits())
        self.assertEqual(result.math_status, 'certified')
        self.assertEqual(result.proof_status, 'invalid')
        self.assertFalse(result.verified)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'RLIMIT_AS support is Linux-only')
    def test_address_space_receipt_and_allocation_failure_recovery(self):
        result = run_isolated(request(), WorkerLimits(address_space_bytes=64*1024*1024))
        self.assertTrue(result.verified, result.as_dict())
        self.assertEqual(result.memory_enforcement, 'rlimit_as')
        self.assertEqual(result.address_space_bytes, 64*1024*1024)
        code = ('import sys\nimport dexted_dsp.worker as w\n'
                'w._execute=lambda *_args:bytearray(1024**3)\n'
                'raise SystemExit(w._child_main(sys.argv[1:]))')
        with injected(code):
            result = run_isolated(request(), WorkerLimits(address_space_bytes=64*1024*1024))
        self.assertEqual(result.execution_status, 'resource_limited', result.as_dict())
        self.assertFalse(result.verified)
        self.assertTrue(run_isolated(request(), limits()).verified)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'RLIMIT_AS support is Linux-only')
    def test_policy_installation_failure_blocks_work(self):
        code = ('import sys\nimport dexted_dsp.worker as w\n'
                'def fail(*args):raise OSError("injected")\n'
                'w._install_address_limit=fail\n'
                'w._execute=lambda *args:sys.exit(77)\n'
                'raise SystemExit(w._child_main(sys.argv[1:]))')
        with injected(code):
            result = run_isolated(request(), WorkerLimits())
        self.assertEqual(result.execution_status, 'unsupported')
        self.assertEqual(result.exit_code, 0)
        self.assertFalse(result.verified)

    def test_serialized_biquad_roundtrip(self):
        result = check_biquad(Biquad.from_coefficients([0.25,0,0,-0.5,0]))
        self.assertTrue(result.verified)
        with self.assertRaises(TypeError):
            bool(result)


class IsolatedCLITests(unittest.TestCase):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def test_isolated_output_reuses_legacy_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            inp, proof = Path(tmp)/'input.json', Path(tmp)/'proof.json'
            inp.write_bytes(request())
            code, out, err = self.call('check', inp, '--isolated', '--address-space-mib', 0,
                                      '--output', proof)
            self.assertEqual(code, 0, err)
            self.assertTrue(json.loads(out)['verified'])
            self.assertEqual(self.call('verify', inp, proof)[0], 0)

    def test_synchronous_timeout_option_is_never_silently_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp)/'input.json'
            inp.write_bytes(request())
            self.assertEqual(self.call('check', inp, '--timeout', 1)[0], 2)
            self.assertEqual(self.call('check', inp, '--address-space-mib', 128)[0], 2)

    def test_cli_timeout_retains_nonzero_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp)/'input.json'
            inp.write_bytes(request())
            with injected('import time; time.sleep(60)'):
                code, out, err = self.call('check', inp, '--isolated', '--address-space-mib', 0,
                                          '--timeout', 0.2)
            self.assertEqual(code, 3, err)
            self.assertFalse(json.loads(out)['verified'])


if __name__ == '__main__':
    unittest.main()
