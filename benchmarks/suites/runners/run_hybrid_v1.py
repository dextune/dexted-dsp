#!/usr/bin/env python3
"""Matched Python proof-roundtrip pilot for the opt-in exact hybrid engine.

All trial observations, failures and UNKNOWNs are retained. Prepared producer
creation is measured separately and excluded only from the explicitly named
prepared-warm method. This is a small synthetic pilot, not a release score.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'src/python'))

from dexted_dsp import Biquad, certify, certify_cascade, verify_biquad, verify_cascade
from dexted_dsp.certification.hybrid import certify_hybrid_cascade
from dexted_dsp.certification.prepared import prepare_cascade
from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade, verify_hybrid_rejection


def cases():
    path = ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3':
        raise ValueError('frozen hybrid corpus digest mismatch')
    frozen = json.loads(raw)
    return frozen['cases'], sha256(raw).hexdigest()


def _pipeline(name, rows, prepared, gamma, precision, native=None, strict_parser=None):
    start = perf_counter_ns()
    if name == 'native-v1-verified':
        wire = native[precision][0].certify_bytes(rows, gamma, max_depth=48,
                                                  max_nodes=20_000, max_proof_bytes=4_194_304)
        producer_ns = perf_counter_ns()-start
        # The public native bytes API includes report encoding/serialization.
        serialization_ns = 0
    elif name == 'legacy-v1-verified':
        report = certify_cascade(rows, gamma)
    elif name == 'legacy-biquad-verified':
        report = certify(rows[0], gamma).as_dict()
    else:
        report = certify_hybrid_cascade(prepared if name == 'hybrid-prepared-warm-verified' else rows, gamma,
                                        precision=precision)
    if name != 'native-v1-verified':
        producer_ns = perf_counter_ns()-start
        start = perf_counter_ns()
        wire = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        serialization_ns = perf_counter_ns()-start
    start = perf_counter_ns()
    consumer_input = strict_parser(wire) if strict_parser else json.loads(wire)
    report = consumer_input
    decoding_ns = perf_counter_ns()-start
    start = perf_counter_ns()
    if name == 'native-v1-verified':
        checked = native[precision][1].verify(consumer_input, rows, gamma,
                                              max_operations=2_000_000) if report['certified'] else None
    elif name == 'legacy-v1-verified':
        checked = verify_cascade(consumer_input, rows, gamma) if report['certified'] else None
    elif name == 'legacy-biquad-verified':
        checked = verify_biquad(consumer_input, rows[0], gamma) if report['certified'] else None
    else:
        checked = (verify_hybrid_cascade(consumer_input, rows, gamma, precision=precision) if report['certified'] else
                   verify_hybrid_rejection(consumer_input, rows, gamma, precision=precision) if report['status'] != 'unknown' else None)
    verifier_ns = perf_counter_ns()-start
    status = 'condition_failed' if report['status'] == 'gain_limit_not_met' else report['status']
    return {'status': status, 'reported_status': report['status'], 'claim_reverified': checked,
            'proof_bytes': len(wire), 'proof_kind': report.get('proof', {}).get('kind') if report.get('proof') else report['method'],
            'resources': report.get('resources', {'nodes': report.get('nodes')}),
            'stages_ns': {'producer': producer_ns, 'serialization': serialization_ns,
                          'decode': decoding_ns, 'independent_verifier': verifier_ns}}


def _quantile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered)-1)*q
    lower = int(position)
    fraction = position-lower
    return ordered[lower]+fraction*(ordered[min(lower+1, len(ordered)-1)]-ordered[lower])


def run(trials, *, single_biquad_baseline=False, native_library=None):
    if type(trials) is not int or not 1 <= trials <= 10_000:
        raise ValueError('trials must be in [1,10000]')
    source_files = [
        'src/python/dexted_dsp/filters/'+name for name in ('model.py', 'biquad.py', 'cascade.py')
    ] + [
        'src/python/dexted_dsp/certification/'+name for name in
        ('reference.py', 'verify.py', 'prepared.py', '_exact_poly.py', 'hybrid.py', 'verify_hybrid.py')
    ]
    source_files.extend(['benchmarks/suites/runners/run_hybrid_v1.py', 'benchmarks/suites/fixtures/generate_hybrid_fixtures.py'])
    native, native_metadata, strict_parser = None, None, None
    if native_library is not None:
        from dexted_dsp.runtime.native import NativeCascade, NativeCascadeVerifier
        from dexted_dsp.io.envelope import parse_certificate_json, KNOWN_SCHEMAS
        if 'dexted-dsp/cascade/v2' not in KNOWN_SCHEMAS:
            raise ValueError('native comparison requires integrated v2 bounded certificate parser')
        native_library = native_library.resolve(strict=True)
        native = {precision: (NativeCascade(native_library, precision=precision),
                              NativeCascadeVerifier(native_library, precision=precision))
                  for precision in ('float32', 'float64')}
        strict_parser = parse_certificate_json
        source_files.extend(['src/python/dexted_dsp/runtime/native.py', 'src/python/dexted_dsp/io/envelope.py',
                             'src/cpp/src/c_api.cpp'])
        source_files.extend(str(path.relative_to(ROOT)) for path in sorted((ROOT/'src/cpp/include/dexted_dsp').glob('*')) if path.is_file())
        native_metadata = {'library_filename': native_library.name,
                           'library_sha256': sha256(native_library.read_bytes()).hexdigest(),
                           'producer_api': 'NativeCascade.certify_bytes',
                           'checker_api': 'NativeCascadeVerifier.verify',
                           'producer_stage_includes': ['snapshot', 'all C ABI generation calls including capacity retry', 'canonical JSON encoding'],
                           'native_serialization_stage_zero_reason': 'already included inside certify_bytes producer stage',
                           'max_depth': 48, 'max_nodes': 20_000, 'max_proof_bytes': 4_194_304,
                           'checker_max_operations': 2_000_000,
                           'rejection_contract': 'predicate result only; no independently checked rejection certificate',
                           'library_load_excluded': True}
        cache = native_library.parent/'CMakeCache.txt'
        if cache.is_file():
            wanted = ('CMAKE_BUILD_TYPE', 'CMAKE_CXX_COMPILER', 'CMAKE_CXX_FLAGS',
                      'CMAKE_CXX_FLAGS_RELEASE', 'CMAKE_GENERATOR', 'Boost_INCLUDE_DIR')
            native_metadata['cmake_cache'] = {line.split(':', 1)[0]: line.split('=', 1)[1]
                                             for line in cache.read_text().splitlines()
                                             if ':' in line and '=' in line and line.split(':', 1)[0] in wanted}
    sources = {name: sha256((ROOT/name).read_bytes()).hexdigest() for name in source_files}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip())
    names = ['legacy-v1-verified', 'hybrid-cold-verified', 'hybrid-prepared-warm-verified']
    if native is not None:
        names.append('native-v1-verified')
    rng = random.Random(20261129)
    records, errors = [], []
    frozen, fixture_digest = cases()
    if single_biquad_baseline:
        frozen = [case for case in frozen if len(case['sections_hex']) == 1]
        names.append('legacy-biquad-verified')
    for case in frozen:
        case_id, precision, expected = case['id'], case['precision'], case['expected']
        rows = tuple(Biquad.from_coefficients([float.fromhex(value) for value in row], precision=precision)
                     for row in case['sections_hex'])
        gamma = float.fromhex(case['max_gain_hex'])
        preparation_samples = []
        for _ in range(trials):
            start = perf_counter_ns()
            prepared = prepare_cascade(rows, precision=precision)
            preparation_samples.append(perf_counter_ns()-start)
        record = {'case_id': case_id, 'precision': precision, 'family': case['family'], 'split': case['split'],
                  'sections_hex': [s.hex_coefficients() for s in rows],
                  'gamma_hex': gamma.hex(), 'expected': expected,
                  'producer_preparation_samples_ns': preparation_samples,
                  'preparation': {'nodes_built': prepared.stats.nodes_built,
                                  'coefficient_products': prepared.stats.coefficient_products,
                                  'peak_integer_bits': prepared.stats.peak_integer_bits,
                                  'content_reductions': prepared.stats.content_reductions},
                  'samples': {name: [] for name in names}, 'summary': {}, 'warmup_errors': []}
        for name in names:
            for warmup in range(5):
                try:
                    _pipeline(name, rows, prepared, gamma, precision, native, strict_parser)
                except Exception as exc:
                    failure = {'case': case_id, 'method': name, 'warmup': warmup,
                               'error_type': type(exc).__name__, 'error': str(exc)}
                    record['warmup_errors'].append(failure)
                    errors.append(failure)
        for trial in range(trials):
            order = names[:]
            rng.shuffle(order)
            for name in order:
                start = perf_counter_ns()
                try:
                    observation = _pipeline(name, rows, prepared, gamma, precision, native, strict_parser)
                    observation.update(elapsed_ns=perf_counter_ns()-start, trial=trial, execution='completed')
                    valid_status = observation['status'] in (expected, 'unknown')
                    # Every claimed PASS must be independently checked. New
                    # exact rejection certificates must also recheck.
                    valid_proof = (observation['status'] == 'unknown' or
                                   observation['claim_reverified'] is True or
                                   ((name.startswith('legacy-') or name == 'native-v1-verified')
                                    and observation['status'] != 'certified'))
                    if not valid_status or not valid_proof:
                        errors.append({'case': case_id, 'method': name, 'trial': trial,
                                       'status': observation['status'], 'claim_reverified': observation['claim_reverified']})
                except Exception as exc:
                    observation = {'elapsed_ns': perf_counter_ns()-start, 'trial': trial,
                                   'execution': 'error', 'error_type': type(exc).__name__, 'error': str(exc)}
                    errors.append({'case': case_id, 'method': name, 'trial': trial, 'error': str(exc)})
                record['samples'][name].append(observation)
        for name in names:
            values = [sample['elapsed_ns'] for sample in record['samples'][name]
                      if sample['execution'] == 'completed']
            status_counts = {}
            for sample in record['samples'][name]:
                status = sample.get('status', sample['execution'])
                status_counts[status] = status_counts.get(status, 0)+1
            record['summary'][name] = {'completed': len(values), 'p50_ns': _quantile(values, .5),
                                       'p95_ns': _quantile(values, .95), 'p99_ns': _quantile(values, .99),
                                       'status_counts': status_counts}
        records.append(record)
    cpu = platform.processor()
    if Path('/proc/cpuinfo').is_file():
        cpu = next((line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                    if line.startswith('model name')), cpu)
    return {'schema': 'dexted-dsp/hybrid-pilot/v1',
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'source_sha': revision, 'source_dirty': dirty, 'source_file_sha256': sources,
            'fixture_sha256': fixture_digest,
            'environment': {'python': sys.version, 'platform': platform.platform(), 'machine': platform.machine(),
                            'cpu_model': cpu, 'logical_cpus': os.cpu_count()},
            'native': native_metadata,
            'protocol': {'trials_per_case_method': trials, 'warmup': 5, 'seed': 20261129,
                         'unique_synthetic_cases': len(records), 'ordinary_section_counts': [1, 2, 4, 8, 16, 32],
                         'selection': 'all-single-section-cases' if single_biquad_baseline else 'complete-frozen-corpus',
                         'parser': 'bounded parse_certificate_json for all methods' if strict_parser else 'json.loads for all methods',
                         'includes': ['producer', 'JSON serialization', 'JSON decode', 'independent verification'],
                         'excludes': ['process startup', 'CLI input parsing', 'I/O', 'supervisor', 'peak inspection'],
                         'prepared_warm_exclusion': 'producer preparation measured separately; checker reconstruction remains included',
                         'legacy_rejection_contract': 'legacy does not supply independently checked rejection proof',
                         'memory_measured': False, 'release_gate_evidence': False,
                         'qualification': 'one shared host, small synthetic pilot; no independent reproduction'},
            'cases': records, 'errors': errors, 'passed': not errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trials', type=int, default=30)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--single-biquad-baseline', action='store_true',
                        help='compare every frozen one-section case against the existing dedicated biquad API')
    parser.add_argument('--native-library', type=Path,
                        help='include native f32/f64 proof export + bounded parser + independent native checker; all methods use bounded parsing')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output already exists; historical runs must not be overwritten')
    if not (args.output.name.endswith('.json') or args.output.name.endswith('.json.gz')):
        parser.error('output must end in .json or .json.gz')
    result = run(args.trials, single_biquad_baseline=args.single_biquad_baseline,
                 native_library=args.native_library)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(result, indent=2, sort_keys=True)+'\n').encode()
    if args.output.name.endswith('.gz'):
        encoded = gzip.compress(encoded, mtime=0)
    with args.output.open('xb') as target:
        target.write(encoded)
    print(json.dumps({'passed': result['passed'], 'cases': len(result['cases']),
                      'trials': args.trials, 'output': str(args.output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
