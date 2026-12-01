#!/usr/bin/env python3
"""Reproduce WebRTC source-derived fixed high-pass checks (not a browser test)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess

from dexted_dsp import inspect_sos, verify_inspection
import numpy as np
import scipy
from scipy.signal import freqz_sos
import sympy

from sympy_oracle_audit import oracle_verdict

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "validation/webrtc_highpass/case.json"


def encode_binary32(literal: str) -> str:
    # Confirm direct binary32 rounding of the exact decimal; float() is used
    # only to propose the winner, not to prove it (avoid hidden double rounding).
    exact = Fraction(literal)
    bits = struct.pack("!f", float(exact))
    unsigned, = struct.unpack("!I", bits)
    candidate = Fraction(struct.unpack("!f", bits)[0])
    neighbors = (Fraction(struct.unpack("!f", struct.pack("!I", i))[0])
                 for i in (unsigned - 1, unsigned + 1))
    if any(abs(candidate - exact) >= abs(other - exact) for other in neighbors):
        raise ValueError(f"unverified binary32 rounding or tie: {literal}")
    return bits.hex()


def verify_source(path: Path, data: dict) -> None:
    raw = path.read_bytes()
    expected = data["source"]
    framed = f"blob {len(raw)}\0".encode("ascii") + raw
    if (hashlib.sha1(framed).hexdigest() != expected["git_blob_sha1"]
            or hashlib.sha256(raw).hexdigest() != expected["blob_sha256"]):
        raise ValueError("source file differs from pinned upstream bytes")
    source = raw.decode("utf-8")
    for case in data["cases"]:
        khz = case["sample_rate_hz"] // 1000
        match = re.search(rf"kHighPassFilterCoefficients{khz}kHz = \{{\{{(.*?)\}}\}};",
                          source, re.S)
        if match is None:
            raise ValueError(f"missing {khz} kHz array")
        actual = []
        for b, a in re.findall(r"\.b = \{([^{}]+)\},\s*\.a = \{([^{}]+)\}", match[1]):
            tokens = [token.strip() for token in (b + ",1.0f," + a).split(",")]
            if any(not token.endswith("f") for token in tokens):
                raise ValueError("expected a C++ float literal")
            actual.append([encode_binary32(token[:-1]) for token in tokens])
        if actual != case["sections_binary32_be_hex"]:
            raise ValueError(f"fixture coefficients disagree with {khz} kHz array")


def exact_witness(sos: list[list[float]], cosine: Fraction, sample_rate_hz: int) -> dict:
    # Evaluate the real part and the imaginary coefficient of sin(omega)
    # directly. All inputs and the squared cascade gain are exact rationals.
    def norm_squared(row: list[float]) -> Fraction:
        p, q, r = map(Fraction, row)
        real = p + q * cosine + r * (2 * cosine**2 - 1)
        imag_coeff = q + 2 * r * cosine
        return real**2 + (1 - cosine**2) * imag_coeff**2

    if not -1 <= cosine <= 1:
        raise ValueError("witness outside cosine domain")
    num = math.prod(norm_squared(row[:3]) for row in sos)
    den = math.prod(norm_squared(row[3:]) for row in sos)
    if den <= 0 or num <= den:
        raise ValueError("witness does not establish a strict unity violation")
    squared = num / den
    return {"cosine": str(cosine), "gain_squared_exact": str(squared),
            "greater_than_one": True, "linear_gain_approx": math.sqrt(squared),
            "frequency_hz_approx": math.acos(float(cosine)) * sample_rate_hz / (2 * math.pi)}


def reproduce(fixture_path: Path, source: Path | None = None) -> dict:
    raw = fixture_path.read_bytes()
    data = json.loads(raw)
    if source is not None:
        verify_source(source, data)
    if (data["schema"] != "dexted-dsp/webrtc-highpass-case/v1"
            or [case["sample_rate_hz"] for case in data["cases"]] != [16000, 32000, 48000]
            or data["threshold"] != {"max_gain": 1.0, "strict": True, "upstream_requirement": False}
            or data["grids"] != [1024, 65537]):
        raise ValueError("unexpected fixture protocol")
    results = []
    for case in data["cases"]:
        rate = case["sample_rate_hz"]
        sos = [[struct.unpack("!f", bytes.fromhex(bits))[0] for bits in row]
               for row in case["sections_binary32_be_hex"]]
        if len(sos) != 3 or any(len(row) != 6 or row[3] != 1 for row in sos):
            raise ValueError("expected three normalized six-column SOS rows")
        limit = data["threshold"]["max_gain"]
        expected = oracle_verdict(sos, limit)
        inspection = inspect_sos(sos, precision="float32", max_gain=limit, fs=rate,
                                 **data["producer"])
        verified = (verify_inspection(inspection.as_dict(), sos, precision="float32",
                                      max_gain=limit, fs=rate)
                    if inspection.certified else None)
        decision = inspection.reason
        if (expected != case["oracle_expected"]
                or (expected == "certified" and (decision != "certified" or verified is not True))
                or (expected == "gain_limit_not_met" and decision != "condition_failed")):
            raise ValueError(f"{rate} Hz oracle, producer or verifier disagrees: {expected}, {decision}, {verified}")
        grids = {}
        for points in data["grids"]:
            omega = np.linspace(0, np.pi, points, endpoint=True, dtype=np.float64)
            _, response = freqz_sos(np.asarray(sos, dtype=np.float64), worN=omega)
            gain = np.abs(response)
            idx = int(np.argmax(gain))
            grids[str(points)] = {"max_sampled_gain": float(gain[idx]),
                                  "frequency_hz_approx": float(omega[idx] * rate / (2 * np.pi)),
                                  "sample_estimate_below_one": bool(gain[idx] < limit)}
        result = {"sample_rate_hz": rate, "oracle": expected, "dexted_producer": decision,
                  "pass_envelope_reverified": verified, "grids": grids}
        if rate == 32000:
            result["exact_witness"] = exact_witness(sos, Fraction(data["exact_witness_32k_cosine"]), rate)
            if not grids["1024"]["sample_estimate_below_one"] or grids["65537"]["sample_estimate_below_one"]:
                raise ValueError("32 kHz numerical controls differ: expected coarse miss and dense detection")
        results.append(result)
    try:
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                         text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    return {"schema": "dexted-dsp/webrtc-highpass-result/v1",
            "scope": "upstream source-derived offline check; no browser, hardware, or deployment test",
            "dexted_test_base_commit": commit, "upstream_source_bytes_verified": source is not None,
            "case_sha256": hashlib.sha256(raw).hexdigest(),
            "versions": {"numpy": np.__version__, "scipy": scipy.__version__, "sympy": sympy.__version__},
            "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="verify local bytes of the pinned upstream .cc")
    parser.add_argument("--out", type=Path, help="new file for the JSON evidence")
    args = parser.parse_args()
    report = json.dumps(reproduce(FIXTURE, args.source), indent=2, allow_nan=False) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as output:
            output.write(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
