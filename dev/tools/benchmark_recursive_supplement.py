#!/usr/bin/env python3
"""Supplement v1: distinct coefficient components and four probe transitions.

Use the frozen recursive driver unchanged for every timer, worker, roundtrip,
warmup, trial, audit and source check. This wrapper accepts only --family matrix
(also the default). See docs/plan/RECURSIVE_OPTIMIZATION_V1.md for the population.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys


WRAPPER = Path(__file__).resolve()
DEPENDENCY = WRAPPER.with_name("benchmark_recursive_optimization.py")
DEPENDENCY_SHA = "39ca7120272e4d8cd042792eda4672a2ff7d4fdfca991417f2c0324409f75d3c"
EXPECTED_CORPUS_HEX_STREAM_SHA = "2372949eb60407d011b4d92078b2bfeac2337ec7b0404f7fc5c89689326bf18a"
SEED = 20261130
POLYNOMIALS = 128
REPEATED = complex(.125,-.125)

# Order is part of the fixture: the RNG and used-component set span all cases.
# Each tuple is (name, base dimension, coefficient dimension, degree, replacement).
CASES = (
    ("distinct-m1-d0",2,1,0,None),
    ("distinct-m1-d1",2,1,1,None),
    ("distinct-m2-d8",2,2,8,None),
    ("distinct-m2-d16",2,2,16,None),
    ("distinct-m3-d4",2,3,4,None),
    ("distinct-m3-d8",2,3,8,None),
    ("distinct-m4-d4",2,4,4,None),
    ("distinct-m4-d8",2,4,8,None),
    ("repeat-first-m2-d16",2,2,16,"first"),
    ("repeat-tail-m2-d16",2,2,16,"tail"),
    ("repeat-first-m4-d8",2,4,8,"first"),
    ("repeat-tail-m4-d8",2,4,8,"tail"),
)
MATRIX = tuple(case[:4] for case in CASES)


def dependency_hash():
    return hashlib.sha256(DEPENDENCY.read_bytes()).hexdigest()


def checked_dependency_hash():
    value = dependency_hash()
    if value != DEPENDENCY_SHA:
        raise SystemExit("frozen recursive driver SHA-256 mismatch: " + value)
    return value


# Check the exact file before executing it; no import-path fallback is allowed.
checked_dependency_hash()
_spec = importlib.util.spec_from_file_location("_recursive_optimization_frozen",DEPENDENCY)
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)


def corpus():
    rng = random.Random(SEED)
    used = set()

    def component():
        while True:
            value = (rng.random()-.5)/2
            if value not in used:
                used.add(value)
                return value

    def coefficient_matrix(m):
        return [[complex(component(),component()) for _ in range(m)] for _ in range(m)]

    def repeated_matrix(m):
        return [[REPEATED for _ in range(m)] for _ in range(m)]

    result = {}
    for name,n,m,degree,replacement in CASES:
        base = [[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                 for _ in range(n)] for _ in range(n)]
        polynomials = [[coefficient_matrix(m) for _ in range(degree+1)]
                       for _ in range(POLYNOMIALS)]
        # Generate every unique value first. Never rewind RNG draws or remove
        # replaced components from the corpus-wide used set.
        if replacement == "first":
            for polynomial in polynomials:
                polynomial[0] = repeated_matrix(m)
        elif replacement == "tail":
            for polynomial in polynomials:
                for k in range(1,degree+1):
                    polynomial[k] = repeated_matrix(m)
        result[name] = (base,polynomials,degree)
    return result


# ROOT was captured from the original adjacent driver and remains the repo.
# __file__ selects this wrapper for subprocesses and its before/after digest;
# workers therefore build exactly the same supplementary fixture as the parent.
bench.MATRIX = MATRIX
bench.corpus = corpus
bench.__file__ = str(WRAPPER)
bench.__doc__ = __doc__


def annotate_output(output,before,after,after_error):
    """Append dependency provenance only after the frozen driver has finished."""
    report = json.loads(output.read_text())
    dependency = str(DEPENDENCY.relative_to(bench.ROOT))
    unchanged = before == after == DEPENDENCY_SHA and after_error is None
    report["driver_dependencies_before"] = {dependency:before}
    report["driver_dependencies_after"] = {dependency:after}
    report["driver_dependencies_unchanged"] = unchanged
    report["supplement"] = {
        "name":"distinct-components-and-probe-transitions/v1",
        "base_driver_sha256_expected":DEPENDENCY_SHA,
        "inherited_fixture_sha256_scope":"unused frozen SOS manifest; no SOS cases in this run",
        "expected_corpus_hex_stream_sha256":EXPECTED_CORPUS_HEX_STREAM_SHA,
        "corpus_fingerprint_observation":"validated by pre-run fixture generation; not observed per worker",
        "corpus_fingerprint_encoding":(
            "In case order: compact JSON [name,n,m,degree,replacement], then base and "
            "polynomial cells in row-major order as real.hex()+','+imag.hex()+';' (UTF-8)."),
        "polynomials_per_case":POLYNOMIALS,
        "generated_unique_components":sum(POLYNOMIALS*(d+1)*m*m*2 for _,_,m,d,_ in CASES),
        "replacement_value_hex":[REPEATED.real.hex(),REPEATED.imag.hex()],
        "cases":[{"name":name,"base_dimension":n,"coefficient_dimension":m,
                  "degree":d,"replacement":replacement}
                 for name,n,m,d,replacement in CASES],
    }
    if not unchanged:
        report["failures"].append("supplement driver dependency changed: " +
                                  (after_error if after_error is not None else str(after)))
        report["passed"] = False
    output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")


def main():
    # The original parser owns all benchmark arguments. Only restrict the
    # family and locate the output for untimed dependency provenance.
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--family")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--worker",type=Path)
    args,_ = parser.parse_known_args()
    if args.family not in (None,"matrix"):
        parser.error("the supplementary population supports only --family matrix")
    if args.family is None:
        sys.argv.extend(("--family","matrix"))
    before = checked_dependency_hash()
    output_existed = args.output is not None and args.output.exists()
    unchanged = True
    try:
        bench.main()
    finally:
        after_error = None
        try:
            after = dependency_hash()
        except OSError as error:
            after = None
            after_error = repr(error)
        unchanged = before == after == DEPENDENCY_SHA and after_error is None
        # In particular, never touch evidence the original driver refused to
        # overwrite, and never emit metadata into a worker's stdout protocol.
        if (args.worker is None and args.output is not None and not output_existed
                and args.output.exists()):
            annotate_output(args.output,before,after,after_error)
    if not unchanged:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
