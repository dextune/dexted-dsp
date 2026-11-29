#!/usr/bin/env python3
"""Replay pinned Beocreate coefficient export offline; no hardware or network I/O."""
from __future__ import annotations

import argparse
import ast
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace
from xml.etree import ElementTree

# A separate exact polynomial root count, with rational FLINT acceleration.
os.environ["SYMPY_GROUND_TYPES"] = "flint"
import numpy as np
from scipy.signal import freqz_sos
from sympy.external.gmpy import GROUND_TYPES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / p) for p in ("src", "tools")]
from dexted_dsp import certify_cascade, from_sos, verify_cascade
from sympy_oracle_audit import oracle_verdict

PROFILE_REV = "5d8945541d328fe03f05d9e543363c3964cb829a"
TOOLKIT_REV = "257412d1aa005d6697a5acfd6f67ae393f250e9c"
WRITER_PATH = "src/hifiberrydsp/hardware/adau145x.py"
WRITER_SHA = "8254888a1724b6a139931c9be6c312853b044f260f9a0c7aed36c554bf93b4d2"
PINS = {"numpy": "2.3.5", "scipy": "1.17.0", "sympy": "1.14.0", "python-flint": "0.9.0"}
SAMPLE_RATE = 48_000
CAP = 2.0
MAX_DEPTH = 48
MAX_NODES = 20_000
UNIT = 1 << 24
IDENTITY = (0, 0, UNIT, 0, 0)
NORMALIZED_IDENTITY = dict(a0=1.0, a1=0.0, a2=0.0, b0=1.0, b1=0.0, b2=0.0)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], timeout=20)


def blob(repo, revision, path):
    return git(repo, "show", f"{revision}:{path}")


def packed_writer(source):
    if sha256(source).hexdigest() != WRITER_SHA:
        raise ValueError("pinned vendor writer bytes failed their SHA-256 check")
    tree = ast.parse(source, filename=WRITER_PATH)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Adau145x")
    methods = {"write_biquad", "decimal_repr"}
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in methods]
    if {n.name for n in cls.body} != methods:
        raise ValueError("pinned writer methods not found")
    ns = {"logging": logging, "LSB_SIGMA": 2**-23}
    # Evaluate only the two hash-pinned method definitions, not imports or
    # hardware initialization. The absent SPI fallback cannot be reached.
    exec(compile(ast.Module(body=[cls], type_ignores=[]), WRITER_PATH, "exec"), ns)
    writer = ns["Adau145x"]
    captured = []

    def capture(address, words):
        captured.append((address, tuple(w & 0xffffffff for w in words)))
        return True

    writer._write_biquad_safeload = staticmethod(capture)

    def pack(address, row):
        if row["a0"] != 1:
            raise ValueError("expected a pre-normalized vendor biquad")
        coeffs = SimpleNamespace(**row)
        coeffs.normalized = lambda: coeffs
        captured.clear()
        writer.write_biquad(address, coeffs)
        if len(captured) != 1 or captured[0][0] != address or len(captured[0][1]) != 5:
            raise RuntimeError("unexpected writer output")
        return captured[0][1]

    return pack


def profile_map(profiles):
    xml = ElementTree.fromstring(blob(profiles, PROFILE_REV, "beocreate/beocreate-universal-11.xml"))
    attrs = {e.attrib["type"]: e.text for e in xml.iter("metadata")}
    mapping = {ch: tuple(map(int, attrs[f"IIR_{ch.upper()}"].split("/"))) for ch in "abcd"}
    if mapping != {"a": (691, 80), "b": (611, 80), "c": (531, 80), "d": (451, 80)}:
        raise ValueError("unexpected fixed v11 bank layout")
    return mapping


def extract(profiles, pack):
    mapping = profile_map(profiles)
    paths = git(profiles, "ls-tree", "-r", "--name-only", PROFILE_REV, "--", "speaker-presets/")
    raw = []
    groups = defaultdict(list)
    for path in paths.decode().splitlines():
        if not path.endswith(".json"):
            continue
        doc = json.loads(blob(profiles, PROFILE_REV, path))
        if doc["sampleRate"] != SAMPLE_RATE or doc["minProfileVersion"] != 11:
            raise ValueError(f"unexpected preset sample rate or version: {path}")
        if set(doc["channels"]) != set(mapping):
            raise ValueError(f"unexpected channel map: {path}")
        preset_blob = git(profiles, "rev-parse", f"{PROFILE_REV}:{path}").decode().strip()
        for ch, setting in doc["channels"].items():
            address, cells = mapping[ch]
            filters = setting["filters"]
            slots = cells // 5
            if len(filters) > slots:
                raise ValueError(f"too many filters for {path} channel {ch}")
            words = tuple(pack(address + i * 5, row)
                          for i, row in enumerate(filters + [NORMALIZED_IDENTITY] * (slots - len(filters))))
            used = tuple(row for row in words if row != IDENTITY)
            bank = {"preset": doc["id"], "channel": ch, "enabled": setting["enabled"],
                    "level": setting["level"], "delay_ms": setting["delayMs"],
                    "invert": setting["invert"], "preset_blob": preset_blob,
                    "base_address": address, "raw_words": words}
            if used:
                groups[used].append(bank)
            raw.append(bank)
    if (len(raw), sum(map(len, groups.values())), len(groups)) != (40, 36, 17):
        raise RuntimeError("unexpected total, nonidentity, or deduplicated bank count")
    return raw, groups


