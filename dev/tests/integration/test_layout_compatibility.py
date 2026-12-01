"""Protect legacy Python entry points across physical source moves."""
import importlib
import os
import pickle
import subprocess
import sys
import unittest
from unittest.mock import patch


class LayoutCompatibilityTest(unittest.TestCase):
    def test_legacy_module_names_share_the_real_module(self):
        cases = (
            ("dexted_dsp.model", "dexted_dsp.filters.model"),
            ("dexted_dsp.verify_hybrid", "dexted_dsp.certification.verify_hybrid"),
            ("dexted_dsp.cli", "dexted_dsp.io.cli"),
            ("dexted_dsp.worker", "dexted_dsp.runtime.worker"),
            ("dexted_dsp.experimental.matrix_quotient_verify",
             "dexted_dsp.experimental.matrix.matrix_quotient_verify"),
        )
        for legacy, real in cases:
            with self.subTest(legacy=legacy):
                old = importlib.import_module(legacy)
                target = importlib.import_module(real)
                self.assertIs(old, target)
                self.assertEqual(target.__spec__.name, real)
        canonical = importlib.import_module("dexted_dsp.runtime.worker")
        token = object()
        with patch("dexted_dsp.worker._unsupported_reason", token):
            self.assertIs(canonical._unsupported_reason, token)

    def test_legacy_pickle_global_resolves(self):
        from dexted_dsp import Biquad

        self.assertIs(pickle.loads(b"cdexted_dsp.model\nBiquad\n."), Biquad)

    def test_both_generations_of_worker_entry_points(self):
        env = dict(os.environ)
        env["PYTHONWARNINGS"] = "error"
        for leaf in ("_worker_process", "_worker_verify_process"):
            checks = []
            for prefix in ("dexted_dsp", "dexted_dsp.runtime"):
                with self.subTest(module=prefix + "." + leaf):
                    result = subprocess.run(
                        [sys.executable, "-m", prefix + "." + leaf],
                        env=env, capture_output=True, text=True, timeout=15, check=False,
                    )
                    self.assertEqual(result.returncode, 2)
                    checks.append((result.stdout, result.stderr))
            self.assertEqual(checks[0], checks[1])


if __name__ == "__main__":
    unittest.main()
