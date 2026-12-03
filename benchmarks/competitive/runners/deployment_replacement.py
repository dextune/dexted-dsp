"""Offline replacement of a strict SOS deployment decision, with exact reference."""
from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
from time import perf_counter_ns
import warnings

import control
import numpy as np
import scipy
from scipy import signal
import slycot
import sympy

import dexted_dsp
from dexted_dsp import Biquad, check_sos, export_cmsis_c_header, from_sos, parse_autoeq_txt

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dev' / 'tools' / 'validation'))
from sympy_oracle_audit import oracle_verdict

AUTOEQ_REV = '7ae0f56d53074872b028649617a22bbb4232feb7'
PRESETS = {
    'over-ear': ('AKG K371', 'AKG K702', 'Audio-Technica ATH-M50x',
                 'Beyerdynamic DT 770 Pro', 'Sennheiser HD 600', 'Sennheiser HD 650'),
    'in-ear': ('Etymotic ER2XR', 'Moondrop Aria', 'Shure SE215'),
}
ADDITIONAL_PRESETS = {
    'over-ear': ('Beyerdynamic DT 990 Pro', 'Sennheiser HD 560S', 'Sennheiser HD 599'),
    'in-ear': ('Etymotic ER4XR', 'Moondrop Blessing 2', 'Tin HiFi T2'),
}
METHODS = ('scipy-512', 'scipy-16384', 'python-control', 'dexted')
TRIALS = 7


def git_at(checkout, *args):
    return subprocess.check_output(['git', '-C', str(checkout), *args], timeout=45)


def preset_bytes(checkout, family, name):
    path = f'results/oratory1990/{family}/{name}/{name} ParametricEQ.txt'
    return path, git_at(checkout, 'show', f'{AUTOEQ_REV}:{path}')


def public_cases(checkout, *, expanded=False):
    for family, original in PRESETS.items():
        names = original + ADDITIONAL_PRESETS[family] if expanded else original
        for name in names:
            path, source = preset_bytes(checkout, family, name)
            for fs in (44100, 48000):
                sections = parse_autoeq_txt(source.decode(), sample_rate_hz=fs).sections
                binary32 = tuple(Biquad.from_coefficients(s.coefficients, precision='float32')
                                 for s in sections)
                export = export_cmsis_c_header(sections, fmt='q15', optimize_stages=False, peak_bits=4)
                identity = {'group': 'public', 'source': path, 'source_sha256': sha256(source).hexdigest(),
                            'sample_rate': fs, 'cap': 1.0}
                yield {**identity, 'id': f'{name}/{fs}/f32', 'precision': 'f32'}, binary32
                yield {**identity, 'id': f'{name}/{fs}/q15', 'precision': 'q15',
                       'post_shift': export.post_shift, 'export_approved': export.verified,
                       'q15_coefficient_sha256': export.coefficients_sha256}, export.quantized_sections


def designed_cases():
    for name, q, gain in (('peak-under-cap', 12000, 0.95), ('peak-over-cap', 12000, 1.03),
                          ('narrow-monitor-peak', 2400, 1.005)):
        w0 = (5087.5 if q == 12000 else 3509.5) / 16384
        b, a = signal.iirpeak(w0, q)
        yield name, from_sos([np.r_[gain*b, a]])
    for name, cut, kind in (('monitor-crossover', 0.05, 'lowpass'), ('input-dc-blocker', 0.003, 'highpass')):
        rows = signal.butter(4, cut, btype=kind, output='sos')
        rows[0, :3] *= 0.95
        yield name, from_sos(rows)
    yield 'unity-strict-boundary', (Biquad.from_coefficients([1, 0, 0, 0, 0]),)


def strictly_stable(sos):
    for row in sos:
        a1, a2 = (Fraction(float(value)) for value in row[4:])
        if not abs(a2) < 1 or not 1 + a2 > abs(a1):
            return False
    return True


def measured_grid(sos, cap, grid):
    if not strictly_stable(sos):
        return {'decision': 'reject', 'reason': 'section instability'}
    peak = float(np.abs(signal.freqz_sos(sos, worN=grid)[1]).max())
    return {'decision': 'approve' if peak < cap else 'reject', 'peak': peak}


def control_estimate(sos, cap):
    if not strictly_stable(sos):
        return {'decision': 'reject', 'reason': 'section instability'}
    try:
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter('always')
            states = [control.ss(*signal.tf2ss(row[:3], row[3:]), dt=1.0) for row in sos]
            peak, frequency = control.linfnorm(control.series(*states), tol=1e-10)
        if messages:
            return {'decision': 'unknown', 'reason': 'solver warning',
                    'warnings': [str(warning.message) for warning in messages]}
    except (ArithmeticError, RuntimeError, ValueError, np.linalg.LinAlgError) as exc:
        return {'decision': 'unknown', 'reason': type(exc).__name__, 'detail': str(exc)}
    if not math.isfinite(float(peak)):
        return {'decision': 'unknown', 'reason': 'nonfinite numerical peak'}
    guard = 1e-8 * cap
    verdict = 'unknown' if abs(peak-cap) <= guard else ('approve' if peak < cap else 'reject')
    return {'decision': verdict, 'peak': float(peak),
            'peak_rad_per_sample': float(frequency) if np.isfinite(frequency) else None}


