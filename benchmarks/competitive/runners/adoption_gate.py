"""Matched deployment decisions and approval-path timings for the adoption workflow."""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import resource
import subprocess
import sys
import tempfile
from time import perf_counter_ns

import numpy as np

from deployment_replacement import (
    ROOT, control_estimate, exact_gate, measured_grid, public_cases,
)
from dexted_dsp import Biquad, __version__, certify_cascade, check_hybrid_sos, verify_cascade
from dexted_dsp.io.envelope import parse_certificate_json, read_bounded_file
from dexted_dsp.io.request import parse_filter_request

SIZES = (1, 5, 10, 20, 64)
FAMILIES = ('fir', 'first-order', 'repeated-pole', 'nyquist', 'cancellation')
OUTCOMES = ('pass', 'close-pass', 'gain-reject', 'boundary')
REPEATS = 3
FIXED_STOCK = ROOT / 'validation/runs/deployment/20261203-020022-eq-gate-replacement/decisions.json'


def analytic_cases():
    rng = random.Random(2026120304)
    for size in SIZES:
        for family in FAMILIES:
            for case in OUTCOMES:
                sign = -1 if family == 'nyquist' else 1
                rows = []
                for _ in range(size):
                    pole = rng.choice((0.125, 0.25, 0.375, 0.5, 0.625))
                    a1, a2 = -pole, 0.0
                    if family == 'fir':
                        a1 = 0.0
                    if family == 'repeated-pole':
                        a1, a2 = -2*pole, pole*pole
                    gain = 1+a1+a2
                    b = [0.5*gain, 0.25*gain, 0.25*gain]
                    if family == 'cancellation':
                        b = [1, a1, a2]
                    rows.append([b[0], sign*b[1], b[2], sign*a1, a2])
                factor = {'pass': .75, 'close-pass': 1-2**-20, 'gain-reject': 1+2**-12, 'boundary': 1}[case]
                rows[0][:3] = [factor*c for c in rows[0][:3]]
                if family == 'first-order' and case == 'boundary':
                    rows[-1][3:] = [-1.0, 0.0]
                sections = tuple(Biquad.from_coefficients(row) for row in rows)
                peak = Fraction(1)
                verdict = 'certified'
                for section in sections:
                    b0, b1, b2, a1, a2 = map(Fraction, section.coefficients)
                    if abs(a2) >= 1 or 1 + a2 <= abs(a1):
                        verdict = 'denominator_not_schur'
                        break
                    peak *= abs(b0 + sign*b1 + b2) / (1 + sign*a1 + a2)
                if verdict == 'certified' and peak >= 1:
                    verdict = 'gain_limit_not_met'
                yield dict(id=f'{family}/{size}/{case}', group='analytic', cap=1.0,
                           family=family, split='holdout' if family in ('repeated-pole', 'nyquist') else 'comparison',
                           expected=verdict, peak_exact=None if verdict == 'denominator_not_schur' else str(peak)), sections


def hybrid_gate(sections, cap):
    result = check_hybrid_sos(sections, max_gain=cap)
    verdict = ('approve' if result.verified else
               'reject' if result.math_status in ('condition_failed', 'denominator_not_schur') else 'unknown')
    return {'decision': verdict, 'math_status': result.math_status,
            'proof_status': result.proof_status, 'reason': result.reason}


def timed(function, *args, **kwargs):
    start = perf_counter_ns()
    result = function(*args, **kwargs)
    return result, perf_counter_ns() - start


def approval_profile(sections, cap, folder, number):
    src = folder/f'profile-{number}.json'
    src.write_text(json.dumps({'type':'cascade', 'sections':[s.coefficients for s in sections],
                               'max_gain':cap}), encoding='utf-8')
    phases = []
    for _ in range(REPEATS):
        data, read = timed(read_bounded_file, src)
        model, normalize = timed(parse_filter_request, data)
        proof, produce = timed(certify_cascade, model.sections, cap)
        if proof.get('status') != 'certified':
            return None
        payload, serialize = timed(json.dumps, proof, separators=(',', ':'))
        loaded, parse = timed(parse_certificate_json, payload.encode('utf-8'))
        passed, verify = timed(verify_cascade, loaded, model.sections, cap)
        assert passed
        phases.append(dict(read=read, normalize=normalize, produce=produce, serialize=serialize,
                           parse_proof=parse, verify=verify, proof_bytes=len(payload)))
    return phases


