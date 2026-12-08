#!/usr/bin/env python3
"""Family-held-out CMSIS deployment qualification and reproducible timing protocol."""
from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import time
from urllib.request import urlopen

from cmsis_release_reference import reference_label
from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, load_filter_file, verify_cmsis_deployment

ROOT = Path(__file__).resolve().parents[3]
CATALOG = ROOT / 'validation' / 'oracle' / 'cmsis_release_051.json'
CATALOG_SHA256 = 'c7882b0e8971974dd03b9de1afd9c39d6542d6d93eb22134361aa045a69b422d'
P95_LIMITS = {10: 0.5, 32: 2.0, 48: 5.0, 64: 5.0}
MIN_TRIALS = 30


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _source_rows(source, input_dir, fetch):
    path = (input_dir if source['kind'] == 'autoeq' else ROOT) / source['path']
    if fetch and source['kind'] == 'autoeq' and not path.is_file():
        with urlopen(source['url'], timeout=20) as response:
            data = response.read(8193)
        if len(data) > 8192 or _digest(data) != source['sha256']:
            raise ValueError(f"unexpected upstream bytes: {source['id']}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    if _digest(data) != source['sha256']:
        raise ValueError(f"input digest mismatch: {source['id']}")
    fs = source.get('sample_rate_hz', 48000)
    if path.suffix == '.json':
        rows = json.loads(data)['sections']
        return [tuple(row[:3] + row[4:]) if len(row) == 6 and row[3] == 1 else row for row in rows], fs
    return load_filter_file(path, sample_rate_hz=fs).sections, fs


def _case(name, family, rows, *, gain=1.0, cap=Fraction(1, 2), fs=48000, fmt=None,
          split='holdout', timing=None, shift=None, sentinel=False, input_sha256=None):
    return dict(name=name, family=family, split=split, sections=rows, gain=gain, input_cap=cap,
                fs=fs, fmt=fmt, timing=timing, shift=shift, sentinel=sentinel,
                input_sha256=input_sha256)


def _difficult_cases():
    r = Fraction(255, 256)
    yield _case('review-repeated-255-256', 'review-regression',
                [(float((1-r)**2 / 2), 0., 0., float(-2*r), float(r*r))],
                fmt='q31', cap=Fraction(1), shift=1, sentinel=True, split='calibration')
    # Freeze by pole family. The known review case above is calibration only.
    for lo in (12, 25, 41, 49, 55, 59):
        p = Fraction(lo, 64)
        for delta in (0, 1):
            q = Fraction(lo + delta, 64)
            rows = [(float((1-p)*(1-q)/2), 0., 0., float(-p-q), float(p*q))]
            yield _case(f'poles-{lo}-delta-{delta}', 'repeated' if not delta else 'close-real',
                        rows, cap=Fraction(1), sentinel=True)
    for numerator in (5, 9, 17, 25):
        p = Fraction(numerator, 32)
        # Two identical low/high-pass sections provide fourth-order crossover paths.
        low = (float((1-p)**2/8), float((1-p)**2/4), float((1-p)**2/8), float(-2*p), float(p*p))
        high = (.03125, -.0625, .03125, float(-2*p), float(p*p))
        yield _case(f'crossover-low-{numerator}', 'crossover-low', [low, low])
        yield _case(f'crossover-high-{numerator}', 'crossover-high', [high, high])
    for a in (0.5, 0.625, 0.75, 0.875):
        yield _case(f'overflow-allpass-{a}', 'witnessed-overflow',
                    [(-.9*a, .9, 0., -a, 0.)], cap=Fraction(1), shift=0)
    for n in P95_LIMITS:
        # A mild recursive cascade at each width. Lock the response family and order.
        rows = [(.5, 0., 0., -.25, 0.)] * n
        yield _case(f'timing-{n}-stage', 'timing-cascade', rows, timing=n, shift=0)


def _represented(rows, result):
    bits = 15 if result.fmt == 'q15' else 31
    multiplier = 1 << (bits - result.post_shift)
    for section, shipped in zip(rows, result.raw_coefficients, strict=True):
        if hasattr(section, 'coefficients'):
            section = section.coefficients
        b0, b1, b2, a1, a2 = section
        expected = tuple(round(Fraction(x) * multiplier) for x in (b0, b1, b2, -a1, -a2))
        if bits == 15:
            expected = (expected[0], 0, *expected[1:])
        if expected != shipped:
            raise RuntimeError('export and reference disagree on represented coefficients')


def _execute(case, fmt, policy):
    before = time.perf_counter()
    candidate = export_cmsis_c_header(case['sections'], fmt=fmt, deployment_policy=policy,
                                     optimize_stages=False, diagnostics=False)
    after_export = time.perf_counter()
    if candidate.deployment_approved:
        detached = verify_cmsis_deployment(candidate.deployment_bundle, policy)
        if not detached.deployment_approved:
            raise RuntimeError(f"detached proof mismatch in {case['name']}")
    return candidate, after_export - before, time.perf_counter() - after_export


def _p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq-dir', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true', help='fetch only pinned presets into --autoeq-dir')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--trials', type=int, default=MIN_TRIALS)
    parser.add_argument('--baseline-crossover', action='store_true',
                        help='capture equivalent 48-stage application preparation, with safe preamp')
    args = parser.parse_args(argv)
    if args.trials < 1:
        parser.error('--trials must be positive')
    if _digest(CATALOG.read_bytes()) != CATALOG_SHA256:
        raise SystemExit('release catalog SHA-256 mismatch')

    cases = list(_difficult_cases())
    for source in json.loads(CATALOG.read_bytes())['sources']:
        rows, fs = _source_rows(source, args.autoeq_dir, args.fetch)
        is_long_rew = len(rows) == 48 and source['kind'] == 'repo-preset'
        cases.append(_case(source['id'], source['family'], rows, fs=fs, split=source['split'],
                           gain=1.0 if is_long_rew else 2.5,
                           cap=Fraction(1, 2) if is_long_rew else Fraction(1, 4),
                           input_sha256=source['sha256']))

    results = []
    counters = defaultdict(lambda: {k: 0 for k in ('reference_safe', 'reference_unsafe', 'reference_unresolved',
                                                   'approved', 'blocked', 'undecided', 'false_approvals',
                                                   'safe_undecided', 'false_rejections', 'unresolved_approved')})
    for case in sorted(cases, key=lambda value: (value['split'], value['family'], value['name'])):
        for fmt in (case['fmt'],) if case['fmt'] else ('q15', 'q31'):
            policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', sample_rate_hz=case['fs'],
                                           max_input=case['input_cap'], max_gain=case['gain'],
                                           post_shift=case['shift'])
            candidate, export, reverify = _execute(case, fmt, policy)
            _represented(case['sections'], candidate)
            reference, reason = reference_label(candidate.raw_coefficients, candidate.post_shift, policy)
            timing = case['timing']
            export_times, reverify_times = [export], [reverify]
            if timing:
                for _ in range(args.trials - 1):
                    retried, export, reverify = _execute(case, fmt, policy)
                    if not retried.deployment_approved or retried.deployment_bundle != candidate.deployment_bundle:
                        raise RuntimeError(f"nonrepeatable benchmark proof: {case['name']}/{fmt}")
                    export_times.append(export)
                    reverify_times.append(reverify)
            total = [a+b for a,b in zip(export_times,reverify_times,strict=True)]
            decision = ('approved' if candidate.deployment_approved else 'blocked'
                        if candidate.decision == 'constraint_violated' else 'undecided')
            group = counters[f"{case['split']}/{case['family']}/{fmt}"]
            group[f'reference_{reference}'] += 1
            group[decision] += 1
            group['false_approvals'] += reference == 'unsafe' and decision == 'approved'
            group['false_rejections'] += reference == 'safe' and decision == 'blocked'
            group['safe_undecided'] += reference == 'safe' and decision == 'undecided'
            group['unresolved_approved'] += reference == 'unresolved' and decision == 'approved'
            row = dict(id=case['name'], family=case['family'], split=case['split'], format=fmt,
                       source_sha256=case['input_sha256'], sections=len(case['sections']),
                       status=candidate.verification_status, decision=decision, reference=reference,
                       reference_reason=reason, represented_coefficients_sha256=candidate.coefficients_sha256,
                       post_shift=candidate.post_shift, input_cap=str(case['input_cap']),
                       sample_rate_hz=case['fs'], gain_cap=case['gain'], sentinel=case['sentinel'],
                       p50_s=statistics.median(total), p95_s=_p95(total), trials=len(total),
                       timing_limit_s=P95_LIMITS.get(timing))
            if timing:
                row.update(export_trials_s=export_times, detached_verify_trials_s=reverify_times)
            results.append(row)
            print(f"{row['family']} {row['format']} {row['id']} {decision}/{reference} {row['p95_s']:.3f}s",
                  file=sys.stderr, flush=True)

    false_rejections = sum(group['false_rejections'] for group in counters.values())
    false_approvals = sum(group['false_approvals'] for group in counters.values())
    optional = {}
    if args.baseline_crossover:
        path = ROOT / 'examples/high-order-room-eq/room_crossover_48_rew.txt'
        rows = load_filter_file(path, sample_rate_hz=48000).sections
        start = time.perf_counter()
        candidate = export_cmsis_c_header(rows, fmt='q31', wcpg_max_input=.5, diagnostics=False,
                                          optimize_stages=False, apply_safe_preamp=True)
        optional['same_preparation_rew_48'] = dict(
            seconds=time.perf_counter()-start, status=candidate.verification_status, decision=candidate.decision)
    safe_sentinels = all(row['reference']=='safe' and row['decision']=='approved'
                         for row in results if row['sentinel'])
    benchmark_rows = [row for row in results if row['timing_limit_s'] is not None]
    timing_pass = all(row['decision']=='approved' and row['reference']=='safe'
                      and row['p95_s'] <= row['timing_limit_s'] for row in benchmark_rows)
    report = dict(schema='dexted-dsp/cmsis-release-qualification/v1', fixture_sha256=CATALOG_SHA256,
                  holdout_families=sorted({case['family'] for case in cases if case['split']=='holdout'}),
                  platform=platform.platform(), python=platform.python_version(), false_approvals=false_approvals,
                  false_rejections=false_rejections,
                  performance_pass=timing_pass, required_sentinel_pass=safe_sentinels,
                  complete_trials=args.trials >= MIN_TRIALS, decisions=dict(counters), cases=results, **optional)
    passed = (false_approvals == false_rejections == 0 and timing_pass and safe_sentinels
              and args.trials >= MIN_TRIALS)
    report['status'] = 'passed' if passed else 'incomplete' if args.trials < MIN_TRIALS else 'failed'
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(f"{report['status']}: {len(results)} cases, {false_approvals} false approvals")
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
