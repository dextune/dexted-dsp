#!/usr/bin/env python3
"""Audit retained hybrid samples, frozen inputs, source hashes and claim checks."""
from __future__ import annotations

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_SHA256 = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'


def load(path):
    opener = gzip.open if path.name.endswith('.gz') else open
    with opener(path, 'rb') as source:
        raw = source.read(50_000_001)
    if len(raw) > 50_000_000:
        raise ValueError('pilot JSON exceeds audit byte limit')
    return json.loads(raw), raw


def audit(path, *, allow_source_drift=False, minimum_trials=30):
    report, raw = load(path)
    errors = []
    def require(condition, message):
        if not condition:
            errors.append(message)
    require(report.get('schema') == 'dexted-dsp/hybrid-pilot/v1', 'schema')
    require(report.get('source_dirty') is False, 'source checkout was dirty')
    fixture_path = ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
    require(sha256(fixture_path.read_bytes()).hexdigest() == FIXTURE_SHA256, 'local frozen fixture changed')
    require(report.get('fixture_sha256') == FIXTURE_SHA256, 'reported fixture digest')
    fixture = json.loads(fixture_path.read_text())
    protocol = report['protocol']
    trials = protocol['trials_per_case_method']
    require(type(trials) is int and trials >= minimum_trials, 'not enough raw trials')
    require(protocol['warmup'] >= 5, 'warmup policy')
    selected = fixture['cases']
    methods = {'legacy-v1-verified', 'hybrid-cold-verified', 'hybrid-prepared-warm-verified'}
    if report.get('native') is not None:
        methods.add('native-v1-verified')
        require(protocol.get('parser') == 'bounded parse_certificate_json for all methods', 'native comparison parsing scope')
    if protocol.get('selection') == 'all-single-section-cases':
        selected = [case for case in selected if len(case['sections_hex']) == 1]
        methods.add('legacy-biquad-verified')
    else:
        require(protocol.get('selection', 'complete-frozen-corpus') == 'complete-frozen-corpus', 'unknown selection')
    expected = {case['id']: case for case in selected}
    require(len(report['cases']) == len(expected), 'case count')
    require({case['case_id'] for case in report['cases']} == set(expected), 'missing/extra case')
    total_samples = 0
    def quantile(values, q):
        values = sorted(values)
        position = (len(values)-1)*q
        lower = int(position)
        return values[lower]+(position-lower)*(values[min(lower+1, len(values)-1)]-values[lower])
    for case in report['cases']:
        case_id = case['case_id']
        frozen = expected.get(case_id)
        if frozen is None:
            continue
        require(case['sections_hex'] == frozen['sections_hex'], case_id+' coefficients')
        require(case['gamma_hex'] == frozen['max_gain_hex'], case_id+' threshold')
        require(case['precision'] == frozen['precision'], case_id+' precision')
        require(case['expected'] == frozen['expected'], case_id+' oracle verdict')
        require(set(case['samples']) == methods, case_id+' method membership')
        require(len(case['producer_preparation_samples_ns']) == trials, case_id+' preparation trials')
        for method, samples in case['samples'].items():
            total_samples += len(samples)
            require(len(samples) == trials and {sample['trial'] for sample in samples} == set(range(trials)),
                    case_id+'/'+method+' dropped or duplicate trials')
            completed = [sample['elapsed_ns'] for sample in samples if sample['execution'] == 'completed']
            counts = {}
            for sample in samples:
                status = sample.get('status', sample['execution'])
                counts[status] = counts.get(status, 0)+1
            expected_summary = {'completed': len(completed), 'status_counts': counts,
                                'p50_ns': quantile(completed, .5) if completed else None,
                                'p95_ns': quantile(completed, .95) if completed else None,
                                'p99_ns': quantile(completed, .99) if completed else None}
            require(case['summary'][method] == expected_summary, case_id+'/'+method+' altered summary')
            for sample in samples:
                require(type(sample['elapsed_ns']) is int and sample['elapsed_ns'] > 0, case_id+' elapsed time')
                require(sample['execution'] == 'completed', case_id+'/'+method+' execution failure')
                if sample['execution'] != 'completed':
                    continue
                require(sample['status'] in (frozen['expected'], 'unknown'), case_id+' oracle disagreement')
                if sample['status'] == 'certified' or (method.startswith('hybrid-') and sample['status'] != 'unknown'):
                    require(sample['claim_reverified'] is True, case_id+'/'+method+' unverified claim')
                stages = sample['stages_ns']
                require(set(stages) == {'producer', 'serialization', 'decode', 'independent_verifier'}, case_id+' timing stages')
                require(all(type(value) is int and value >= 0 for value in stages.values()), case_id+' stage values')
                require(sum(stages.values()) <= sample['elapsed_ns'], case_id+' stage timing sum')
    require(report['passed'] is True and report['errors'] == [], 'reported run errors')
    drift = [name for name, digest in report['source_file_sha256'].items()
             if not (ROOT/name).is_file() or sha256((ROOT/name).read_bytes()).hexdigest() != digest]
    if not allow_source_drift:
        require(not drift, 'source hash drift: '+','.join(drift))
    return {'schema': 'dexted-dsp/hybrid-pilot-audit/v1', 'passed': not errors,
            'cases': len(report['cases']), 'samples': total_samples, 'trials_per_case_method': trials,
            'raw_json_sha256': sha256(raw).hexdigest(), 'source_sha': report['source_sha'],
            'source_drift_allowed': allow_source_drift, 'source_drift_files': drift,
            'errors': errors, 'scope': 'saved-data completeness and self-check audit; not independent benchmark reproduction'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--allow-source-drift', action='store_true')
    parser.add_argument('--minimum-trials', type=int, default=30)
    args = parser.parse_args()
    result = audit(args.input, allow_source_drift=args.allow_source_drift, minimum_trials=args.minimum_trials)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
