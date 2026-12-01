#!/usr/bin/env python3
"""Compare sampled SOS peaks, SLICOT AB13DD and Dexted on the frozen nine fixtures.

Numerical estimators (including AB13DD) are not certificates. Timing is a local,
warm, in-process pilot; read the companion runbook before comparing costs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import sys
from time import perf_counter_ns
import warnings

import control as ct
import numpy as np
import scipy
from scipy import optimize, signal
import slycot
import sympy

PINS = {"control": "0.10.2", "numpy": "2.3.5", "scipy": "1.17.0",
        "slycot": "0.7.1", "sympy": "1.14.0"}
BASELINE_REVISION = "ae8b90e459f97b111a86f6c34a0e215ca6dd1f80"
FIXTURE_SHA256 = "ddf123b7bcd6176629b29fd1ce287656de9dcad9662b4ccd3527b8b9d9b7a8a3"
EXPECTED_ORIGINAL_NINE = (
    "butter-lowpass-2-0.02", "butter-lowpass-4-0.12", "cheby1-lowpass-4-0.2",
    "ellip-lowpass-4", "iirpeak-0.01-100", "iirpeak-0.49-10000",
    "hidden-peak-adversarial", "compensating-two-sections", "strict-unity-boundary",
)
METHODS = ("scipy_1024", "scipy_65537", "scipy_65537_local", "slicot_ab13dd", "dexted_certify_verify")
REL_DECISION_BAND = 1e-9
MAX_CANDIDATES = 64
CERT_PARAMS = {"max_depth": 32, "max_nodes": 5000}
SEED = 20261129


def cascade_state_space(sos):
    """Compose second-order realizations without a high-order polynomial."""
    a, b, c, d = signal.tf2ss(sos[0, :3], sos[0, 3:])
    for section in sos[1:]:
        e, f, g, h = signal.tf2ss(section[:3], section[3:])
        a, b, c, d = (
            np.block([[a, np.zeros((a.shape[0], e.shape[1]))], [f @ c, e]]),
            np.vstack((b, f @ d)),
            np.hstack((h @ c, g)),
            h @ d,
        )
    return ct.ss(a, b, c, d, 1.0)


def response(sos, frequencies):
    return signal.freqz_sos(sos, worN=frequencies)[1]


def grid_peak(sos, omega):
    magnitudes = np.abs(response(sos, omega))
    if not np.isfinite(magnitudes).all():
        raise ValueError("non-finite SOS response")
    i = int(np.argmax(magnitudes))
    return float(magnitudes[i]), float(omega[i])


def local_peak(sos, omega):
    """Refine the strongest local maxima on the dense grid, not a global proof."""
    mags = np.abs(response(sos, omega))
    if not np.isfinite(mags).all():
        raise ValueError("non-finite SOS response")
    best_i = int(np.argmax(mags))
    best = float(mags[best_i]), float(omega[best_i])
    mid = mags[1:-1]
    # A flat plateau isn't a strict local maximum. Retain sampled maximum
    # regardless of whether its bin becomes a refinement candidate.
    candidates = np.flatnonzero(((mid > mags[:-2]) & (mid >= mags[2:])) |
                                ((mid >= mags[:-2]) & (mid > mags[2:]))) + 1
    top = sorted(candidates.tolist(), key=lambda i: (-mags[i], i))[:MAX_CANDIDATES]
    success = 0
    for i in top:
        # Minimize a unit-interval argument rather than absolute frequency.
        # This avoids xatol becoming ineffective around frequencies of order 1.
        start, width = float(omega[i-1]), float(omega[i+1] - omega[i-1])
        fn = lambda t: -float(abs(response(sos, [start + width*t])[0]))
        opt = optimize.minimize_scalar(fn, method="bounded", bounds=(0., 1.),
                                       options={"xatol": 1e-8, "maxiter": 80})
        if opt.success and math.isfinite(opt.fun):
            success += 1
            if -opt.fun > best[0]:
                best = float(-opt.fun), float(start + width*opt.x)
    return (*best, {"grid_candidates": int(len(candidates)), "refinements": len(top),
                    "refinements_succeeded": success})


def numerical_verdict(peak, bound):
    if not math.isfinite(peak) or peak < 0.0:
        return "unavailable"
    margin = REL_DECISION_BAND * max(abs(peak), abs(bound))
    if abs(peak - bound) <= margin:
        return "borderline"
    return "pass" if peak < bound else "reject"


def prep_slicot(sos):
    """Require approximate realization equivalence before using AB13DD."""
    system = cascade_state_space(sos)
    pole_angles = [abs(np.angle(pole)) for row in sos for pole in np.roots(row[3:])]
    sample = np.unique(np.r_[np.linspace(0., np.pi, 257), pole_angles])
    z = np.exp(1j * sample)
    ref = response(sos, sample)
    matrix = z[:, None, None] * np.eye(system.nstates) - system.A[None, :, :]
    rhs = np.broadcast_to(system.B, (len(sample), *system.B.shape))
    predicted = (system.C @ np.linalg.solve(matrix, rhs) + system.D).reshape(-1)
    if not np.isfinite(predicted).all() or not np.isfinite(ref).all():
        raise ValueError("non-finite state-space response cross-check")
    observed = float(np.max(np.abs(predicted - ref)))
    reference_scale = float(np.max(np.abs(ref)))
    limit = 5e-8 * max(1.0, reference_scale)
    if observed > limit:
        raise ValueError(f"sectionwise realization response disagreement: {observed:.3g} > {limit:.3g}")
    condition = float(np.max(np.linalg.cond(matrix)))
    if not math.isfinite(condition):
        raise ValueError("non-finite sampled state-space condition number")
    return system, {"sample_count": int(len(sample)), "max_complex_response_delta": observed,
                    "global_delta_limit": limit, "reference_max_abs": reference_scale,
                    "state_count": system.nstates,
                    "max_grid_condition_number": condition}


def peak_slicot(system):
    # Verify Python-control wired the installed backend; linfnorm has no fallback.
    if ct.linfnorm.__globals__.get("ab13dd") is not slycot.ab13dd:
        raise RuntimeError("control.linfnorm does not expose installed slycot.ab13dd")
    return tuple(float(x) for x in ct.linfnorm(system, tol=1e-10))


def safe_call(fn):
    try:
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            v = fn()
        return v, [f"{type(w.message).__name__}: {w.message}" for w in captured], None
    except (ValueError, ArithmeticError, RuntimeError, np.linalg.LinAlgError) as e:
        return None, [], f"{type(e).__name__}: {e}"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def measurement_host():
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8")
        model = next((line.split(":", 1)[1].strip() for line in cpuinfo.splitlines()
                      if line.partition(":")[0].strip() == "model name"), None)
    except OSError:
        model = None
    available = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
    return {"platform": platform.platform(), "machine": platform.machine(),
            "cpu_model": model or platform.processor() or None, "available_logical_cpus": available}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="Dexted DSP source checkout")
    parser.add_argument("--out", required=True, type=Path, help="new JSON report (never overwritten)")
    parser.add_argument("--trials", default=30, type=int, help="warm trials per method and fixture (>=30)")
    args = parser.parse_args()
    if args.trials < 30:
        parser.error("--trials must be at least 30")
    if args.out.exists():
        parser.error("--out already exists")
    versions = {x.__name__: x.__version__ for x in (ct, np, scipy, slycot, sympy)}
    if versions != PINS:
        parser.error(f"dependency pins differ: expected {PINS}; installed {versions}")
    repo = args.repo.resolve()
    oracle_dir = next((d for d in ("dev/tools/validation", "dev/tools", "tools")
                       if (repo / d / "sympy_oracle_audit.py").is_file()), None)
    if oracle_dir is None:
        parser.error("logical oracle script is unavailable in the chosen source checkout")
    python_src = repo / "src/python" if (repo / "src/python/dexted_dsp").is_dir() else repo / "src"
    sys.path[:0] = [str(python_src), str(repo / oracle_dir)]
    from dexted_dsp import from_sos, certify_cascade, verify_cascade
    from sympy_oracle_audit import oracle_verdict
    fixture = repo / "benchmarks/suites/fixtures/designed_sos_pilot_v1.json"
    fixture_digest = digest(fixture)
    if fixture_digest != FIXTURE_SHA256:
        raise ValueError(f"frozen fixture SHA-256 changed: {fixture_digest}")
    all_cases = json.loads(fixture.read_text(encoding="utf-8"))
    if all_cases["schema"] != "dexted-dsp/designed-sos-pilot/v1":
        raise ValueError("unexpected fixture schema")
    by_id = {x["id"]: x for x in all_cases["cases"]}
    assert len(by_id) == len(all_cases["cases"])
    started_at = datetime.now(timezone.utc).isoformat()
    grids = {n: np.linspace(0., np.pi, n) for n in (1024, 65537)}
    rng = random.Random(SEED)
    cases = []
    for name in EXPECTED_ORIGINAL_NINE:
        source = by_id[name]
        sos = np.asarray(source["sos"], dtype=np.float64)
        if source["precision"] != "float32" or not np.all(sos == sos.astype(np.float32)):
            raise ValueError(f"fixture is not already binary32: {name}")
        if not np.isfinite(sos).all() or not np.all(sos[:, 3] == 1.0):
            raise ValueError(f"non-finite or non-normalized fixture: {name}")
        limit = source["max_gain"]
        oracle = oracle_verdict(source["sos"], limit)
        # Numerical methods here estimate gain for stable filters only; their
        # L-infinity gain is not an instability detector. The nine inputs have
        # exact stable denominators; refuse silently expanded case coverage.
        if oracle == "denominator_not_schur":
            raise ValueError(f"not a stable-filter gain benchmark case: {name}")

        rows = from_sos(sos, precision="float32")
        def proof_gate():
            proof = certify_cascade(rows, limit, **CERT_PARAMS)
            if proof["certified"] and not verify_cascade(proof, rows, limit):
                raise RuntimeError("positive certificate failed re-verification")
            return proof["status"]

        system, diagnostic = None, None
        ss_started = perf_counter_ns()
        prep, ss_warnings, ss_error = safe_call(lambda: prep_slicot(sos))
        ss_preparation_ns = perf_counter_ns() - ss_started
        if prep is not None:
            system, diagnostic = prep
            diagnostic["preparation_warnings"] = ss_warnings
        functions = {
            "scipy_1024": lambda: grid_peak(sos, grids[1024]),
            "scipy_65537": lambda: grid_peak(sos, grids[65537]),
            "scipy_65537_local": lambda: local_peak(sos, grids[65537]),
            "slicot_ab13dd": lambda: peak_slicot(system),
            "dexted_certify_verify": proof_gate,
        }
        methods = {}
        for m, fn in functions.items():
            val, warn, err = (None, ss_warnings, ss_error) if m == "slicot_ab13dd" and system is None else safe_call(fn)
            if m == "slicot_ab13dd" and val is not None:
                peak, freq = val
                if not math.isfinite(peak) or not math.isfinite(freq) or not 0 <= freq <= np.pi + 1e-10:
                    val, err = None, "non-finite norm/frequency or frequency outside [0, pi]"
                else:
                    check = float(abs(response(sos, [freq])[0]))
                    assert diagnostic is not None
                    diagnostic.update(peak_response_at_returned_frequency=check,
                                      peak_response_delta=abs(peak - check))
                    if abs(peak - check) > 5e-8 * max(1.0, peak, check):
                        val, err = None, "SLICOT peak gain disagrees with SOS at returned frequency"
            if val is None:
                result = {"verdict": "unavailable", "error": err}
            elif m == "dexted_certify_verify":
                result = {"verdict": "pass" if val == "certified" else
                          "unknown" if val == "unknown" else "reject", "engine_status": val}
            else:
                peak, frequency, *extras = val
                result = {"verdict": numerical_verdict(peak, limit),
                          "peak_gain": peak, "peak_rad_per_sample": frequency,
                          "strict_raw_comparison": "pass" if peak < limit else "reject"}
                if extras:
                    result.update(extras[0])
            result.update({"warnings": warn, "time_ns": [], "trial_errors": []})
            methods[m] = result
        for _ in range(args.trials):
            order = list(METHODS)
            rng.shuffle(order)
            for m in order:
                if methods[m]["verdict"] == "unavailable":
                    continue
                beg = perf_counter_ns()
                got, warn, err = safe_call(functions[m])
                elapsed = perf_counter_ns() - beg
                if not err:
                    pair_changed = (
                        got != methods[m]["engine_status"] if m == "dexted_certify_verify"
                        else got[:2] != (methods[m]["peak_gain"], methods[m]["peak_rad_per_sample"])
                    )
                    if pair_changed:
                        err = "warm trial result differs from untimed result"
                if err:
                    methods[m]["trial_errors"].append(err)
                else:
                    methods[m]["time_ns"].append(elapsed)
        for m in methods.values():
            ts = m["time_ns"]
            if len(ts) >= 2:
                m["p50_ms"] = statistics.median(ts) / 1e6
                m["p95_ms"] = statistics.quantiles(ts, n=20, method="inclusive")[18] / 1e6
        cases.append({"case": name, "family": source["family"], "precision": source["precision"],
                      "sections": len(sos), "max_gain": limit, "oracle_status": oracle,
                      "slicot_preparation_ns_including_cross_check": ss_preparation_ns,
                      "slicot_realization": diagnostic, "methods": methods})
    summary = {}
    for m in METHODS:
        counts = Counter()
        for c in cases:
            r = c["methods"][m]
            actual, oracle = r["verdict"], c["oracle_status"]
            counts[actual] += 1
            counts["false_accept"] += int(actual == "pass" and oracle != "certified")
            counts["false_reject"] += int(actual == "reject" and oracle == "certified")
            counts["trial_errors"] += len(r["trial_errors"])
            if "strict_raw_comparison" in r:
                raw = r["strict_raw_comparison"]
                counts["raw_false_accept"] += int(raw == "pass" and oracle != "certified")
                counts["raw_false_reject"] += int(raw == "reject" and oracle == "certified")
        summary[m] = dict(counts)
    src = [f"{oracle_dir}/sympy_oracle_audit.py"] + [str(p.relative_to(repo)) for p in sorted((python_src / "dexted_dsp").rglob("*.py"))]
    report = {
        "schema": "dexted-dsp/numerical-method-pilot/v1",
        "scope": "fixed nine synthetic fixtures; one VM; no measurement of production prevalence",
        "python": platform.python_version(), "host": measurement_host(), "started_at_utc": started_at,
        "dependencies": versions, "trials_per_available_case_method": args.trials,
        "fixture_baseline_revision": BASELINE_REVISION, "fixture_sha256": fixture_digest,
        "thread_environment": {k: os.environ.get(k) for k in
                               ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "comparator_sha256": digest(Path(__file__)), "source_sha256": {p: digest(repo / p) for p in src},
        "relative_decision_band": REL_DECISION_BAND, "dexted_budget": CERT_PARAMS, "seed": SEED,
        "slicot": "python-control.linfnorm -> installed slycot.ab13dd; tol=1e-10; 1 s sample period gives rad/sample",
        "timing": "warm method only; validated arrays, grids, and state-space prepared beforehand; includes no I/O",
        "summary": summary, "cases": cases,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(summary, indent=2))
    exact = summary["dexted_certify_verify"]
    return int(bool(exact.get("false_accept") or exact.get("false_reject") or
                    exact.get("unknown") or exact.get("unavailable") or
                    any(c.get("trial_errors") for c in summary.values())))


if __name__ == "__main__":
    raise SystemExit(main())
