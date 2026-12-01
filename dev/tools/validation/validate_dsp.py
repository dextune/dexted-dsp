#!/usr/bin/env python3
"""Run the pinned synthetic DSP baseline or full exact-oracle producer comparison."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'src/python'), str(ROOT / 'benchmarks/suites' / 'fixtures'), str(Path(__file__).resolve().parent)]
from eq_catalog import canonical_bytes, generate

# The preexisting old release/benchmarks and frozen holdout remain unchanged.
SCHEMA = 'dexted-dsp/validation-run/v1'
SEED = 20261008
CATALOG = '873ce092e2fe7fa7e8d16c8fd50b251f377c05c4a02ed267e6917d7599a69120'
HOLDOUT = 'validation/oracle/reference_holdout_64.json'
BENCHMARK_FIXTURE = 'benchmarks/suites/fixtures/designed_sos_pilot_v1.json'
FIXTURE_HASHES = {
    HOLDOUT: 'ecf0d7b092e8fa3cebf87289cbf6fd156f814b53aaca255dd7ba01c150e96a1d',
    BENCHMARK_FIXTURE: 'ddf123b7bcd6176629b29fd1ce287656de9dcad9662b4ccd3527b8b9d9b7a8a3',
}
PINNED = {'sympy': '1.14.0', 'numpy': '2.3.5', 'scipy': '1.17.0', 'control': '0.10.2'}
LIMITS = {'max_depth': 32, 'max_nodes': 3500}
PROFILES = {'baseline': (64, 'holdout'), 'full': (1200, 'all')}
ORACLE = {'certified', 'gain_limit_not_met', 'denominator_not_schur'}
PRODUCER = {'certified', 'condition_failed', 'denominator_not_schur', 'unknown'}
SOURCES = (HOLDOUT, BENCHMARK_FIXTURE, 'dev/tools/validation/validate_dsp.py', 'dev/tools/validation/sympy_oracle_audit.py',
           'dev/tools/benchmark/audit_competitive.py', 'benchmarks/competitive/runners/run.py',
           'benchmarks/suites/fixtures/eq_catalog.py', 'benchmarks/shared/requirements-validation.txt')
ASSERTION = ('For the pinned synthetic inputs, the shipped exact producer agrees with the '
             'SymPy exact-root oracle and every producer pass verifies independently.')
SCOPE = ('Synthetic, ideal, fixed-coefficient real LTI only; no external data, human proof '
         'audit, deployment, roundoff or throughput assurance.')


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def file_hash(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    # Same-directory replace makes a completed shard visible all at once.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as dest:
        tmp = Path(dest.name)
        try:
            dest.write(canonical_bytes(value))
            dest.flush()
            os.fsync(dest.fileno())
            dest.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def now():
    return datetime.now(timezone.utc).isoformat()


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()


def hardware():
    cpu = platform.processor() or platform.machine()
    system_cpu = Path('/proc/cpuinfo')
    if system_cpu.is_file():
        for line in system_cpu.read_text(encoding='utf-8').splitlines():
            if line.startswith('model name'):
                cpu = line.split(':', 1)[1].strip()
                break
    affinity = sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None
    return {'platform': platform.platform(), 'cpu': cpu,
            'logical_cpu_count': os.cpu_count(), 'affinity': affinity}


def provenance(profile, workers, batch_size):
    versions = {}
    for name in PINNED if profile == 'baseline' else ('sympy',):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError as exc:
            raise ValueError(f'{name}=={PINNED[name]} is required') from exc
        if versions[name] != PINNED[name]:
            raise ValueError(f'{name}=={PINNED[name]} is required; found {versions[name]}')
    if sys.version_info[:2] != (3, 13):
        raise ValueError('these validation profiles require Python 3.13')
    if git('status', '--porcelain'):
        raise ValueError('use a clean Git checkout for validation provenance')
    sources = [*SOURCES, *(str(p.relative_to(ROOT)).replace(os.sep, '/')
                           for p in sorted((ROOT / 'src/python/dexted_dsp').rglob('*.py')))]
    hashes = {name: file_hash(ROOT / name) for name in sources}
    for name, expected in FIXTURE_HASHES.items():
        if hashes[name] != expected:
            raise ValueError(f'predeclared fixture hash mismatch: {name}')
    versions = {'pinned': versions,
                'installed': dict(sorted((d.metadata['Name'].lower(), d.version)
                                         for d in metadata.distributions() if d.metadata['Name']))}
    return {
        'schema': SCHEMA, 'profile': profile, 'commit': git('rev-parse', 'HEAD'), 'dirty': False,
        'inputs_sha256': hashes, 'catalog_sha256': CATALOG, 'seed': SEED,
        'plan': {'case_count': PROFILES[profile][0], 'split': PROFILES[profile][1],
                 'producer': LIMITS, 'precision': 'float32', 'threshold': 'per frozen case',
                 'decision_gate': 'zero mismatches, errors, unverified passes or unknowns',
                 'benchmark': {'seed': SEED, 'cases': 9, 'timing_repeats': 30,
                               'memory_repeats': 30} if profile == 'baseline' else None},
        'python': sys.version, 'python_executable': sys.executable, 'deps': versions,
        'hardware': hardware(), 'workers': workers, 'batch_size': batch_size,
        'threads': {key: os.environ[key] for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')},
        'assertion_tested': ASSERTION, 'scope': SCOPE,
    }


def inputs(profile):
    from sympy_oracle_audit import select_cases
    catalog = generate(count=1200, seed=SEED)
    if digest(catalog) != CATALOG:
        raise ValueError('generated catalog disagrees with frozen SHA256')
    count, split = PROFILES[profile]
    cases = select_cases(catalog['cases'], count=count, split=split, seed=SEED)
    if len({c['id'] for c in cases}) != count:
        raise ValueError('selected case IDs are incomplete or duplicated')
    return cases


def compare(index, cases):
    from dexted_dsp import certify_cascade, from_sos, verify_cascade
    from sympy_oracle_audit import oracle_verdict
    results = []
    for case in cases:
        row = {k: case[k] for k in ('id', 'family', 'split', 'sections')}
        row.update(case_sha256=digest(case), oracle=None, producer=None, verified=None,
                   producer_certified=None, proof_sha256=None, oracle_ns=None,
                   producer_ns=None, verifier_ns=None, nodes=None, depth=None, error=None)
        phase = 'oracle'
        try:
            sos, gain = case['sos'], case['max_gain']
            start = perf_counter_ns()
            row['oracle'] = oracle_verdict(sos, gain)
            row['oracle_ns'] = perf_counter_ns() - start
            if row['oracle'] not in ORACLE:
                raise ValueError('unrecognized oracle decision')
            phase = 'producer'
            start = perf_counter_ns()
            sections = from_sos(sos, precision='float32')
            proof = certify_cascade(sections, gain, **LIMITS)
            row['producer_ns'] = perf_counter_ns() - start
            row.update(producer=proof['status'], producer_certified=proof['certified'],
                       nodes=proof.get('nodes'), depth=proof.get('max_depth'),
                       proof_sha256=digest(proof))
            if row['producer'] not in PRODUCER:
                raise ValueError('unrecognized producer decision')
            if proof['certified'] is True:
                phase = 'verifier'
                start = perf_counter_ns()
                row['verified'] = verify_cascade(proof, sections, gain)
                row['verifier_ns'] = perf_counter_ns() - start
        except Exception as exc:
            row['error'] = {'stage': phase, 'type': type(exc).__name__, 'message': str(exc)}
        results.append(row)
    return index, results


def summarize(rows):
    outcomes = Counter()
    by_oracle = Counter()
    by_producer = Counter()
    details = {'errors': [], 'unknown': [], 'decision_mismatches': [],
               'verification_mismatches': [], 'false_accepts': [], 'false_rejects': []}
    for row in rows:
        rid, expected, actual = row['id'], row['oracle'], row['producer']
        by_oracle[expected or 'missing'] += 1
        by_producer[actual or 'missing'] += 1
        if row['error'] is not None:
            details['errors'].append(rid)
        if actual == 'unknown':
            details['unknown'].append(rid)
        if actual in PRODUCER:
            claimed = row['producer_certified']
            passes = actual == 'certified'
            if claimed is not passes or (passes and row['verified'] is not True):
                details['verification_mismatches'].append(rid)
            if passes and row['verified'] is True:
                outcomes['verified_passes'] += 1
            if expected in ORACLE and actual != 'unknown':
                agrees = expected == actual or (expected == 'gain_limit_not_met' and
                                                 actual == 'condition_failed')
                if not agrees:
                    details['decision_mismatches'].append(rid)
                    if passes and expected != 'certified':
                        details['false_accepts'].append(rid)
                    if not passes and expected == 'certified':
                        details['false_rejects'].append(rid)
    return {'cases': len(rows), 'oracle': dict(by_oracle), 'producer': dict(by_producer),
            'verified_passes': outcomes['verified_passes'],
            **{k: len(v) for k, v in details.items()}, 'exception_case_ids': details,
            'sum_case_ns': {phase: sum(row[phase + '_ns'] or 0 for row in rows)
                            for phase in ('oracle', 'producer', 'verifier')}}


def load_batch(path, key, index, cases):
    payload = read(path)
    rows = payload['rows']
    expected = [(case['id'], digest(case)) for case in cases]
    actual = [(row['id'], row['case_sha256']) for row in rows]
    if (payload['fingerprint'] != key or payload['index'] != index or actual != expected
            or payload['rows_sha256'] != digest(rows)):
        raise ValueError(f'checkpoint provenance or case coverage mismatch: {path.name}')
    return rows


def execute(out, identity, cases):
    started = perf_counter_ns()
    key = digest(identity)
    size = identity['batch_size']
    batches = [cases[i:i+size] for i in range(0, len(cases), size)]
    saved, pending = {}, []
    for i, batch in enumerate(batches):
        path = out / 'checkpoints' / f'batch-{i:04}.json'
        if path.exists():
            saved[i] = load_batch(path, key, i, batch)
        else:
            pending.append((i, batch, path))

    def store(index, rows, path):
        payload = {'fingerprint': key, 'index': index, 'rows': rows, 'rows_sha256': digest(rows)}
        write(path, payload)
        saved[index] = load_batch(path, key, index, batches[index])

    if pending:
        with ProcessPoolExecutor(max_workers=identity['workers']) as pool:
            active = {pool.submit(compare, i, batch): path for i, batch, path in pending}
            for future in as_completed(active):
                index, rows = future.result()
                store(index, rows, active[future])

    rows = [row for i in range(len(batches)) for row in saved[i]]
    summary = summarize(rows)
    reference = read(ROOT / HOLDOUT)['verdicts']
    reference_ok = (len(reference) == 64 and
                    {row['id']: row['oracle'] for row in rows if row['id'] in reference} == reference)
    summary['frozen_64_agreement'] = reference_ok
    summary['checkpoint_count'] = len(batches)
    summary['this_invocation_exact_wall_ns'] = perf_counter_ns() - started
    summary['reused_checkpoints'] = len(batches) - len(pending)
    return rows, summary


def benchmark(out, key):
    import audit_competitive
    from run import CASE_IDS, run
    from sympy_oracle_audit import oracle_verdict
    path = out / 'competitive.json'
    started = perf_counter_ns()
    if not path.exists():
        result = run(trials=30, memory_trials=30, seed=SEED, case_ids=CASE_IDS)
        write(path, {**result, 'validation': {'fingerprint': key, 'payload_sha256': digest(result)}})
    raw = read(path)
    binding = raw.pop('validation')
    if (binding != {'fingerprint': key, 'payload_sha256': digest(raw)}
            or len(raw['cases']) != 9 or raw['inputs']['trials'] != 30
            or raw['inputs']['memory_trials'] != 30 or raw['inputs']['seed'] != SEED):
        raise ValueError('competitive evidence differs from predeclared policy')
    verified = audit_competitive.audit(path, archived=False)
    for case in raw['cases']:
        if case['oracle_verdict'] != oracle_verdict(case['sos'], case['gain_limit']):
            raise ValueError(f'competitive oracle verdict disagrees for {case["id"]}')
    return {'sha256': file_hash(path), 'audit': verified, 'decisions_and_timings': raw['summary'],
            'this_invocation_wall_ns': perf_counter_ns() - started}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=PROFILES)
    parser.add_argument('--out', type=Path, required=True, help='new directory outside the checkout')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error('--out must be outside the checkout')
    if not 1 <= args.workers <= 16 or not 1 <= args.batch_size <= 1200:
        parser.error('workers must be 1..16 and batch size 1..1200')
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
        os.environ[key] = '1'
    identity = provenance(args.profile, args.workers, args.batch_size)
    key = digest(identity)
    manifest = out / 'manifest.json'
    if args.resume:
        previous = read(manifest)
        if (previous['provenance'] != identity or previous['fingerprint'] != key):
            raise ValueError('resume requires identical source, policy, environment and batching')
    else:
        out.mkdir(parents=True, exist_ok=False)
        (out / 'checkpoints').mkdir()
        write(manifest, {'created_utc': now(), 'provenance': identity, 'fingerprint': key})
    lock = out / 'writer.lock'
    # Never clear someone else's lock. After a killed run, inspect the PID first.
    with lock.open('x') as writer:
        writer.write(f'{os.getpid()}\n')
    try:
        started = perf_counter_ns()
        rows, summary = execute(out, identity, inputs(args.profile))
        exact_ok = (len(rows) == identity['plan']['case_count'] and summary['frozen_64_agreement']
                    and not any(summary[k] for k in ('unknown', 'errors', 'decision_mismatches',
                                                     'verification_mismatches')))
        # Pass/fail does not require samplers to disagree; their error counts are observations.
        competitive = None
        if args.profile == 'baseline':
            try:
                competitive = benchmark(out, key)
            except (AssertionError, ValueError, KeyError) as exc:
                competitive = {'error': f'{type(exc).__name__}: {exc}'}
                exact_ok = False
        if provenance(args.profile, args.workers, args.batch_size) != identity:
            raise ValueError('source or execution identity drifted during validation; rerun')
        report = {'schema': SCHEMA, 'fingerprint': key, 'status': 'passed' if exact_ok else 'failed',
                  'profile': args.profile, 'finished_utc': now(),
                  'this_invocation_wall_ns': perf_counter_ns() - started,
                  'exact': summary, 'competitive': competitive, 'results': rows}
        write(out / 'report.json', report)
        print(json.dumps({k: v for k, v in report.items() if k != 'results'}, indent=2))
        return 0 if exact_ok else 1
    finally:
        lock.unlink()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Validation incomplete: {exc}', file=sys.stderr)
        raise SystemExit(2)
