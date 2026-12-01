#!/usr/bin/env python3
"""Frozen JSON versus bounded compact proof transport/consumer experiment."""
from __future__ import annotations

import argparse
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import platform
import random
import re
import subprocess
import sys
from time import perf_counter_ns
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'src/python'))
from dexted_dsp import Biquad, certify_hybrid_cascade, verify_serialized_certificate
from dexted_dsp.certification.verify_hybrid import verify_hybrid_rejection
from dexted_dsp.io.compact import encode_compact_certificate, decode_compact_certificate
from run_hybrid_v1 import cases, _quantile

METHODS = ('json', 'compact-zlib-6')
STATUSES = ('certified', 'condition_failed', 'denominator_not_schur', 'unknown', 'error')
RUN_SOURCES = {'benchmarks/suites/runners/run_proof_transport_v1.py',
               'benchmarks/suites/runners/run_hybrid_v1.py',
               'benchmarks/mathematics/PROOF_TRANSPORT_PROTOCOL.md'}
LEGACY_CRITICAL_SOURCES = RUN_SOURCES | {'src/dexted_dsp/'+p for p in (
    '__init__.py', 'model.py', 'biquad.py', 'cascade.py', 'hybrid.py', 'verify_hybrid.py', 'prepared.py',
    '_exact_poly.py', 'envelope.py', 'verify.py', 'reference.py', 'compact.py', 'request.py')}
