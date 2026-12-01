#!/usr/bin/env python3
"""Compare real proof pipelines with the frozen exact 1,200-case EQ oracle.

Every PASS is serialized, bounded-parsed and independently checked. This is a
finite synthetic correctness experiment, not a latency benchmark or an external
mathematics audit. The original oracle-only and 64-case archives stay unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'validation'))
from sympy_oracle_audit import (CATALOG_DIGEST, DEFAULT_COUNT, DEFAULT_SEED,
                               ROOT, SUITES, oracle_verdict, select_cases)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(*, count=1200, split='all', seed=20261008, native_library=None):
    import sympy
    from dexted_dsp import (certify_cascade, certify_hybrid_cascade, from_sos,
                            verify_cascade, verify_hybrid_cascade,
                            verify_hybrid_rejection)
    from dexted_dsp.envelope import parse_certificate_json

    sys.path.insert(0, str(SUITES))
    from eq_catalog import canonical_bytes, generate
    catalog = generate(count=DEFAULT_COUNT, seed=DEFAULT_SEED)
    digest = hashlib.sha256(canonical_bytes(catalog)).hexdigest()
    if digest != CATALOG_DIGEST:
        raise ValueError('frozen catalog digest changed')
    cases = select_cases(catalog['cases'], count=count, split=split, seed=seed)
    methods = ['python_legacy', 'python_hybrid_f32', 'python_hybrid_f64']
    native = {}
    if native_library is not None:
        from dexted_dsp.native import NativeCascade, NativeCascadeVerifier
        native_library = Path(native_library).resolve(strict=True)
        for precision in ('float32', 'float64'):
            name = 'native_' + ('f32' if precision == 'float32' else 'f64')
            methods.append(name)
            native[name] = (NativeCascade(native_library, precision=precision),
                            NativeCascadeVerifier(native_library, precision=precision))
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                     text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT))
    started = time.monotonic()
    results, anomalies = [], []
    for case in cases:
        rows = from_sos(case['sos'], precision='float32')
        gamma = case['max_gain']  # binary64 threshold, including f32 coefficient ABI.
        record = {'id': case['id'], 'family': case['family'], 'split': case['split'],
                  'sections': case['sections'], 'methods': {}}
        try:
            oracle = oracle_verdict(case['sos'], gamma)
            record['oracle'] = oracle
        except Exception as exc:
            record['oracle'] = 'unresolved'
            record['oracle_error'] = type(exc).__name__ + ': ' + str(exc)
            results.append(record)
            anomalies.append({'id': case['id'], 'method': 'oracle', 'reason': 'unresolved'})
            continue
        expected_pass = oracle == 'certified'
        for name in methods:
            try:
                if name == 'python_legacy':
                    payload = canonical(certify_cascade(rows, gamma, max_depth=32,
                                                        max_nodes=3500))
                elif name.startswith('python_hybrid'):
                    precision = 'float32' if name.endswith('f32') else 'float64'
                    payload = canonical(certify_hybrid_cascade(
                        rows, gamma, precision=precision, max_depth=12, max_nodes=255,
                        max_sturm_steps=100000, max_integer_bits=262144))
                else:
                    payload = native[name][0].certify_bytes(rows, gamma,
                                                           max_depth=32, max_nodes=3500)
                proof = parse_certificate_json(payload)
                status = proof['status']
                claimed_pass = proof.get('certified') is True
                rejection_verified = None
                secondary = None
                if name == 'python_legacy':
                    verified = verify_cascade(proof, rows, gamma)
                elif name.startswith('python_hybrid'):
                    verified = verify_hybrid_cascade(proof, rows, gamma,
                                                      precision=precision)
                    rejection_verified = verify_hybrid_rejection(
                        proof, rows, gamma, precision=precision)
                else:
                    verified = native[name][1].verify(proof, rows, gamma)
                    secondary = verify_cascade(proof, rows, gamma)
                item = {'status': status, 'claimed_pass': claimed_pass,
                        'verified_pass': verified, 'python_crosscheck': secondary,
                        'rejection_verified': rejection_verified,
                        'proof_bytes': len(payload),
                        'proof_sha256': hashlib.sha256(payload).hexdigest()}
                failure_statuses = {'condition_failed', 'denominator_not_schur',
                                    'gain_limit_not_met'}
                failures = []
                if status not in failure_statuses | {'certified', 'unknown'}:
                    failures.append('unsupported_status')
                if claimed_pass != (status == 'certified'):
                    failures.append('inconsistent_pass_metadata')
                if verified != claimed_pass or (secondary is not None and secondary != claimed_pass):
                    failures.append('consumer_disagreement')
                if claimed_pass and not expected_pass:
                    failures.append('false_accept')
                if status in failure_statuses and expected_pass:
                    failures.append('false_reject')
                if rejection_verified is not None:
                    if rejection_verified != (status in failure_statuses):
                        failures.append('rejection_proof_disagreement')
                item['anomalies'] = failures
                for reason in failures:
                    anomalies.append({'id': case['id'], 'method': name, 'reason': reason})
            except Exception as exc:
                item = {'status': 'error', 'error': type(exc).__name__ + ': ' + str(exc),
                        'verified_pass': False}
                anomalies.append({'id': case['id'], 'method': name, 'reason': 'error'})
            record['methods'][name] = item
        results.append(record)
    counts = {}
    for name in methods:
        items = [r['methods'][name] for r in results if name in r['methods']]
        counts[name] = {'executed': len(items),
                        'status_counts': dict(Counter(x['status'] for x in items)),
                        'verified_passes': sum(x['verified_pass'] is True for x in items),
                        'verified_rejections': sum(x.get('rejection_verified') is True for x in items),
                        'anomalies': sum(x['method'] == name for x in anomalies)}
    source_files = ['dev/tools/benchmark/integrated_catalog_audit.py', 'dev/tools/validation/sympy_oracle_audit.py',
                    'benchmarks/suites/fixtures/eq_catalog.py', 'src/python/dexted_dsp/certification/hybrid.py',
                    'src/python/dexted_dsp/certification/verify_hybrid.py', 'src/python/dexted_dsp/runtime/native.py',
                    'src/python/dexted_dsp/certification/verify.py']
    return {'schema': 'dexted-dsp/integrated-catalog-audit/v1',
            'status': 'passed' if not anomalies else 'failed',
            'source_sha': source, 'working_tree_dirty': dirty,
            'source_files_sha256': {p: file_hash(ROOT / p) for p in source_files},
            'catalog_sha256': digest, 'catalog_seed': DEFAULT_SEED,
            'selection': {'count': count, 'split': split, 'seed': seed},
            'host': {'platform': platform.platform(), 'machine': platform.machine(),
                     'python': platform.python_version(), 'sympy': sympy.__version__,
                     'dedicated_benchmark_host': False},
            'native_library_sha256': file_hash(native_library) if native_library else None,
            'method_counts': counts,
            'oracle_counts': dict(Counter(r['oracle'] for r in results)),
            'split_counts': dict(Counter(r['split'] for r in results)),
            'case_count': len(results), 'anomaly_count': len(anomalies),
            'runtime_seconds': time.monotonic() - started,
            'scope': ('Finite synthetic 1-2 SOS binary32 coefficient catalog; f64 ABI '
                      'uses the same exact represented values. No claim about generic '
                      'binary64 exponent coverage, field data, latency or external audit.'),
            'anomalies': anomalies, 'results': results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--count', type=int, default=1200)
    p.add_argument('--split', choices=('all', 'development', 'holdout'), default='all')
    p.add_argument('--seed', type=int, default=20261008)
    p.add_argument('--native-library', type=Path)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        p.error('refusing to overwrite saved evidence')
    report = audit(count=args.count, split=args.split, seed=args.seed,
                   native_library=args.native_library)
    payload = canonical(report) + b'\n'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(gzip.compress(payload, mtime=0) if args.output.suffix == '.gz' else payload)
    print(json.dumps({k: v for k, v in report.items() if k not in ('results', 'source_files_sha256')},
                     indent=2, allow_nan=False))
    raise SystemExit(0 if report['status'] == 'passed' else 1)


if __name__ == '__main__':
    main()
