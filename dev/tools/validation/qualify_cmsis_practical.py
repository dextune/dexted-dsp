#!/usr/bin/env python3
"""Measure real Q31 preset latency and quality separately from the safety corpus."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import time

from dexted_dsp import __version__, CmsisDeploymentPolicy, export_cmsis_c_header, verify_cmsis_deployment
from qualify_cmsis_release import CATALOG, CATALOG_SHA256, _source_rows

EXTRA = CATALOG.with_name('cmsis_practical_070.json')
EXTRA_SHA256 = '21ef0919914410c0ca9aea5e88a38c24eab57f2ee32bacc60372d5fadf8542f1'


def _sources(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('source catalog digest mismatch')
    return json.loads(raw)['sources']


def _timing(name, rows, policy, trials):
    wall, cpu, identity = [], [], None
    for _ in range(trials):
        t = time.perf_counter()
        start_cpu = time.process_time()
        result = export_cmsis_c_header(rows, fmt='q31', deployment_policy=policy, diagnostics=False)
        if result.deployment_approved:
            if not verify_cmsis_deployment(result.deployment_bundle, policy).deployment_approved:
                raise RuntimeError('detached verification failed')
        cpu.append(time.process_time()-start_cpu)
        wall.append(time.perf_counter()-t)
        current = (result.decision, result.coefficients_sha256)
        if identity is not None and identity != current:
            raise RuntimeError('decision or represented coefficients changed across trials')
        identity = current
    p95 = sorted(wall)[math.ceil(.95*trials)-1]
    print(name, result.decision, 'p95', round(p95, 4), flush=True)
    return dict(id=name, stages=len(rows), decision=result.decision, coefficients_sha256=result.coefficients_sha256,
                stage_order=result.stage_order, post_shift=result.post_shift, peak_bound_fs=result.wcpg_max_register_peak,
                p50_s=statistics.median(wall), p95_s=p95, wall_s=wall, cpu_s=cpu)


def _quality(name, rows, policy, strategy):
    from dexted_dsp import measure_cmsis_quality
    result = export_cmsis_c_header(rows, fmt='q31', deployment_policy=policy,
                                   diagnostics=False, stage_strategy=strategy)
    record = dict(id=name, order=strategy, decision=result.decision, coefficients_sha256=result.coefficients_sha256)
    if result.deployment_approved:
        measured = measure_cmsis_quality(result.deployment_bundle, policy, rows)
        record.update(response_db=measured['response']['max_error_db'], snr_db=measured['snr']['db'],
                      snr_ac_db=measured['snr_ac']['db'], silence=measured['silence'])
    print(name, strategy, record['decision'], flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq-dir', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--trials', type=int, default=30)
    parser.add_argument('--mode', choices=('latency', 'quality'), default='latency')
    args = parser.parse_args()
    if args.trials < 1:
        parser.error('trials must be positive')
    standard = _sources(CATALOG, CATALOG_SHA256)
    sources = [s for s in standard if s['kind'] == 'autoeq' and s['split'] == 'holdout']
    if args.mode == 'latency':
        sources.append(next(s for s in standard if s['id'] == '48-section REW room EQ'))
    else:
        sources.extend(_sources(EXTRA, EXTRA_SHA256))
    cases = []
    for source in sources:
        rows, fs = _source_rows(source, args.autoeq_dir, args.fetch)
        eq = source['kind'] == 'autoeq'
        if len(rows) != (10 if eq else 48) or fs != 48000:
            raise RuntimeError('unexpected fixture dimensions')
        policy = CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar', fs, 2.5 if eq else 1, .25 if eq else .5)
        if args.mode == 'latency':
            cases.append(_timing(source['id'], rows, policy, args.trials))
        else:
            cases.extend(_quality(source['id'], rows, policy, order) for order in ('input', 'radius'))
    report = dict(schema='dexted-dsp/cmsis-practical/v1', mode=args.mode, version=__version__,
                  python=platform.python_version(), platform=platform.system()+' '+platform.machine(),
                  source_sha256=CATALOG_SHA256, cases=cases)
    if args.mode == 'quality':
        report.update(extra_sha256=EXTRA_SHA256, samples_per_phase=48000, grid_points=8192)
    else:
        report.update(trials=args.trials, median_10_stage_s=statistics.median(r['p50_s'] for r in cases[:-1]))
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    # Radius order is an exploratory comparison. The deployment gate is on
    # the fixed input order (quality) or the actual default path (latency).
    return int(any(c['decision'] != 'deployment_approved' for c in cases if c.get('order') != 'radius'))


if __name__ == '__main__':
    raise SystemExit(main())
