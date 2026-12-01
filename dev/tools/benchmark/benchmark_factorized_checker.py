#!/usr/bin/env python3
"""F01 same-proof internal microbenchmark; no timing threshold in CI."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp import verify_hybrid as checker

ROOT = Path(__file__).resolve().parents[3]
BASELINE = '8421f227bc34f1675abc4719eb0de87ca819d244'
FIXTURE = ROOT / 'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
FIXTURE_SHA = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'


# Baseline factorized consumer reproduced verbatim except qualified helpers;
# all other verifier operations, proof parsing and caller identity are shared.
def baseline_factorized_bound(rows, gamma, budget):
    def extrema(p):
        c, b, a = p
        points = [F(-1), F(1)]
        if a:
            vertex = budget.divide(-b, budget.multiply(F(2), a))
            if -1 < vertex < 1:
                points.append(vertex)
        values = [checker._evaluate(p, point, budget) for point in points]
        return min(values), max(values)
    upper = F(1)
    for row in rows:
        b0, b1, b2, a1, a2 = [budget.check(F(value)) for value in row.coefficients]
        _, n_hi = extrema(checker._square(b0, b1, b2, budget))
        d_lo, _ = extrema(checker._square(F(1), a1, a2, budget))
        if d_lo <= 0:
            return False
        upper = budget.multiply(upper, budget.divide(n_hi, d_lo))
    return upper < budget.multiply(F(gamma), F(gamma))


def run():
    raw = FIXTURE.read_bytes()
    if sha256(raw).hexdigest() != FIXTURE_SHA:
        raise ValueError('frozen fixture changed')
    cases = json.loads(raw)['cases']
    for precision in ('float32', 'float64'):
        for n in (2, 4, 8, 16, 32):
            cases.append({'id': f'factorized-control/{precision}/{n}',
                          'precision': precision, 'expected': 'certified',
                          'sections_hex': [[x.hex() for x in (.25,.0625,-.125,.125,.25)]]*n,
                          'max_gain_hex': float(1).hex()})
    records = []
    optimized = checker._factorized_bound
    for case in cases:
        precision = case['precision']
        rows = tuple(Biquad.from_coefficients([float.fromhex(x) for x in row],
                     precision=precision) for row in case['sections_hex'])
        gamma = float.fromhex(case['max_gain_hex'])
        report = certify_hybrid_cascade(rows, gamma, precision=precision)
        if report['status'] != case['expected']:
            raise ValueError('producer mismatch: '+case['id'])
        check = (checker.verify_hybrid_cascade if report['certified']
                 else checker.verify_hybrid_rejection)
        samples = {'baseline': [], 'optimized': []}
        for i in range(35):
            lanes = [('baseline', baseline_factorized_bound), ('optimized', optimized)]
            if i % 2:
                lanes.reverse()
            for name, fn in lanes:
                with patch.object(checker, '_factorized_bound', fn):
                    t0 = perf_counter_ns()
                    valid = check(report, rows, gamma, precision=precision)
                    elapsed = perf_counter_ns()-t0
                if not valid:
                    raise ValueError('consumer mismatch: '+case['id']+'/'+name)
                if i >= 5:
                    samples[name].append(elapsed)
        def summary(ns):
            s = sorted(ns)
            def q(p):
                i=(len(s)-1)*p
                k=int(i)
                return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
            return {'p50_ms': statistics.median(s)/1e6, 'p95_ms': q(.95), 'p99_ms': q(.99)}
        summaries = {name: summary(ns) for name, ns in samples.items()}
        records.append({'id': case['id'], 'precision': precision,
                        'sections': len(rows), 'status': report['status'],
                        'proof_kind': report['proof']['kind'],
                        'proof_sha256': sha256(json.dumps(report, sort_keys=True,
                            separators=(',', ':')).encode()).hexdigest(),
                        'samples_ns': samples, 'summary': summaries,
                        'speedup_p50': summaries['baseline']['p50_ms']/summaries['optimized']['p50_ms']})
    return {'schema': 'dexted-dsp/factorized-checker-pilot/v1',
            'source_sha': subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'baseline_sha': BASELINE, 'fixture_sha256': FIXTURE_SHA,
            'candidate_source_sha256': sha256((ROOT/'src/python/dexted_dsp/certification/verify_hybrid.py').read_bytes()).hexdigest(),
            'driver_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'host': platform.platform(), 'python': sys.version, 'processor': platform.processor(),
            'trials': 30, 'warmups': 5, 'case_count': len(records),
            'timed_observations': len(records)*60, 'results': records,
            'scope': 'Same in-memory public independent verifier, identical proof and inputs. No producer, parsing, I/O or worker timing; shared CI host, not external reproduction.'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    result = run()
    with args.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    # Machine-readable raw data in CI log as well as artifact.
    print('F01_EVIDENCE_JSON='+json.dumps(result, separators=(',', ':')))
