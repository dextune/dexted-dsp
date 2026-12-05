"""Encode the pinned 48 kHz WebRTC coefficient rows and produce a proof."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from dexted_dsp import ArtifactPolicy, certify_hybrid_cascade, decode_coefficient_artifact

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("fixture", type=Path)
p.add_argument("output", type=Path, help="new directory for generated files")
a = p.parse_args()
fixture = json.loads(a.fixture.read_text(encoding="utf-8"))
if fixture["source"]["commit"] != "abec0c51cc761fba91e27ccd6294ccd65fbab84e":
    raise SystemExit("unexpected WebRTC source pin")
raw = next(row["sections_binary32_be_hex"] for row in fixture["cases"] if row["sample_rate_hz"] == 48000)
policy = ArtifactPolicy("webrtc-hpf-48000", 1, "float32", "little",
                        tuple(f"sos{i}" for i in range(len(raw))), 1.0)
blob = b""
for r in raw:
    b0, b1, b2, a0, a1, a2 = [struct.unpack(">f", bytes.fromhex(h))[0] for h in r]
    if a0 != 1.0:
        raise SystemExit("expected normalized coefficients")
    blob += struct.pack("<5f", b0, b1, b2, a1, a2)
sections = decode_coefficient_artifact(blob, policy)
proof = certify_hybrid_cascade(sections, 1.0, precision="float32")
if not proof["certified"]:
    raise SystemExit(f"expected positive proof, got {proof['status']}")
a.output.mkdir()
(a.output / "coefficients.bin").write_bytes(blob)
(a.output / "policy.json").write_bytes(policy.to_bytes())
(a.output / "proof.json").write_text(json.dumps(proof, allow_nan=False), encoding="utf-8")
print(hashlib.sha256(blob).hexdigest())
