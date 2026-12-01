#!/usr/bin/env python3
"""Frozen finite 2x2 transient bounds versus a strong exact direct-power baseline.

This is research evidence, not a general matrix solver or a public certificate
format. Baseline production uses generic Fraction matrix multiplication; its
consumer uses independent closed formulas for the frozen triangular matrices.
All reported bounds receive an additional exact 2x2 Gram PSD check. Numerical
SVD values are diagnostic only and do not participate in any acceptance result.
"""
from __future__ import annotations

import argparse
import copy
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT/'benchmarks/mathematics/matrix_transient_cases.json'
PROTOCOL = ROOT/'benchmarks/mathematics/MATRIX_TRANSIENT_PROTOCOL.md'
FIXTURE_SHA256 = '9fb226a74192490c2443a914269c405ac7261ea75ac8079e83dfe158dd6a8e84'
METHODS = ('numerical_range', 'direct_minimum')
MAX_BITS = 32768
MAX_BYTES = 4_194_304
SQRT_BITS = 128
DIRECT_SCHEMA = 'dexted-dsp/research/direct-power-bound/v1'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ArithmeticError('direct baseline integer bit budget exhausted')
    return value


def pack(value):
    checked(value)
    return [hex(value.numerator), hex(value.denominator)]


def unpack(value):
    if (type(value) is not list or len(value) != 2 or
            any(type(v) is not str or len(v) > MAX_BITS//4 + 4 for v in value)):
        raise ValueError('invalid rational encoding')
    numerator, denominator = (int(v, 16) for v in value)
    if denominator <= 0:
        raise ValueError('nonpositive denominator')
    result = checked(F(numerator, denominator))
    if pack(result) != value:
        raise ValueError('noncanonical rational')
    return result


def sqrt_ceiling(value):
    """An exact outward multiple of 2^-128; no floating square root."""
    numerator = checked(value).numerator << (2*SQRT_BITS)
    lower = math.isqrt(numerator // value.denominator)
    if lower*lower*value.denominator != numerator:
        lower += 1
    return checked(F(lower, 1 << SQRT_BITS))


def multiply(left, right):
    return tuple(tuple(checked(sum((left[i][k]*right[k][j] for k in range(2)), F(0)))
                       for j in range(2)) for i in range(2))


def direct_powers(matrix, horizon):
    exact = tuple(tuple(F.from_float(v) for v in row) for row in matrix)
    power = ((F(1), F(0)), (F(0), F(1)))
    yield power
    for _ in range(horizon):
        power = multiply(power, exact)
        yield power


def norm_squares(power):
    frobenius = sum((v*v for row in power for v in row), F(0))
    rows = max(sum((abs(v) for v in row), F(0)) for row in power)
    columns = max(sum((abs(power[i][j]) for i in range(2)), F(0)) for j in range(2))
    return checked(frobenius), checked(rows*columns)


def direct_certificate(matrix, horizon):
    bounds = []
    for k, power in enumerate(direct_powers(matrix, horizon)):
        squared = min(norm_squares(power))
        bounds.append(pack(F(1) if k == 0 else sqrt_ceiling(squared)))
    return {'schema': DIRECT_SCHEMA, 'status': 'certified',
            'matrix_hex': [[v.hex() for v in row] for row in matrix],
            'horizon': horizon, 'method': 'minimum-frobenius-induced-1-infinity',
            'sqrt_fraction_bits': SQRT_BITS, 'power_norm_uppers': bounds}


def closed_power(matrix, k):
    """Independent finite-family consumer: no call to producer multiplication."""
    a, b = F.from_float(matrix[0][0]), F.from_float(matrix[0][1])
    c, d = F.from_float(matrix[1][0]), F.from_float(matrix[1][1])
    if c != 0:
        raise ValueError('closed-form consumer supports upper triangular matrices only')
    if k == 0:
        return ((F(1), F(0)), (F(0), F(1)))
    off_diagonal = (k*b*a**(k-1) if a == d else b*(a**k-d**k)/(a-d))
    return ((checked(a**k), checked(off_diagonal)), (F(0), checked(d**k)))


def independent_norm_square(power):
    # An explicit formula, separate from the producer's row/column reductions.
    a, b = power[0]
    c, d = power[1]
    frobenius = a*a+b*b+c*c+d*d
    induced = max(abs(a)+abs(c), abs(b)+abs(d))*max(abs(a)+abs(b), abs(c)+abs(d))
    return checked(min(frobenius, induced))


def gram_psd(power, upper):
    """Exactly verify upper^2 I - P^T P >= 0 for a real 2x2 matrix."""
    if upper < 0:
        return False
    a, b = power[0]
    c, d = power[1]
    first = checked(upper*upper-a*a-c*c)
    second = checked(upper*upper-b*b-d*d)
    cross = checked(a*b+c*d)
    determinant = checked(first*second-cross*cross)
    return first >= 0 and second >= 0 and determinant >= 0


def verify_direct(proof, matrix, horizon):
    try:
        fields = {'schema', 'status', 'matrix_hex', 'horizon', 'method',
                  'sqrt_fraction_bits', 'power_norm_uppers'}
        if type(proof) is not dict or set(proof) != fields:
            return False
        if (proof['schema'] != DIRECT_SCHEMA or proof['status'] != 'certified' or
                proof['matrix_hex'] != [[v.hex() for v in row] for row in matrix] or
                type(proof['horizon']) is not int or proof['horizon'] != horizon or
                proof['method'] != 'minimum-frobenius-induced-1-infinity' or
                type(proof['sqrt_fraction_bits']) is not int or proof['sqrt_fraction_bits'] != SQRT_BITS):
            return False
        bounds = proof['power_norm_uppers']
        if type(bounds) is not list or len(bounds) != horizon+1 or unpack(bounds[0]) != 1:
            return False
        for k, wire_bound in enumerate(bounds[1:], 1):
            upper = unpack(wire_bound)
            if upper < 0 or checked(upper*upper) < independent_norm_square(closed_power(matrix, k)):
                return False
        return True
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return False


def canonical(proof):
    payload = json.dumps(proof, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    if len(payload) > MAX_BYTES:
        raise ValueError('proof byte budget exhausted')
    return payload


def parse(payload):
    if len(payload) > MAX_BYTES:
        raise ValueError('proof byte budget exhausted')
    return json.loads(payload)


def timing_summary(records):
    values = sorted(record['elapsed_ns'] for record in records)
    return {'observations': len(values), 'p50_ns': statistics.median(values),
            'p95_ns': values[math.ceil(.95*len(values))-1],
            'p99_ns': values[math.ceil(.99*len(values))-1],
            'min_ns': values[0], 'max_ns': values[-1]}


def peak_rss_bytes():
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(value if sys.platform == 'darwin' else 1024*value)
    except (ImportError, AttributeError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True,
                        help='separate checkout of the original pinned source revision')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('--output must be new; historical evidence is immutable')
    checkout = args.source_root.resolve()
    source_tree = checkout / 'src/dexted_dsp'
    if not source_tree.is_dir():
        parser.error('--source-root must be a pre-migration source checkout with src/dexted_dsp')
    if sha(FIXTURE) != FIXTURE_SHA256:
        parser.error('frozen fixture digest changed')
    fixture = json.loads(FIXTURE.read_text(encoding='utf-8'))
    if (len(fixture['cases']) != 4 or fixture['horizons'] != [4, 16, 64] or
            fixture['trials'] != 30 or fixture['refinement_steps'] != 12 or
            fixture['direct_sqrt_fraction_bits'] != SQRT_BITS):
        parser.error('unsupported finite protocol')
    driver_path = Path(__file__).resolve().relative_to(ROOT).as_posix()
    historical_paths = {p.relative_to(checkout).as_posix(): p
                        for p in source_tree.rglob('*.py')}
    contract_path = 'benchmarks/mathematics/matrix_transient_contract.json'
    contract = json.loads((ROOT/contract_path).read_text(encoding='utf-8'))
    tooling_paths = {
        driver_path: ROOT/driver_path,
        FIXTURE.relative_to(ROOT).as_posix(): FIXTURE,
        PROTOCOL.relative_to(ROOT).as_posix(): PROTOCOL,
        contract_path: ROOT/contract_path,
    }
    # The protocol still names the actual original driver. No historical
    # manifest is modified; this run records the launcher it actually used.
    legacy_driver = 'tools/matrix_transient_audit.py'
    declared = {driver_path if p == legacy_driver else p for p in contract['execution_artifacts']}
    input_paths = historical_paths | tooling_paths
    if not declared <= input_paths.keys():
        raise RuntimeError('pinned checkout is missing protocol input files')
    inputs_before = {key: sha(path) for key, path in sorted(input_paths.items())}
    matrix_paths = ['src/dexted_dsp/experimental/'+name for name in
                    ('matrix.py', 'matrix_verify.py', '_matrix_exact.py')]
    for path in matrix_paths:
        original = subprocess.check_output(
            ['git', 'show', fixture['matrix_source_base']+':'+path], cwd=checkout)
        if hashlib.sha256(original).hexdigest() != inputs_before[path]:
            raise RuntimeError('matrix implementation differs from the frozen public source: '+path)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=checkout, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=checkout))

    # Imports occur before every timing observation. SVD is outside all timings.
    sys.path.insert(0, str(checkout/'src'))
    import numpy as np
    import dexted_dsp.experimental.matrix as matrix_module
    import dexted_dsp.experimental.matrix_verify as verifier_module
    from dexted_dsp.experimental.matrix import bound_transient
    from dexted_dsp.experimental.matrix_verify import verify_transient
    if (Path(matrix_module.__file__).resolve() != checkout/'src/dexted_dsp/experimental/matrix.py' or
            Path(verifier_module.__file__).resolve() != checkout/'src/dexted_dsp/experimental/matrix_verify.py'):
        raise RuntimeError('matrix implementation was not imported from the frozen checkout')

    def pipeline(method, matrix, horizon):
        proof = (bound_transient(matrix, horizon, refinement_steps=fixture['refinement_steps'])
                 if method == 'numerical_range' else direct_certificate(matrix, horizon))
        payload = canonical(proof)
        decoded = parse(payload)
        verified = (verify_transient(decoded, matrix, horizon) if method == 'numerical_range'
                    else verify_direct(decoded, matrix, horizon))
        return payload, decoded, verified

    def observe(method, matrix, horizon):
        before = time.perf_counter_ns()
        try:
            payload, proof, verified = pipeline(method, matrix, horizon)
            elapsed = time.perf_counter_ns()-before
            return proof, {'elapsed_ns': elapsed, 'verified': verified, 'status': proof['status'],
                'proof_sha256': hashlib.sha256(payload).hexdigest(), 'proof_bytes': len(payload)}
        except Exception as exc:
            # Keep failed observations in the same finite population and artifact.
            return None, {'elapsed_ns': time.perf_counter_ns()-before, 'verified': False,
                'status': 'error', 'error': type(exc).__name__+': '+str(exc),
                'proof_sha256': None, 'proof_bytes': None}

    cases = []
    anomalies = []
    started = time.monotonic()
    for case in fixture['cases']:
        matrix = [[float.fromhex(v) for v in row] for row in case['matrix_hex']]
        if any(not math.isfinite(v) for row in matrix for v in row):
            raise ValueError('nonfinite fixture')
        for horizon in fixture['horizons']:
            record = {'case_id': case['id'], 'matrix_hex': case['matrix_hex'], 'horizon': horizon,
                      'methods': {}, 'powers': []}
            for method in METHODS:
                proof, first_call = observe(method, matrix, horizon)
                record['methods'][method] = {'proof': proof, 'proof_sha256': first_call['proof_sha256'],
                    'proof_bytes': first_call['proof_bytes'], 'verified': first_call['verified'],
                    'first_call': first_call, 'observations': [], 'mutations_checked': 0,
                    'mutations_accepted': 0}
                if not first_call['verified']:
                    anomalies.append({'case_id': case['id'], 'horizon': horizon,
                        'method': method, 'reason': 'first_certificate_not_verified',
                        'status': first_call['status']})
                    continue
                mutations = []
                changed = copy.deepcopy(proof); changed['horizon'] = horizon+1; mutations.append(changed)
                changed = copy.deepcopy(proof); changed['power_norm_uppers'][0] = pack(F(0)); mutations.append(changed)
                changed = copy.deepcopy(proof)
                if method == 'numerical_range':
                    changed['numerical_range']['matrix_hex'][0][0][0] = '0x1.0000000000000p+0'
                else:
                    changed['matrix_hex'][0][0] = '0x1.0000000000000p+0'
                mutations.append(changed)
                checker = verify_transient if method == 'numerical_range' else verify_direct
                accepted_mutations = sum(bool(checker(bad, matrix, horizon)) for bad in mutations)
                record['methods'][method]['mutations_checked'] = len(mutations)
                record['methods'][method]['mutations_accepted'] = accepted_mutations
                if accepted_mutations:
                    anomalies.append({'case_id': case['id'], 'horizon': horizon,
                                      'method': method, 'reason': 'mutation_accepted'})
            for k, power in enumerate(direct_powers(matrix, horizon)):
                formula = closed_power(matrix, k)
                if formula != power:
                    anomalies.append({'case_id': case['id'], 'horizon': horizon, 'power': k,
                                      'reason': 'direct_and_closed_form_powers_disagree'})
                frobenius, induced = norm_squares(power)
                numerical = np.asarray([[float(v) for v in row] for row in power], dtype=np.float64)
                # This is an unverified floating diagnostic, never a proof oracle.
                svd = float(np.linalg.svd(numerical, compute_uv=False)[0])
                row = {'k': k, 'frobenius_squared': pack(frobenius), 'induced_product': pack(induced),
                       'svd_diagnostic': svd, 'exact_norm_exceeds_one': not gram_psd(power, F(1)),
                       'bound_gram_psd': {}}
                for method in METHODS:
                    data = record['methods'][method]
                    proof = data['proof']
                    valid = gram_psd(formula, unpack(proof['power_norm_uppers'][k])) if data['verified'] else None
                    row['bound_gram_psd'][method] = valid
                    if valid is False:
                        anomalies.append({'case_id': case['id'], 'horizon': horizon, 'power': k,
                                          'method': method, 'reason': 'exact_gram_bound_failed'})
                record['powers'].append(row)
            nr_proof = record['methods']['numerical_range']['proof']
            record['sufficient_decay'] = nr_proof.get('sufficient_decay') if nr_proof else None
            record['diagonal_schur'] = all(abs(F.from_float(matrix[i][i])) < 1 for i in range(2))
            record['rayleigh_at_ones'] = pack(sum((F.from_float(v) for row in matrix for v in row), F(0))/2)
            cases.append((record, matrix))

    rng = random.Random(fixture['order_seed'])
    for trial in range(fixture['trials']):
        order = list(range(len(cases)))
        rng.shuffle(order)
        for position in order:
            record, matrix = cases[position]
            for method in METHODS[::1 if (trial+position)%2 == 0 else -1]:
                _, item = observe(method, matrix, record['horizon'])
                item['trial'] = trial
                record['methods'][method]['observations'].append(item)
                if not item['verified'] or item['proof_sha256'] != record['methods'][method]['proof_sha256']:
                    anomalies.append({'case_id': record['case_id'], 'horizon': record['horizon'],
                        'method': method, 'trial': trial, 'reason': 'verification_or_payload_drift',
                        'status': item['status']})
    summary = []
    for record, _ in cases:
        for data in record['methods'].values():
            data['timing'] = timing_summary(data['observations'])
        direct = record['methods']['direct_minimum']
        nr = record['methods']['numerical_range']
        last_direct = unpack(direct['proof']['power_norm_uppers'][-1]) if direct['verified'] else None
        last_nr = unpack(nr['proof']['power_norm_uppers'][-1]) if nr['verified'] else None
        both_verified = last_direct is not None and last_nr is not None
        all_timed_verified = all(item['verified'] for method in (direct, nr) for item in method['observations'])
        summary.append({'case_id': record['case_id'], 'horizon': record['horizon'],
            'sufficient_decay': record['sufficient_decay'],
            'final_direct_upper_approx': float(last_direct) if last_direct is not None else None,
            'final_numerical_range_upper_approx': float(last_nr) if last_nr is not None else None,
            'final_bound_ratio_approx': float(last_nr/last_direct) if both_verified and last_direct else None,
            'final_numerical_range_bound_looser': last_nr > last_direct if both_verified else None,
            'numerical_range_p50_ns': nr['timing']['p50_ns'], 'direct_p50_ns': direct['timing']['p50_ns'],
            'p50_time_ratio': nr['timing']['p50_ns']/direct['timing']['p50_ns'] if all_timed_verified else None,
            'numerical_range_proof_bytes': nr['proof_bytes'], 'direct_proof_bytes': direct['proof_bytes']})
    inputs_after = {key: sha(path) for key, path in sorted(input_paths.items())}
    if inputs_before != inputs_after:
        raise RuntimeError('source or frozen inputs changed during experiment')
    report = {'schema': 'dexted-dsp/matrix-transient-audit/v1',
        'status': 'passed' if not anomalies else 'failed', 'anomalies': anomalies,
        'matrix_source_base': fixture['matrix_source_base'], 'source_sha': revision,
        'working_tree_dirty': dirty, 'fixture_sha256': FIXTURE_SHA256,
        'measured_source_checkout': str(checkout),
        'source_sha256_before': inputs_before, 'source_sha256_after': inputs_after,
        'argv': sys.argv, 'python': sys.version, 'numpy': np.__version__, 'platform': platform.platform(),
        'machine': platform.machine(), 'processor': platform.processor(),
        'affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
        'peak_rss_bytes_whole_process': peak_rss_bytes(),
        'dedicated_benchmark_host': False, 'runtime_seconds': time.monotonic()-started,
        'trials_per_case_method': fixture['trials'], 'order_seed': fixture['order_seed'],
        'case_horizon_pairs': len(cases), 'power_points': sum(len(c['powers']) for c, _ in cases),
        'timed_observations': sum(len(m['observations']) for c, _ in cases for m in c['methods'].values()),
        'first_call_observations': len(cases)*len(METHODS),
        'assertion_tested': 'All frozen real 2x2 power bounds pass separate certificate consumers and exact Gram PSD checks; direct powers equal independent closed formulas.',
        'non_claims': ['No external mathematical review; no constant-two theorem use.',
            'No general matrix-population, forced-response or runtime-roundoff guarantee.',
            'No multi-host speed claim; SVD diagnostics are not certified.',
            'Direct consumer specializes the frozen upper-triangular family.'],
        'summary': summary, 'results': [record for record, _ in cases]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: report[k] for k in ('status', 'case_horizon_pairs', 'power_points',
        'timed_observations', 'first_call_observations', 'runtime_seconds', 'anomalies', 'summary')}, indent=2))
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
