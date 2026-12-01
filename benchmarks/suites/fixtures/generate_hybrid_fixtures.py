#!/usr/bin/env python3
"""Freeze the hybrid pilot before timing: all existing 25 cases plus 12 controls."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'dev/tools/validation'))
from sympy_oracle_audit import oracle_verdict


def generate():
    original_path = ROOT/'benchmarks/suites/fixtures/designed_sos_pilot_v1.json'
    original = json.loads(original_path.read_text())
    cases = []
    for case in original['cases']:
        cases.append({'id': 'designed/'+case['id'], 'family': case['family'],
                      'precision': case['precision'], 'sos': case['sos'],
                      'max_gain': case['max_gain'], 'split': case['split'],
                      'origin': 'complete-existing-designed-sos-pilot-v1'})
    def add(case_id, rows, gamma=1.):
        cases.append({'id': case_id, 'family': 'hybrid-mechanism-control',
                      'precision': 'float64', 'sos': [r[:3]+[1.]+r[3:] for r in rows],
                      'max_gain': gamma, 'split': 'development', 'origin': 'supplemental-synthetic-control'})
    for count in (1, 2, 4, 8, 16, 32):
        add(f'attenuation-{count:02d}', [[.5, 0., 0., -.25, 0.]]*count)
    add('compensating-04', [[1., -.75, 0., -.125, 0.], [.75, -.09375, 0., -.75, 0.]]*2)
    tangent = [[-.625, 0., .625, -.625, -.25], [.125, .25, 1., .25, .125]]
    add('tangent-equality', tangent)
    add('tangent-one-ulp-above', tangent, math.nextafter(1., 2.))
    add('tangent-one-ulp-below', tangent, math.nextafter(1., 0.))
    add('exact-unity', [[1., 0., 0., 0., 0.]])
    add('unstable-canceled', [[1., 0., 1., 0., 1.]])
    for case in cases:
        verdict = oracle_verdict(case['sos'], case['max_gain'])
        case['expected'] = 'condition_failed' if verdict == 'gain_limit_not_met' else verdict
        case['sections_hex'] = [[float(value).hex() for value in row[:3]+row[4:]] for row in case.pop('sos')]
        case['max_gain_hex'] = float(case.pop('max_gain')).hex()
    return {'schema': 'dexted-dsp/hybrid-fixtures/v1',
            'description': 'All 25 existing designed SOS cases plus 12 predeclared mechanism controls; no field data',
            'original_fixture_sha256': sha256(original_path.read_bytes()).hexdigest(),
            'oracle_source_sha256': sha256((ROOT/'dev/tools/validation/sympy_oracle_audit.py').read_bytes()).hexdigest(),
            'oracle': 'SymPy exact rational polynomial real-root count; all cases independently evaluated before timing',
            'producer_used_for_expected_verdict': False,
            'cases': cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    encoded = (json.dumps(generate(), indent=2, sort_keys=True)+'\n').encode()
    if args.check:
        if args.output.read_bytes() != encoded:
            raise SystemExit('frozen hybrid fixture differs; do not rewrite to match results')
    else:
        with args.output.open('xb') as target:
            target.write(encoded)
    print(json.dumps({'cases': 37, 'sha256': sha256(encoded).hexdigest(), 'path': str(args.output)}))


if __name__ == '__main__':
    main()