def exact_gate(sections, cap):
    result = check_sos(sections, max_gain=cap)
    if result.verified:
        decision = 'approve'
    elif result.math_status in ('condition_failed', 'gain_limit_not_met', 'denominator_not_schur'):
        decision = 'reject'
    else:
        decision = 'unknown'
    return {'decision': decision, 'math_status': result.math_status, 'proof_status': result.proof_status,
            'input_digest': result.input_digest}


def experiment(identity, sections, grids, rng):
    sos = [list((*section.b, *section.a)) for section in sections]
    array = np.asarray(sos)
    cap = identity['cap']
    functions = {
        'scipy-512': lambda: measured_grid(array, cap, grids[0]),
        'scipy-16384': lambda: measured_grid(array, cap, grids[1]),
        'python-control': lambda: control_estimate(array, cap),
        'dexted': lambda: exact_gate(sections, cap),
    }
    results = {name: call() for name, call in functions.items()}
    times = {name: [] for name in functions}
    for _ in range(TRIALS):
        for name in rng.sample(METHODS, len(METHODS)):
            start = perf_counter_ns()
            measured = functions[name]()
            times[name].append(perf_counter_ns() - start)
            if measured['decision'] != results[name]['decision']:
                raise RuntimeError(f'nonreproducible verdict {identity["id"]}/{name}')

    expected = oracle_verdict(sos, cap)
    if 'export_approved' in identity:
        assert identity['export_approved'] == (results['dexted']['decision'] == 'approve')
    return {**identity, 'sections': len(sections),
            'coefficient_sha256': sha256(np.asarray(sos, dtype='<f8').tobytes()).hexdigest(),
            'oracle': expected, 'methods': results, 'raw_ns': times}


def summarize(rows):
    summaries = {}
    for group in ('public', 'designed'):
        selected = [row for row in rows if row['group'] == group]
        tables = {}
        for method in METHODS:
            pairs = [(row['oracle'] == 'certified', row['methods'][method]['decision']) for row in selected]
            timings = [elapsed / 1000 for row in selected for elapsed in row['raw_ns'][method]]
            tables[method] = {
                'correct_approve': sum(truth and decision == 'approve' for truth, decision in pairs),
                'correct_reject': sum(not truth and decision == 'reject' for truth, decision in pairs),
                'false_approve': sum(not truth and decision == 'approve' for truth, decision in pairs),
                'false_reject': sum(truth and decision == 'reject' for truth, decision in pairs),
                'unknown': sum(decision == 'unknown' for _, decision in pairs),
                'p50_us': round(float(np.percentile(timings, 50)), 3),
                'p95_us': round(float(np.percentile(timings, 95)), 3),
            }
        summaries[group] = {'cases': len(selected), 'norm_passes': sum(row['oracle'] == 'certified' for row in selected),
                            'instability': sum(row['oracle'] == 'denominator_not_schur' for row in selected),
                            'methods': tables}
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq', required=True, type=Path)
    parser.add_argument('--expanded', action='store_true', help='include six additional pinned public presets')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output must be a new path')
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    grids = tuple(np.linspace(0, np.pi, bins + 1) for bins in (512, 16384))
    rng = random.Random(20261203)
    environment = dict(platform=platform.platform(), cpu=cpu, python=platform.python_version(),
                       numpy=np.__version__, scipy=scipy.__version__, control=control.__version__,
                       slycot=slycot.__version__, sympy=sympy.__version__, dexted=dexted_dsp.__version__,
                       autoeq_revision=AUTOEQ_REV, repeats=TRIALS, expanded=args.expanded)
    print(json.dumps({'environment': environment}), flush=True)
    cases = list(public_cases(args.autoeq, expanded=args.expanded))
    for name, sections in designed_cases():
        cases.append(({'id': name, 'group': 'designed', 'cap': 1.0, 'precision': 'f64'}, sections))
    rows = []
    for identity, sections in cases:
        row = experiment(identity, sections, grids, rng)
        print(json.dumps({'id': row['id'], 'oracle': row['oracle'],
                          'decisions': {k: v['decision'] for k, v in row['methods'].items()}}), flush=True)
        rows.append(row)
    summary = summarize(rows)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump({'environment': environment, 'summary': summary, 'cases': rows},
                  stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(summary, indent=2))
    return int(any(group['methods']['dexted']['false_approve'] or group['methods']['dexted']['false_reject']
                   for group in summary.values()))


if __name__ == '__main__':
    raise SystemExit(main())