def measure(entry):
    bank, metadata = entry

    def signed(w):
        return w if w < 1 << 31 else w - (1 << 32)

    sos = []
    for row in bank:
        b2, b1, b0, ma2, ma1 = map(signed, row)
        if not (abs(ma2) < UNIT and UNIT - ma1 - ma2 > 0 and UNIT + ma1 - ma2 > 0):
            raise RuntimeError("quantized denominator failed exact stability check")
        sos.append([v / UNIT for v in (b0, b1, b2, UNIT, -ma1, -ma2)])
    sections = from_sos(sos, precision="float64")
    proof = certify_cascade(sections, CAP, max_depth=MAX_DEPTH, max_nodes=MAX_NODES)
    verified = verify_cascade(proof, sections, CAP) if proof["certified"] else None
    oracle = oracle_verdict(sos, CAP)
    if proof["status"] == "unknown" or verified is False or proof["certified"] != (oracle == "certified"):
        raise RuntimeError(f"unexpected engine/proof/oracle outcomes: {proof['status']} / {verified} / {oracle}")
    frequencies, response = freqz_sos(sos, worN=np.linspace(0, SAMPLE_RATE / 2, 65537), fs=SAMPLE_RATE)
    peak = int(np.argmax(abs(response)))
    return {"id": sha256(json.dumps(bank, separators=(",", ":")).encode()).hexdigest(),
            "sections": len(bank), "aliases": [(b["preset"], b["channel"]) for b in metadata],
            "engine": proof["status"], "verified": verified, "oracle": oracle,
            "sampled_gain": float(abs(response[peak])), "sampled_hz": float(frequencies[peak])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, required=True, help="local HiFiBerry dspprofiles Git repository")
    parser.add_argument("--toolkit", type=Path, required=True, help="local hifiberry-dsp Git repository")
    parser.add_argument("--output", type=Path, required=True, help="write to a new JSON path")
    parser.add_argument("--jobs", type=int, default=4, choices=range(1, 9))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("--output may not overwrite an existing file")
    installed = {p: version(p) for p in PINS}
    if installed != PINS or GROUND_TYPES != "flint":
        raise RuntimeError(f"expected pinned packages and exact FLINT arithmetic; got {installed}, {GROUND_TYPES}")
    for repo, revision, upstream, notice in (
        (args.profiles, PROFILE_REV, "debian/copyright", "dspprofiles-NOTICE.txt"),
        (args.toolkit, TOOLKIT_REV, "LICENSE", "hifiberry-dsp-LICENSE.txt"),
    ):
        if blob(repo, revision, upstream) != (HERE / notice).read_bytes():
            raise ValueError(f"vendored notice differs from pinned upstream: {notice}")
    pack = packed_writer(blob(args.toolkit, TOOLKIT_REV, WRITER_PATH))
    raw, groups = extract(args.profiles, pack)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        banks = list(pool.map(measure, groups.items()))
    refusals = [b for b in banks if b["oracle"] == "gain_limit_not_met"]
    if (sum(b["verified"] is True for b in banks) != 16 or len(refusals) != 1 or
            refusals[0]["aliases"] != [("beovox-s80", "a")] or
            not (3.19 < refusals[0]["sampled_gain"] < 3.20 and 34.7 < refusals[0]["sampled_hz"] < 34.9)):
        raise RuntimeError("expected 16 certifications and the S80 channel A refusal")
    summary = {"channel_banks": 40, "nonidentity_banks": 36, "unique_ordered_chains": 17,
               "verified_certifications": 16, "exact_refusals": 1, "unknown_or_mismatch": 0}
    result = {
        "schema": "dexted-dsp/exploratory-beocreate-banks/v1",
        "scope": "offline coefficient model only; no device readback or preset gain/delay/inversion",
        "revisions": {"dspprofiles": PROFILE_REV, "hifiberry-dsp": TOOLKIT_REV,
                      "dexted": git(ROOT, "rev-parse", "HEAD").decode().strip()},
        "platform": platform.platform(), "python": platform.python_version(), "packages": installed,
        "experimental_cap": CAP, "sample_rate_hz": SAMPLE_RATE,
        "engine_limits": {"max_depth": MAX_DEPTH, "max_nodes": MAX_NODES},
        "writer_sha256": WRITER_SHA, "reproducer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "summary": summary, "banks": banks, "raw": raw,
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
