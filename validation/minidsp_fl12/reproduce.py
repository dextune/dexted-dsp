#!/usr/bin/env python3
"""Reproduce the exploratory miniDSP FL12 comparison from a source checkout."""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

import control
import numpy as np
from scipy import optimize, signal
import slycot

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from sympy_oracle_audit import oracle_verdict

PINS = {"numpy": "2.3.5", "scipy": "1.17.0", "sympy": "1.14.0",
        "control": "0.10.2", "slycot": "0.7.1"}


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_cli(*args, expected_code=0):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run([sys.executable, "-m", "dexted_dsp", *map(str, args)],
                          cwd=ROOT, env=env, text=True, capture_output=True, timeout=20)
    if proc.returncode != expected_code:
        raise RuntimeError(f"CLI {args[0]} exited {proc.returncode}: {proc.stdout}{proc.stderr}")
    return json.loads(proc.stdout)


def comparison(sos, fs, cap):
    def response(angles):
        return signal.freqz_sos(sos, worN=angles)[1]

    def observation(peak, angle):
        if not (math.isfinite(peak) and math.isfinite(angle) and 0 <= angle <= np.pi + 1e-10):
            raise ValueError("non-finite or out-of-band numerical result")
        return {"gain": float(peak), "hz": float(angle * fs / (2.0 * math.pi)),
                "below_cap_numerically": bool(peak < cap)}

    result = {}
    for n in (1024, 65537):
        grid = np.linspace(0.0, np.pi, n)
        magnitude = abs(response(grid))
        i = int(np.argmax(magnitude))
        peak, angle = float(magnitude[i]), float(grid[i])
        result[f"grid_{n}"] = observation(peak, angle)
    # Refine only the largest dense-grid bin and retain the sampled peak.
    # This is a peak estimate, not a proof of completeness.
    if 0 < i < len(grid) - 1:
        lo, hi = grid[i-1:i+2:2]
        refined = optimize.minimize_scalar(
            lambda t: -float(abs(response([lo + t * (hi - lo)])[0])),
            bounds=(0.0, 1.0), method="bounded",
            options={"xatol": 1e-8, "maxiter": 80},
        )
        if refined.success and -refined.fun > peak:
            peak, angle = -refined.fun, lo + refined.x * (hi - lo)
    result["dense_refined"] = observation(peak, angle)

    # Explicitly check backend binding; no fallback or numerical oracle.
    if control.linfnorm.__globals__.get("ab13dd") is not slycot.ab13dd:
        raise RuntimeError("python-control is not using the installed Slycot AB13DD")
    a, b, c, d = signal.tf2ss(sos[0, :3], sos[0, 3:])
    system = control.ss(a, b, c, d, 1.0)
    pole_angles = np.abs(np.angle(np.roots(sos[0, 3:])))
    probes = np.unique(np.r_[np.linspace(0.0, np.pi, 257), pole_angles])
    matrices = np.exp(1j * probes)[:, None, None] * np.eye(2) - a
    predicted = (c @ np.linalg.solve(matrices, np.broadcast_to(b, (len(probes), 2, 1))) + d).ravel()
    ref = response(probes)
    delta = float(np.max(abs(predicted - ref)))
    if not math.isfinite(delta) or delta > 5e-8 * max(1.0, float(np.max(abs(ref)))):
        raise RuntimeError("state-space realization disagrees with the SOS at sampled frequencies")
    peak, angle = control.linfnorm(system, tol=1e-10)
    result["ab13dd"] = observation(peak, angle)
    observed_delta = float(abs(peak - abs(response([angle])[0])))
    if not math.isfinite(observed_delta) or observed_delta > 5e-8 * max(1.0, peak):
        raise RuntimeError("AB13DD peak disagrees with the SOS at the returned frequency")
    result["ab13dd"].update(response_delta=observed_delta, realization_max_delta=delta)
    return result


