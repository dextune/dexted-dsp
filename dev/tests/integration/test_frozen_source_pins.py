"""Historical source authentication cannot masquerade as a live input match."""
import hashlib
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "benchmarks" / "competitive"))
from pinned_sources import matches_source


class FrozenSourcePinsTest(unittest.TestCase):
    def test_current_and_archived_inputs_are_distinct(self):
        old = "tools/sympy_oracle_audit.py"
        live = "dev/tools/validation/sympy_oracle_audit.py"
        old_hash = "ff1bf9d371de7ad7941421c31e36ce328d35501e6850de6c3ede2459febf00a3"
        live_hash = hashlib.sha256((ROOT / live).read_bytes()).hexdigest()
        self.assertTrue(matches_source(old, old_hash, archived=True))
        self.assertFalse(matches_source(old, old_hash))
        self.assertTrue(matches_source(live, live_hash))
        self.assertFalse(matches_source(live, old_hash))
        self.assertFalse(matches_source(old, "0" * 64, archived=True))
        self.assertFalse(matches_source("../" + old, old_hash, archived=True))


    def test_recorded_git_blob_is_explicit_historical_only(self):
        revision = "43f2bf1938d4126df1abbc87d2019722ef8dd6c8"
        old = "cpp/include/dexted_dsp/biquad.hpp"
        source = subprocess.run(
            ["git", "show", f"{revision}:{old}"], cwd=ROOT, capture_output=True,
        )
        if source.returncode:
            self.skipTest("full repository history needed to exercise Git provenance fallback")
        digest = hashlib.sha256(source.stdout).hexdigest()
        self.assertTrue(matches_source(old, digest, archived=True, revision=revision))
        self.assertFalse(matches_source(old, digest, revision=revision))
        self.assertFalse(matches_source(old, "0" * 64, archived=True, revision=revision))
        self.assertFalse(matches_source(old, digest, archived=True, revision="main"))
        self.assertFalse(matches_source("../" + old, digest, archived=True, revision=revision))


if __name__ == "__main__":
    unittest.main()
