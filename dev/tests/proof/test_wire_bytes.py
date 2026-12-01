"""Only identical transport encodings share code; preserve frozen proof bytes."""
import gzip
import hashlib
import json
from pathlib import Path
import unittest

from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.artifact import _canonical


class CanonicalJSONWireTest(unittest.TestCase):
    def test_unicode_order_and_signed_zero_use_legacy_wire_bytes(self):
        value = {"text": "\u00e9\U0001f642", "number": -0.0, "\u03bb": [True, None]}
        former_transport = json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
        self.assertEqual(
            former_transport,
            b'{"number":-0.0,"text":"\\u00e9\\ud83d\\ude42","\\u03bb":[true,null]}',
        )
        self.assertEqual(canonical_json_bytes(value), former_transport)
        self.assertEqual(_canonical(value), former_transport)

    def test_rejects_nonfinite_values_at_either_entry(self):
        for encoder in (canonical_json_bytes, _canonical):
            for invalid in (float("nan"), float("inf"), -float("inf")):
                with self.subTest(encoder=encoder, invalid=invalid):
                    with self.assertRaises(ValueError):
                        encoder({"proof": [invalid]})

    def test_exact_bytes_of_frozen_sos_proof(self):
        root = Path(__file__).resolve().parents[3]
        path = (root / "validation/competitive-exact/sos-20261201-b73c"
                / "timing.raw.jsonl.gz")
        if not path.exists():
            self.skipTest("archived evidence externalized")
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            next(stream)  # Immutable archive header.
            child = next(data for line in stream if (data := json.loads(line))
                         .get("method") == "dexted_proof" and data.get("event") == "child")
        event = next(e for e in child["events"] if e.get("payload_hex"))
        frozen = bytes.fromhex(event["payload_hex"])
        self.assertEqual(
            hashlib.sha256(frozen).hexdigest(),
            "ecf5db4220055ede86b3a26abe1742af1db3e8dcf2e975d35adb9c9b77a32aa9",
        )
        self.assertEqual(event["payload_sha256"], hashlib.sha256(frozen).hexdigest())
        parsed = json.loads(frozen)
        self.assertEqual(canonical_json_bytes(parsed), frozen)
        self.assertEqual(_canonical(parsed), frozen)


if __name__ == "__main__":
    unittest.main()