def run_native(cxx, boost_include, directory, case, rows):
    source = directory / "fl12.cpp"
    declarations = []
    tests = []
    for i, (name, (precision, coefficients)) in enumerate(rows.items()):
        single = precision == "float32"
        literals = ", ".join(x.hex() + ("f" if single else "") for x in coefficients)
        declarations.append(f"    const {'float' if single else 'double'} c{i}[] = {{{literals}}};")
        expected = int(case["rows"][name]["expected"] == "PASS")
        fn = "certify_biquad_f32" if single else "certify_biquad_f64"
        tests.append(f"    int r{i} = dexted_dsp::{fn}(c{i}, {case['strict_max_gain'].hex()});\n"
                     f'    std::cout << "{name} " << r{i} << "\\n";\n'
                     f"    ok = ok && (r{i} == {expected});")
    source.write_text("#include <iostream>\n#include <dexted_dsp/biquad.hpp>\n"
                      "int main() {\n    bool ok = true;\n" + "\n".join(declarations + tests) +
                      "\n    return ok ? 0 : 1;\n}\n", encoding="utf-8")
    executable = directory / "fl12"
    command = [cxx, "-std=c++20", "-O2", "-I", ROOT / "cpp/include"]
    if boost_include:
        command += ["-I", boost_include]
    subprocess.run([*command, source, "-o", executable], check=True, timeout=90)
    run = subprocess.run([executable], check=True, capture_output=True, text=True, timeout=20)
    compiler = subprocess.check_output([cxx, "--version"], text=True, timeout=10).splitlines()[0]
    return {"status": "passed", "compiler": compiler,
            "verdicts": {line.split()[0]: int(line.split()[1]) for line in run.stdout.splitlines()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write JSON to a new file instead of stdout")
    parser.add_argument("--cxx", help="also compile and run the native parity check with this C++ compiler")
    parser.add_argument("--boost-include", type=Path, help="optional Boost headers for --cxx")
    args = parser.parse_args()
    if args.output is not None and args.output.exists():
        parser.error("--output may not overwrite an existing file")
    if args.boost_include and not args.cxx:
        parser.error("--boost-include requires --cxx")
    installed = {p: version(p) for p in PINS}
    if installed != PINS:
        raise RuntimeError(f"dependency version mismatch: expected {PINS}; installed {installed}")
    fixture = HERE / "case.json"
    case = json.loads(fixture.read_text(encoding="utf-8"))
    rows = {}
    for name, row in case["rows"].items():
        coefficients = row.get("coefficients")
        if coefficients is None:
            coefficients = [v / 2**row["denominator_power_of_two"] for v in row["numerators"]]
            if not np.array_equal(coefficients, np.asarray(coefficients, dtype=np.float32)):
                raise ValueError(f"{name} is not an exact binary32 fixture")
        rows[name] = row["precision"], coefficients
    if not np.array_equal(np.float32(rows["binary64_reference"][1]), rows["ordinary_binary32"][1]):
        raise RuntimeError("ordinary binary32 fixture is not the exact rounding of the reference")
    fs, cap = case["sample_rate_hz"], case["strict_max_gain"]
    result = {}
    with TemporaryDirectory(prefix="dexted-fl12-") as work:
        directory = Path(work)
        for name, (precision, coefficients) in rows.items():
            should_pass = case["rows"][name]["expected"] == "PASS"
            request, proof = directory / f"{name}.json", directory / f"{name}-proof.json"
            request.write_text(json.dumps({"type": "biquad", "precision": precision,
                                          "coefficients": coefficients, "max_gain": cap,
                                          "sample_rate_hz": fs}), encoding="utf-8")
            checked = run_cli("check", request, "--output", proof,
                              expected_code=0 if should_pass else 1)
            status = checked.get("status")
            verified = None
            if should_pass:
                verified = run_cli("verify", request, proof).get("verified")
                if verified is not True or status != "certified":
                    raise RuntimeError(f"positive check or proof mismatch: {name}")
            elif status not in ("condition_failed", "gain_limit_not_met"):
                raise RuntimeError(f"unexpected failure category: {name}: {status}")
            sos = [coefficients[:3] + [1.0] + coefficients[3:]]
            truth = oracle_verdict(sos, cap)
            if truth != ("certified" if should_pass else "gain_limit_not_met"):
                raise RuntimeError(f"exact reference disagrees with the expected result: {name}: {truth}")
            numeric = comparison(np.array(sos), fs, cap)
            expected_numeric = {
                "grid_1024": True,  # regression: coarse grid falsely PASSES the rounded row
                "grid_65537": should_pass, "dense_refined": should_pass, "ab13dd": should_pass,
            }
            if any(numeric[k]["below_cap_numerically"] != v for k, v in expected_numeric.items()):
                raise RuntimeError(f"numerical demonstration changed on {name}: {numeric}")
            result[name] = {"precision": precision, "cli_status": status,
                            "positive_certificate_reverified": verified, "oracle_status": truth,
                            "numeric": numeric}
        native = (run_native(args.cxx, args.boost_include, directory, case, rows)
                  if args.cxx else {"status": "not_requested"})
    report = {"schema": "dexted-dsp/exploratory-fl12/v1", "case_id": case["case_id"],
              "scope": case["scope"], "sample_rate_hz": fs, "strict_max_gain": cap,
              "fixture_sha256": file_digest(fixture), "reproducer_sha256": file_digest(Path(__file__)),
              "engine_revision": subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"],
                                                          text=True, timeout=10).strip(),
              "platform": platform.platform(), "python": platform.python_version(),
              "dependencies": installed, "native": native, "cases": result}
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, allow_nan=False)
            output.write("\n")
    else:
        print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