CRITICAL_SOURCES = RUN_SOURCES | {
    'src/python/dexted_dsp/__init__.py',
    'src/python/dexted_dsp/filters/model.py',
    'src/python/dexted_dsp/filters/biquad.py',
    'src/python/dexted_dsp/filters/cascade.py',
    'src/python/dexted_dsp/certification/hybrid.py',
    'src/python/dexted_dsp/certification/verify_hybrid.py',
    'src/python/dexted_dsp/certification/prepared.py',
    'src/python/dexted_dsp/certification/_exact_poly.py',
    'src/python/dexted_dsp/io/envelope.py',
    'src/python/dexted_dsp/certification/verify.py',
    'src/python/dexted_dsp/certification/reference.py',
    'src/python/dexted_dsp/io/compact.py',
    'src/python/dexted_dsp/io/request.py',
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def byte_groups(records, trials):
    groups = {}
    for status in sorted({r['status'] for r in records}):
        selected = [r for r in records if r['status'] == status]
        complete = all(r.get('summary', {}).get(m, {}).get('completed') == trials
                       and r.get('summary', {}).get(m, {}).get('wire_bytes') is not None
                       for r in selected for m in METHODS)
        totals = ({m: sum(r['summary'][m]['wire_bytes'] for r in selected) for m in METHODS}
                  if complete else None)
        groups[status] = {'cases': len(selected), 'byte_coverage_complete': complete,
                          'aggregate_wire_bytes': totals,
                          'byte_reduction': 1-totals[METHODS[1]]/totals[METHODS[0]] if totals else None}
    return groups


def sample(method, proof, rows, gamma, precision, expected):
    start = perf_counter_ns()
    try:
        raw = canonical(proof)
        if method == 'json':
            wire, decoded = raw, raw
        else:
            wire = encode_compact_certificate(raw, compression_level=6)
            decoded = decode_compact_certificate(wire)
        approved = verify_serialized_certificate(decoded, rows, gamma, precision=precision)
        elapsed = perf_counter_ns()-start
        if decoded != raw:
            raise AssertionError('compact transport changed serialized proof bytes')
        if approved != expected:
            raise AssertionError('consumer approval differs from bound original claim')
        return {'execution': 'completed', 'elapsed_ns': elapsed, 'approved': approved,
                'wire_bytes': len(wire), 'json_bytes': len(raw),
                'wire_sha256': sha256(wire).hexdigest(), 'json_sha256': sha256(raw).hexdigest()}
    except Exception as exc:
        return {'execution': 'error', 'elapsed_ns': perf_counter_ns()-start,
                'approved': False, 'error_type': type(exc).__name__, 'error': str(exc)}


def run(trials):
    if type(trials) is not int or not 1 <= trials <= 10000:
        raise ValueError('trials must be 1..10000')
    frozen, fixture_digest = cases()
    paths = sorted(str(p.relative_to(ROOT)) for p in (ROOT/'src/python/dexted_dsp').rglob('*.py'))
    paths += ['benchmarks/suites/runners/run_proof_transport_v1.py', 'benchmarks/suites/runners/run_hybrid_v1.py',
              'benchmarks/mathematics/PROOF_TRANSPORT_PROTOCOL.md']
    hashes = {p: sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
    revision = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(['git','status','--porcelain'], cwd=ROOT))
    rng = random.Random(20261129)
    records, errors = [], []
    for case in frozen:
        precision, gamma = case['precision'], float.fromhex(case['max_gain_hex'])
        rows = tuple(Biquad.from_coefficients([float.fromhex(v) for v in row], precision=precision)
                     for row in case['sections_hex'])
        try:
            proof = certify_hybrid_cascade(rows, gamma, precision=precision)
        except Exception as exc:
            error = {'id': case['id'], 'family': case['family'], 'split': case['split'],
                     'precision': precision, 'sections': len(rows), 'status': 'error',
                     'oracle': case['expected'], 'error_type': type(exc).__name__,
                     'error': str(exc), 'transport_methods': 'not_run'}
            records.append(error)
            errors.append({'case': case['id'], 'reason': 'producer error: '+str(exc)})
            continue
        status = proof['status']
        if status not in (case['expected'], 'unknown'):
            errors.append({'case': case['id'], 'reason': 'producer disagrees with frozen oracle'})
        expected = status == 'certified'
        if proof.get('certified') is not expected:
            errors.append({'case': case['id'], 'reason': 'inconsistent producer PASS metadata'})
        if status in ('condition_failed', 'denominator_not_schur') and not verify_hybrid_rejection(
                proof, rows, gamma, precision=precision):
            errors.append({'case': case['id'], 'reason': 'independent rejection proof check failed'})
        record = {'id': case['id'], 'family': case['family'], 'split': case['split'],
                  'precision': precision, 'sections': len(rows), 'status': status,
                  'oracle': case['expected'], 'proof': proof, 'first': {}, 'warmups': {},
                  'samples': {m: [] for m in METHODS}, 'summary': {}}
        for method in METHODS:
            record['first'][method] = sample(method, proof, rows, gamma, precision, expected)
            record['warmups'][method] = [sample(method, proof, rows, gamma, precision, expected)
                                         for _ in range(5)]
        for trial in range(trials):
            order = list(METHODS)
            rng.shuffle(order)
            for method in order:
                item = sample(method, proof, rows, gamma, precision, expected)
                item['trial'] = trial
                record['samples'][method].append(item)
        for method in METHODS:
            all_samples = [record['first'][method], *record['warmups'][method], *record['samples'][method]]
            for index, item in enumerate(all_samples):
                if item['execution'] != 'completed':
                    errors.append({'case': case['id'], 'method': method, 'observation': index,
                                   'reason': item.get('error')})
            completed = [x for x in record['samples'][method] if x['execution'] == 'completed']
            times = [x['elapsed_ns']/1e6 for x in completed]
            record['summary'][method] = {
                'completed': len(completed), 'errors': trials-len(completed),
                'p50_ms': _quantile(times,.5), 'p95_ms': _quantile(times,.95),
                'p99_ms': _quantile(times,.99),
                'wire_bytes': completed[0]['wire_bytes'] if completed else None}
        a, b = (record['summary'][m]['wire_bytes'] for m in METHODS)
        record['byte_reduction'] = 1-b/a if a is not None and b is not None else None
        try:
            record['compact_wire_base64'] = base64.b64encode(
                encode_compact_certificate(canonical(proof), compression_level=6)).decode('ascii')
        except Exception as exc:
            record['compact_wire_base64'] = None
            errors.append({'case': case['id'], 'reason': 'could not retain wire payload: '+str(exc)})
        records.append(record)
    if hashes != {p: sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}:
        errors.append({'reason': 'source changed during experiment'})
    byte_coverage_complete = all(r.get('summary', {}).get(m, {}).get('completed') == trials
                                 and r.get('summary', {}).get(m, {}).get('wire_bytes') is not None
                                 for r in records for m in METHODS)
    totals = ({method: sum(r['summary'][method]['wire_bytes'] for r in records) for method in METHODS}
              if byte_coverage_complete else None)
    cpu = platform.processor()
    if Path('/proc/cpuinfo').is_file():
        cpu = next((line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                    if line.startswith('model name')), cpu)
    return {'schema': 'dexted-dsp/proof-transport-pilot/v1', 'status': 'passed' if not errors else 'failed',
            'source_sha': revision, 'working_tree_dirty': dirty, 'source_sha256': hashes,
            'fixture_sha256': fixture_digest, 'trials': trials, 'seed': 20261129,
            'method_count': len(METHODS), 'case_count': len(records),
            'requested_timed_observations': trials*len(records)*len(METHODS),
            'timed_observations': sum(len(items) for r in records for items in r.get('samples', {}).values()),
            'host': {'python': platform.python_version(), 'platform': platform.platform(),
                     'machine': platform.machine(), 'processor': cpu,
                     'zlib_build': zlib.ZLIB_VERSION, 'zlib_runtime': zlib.ZLIB_RUNTIME_VERSION,
                     'dedicated_host': False},
            'status_counts': {s: sum(r['status'] == s for r in records) for s in STATUSES},
            'status_byte_groups': byte_groups(records, trials),
            'aggregate_wire_bytes': totals,
            'byte_coverage_complete': byte_coverage_complete,
            'byte_reduction_definition': '1 - sum(compact wire bytes)/sum(JSON wire bytes); ratio of mean sizes, not mean per-case percentage',
            'aggregate_byte_reduction': (1-totals[METHODS[1]]/totals[METHODS[0]]
                                         if totals and not errors else None),
            'scope': 'Serialization + transport + independent PASS consumer; producer/I/O/worker excluded in both lanes.',
            'errors': errors, 'results': records}


def audit(path, *, allow_source_drift=False):
    raw = gzip.decompress(path.read_bytes()) if path.suffix == '.gz' else path.read_bytes()
    report = json.loads(raw)
    frozen, digest = cases()
    if (report['schema'] != 'dexted-dsp/proof-transport-pilot/v1'
            or report['fixture_sha256'] != digest or report['status'] != 'passed'
            or report['errors'] or type(report['trials']) is not int or not 30 <= report['trials'] <= 10000
            or [r['id'] for r in report['results']] != [r['id'] for r in frozen]):
        raise ValueError('incomplete or failed proof-transport archive')
    if (report['working_tree_dirty'] is not False
            or not re.fullmatch('[0-9a-f]{40}', report['source_sha'])
            or not any(required.issubset(report['source_sha256'])
                       for required in (CRITICAL_SOURCES, LEGACY_CRITICAL_SOURCES))
            or any(not re.fullmatch('[0-9a-f]{64}', h) for h in report['source_sha256'].values())
            or report['byte_coverage_complete'] is not True):
        raise ValueError('missing clean-source provenance or incomplete byte coverage')
    if any(not (ROOT/p).resolve().is_relative_to(ROOT.resolve()) for p in report['source_sha256']):
        raise ValueError('source provenance path escapes the repository')
    for path, expected_hash in report['source_sha256'].items():
        try:
            blob = subprocess.check_output(['git','show',report['source_sha']+':'+path], cwd=ROOT,
                                            stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError as exc:
            raise ValueError('recorded source commit/path unavailable locally; fetch the measured revision') from exc
        if sha256(blob).hexdigest() != expected_hash:
            raise ValueError('recorded file hash differs from its claimed Git source revision')
    source_drift = [p for p,h in report['source_sha256'].items()
                    if not (ROOT/p).is_file() or sha256((ROOT/p).read_bytes()).hexdigest() != h]
    if source_drift and not allow_source_drift:
        raise ValueError('measured source differs; use the original revision or explicit --allow-source-drift')
    count = 0
    totals = dict.fromkeys(METHODS, 0)
    for case, record in zip(frozen, report['results']):
        precision, gamma = case['precision'], float.fromhex(case['max_gain_hex'])
        rows = tuple(Biquad.from_coefficients([float.fromhex(v) for v in row], precision=precision)
                     for row in case['sections_hex'])
        original = canonical(record['proof'])
        compact = base64.b64decode(record['compact_wire_base64'], validate=True)
        if (decode_compact_certificate(compact) != original
                or record['status'] != record['proof']['status']
                or record['status'] not in (case['expected'], 'unknown')
                or record['proof']['certified'] != (record['status'] == 'certified')
                or record['precision'] != precision or record['sections'] != len(rows)
                or record['family'] != case['family'] or record['split'] != case['split']
                or record['oracle'] != case['expected']):
            raise ValueError('record differs from original oracle/input/claim')
        if verify_serialized_certificate(original, rows, gamma, precision=precision) != (record['status'] == 'certified'):
            raise ValueError('saved proof does not independently verify')
        if record['status'] in ('condition_failed', 'denominator_not_schur'):
            if not verify_hybrid_rejection(record['proof'], rows, gamma, precision=precision):
                raise ValueError('saved rejection witness does not independently verify')
        if record['status'] == 'unknown':
            # UNKNOWN has no mathematical witness. Bind its identity explicitly.
            p = record['proof']
            identity = sha256(canonical({'precision': precision,
                                        'sections_hex': [r.hex_coefficients() for r in rows],
                                        'model': 'fixed-real-lti-sos'})).hexdigest()
            if (p.get('schema') != 'dexted-dsp/cascade/v2' or p.get('strict') is not True
                    or p.get('certified') is not False or p.get('proof') is not None
                    or p.get('sections_hex') != [r.hex_coefficients() for r in rows]
                    or p.get('max_gain_hex') != gamma.hex() or p.get('precision') != precision
                    or p.get('method') != 'prepared-integer-hybrid' or p.get('input_digest') != identity
                    or p.get('scope') != 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'):
                raise ValueError('UNKNOWN report is not bound to the frozen request')
        proof_hash = sha256(original).hexdigest()
        for method in METHODS:
            samples = record['samples'][method]
            wire = original if method == 'json' else compact
            if (set(record['samples']) != set(METHODS) or len(record['warmups'][method]) != 5
                    or any(type(x['trial']) is not int for x in samples)
                    or [x['trial'] for x in samples] != list(range(report['trials']))):
                raise ValueError('missing or reordered trial IDs')
            for item in [record['first'][method], *record['warmups'][method], *samples]:
                if (item['execution'] != 'completed' or item['json_sha256'] != proof_hash
                        or item['approved'] is not (record['status'] == 'certified')
                        or item['wire_bytes'] != len(wire) or item['json_bytes'] != len(original)
                        or item['wire_sha256'] != sha256(wire).hexdigest()
                        or type(item['elapsed_ns']) is not int or item['elapsed_ns'] <= 0):
                    raise ValueError('invalid observation')
            times = [x['elapsed_ns']/1e6 for x in samples]
            expected_summary = {'completed': len(samples), 'errors': 0,
                                'p50_ms': _quantile(times,.5), 'p95_ms': _quantile(times,.95),
                                'p99_ms': _quantile(times,.99), 'wire_bytes': len(wire)}
            if record['summary'][method] != expected_summary:
                raise ValueError('summary differs from untrimmed observations')
            totals[method] += len(wire)
            count += len(samples)
        if record['byte_reduction'] != 1-len(compact)/len(original):
            raise ValueError('per-case byte reduction differs')
    if (count != report['timed_observations'] or len(report['results']) != report['case_count']
            or report['requested_timed_observations'] != report['trials']*len(frozen)*len(METHODS)
            or report['timed_observations'] != report['requested_timed_observations']):
        raise ValueError('archive totals differ')
    if (report['method_count'] != len(METHODS) or report['aggregate_wire_bytes'] != totals
            or report['aggregate_byte_reduction'] != 1-totals[METHODS[1]]/totals[METHODS[0]]
            or report['status_byte_groups'] != byte_groups(report['results'], report['trials'])
            or report['status_counts'] != {s: sum(r['status'] == s for r in report['results']) for s in STATUSES}):
        raise ValueError('aggregate byte or status totals differ')
    return {'status': 'passed', 'cases': len(frozen), 'timed_observations': count,
            'raw_json_sha256': sha256(raw).hexdigest(),
            'aggregate_byte_reduction': report['aggregate_byte_reduction'],
            'source_drift': source_drift}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials', type=int, default=30)
    p.add_argument('--output', type=Path)
    p.add_argument('--audit', type=Path)
    p.add_argument('--allow-source-drift', action='store_true')
    args = p.parse_args()
    if args.audit:
        print(json.dumps(audit(args.audit, allow_source_drift=args.allow_source_drift), indent=2))
        return
    if args.output is None:
        p.error('--output is required for a new run')
    summary_path = args.output.with_suffix('').with_suffix('.summary.json') if args.output.suffix == '.gz' else args.output.with_suffix('.summary.json')
    if args.output.exists() or summary_path.exists():
        p.error('refusing to overwrite historical evidence')
    report = run(args.trials)
    payload = canonical(report)+b'\n'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(gzip.compress(payload, mtime=0) if args.output.suffix == '.gz' else payload)
    summary = {k: v for k, v in report.items() if k != 'results'}
    summary['results'] = [{k: v for k, v in r.items() if k not in ('proof','first','warmups','samples','compact_wire_base64')} for r in report['results']]
    with summary_path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(summary, indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256','results')}, indent=2))
    raise SystemExit(0 if not report['errors'] else 1)


if __name__ == '__main__':
    main()
