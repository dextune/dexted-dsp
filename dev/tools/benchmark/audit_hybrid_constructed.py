#!/usr/bin/env python3
"""Finite cross-review using polynomials with known real-root factorizations.

Run with PYTHONPATH pointing at the frozen source revision being reviewed.
This independent fixture generator uses no root solver to obtain expected
answers. It is finite evidence, not an implementation correctness proof.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import random
import subprocess

import dexted_dsp.hybrid as hybrid
from dexted_dsp._exact_poly import sturm_summary
from dexted_dsp.verify_hybrid import _Budget, _sturm


def multiply(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, left in enumerate(a):
        for j, right in enumerate(b):
            out[i + j] += left * right
    return out


def fixtures():
    rng = random.Random(18473261129)
    roots = [Fraction(v) for v in (-3, -2, -1, 0, 1, 2, 3)]
    roots += [Fraction(-2, 3), Fraction(-1, 7), Fraction(1, 9), Fraction(5, 6)]
    for _ in range(120):
        chosen = [rng.choice(roots) for _ in range(rng.randint(1, 4))]
        polynomial = [1]
        for root in chosen:
            for _ in range(rng.randint(1, 4)):
                polynomial = multiply(polynomial, [-root.numerator, root.denominator])
        # These factors have no real roots and are strictly positive.
        for _ in range(rng.randint(1, 2)):
            polynomial = multiply(polynomial, [rng.randint(1, 7), 0, 1])
        count = len({r for r in chosen if -1 < r < 1})
        endpoint = any(abs(r) == 1 for r in chosen)
        for sign in (-1, 1):
            p = [sign * v for v in polynomial]
            yield p, count, endpoint, not endpoint and count == 0 and p[0] > 0
    for multiplicity in range(1, 5):
        polynomial = [1, 0, 1]
        for _ in range(multiplicity):
            polynomial = multiply(polynomial, [-1, 0, 2])
        for sign in (-1, 1):
            yield [sign * v for v in polynomial], 2, False, False
    for value in (-1, 0, 1):
        yield [value], 0, value == 0, value > 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    cases = list(fixtures())
    counts = {'cases': 0, 'strict_positive': 0, 'not_strict_positive': 0,
              'endpoint_or_zero_cases': 0, 'sturm_counts_checked': 0,
              'mismatches': 0, 'unknown': 0}
    failures = []
    for index, (p, roots, endpoint, positive) in enumerate(cases):
        counts['cases'] += 1
        counts['strict_positive' if positive else 'not_strict_positive'] += 1
        counts['endpoint_or_zero_cases'] += int(endpoint)
        result = hybrid.prove_positive_hybrid(p, max_depth=0, max_nodes=1)
        counts['unknown'] += int(result['status'] == 'unknown')
        expected = 'certified' if positive else 'condition_failed'
        if result['status'] != expected:
            failures.append({'index': index, 'kind': 'decision', 'expected': expected,
                             'actual': result['status']})
        if not endpoint:
            producer, _ = sturm_summary(p)
            consumer = _sturm([Fraction(v) for v in p], _Budget(262_144, 1_000_000))
            counts['sturm_counts_checked'] += 1
            for name, summary in [('producer', producer), ('consumer', consumer)]:
                if summary is None or summary['roots_open_interval'] != roots:
                    failures.append({'index': index, 'kind': name + '_root_count',
                                     'expected': roots, 'actual': summary})
    counts['mismatches'] = len(failures)
    import importlib
    hybrid_path = Path(hybrid.__file__).resolve()
    root = next((p for p in hybrid_path.parents if (p / '.git').exists()), None)
    if root is None:
        raise ValueError("audit requires an import from a clean source checkout")
    sources = [
        Path(importlib.import_module(f'dexted_dsp.{name}').__file__).resolve().relative_to(root).as_posix()
        for name in ('_exact_poly', 'hybrid', 'prepared', 'verify_hybrid',
                     'model', 'biquad', 'cascade', 'request')
    ]
    record = {
        'schema': 'dexted-dsp/review-constructed-polynomials/v1',
        'review_scope': 'internal project cross-review; finite constructed polynomial range',
        'source_revision': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        'source_sha256': {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in sources},
        'generator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'fixture_sha256': hashlib.sha256(json.dumps(cases, separators=(',', ':')).encode()).hexdigest(),
        'python': platform.python_version(), 'seed': 18473261129,
        'max_degree': max(len(p) - 1 for p, *_ in cases),
        'max_input_integer_bits': max(abs(v).bit_length() for p, *_ in cases for v in p),
        'counts': counts, 'failures': failures,
        'limitations': 'No exhaustive input claim, no runtime/RSS proof, no external human sign-off.',
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'source_revision': record['source_revision'], 'counts': counts,
                      'max_degree': record['max_degree'], 'output': str(args.output)}))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
