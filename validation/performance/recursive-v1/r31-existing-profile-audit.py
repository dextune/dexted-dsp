"""Inspect retained R31 profiles only; execute no benchmark or candidate code."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CANDIDATE = Path('/workspace/scratch/784914aa7981/dexted-dsp-r31-restored')
FROZEN_SOURCE = '0a81047cb509ceec88d1474ac4e737cfb04766114133548a828f832559090cb8'
FROZEN_TEST = 'e0ff6532e3b89878fc31d4bd1101b3e42f9b72711fd6366429101870895cd7ad'
FUNCTIONS = {
    'norm_upper': r'matrix_tail\.py:\d+\(_norm_upper\)$',
    'integer_gram_2x2': r'matrix_tail\.py:\d+\(_integer_gram_2x2\)$',
    'native_norm_parts': r'matrix_tail\.py:\d+\(_native_norm_parts\)$',
    'native_norm_squares': r'matrix_tail\.py:\d+\(_native_norm_squares\)$',
    'norm_squared': r'_matrix_exact\.py:\d+\(norm_squared\)$',
    'fraction_new': r'fractions\.py:\d+\(__new__\)$',
    'fraction_forward': r'fractions\.py:\d+\(forward\)$',
    'sqrt_upper': r'_matrix_exact\.py:\d+\(sqrt_upper\)$',
    'bounded': r'_matrix_exact\.py:\d+\(bounded\)$',
    'q_post_init': r'_matrix_exact\.py:\d+\(__post_init__\)$',
    'math_gcd': r'\{built-in method math\.gcd\}$',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def literal_assignment(path, name):
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def profile_rows(text):
    result = {}
    for key, pattern in FUNCTIONS.items():
        matches = []
        for line in text.splitlines():
            parts = line.split(None, 5)
            if len(parts) == 6 and re.search(pattern, parts[5]):
                matches.append({'ncalls': int(parts[0]), 'self_seconds_rounded': float(parts[1]),
                                'cumulative_seconds_rounded': float(parts[3]), 'raw_line': line})
        assert len(matches) <= 1, (key, matches)
        result[key] = matches[0] if matches else None
    return result


def main():
    source = CANDIDATE/'src/dexted_dsp/experimental/matrix_tail.py'
    test = CANDIDATE/'tests/test_matrix_norm_bulk_squares.py'
    assert sha(source) == FROZEN_SOURCE and sha(test) == FROZEN_TEST
    driver = CANDIDATE/'tools/benchmark_recursive_optimization.py'
    supplement = CANDIDATE/'tools/benchmark_recursive_supplement.py'
    original_cases = literal_assignment(driver, 'MATRIX')
    supplementary_cases = literal_assignment(supplement, 'CASES')
    dimensions = {name: {'base_dimension': n, 'coefficient_dimension': m, 'degree': d}
                  for name,n,m,d in original_cases}
    dimensions.update({name: {'base_dimension': n, 'coefficient_dimension': m, 'degree': d}
                       for name,n,m,d,_ in supplementary_cases})
    selected = {'matrix/dense3/prepared/128', 'matrix/dense4/prepared/128',
                'matrix/zero/prepared/128', 'matrix/distinct-m4-d8/prepared/128'}
    output = []
    sources = {}
    for filename in ('r31-bulk-norm.json', 'r31-matrix-confirm.json',
                     'r31-distinct-supplement.json', 'r31-supplement-confirm.json'):
        path = HERE/filename
        report = json.loads(path.read_text())
        assert report['passed'] and report['inputs_unchanged']
        assert report['sources_before'] == report['sources_after']
        assert report['sources_before']['candidate']['source_sha256'][
            'src/dexted_dsp/experimental/matrix_tail.py'] == FROZEN_SOURCE
        receipt_path = HERE/(path.stem+'.launcher.json')
        receipt = json.loads(receipt_path.read_text())
        log_path = HERE/(path.stem+'.log')
        assert receipt['exit_status'] == 0 and receipt['log_sha256'] == sha(log_path)
        sources[filename] = {'sha256': sha(path), 'receipt_sha256': sha(receipt_path),
                             'log_sha256': sha(log_path), 'observed_child_exit_status': 0}
        for entry in report['records']:
            if entry['spec']['id'] not in selected:
                continue
            lanes = {lane: profile_rows(value['profile']) for lane,value in entry['profiles'].items()}
            dimension = dimensions[entry['spec']['case']]
            candidate = lanes['candidate']
            if dimension['coefficient_dimension'] == 2:
                assert candidate['norm_upper']['ncalls'] == candidate['integer_gram_2x2']['ncalls']
                conclusion = 'Existing profile calls and source dispatch show the intended 2x2 route; R31 bulk has no target cells.'
            else:
                assert dimension['coefficient_dimension'] == 4
                assert candidate['norm_upper']['ncalls'] == candidate['native_norm_squares']['ncalls'] == 256
                conclusion = 'All 256 producer norm calls invoked the bulk helper. Direct admission/return observations are recorded separately; the profile alone does not record return values.'
            output.append({'report': filename, 'spec': entry['spec'], 'dimensions': dimension,
                           'profile_rows': lanes, 'conclusion': conclusion})
    assert len(output) == 8
    assert sha(source) == FROZEN_SOURCE and sha(test) == FROZEN_TEST
    record = {
        'schema': 'dexted-dsp/r31-retained-profile-inspection/v1',
        'recorded_at': datetime.now(timezone.utc).isoformat(),
        'status': 'inspection passed; R31 remains rejected',
        'script_sha256': sha(Path(__file__)),
        'candidate_source_sha256': FROZEN_SOURCE, 'candidate_test_sha256': FROZEN_TEST,
        'driver_sha256': sha(driver), 'supplement_sha256': sha(supplement),
        'source_reports': sources, 'observations': output,
        'candidate_code_executed': False, 'new_performance_comparisons': 0,
        'limitations': [
            'Profiles are the already-retained instrumented batches, not new uninstrumented timing evidence.',
            'Printed cumulative/self times are rounded to milliseconds and may overlap; do not add cumulative times.',
            'Only the top 35 profile rows were retained; a missing helper row is not evidence of zero calls or zero cost.',
            'Positive helper call counts equal producer norm call counts, but profiles alone do not record helper return values. See the separate untimed call/return diagnostic.',
            'The retained profiles do not isolate protocol scan cost; no unique cancellation mechanism is inferred.',
        ],
    }
    path = HERE/'r31-existing-profile-audit.json'
    with path.open('x') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'status': 'passed', 'observations': len(output), 'output': str(path),
                      'sha256': sha(path), 'candidate_code_executed': False,
                      'new_performance_comparisons': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
