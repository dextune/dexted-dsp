#!/usr/bin/env python3
"""Native binary32/binary64 predicates vs independent Fraction/SymPy decisions.

No producer polynomial, subdivision or native helper is used by the oracle.
UNKNOWN is recorded separately, never counted as agreement on a decision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import sys

from dexted_dsp import Biquad
from dexted_dsp.native import NativeBiquad, NativeCascade
from dexted_dsp.reference import reference_decision


def symbolic_decision(rows, gamma):
    import sympy as sp
    x = sp.Symbol('c')
    numerator = sp.Poly(1, x, domain=sp.QQ)
    denominator = sp.Poly(1, x, domain=sp.QQ)
    for row in rows:
        b0, b1, b2, a1, a2 = [sp.Rational(*v.as_integer_ratio()) for v in row.coefficients]
        if not (-1 < a2 < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
            return False
        # Direct cos(2w)=2c^2-1 expansion, independent of production helpers.
        numerator *= sp.Poly(b0*b0 + b1*b1 + b2*b2 + 2*b1*(b0+b2)*x + 2*b0*b2*(2*x*x-1), x)
        denominator *= sp.Poly(1 + a1*a1 + a2*a2 + 2*a1*(1+a2)*x + 2*a2*(2*x*x-1), x)
    limit = sp.Rational(*gamma.as_integer_ratio())
    gap = limit**2 * denominator - numerator
    if gap.is_zero or gap.eval(-1) <= 0 or gap.eval(1) <= 0:
        return False
    return bool(gap.count_roots(-1, 1) == 0 and gap.eval(0) > 0)


def fixtures(precision, count, seed):
    def rows(values):
        return tuple(Biquad.from_coefficients(v, precision=precision) for v in values)
    yield 'strict-equality', rows([[1, 0, 0, 0, 0]]), 1.
    yield 'ulp-above-equality', rows([[1, 0, 0, 0, 0]]), math.nextafter(1., 2.)
    yield 'ulp-below-equality', rows([[1, 0, 0, 0, 0]]), math.nextafter(1., 0.)
    yield 'signed-zero', rows([[.5, -0., 0, -0., 0]]), 1.
    yield 'pole-cancellation-unstable', rows([[1, -2, 1, -2, 1]]), 2.
    yield 'compensating', rows([[1, -.75, 0, -.125, 0], [.75, -.09375, 0, -.75, 0]]), 1.
    yield 'compensating-reversed', rows([[.75, -.09375, 0, -.75, 0], [1, -.75, 0, -.125, 0]]), 1.
    yield 'high-q', rows([[2.6702880859375e-05, 0, -2.6702880859375e-05, 0, .99993896484375]]), 1.
    yield '32-section-scale', rows([[.5, 0, 0, 0, 0]] * 32), 1.
    tiny = math.ldexp(1., -149 if precision == 'float32' else -1074)
    largest = float.fromhex('0x1.fffffep+127' if precision == 'float32' else '0x1.fffffffffffffp+1023')
    yield 'subnormal-equality', rows([[tiny, 0, 0, 0, 0]]), tiny
    yield 'subnormal-acceptance', rows([[tiny, 0, 0, 0, 0]]), 2*tiny
    yield 'zero-tiny-threshold', rows([[0, 0, 0, 0, 0]]), math.ulp(0.)
    yield 'maximum-equality', rows([[largest, 0, 0, 0, 0]]), largest
    yield 'opposed-extreme-scales', rows([[tiny, 0, 0, 0, 0], [largest, 0, 0, 0, 0]]), 1.
    rng = random.Random(seed)
    for i in range(count):
        values = []
        for _ in range(1 + i % 4):
            radius = rng.uniform(.001, 1.05)
            angle = rng.uniform(.001, math.pi - .001)
            values.append([rng.uniform(-.5, .5) for _ in range(3)] + [-2*radius*math.cos(angle), radius*radius])
        yield f'random-{i:06d}', rows(values), float(2**rng.randint(-2, 2))


def audit(library, count=256, seed=20261129):
    import sympy
    results = []
    for precision in ('float32', 'float64'):
        biquad = NativeBiquad(library, precision=precision)
        cascade = NativeCascade(library, precision=precision)
        for case_id, rows, gamma in fixtures(precision, count, seed):
            expected = symbolic_decision(rows, gamma)
            direct = None
            if len(rows) == 1:
                direct = biquad.certify(rows[0], gamma)
                if expected != reference_decision(rows[0], gamma):
                    raise AssertionError('independent scalar Fraction and SymPy oracles disagree')
            actual = cascade.check(rows, gamma)
            mismatch = actual != 'unknown' and (actual == 'certified') != expected
            mismatch |= direct is not None and direct != expected
            results.append({'case_id': case_id, 'precision': precision,
                            'sections_hex': [r.hex_coefficients() for r in rows],
                            'gamma_hex': gamma.hex(), 'oracle_certified': expected,
                            'native_cascade': actual, 'native_biquad': direct,
                            'mismatch': bool(mismatch)})
    fixtures_bytes = json.dumps([{k: v for k, v in r.items() if k in ('case_id', 'precision', 'sections_hex', 'gamma_hex')}
                                 for r in results], sort_keys=True, separators=(',', ':')).encode()
    return {'schema': 'dexted-dsp/native-precision-audit/v1',
            'status': 'failed' if any(r['mismatch'] for r in results) else 'passed',
            'cases': len(results), 'mismatches': sum(r['mismatch'] for r in results),
            'unknown': sum(r['native_cascade'] == 'unknown' for r in results),
            'seed': seed, 'generated_cases_per_precision': count,
            'fixture_sha256': hashlib.sha256(fixtures_bytes).hexdigest(),
            'library_sha256': hashlib.sha256(Path(library).read_bytes()).hexdigest(),
            'python': sys.version, 'sympy': sympy.__version__, 'platform': platform.platform(),
            'scope': 'finite generated and analytic cases; predicate only; no external independent audit',
            'results': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--count', type=int, default=256)
    parser.add_argument('--seed', type=int, default=20261129)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not 0 <= args.count <= 100000:
        parser.error('--count must be 0..100000')
    if args.output and args.output.exists():
        parser.error('--output must name a new file; prior validation evidence is immutable')
    report = audit(args.library.resolve(), args.count, args.seed)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'results'}, indent=2))
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