def trial(identity, sections, grid, rng, folder, number):
    sos = np.array([(*s.b, *s.a) for s in sections], dtype='<f8')
    digest = sha256(sos.tobytes()).hexdigest()
    if identity.get('coefficient_sha256', digest) != digest:
        raise ValueError(f'{identity["id"]} differs from the audited representation')
    cap = identity['cap']
    methods = {
        'legacy': lambda: exact_gate(sections, cap),
        'hybrid': lambda: hybrid_gate(sections, cap),
        'grid512': lambda: measured_grid(sos, cap, grid),
        'slycot': lambda: control_estimate(sos, cap),
    }
    verdicts = {name: fn() for name, fn in methods.items()}
    times = {name: [] for name in methods}
    for _ in range(REPEATS):
        for name in rng.sample(list(methods), len(methods)):
            result, ns = timed(methods[name])
            assert result['decision'] == verdicts[name]['decision'], (identity['id'], name)
            times[name].append(ns)
    profile = None
    if verdicts['legacy']['decision'] == 'approve' and (identity['group'] == 'public' or
            (identity.get('family') == 'first-order' and identity['id'].endswith('/pass'))):
        profile = approval_profile(sections, cap, folder, number)
    row = {**identity, 'sections': len(sections), 'coefficient_sha256': digest,
           'methods': verdicts, 'elapsed_ns': times, 'legacy_approval_profile': profile}
    print(json.dumps({'case': row['id'], 'expected': row['expected'],
                      'decisions': {k:v['decision'] for k,v in verdicts.items()}}), flush=True)
    return row, methods


def metrics(rows, key):
    results = {}
    for name in rows[0][key]:
        verdicts = [(r['expected'] == 'certified', r[key][name]['decision']) for r in rows]
        elapsed = [ns/1e6 for row in rows for ns in row['elapsed_ns'][name]]
        accepts = [ns/1e6 for row in rows if row['expected'] == 'certified'
                   and row[key][name]['decision'] == 'approve' for ns in row['elapsed_ns'][name]]
        results[name] = {
            'false_pass': sum(not truth and observed == 'approve' for truth, observed in verdicts),
            'false_reject': sum(truth and observed == 'reject' for truth, observed in verdicts),
            'unknown': sum(observed == 'unknown' for _, observed in verdicts),
            'p50_ms': float(np.percentile(elapsed, 50)), 'p95_ms': float(np.percentile(elapsed, 95)),
            'approval_p95_ms': float(np.percentile(accepts, 95)) if accepts else None,
        }
    return results


def starter_processes():
    path = ROOT/'examples/20261203-portable-sos-proof/sos.json'
    trials = []
    for _ in range(15):
        result, elapsed = timed(subprocess.run, [sys.executable, '-m', 'dexted_dsp', 'check', str(path)],
                                capture_output=True, timeout=10)
        assert result.returncode == 0, result.stderr
        trials.append(elapsed)
    return {'raw_ns': trials, 'p95_ms': float(np.percentile(trials, 95))/1e6}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output must not exist')
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    frozen = {row['id']:row for row in json.loads(FIXED_STOCK.read_text())['cases'] if row['group']=='public'}
    cases = list(analytic_cases())
    assert len(cases) == 100 and len(frozen) == 36
    for identity, sections in public_cases(args.autoeq):
        previous = frozen[identity['id']]
        cases.append(({**identity, 'expected':previous['oracle'], 'split':'public',
                       'coefficient_sha256':previous['coefficient_sha256']}, sections))
    grid = np.linspace(0, np.pi, 513)
    rng = random.Random(924)
    rows, batches = [], []
    with tempfile.TemporaryDirectory() as folder:
        for index, (identity, sections) in enumerate(cases):
            row, methods = trial(identity, sections, grid, rng, Path(folder), index)
            rows.append(row)
            batches.append(methods)
    batch_ns = {}
    for name in batches[0]:
        _, batch_ns[name] = timed(lambda: [entry[name]() for entry in batches])
    summary = {
        'public': metrics([row for row in rows if row['group']=='public'], 'methods'),
        'analytic': metrics([row for row in rows if row['group']=='analytic'], 'methods'),
        'holdout': metrics([row for row in rows if row['split']=='holdout'], 'methods'),
        'tier': {str(size):metrics([row for row in rows if row['sections']==size and row['group']=='analytic'], 'methods')
                 for size in SIZES},
        'batch_ns': batch_ns, 'starter_cli': starter_processes(),
    }
    data = {
        'environment': {'dexted':__version__, 'platform':platform.platform(), 'python':platform.python_version(),
                        'cpu':cpu, 'repeats':REPEATS, 'run_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        'summary': summary, 'cases':rows,
    }
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(summary, indent=2))
    return int(any(summary['public'][name][key] or summary['analytic'][name][key]
                   for name in ('legacy','hybrid') for key in ('false_pass','false_reject')))


if __name__ == '__main__':
    raise SystemExit(main())
