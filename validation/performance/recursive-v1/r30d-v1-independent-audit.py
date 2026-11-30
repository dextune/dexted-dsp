#!/usr/bin/env python3
"""Read-only independent audit of all four predeclared R30d-v1 comparisons.

Run on the original host with the measurement sources preserved:
  python3 r30d-v1-independent-audit.py --root /home/dextune/project/dexted-dsp-r30d-measure-20261130

Only existing evidence, fixtures, drivers and source files are read. Production
and benchmark modules are never imported. The resulting JSON is emitted on
stdout for explicit capture by the operator. No test or timing is performed.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import sys


STEMS = ('r30d-v1-matrix', 'r30d-v1-matrix-confirm',
         'r30d-v1-supplement', 'r30d-v1-supplement-confirm')
COMMIT = '25c759214edc89628bb991cc476f4d470d26f53d'
ORIGINAL = ('scalar', 'dense2', 'dense3', 'dense4', 'constant', 'zero')
SUPPLEMENT = (
    ('distinct-m1-d0', 2, 1, 0, None),
    ('distinct-m1-d1', 2, 1, 1, None),
    ('distinct-m2-d8', 2, 2, 8, None),
    ('distinct-m2-d16', 2, 2, 16, None),
    ('distinct-m3-d4', 2, 3, 4, None),
    ('distinct-m3-d8', 2, 3, 8, None),
    ('distinct-m4-d4', 2, 4, 4, None),
    ('distinct-m4-d8', 2, 4, 8, None),
    ('repeat-first-m2-d16', 2, 2, 16, 'first'),
    ('repeat-tail-m2-d16', 2, 2, 16, 'tail'),
    ('repeat-first-m4-d8', 2, 4, 8, 'first'),
    ('repeat-tail-m4-d8', 2, 4, 8, 'tail'),
)
MODES = (('one-shot', 8), ('prepared', 32), ('prepared', 128))
TARGET_CASES = frozenset(row[0] for row in SUPPLEMENT if row[2] == 4 and row[3] >= 8)
DRIVERS = {
    'tools/benchmark_recursive_optimization.py':
        '086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5',
    'tools/benchmark_recursive_supplement.py':
        'ef822d9ead860f77637005135df7e90f0d90bf1aa156143c87119995ace5a94b',
}
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
FIXTURE = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
CORPUS = '2372949eb60407d011b4d92078b2bfeac2337ec7b0404f7fc5c89689326bf18a'
CHECKER = 'src/dexted_dsp/verify_hybrid.py'
INHERITED_GUARD = 'da0ed302ce6dfffe4edc5029dc2cb909f7ddaf0857c48a1068bcf98ef54a426a'
CHANGED = {
    'src/dexted_dsp/experimental/matrix_quotient.py':
        ('d5bbfbddfd48842dc8ab89d3aa16b982f996849a4262ef104002ab57e8fa0e19',
         '11af66ce8ae56934cffb449d50b45e2d0b4e22c04661c6fdfd6fa37bbdfc335d'),
    'src/dexted_dsp/experimental/matrix_quotient_verify.py':
        ('e0175acd4e7c990c80856f621456280b538e31596c8249c367bf0c7e28b6d1c4',
         '1ccba132ee7306afced430b591bf3e638866b40b32ce2fb2fccf1e155ec127ec'),
}
TEST_PATH = 'tests/test_matrix_quotient_global_dyadic.py'
TEST_SHA = '234930d7e9de244c2be227aebeaa38c636f2aff485b0ef31bb3e065d98de6163'
GATE_COMMIT = 'fd6c3a249a2c7892b69b2c9b91cbe67c0815960f'
NATIVE_SHA = 'eed74318bc48568b2f5b998ca6f433a8783b07f1f166b876858465bae3ff76f3'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_record(path):
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': digest(raw), 'bytes': len(raw)}


def percentile(values, numerator):
    values = sorted(values)
    at = Fraction((len(values)-1)*numerator, 100)
    lower = at.numerator // at.denominator
    return values[lower] + (at-lower)*(values[min(lower+1, len(values)-1)]-values[lower])


def median(values):
    values = sorted(values)
    count = len(values)
    return values[count//2] if count % 2 else (values[count//2-1]+values[count//2])/2


def same_number(observed, expected):
    assert math.isclose(observed, float(expected), rel_tol=1e-12, abs_tol=1e-12), (observed, expected)


def option(argv, key):
    assert argv.count(key) == 1, (key, argv)
    return argv[argv.index(key)+1]


def specs(cases):
    return [{'id': f'matrix/{case}/{mode}/{size}', 'family': 'matrix',
             'case': case, 'mode': mode, 'batch_size': size}
            for case in cases for mode, size in MODES]


def audit_correctness_provenance(root, evidence):
    plan_path = evidence/'r30d-v1-measurement-predeclared.json'
    plan = json.loads(plan_path.read_bytes())
    gate_root = Path(plan['gate_execution_cwd'])
    assert plan['accepted_baseline'] == COMMIT
    assert plan['gate_start_commit'] == GATE_COMMIT
    assert plan['cwd'] == plan['candidate_source'] == str(root)
    assert plan['baseline_source'] == str(root/'_build/r30d-baseline')
    assert plan['same_139_gate_input_hashes'] is True
    assert len(plan['commands']) == 4
    copied_names = ('r30d-v1-sources-before.json', 'r30d-v1-sources-after.json',
                    'r30d-v1-before-gates.json', 'r30d-v1-native-suite.launcher.json',
                    'r30d-v1-native-suite.log', 'r30d-v1-focused.launcher.json',
                    'r30d-v1-focused.log')
    copies = []
    for name in copied_names:
        copy = evidence/name
        original = gate_root/'validation/performance/recursive-v1'/name
        assert copy.read_bytes() == original.read_bytes(), name
        copies.append({'copied': file_record(copy), 'original_path': str(original)})
    before = json.loads((evidence/'r30d-v1-sources-before.json').read_bytes())
    after = json.loads((evidence/'r30d-v1-sources-after.json').read_bytes())
    gate = json.loads((evidence/'r30d-v1-before-gates.json').read_bytes())
    assert before == after
    assert before['revision'] == gate['base_commit'] == GATE_COMMIT
    assert gate['guard_source_sha256'] == INHERITED_GUARD
    assert before['sha256'] == plan['source_sha256'] and len(before['sha256']) == 139
    assert gate['source_sha256'] == {**{name: values[1] for name, values in CHANGED.items()}, TEST_PATH: TEST_SHA}
    assert plan['source_sha256'][CHECKER] == INHERITED_GUARD
    for name, sha in plan['source_sha256'].items():
        assert digest((root/name).read_bytes()) == sha, ('measurement', name)
        assert digest((gate_root/name).read_bytes()) == sha, ('gate', name)
    native = file_record(Path(gate['native_library']))
    assert native['sha256'] == gate['native_sha256'] == NATIVE_SHA
    observations = {}
    dates = {}
    for label, count in (('focused', 25), ('native-suite', 485)):
        stem = 'r30d-v1-'+label
        receipt_path = evidence/(stem+'.launcher.json')
        receipt = json.loads(receipt_path.read_bytes())
        log_path = evidence/(stem+'.log')
        log_bytes = log_path.read_bytes()
        log = log_bytes.decode()
        assert receipt['status'] == 'finished' and receipt['exit_status'] == 0
        assert receipt['cwd'] == str(gate_root)
        assert receipt['wrapper_sha256_before'] == receipt['wrapper_sha256_after'] == WRAPPER
        assert digest(Path(receipt['wrapper']).read_bytes()) == WRAPPER
        assert receipt['log_sha256'] == digest(log_bytes)
        assert re.search(r'^Ran '+str(count)+r' tests in ', log, re.MULTILINE)
        assert receipt['argv'][0:2] == ['env', 'PYTHONPATH=src']
        assert receipt['argv'][-1] == '-v' and 'unittest' in receipt['argv'] and 'discover' in receipt['argv']
        skipped = [line for line in log.splitlines() if ') ... skipped ' in line]
        if label == 'native-suite':
            assert 'DEXTED_DSP_NATIVE_LIBRARY='+str(native['path']) in receipt['argv']
            assert len(skipped) == 3 and all('cgroup' in line.lower() for line in skipped)
            assert re.search(r'^OK \(skipped=3\)$', log, re.MULTILINE)
        else:
            assert skipped == [] and re.search(r'^OK$', log, re.MULTILINE)
            assert option(receipt['argv'], '-p') == 'test_matrix_quotient_global_dyadic.py'
        dates[label] = [datetime.fromisoformat(receipt[key]) for key in ('started_at', 'completed_at')]
        assert dates[label][0] <= dates[label][1]
        observations[label] = {
            'receipt': file_record(receipt_path), 'log': file_record(log_path),
            'actual_exit_status': receipt['exit_status'], 'actual_execution_cwd': receipt['cwd'],
            'actual_argv': receipt['argv'], 'started_at': receipt['started_at'],
            'completed_at': receipt['completed_at'], 'total_tests': count,
            'passed_tests': count-len(skipped), 'skipped_tests': len(skipped),
            'explicit_skip_lines': skipped,
        }
    assert dates['focused'][1] <= dates['native-suite'][0]
    assert dates['native-suite'][1] <= datetime.fromisoformat(plan['declared_at'])
    return plan, {
        'measurement_predeclaration': file_record(plan_path),
        'measurement_declared_at': plan['declared_at'],
        'original_gate_execution_cwd': str(gate_root),
        'original_gate_commit': GATE_COMMIT, 'measurement_commit': COMMIT,
        'source_map_sha256': digest(json.dumps(plan['source_sha256'], sort_keys=True).encode()),
        'checked_source_test_tool_native_input_files': len(plan['source_sha256']),
        'before_after_and_measurement_source_maps_equal': True,
        'preserved_gate_artifact_copies': copies, 'native_library': native,
        'gates': observations, 'correctness_gate_provenance_passed': True,
        'scope': 'Original native-enabled gate is retained at its actual fd6c3a2 working directory. All 139 input hashes are independently rechecked against the measurement tree on accepted 25c7592; receipts are not retargeted.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    evidence = root/'validation/performance/recursive-v1'
    plan, correctness = audit_correctness_provenance(root, evidence)
    fixture = file_record(root/'benchmarks/suites/fixtures/hybrid_pilot_v1.json')
    assert fixture['sha256'] == FIXTURE
    script_sha = globals().get('AUDIT_SOURCE_SHA256')
    if script_sha is None:
        script_sha = digest(Path(__file__).read_bytes())
    result = {
        'schema': 'dexted-dsp/r30d-v1-independent-quantitative-audit/v1',
        'recorded_at': datetime.now(timezone.utc).isoformat(),
        'measurement_root': str(root), 'audit_script_sha256': script_sha,
        'audit_python': sys.version, 'baseline_commit': COMMIT,
        'candidate_source_sha256': {key: value[1] for key, value in CHANGED.items()},
        'fixture': fixture, 'runs': [],
        'correctness_provenance': correctness,
        'assertion_tested': ('All 108 case observations and their full sample rows, proof/status '
                            'hashes, first-use old-consumer flags, receipts, sources, '
                            'frozen drivers and independently recomputed statistics.'),
        'decision_rule': {
            'target_shape': 'Native coefficient dimension 4, degree at least 8; fixed corpus targets are the nine m4-d8 variants.',
            'minimum_repeat_target_median_reduction': '1/20 inclusive in both complete comparisons',
            'blocking_repeat_p95_increase': '1/20 exclusive in both complete comparisons on any protected case',
            'threshold_arithmetic': 'Exact Fraction from integer raw nanosecond samples',
            'extra_null_or_reversal_predeclared': False,
        },
        'non_claims': [
            'No new correctness test, benchmark or timing is executed by this audit.',
            'A performance-gate pass requires the separately preserved full correctness gate before adoption.',
            'The original18 and supplement36 cohorts are retained separately, without pooling.',
            'AB/BA order, one-thread environment and 2 GiB worker limits follow the hash-verified frozen driver; no independent scheduling trace is present.',
            'The supplement fingerprint is declared by the frozen wrapper; it is not independently observed per worker.',
            'Proof-hash agreement is finite evidence, not a universal proof or global nonregression result.',
            'Process RSS is a whole-process high-water observation, not isolated live allocation.',
            'No scheduler or garbage-collector causal explanation is inferred from these timings.',
        ],
    }
    exact_rows, source_maps, receipt_intervals = {}, [], []
    for number, stem in enumerate(STEMS):
        raw_path = evidence/(stem+'.json')
        raw = raw_path.read_bytes()
        data = json.loads(raw)
        receipt_path = evidence/(stem+'.launcher.json')
        receipt = json.loads(receipt_path.read_bytes())
        log_path = evidence/(stem+'.log')
        log_bytes = log_path.read_bytes()
        driver = 'tools/benchmark_recursive_optimization.py' if number < 2 else 'tools/benchmark_recursive_supplement.py'
        expected = specs(ORIGINAL if number < 2 else [row[0] for row in SUPPLEMENT])
        assert [row['spec'] for row in data['records']] == expected
        assert data['schema'] == 'dexted-dsp/recursive-optimization/v1'
        assert data['passed'] is True and data['failures'] == [] and data['inputs_unchanged'] is True
        assert (data['seed'], data['trials'], data['warmups']) == (20261130, 30, 3)
        assert data['driver_sha256'] == data['driver_sha256_after'] == DRIVERS[driver]
        assert digest((root/driver).read_bytes()) == DRIVERS[driver]
        assert data['fixture_sha256'] == FIXTURE
        assert data['argv'][0] == driver
        assert option(data['argv'], '--family') == 'matrix'
        assert root/option(data['argv'], '--output') == raw_path
        assert receipt['status'] == 'finished' and receipt['exit_status'] == 0
        assert receipt['cwd'] == str(root) and receipt['argv'][1:] == data['argv']
        assert receipt['argv'] == plan['commands'][number]
        assert receipt['log_sha256'] == digest(log_bytes)
        assert receipt['wrapper_sha256_before'] == receipt['wrapper_sha256_after'] == WRAPPER
        assert digest(Path(receipt['wrapper']).read_bytes()) == WRAPPER
        dates = [datetime.fromisoformat(value) for value in
                 (receipt['started_at'], data['started_at'], data['completed_at'], receipt['completed_at'])]
        assert dates == sorted(dates)
        assert datetime.fromisoformat(plan['declared_at']) <= dates[0]
        receipt_intervals.append((dates[0], dates[-1]))
        if number >= 2:
            dependency = {'tools/benchmark_recursive_optimization.py': DRIVERS['tools/benchmark_recursive_optimization.py']}
            assert data['driver_dependencies_before'] == data['driver_dependencies_after'] == dependency
            assert data['driver_dependencies_unchanged'] is True
            assert digest((root/'tools/benchmark_recursive_optimization.py').read_bytes()) == next(iter(dependency.values()))
            supplement = data['supplement']
            assert supplement['expected_corpus_hex_stream_sha256'] == CORPUS
            assert supplement['base_driver_sha256_expected'] == next(iter(dependency.values()))
            assert supplement['polynomials_per_case'] == 128
            assert supplement['generated_unique_components'] == sum(128*(d+1)*m*m*2 for _, _, m, d, _ in SUPPLEMENT)
            assert supplement['replacement_value_hex'] == [float(.125).hex(), float(-.125).hex()]
            assert supplement['cases'] == [
                {'name': name, 'base_dimension': n, 'coefficient_dimension': m,
                 'degree': degree, 'replacement': replacement}
                for name, n, m, degree, replacement in SUPPLEMENT]
        maps, source_observations = {}, {}
        for lane_index, lane in enumerate(('baseline', 'candidate')):
            before, after = data['sources_before'][lane], data['sources_after'][lane]
            assert before['commit'] == after['commit'] == COMMIT
            assert before['source_sha256'] == after['source_sha256']
            lane_root = Path(option(data['argv'], '--'+lane))
            assert str(lane_root) == plan[lane+'_source']
            maps[lane] = before['source_sha256']
            assert len(maps[lane]) == 38
            assert maps[lane][CHECKER] == INHERITED_GUARD
            for relative, sha in maps[lane].items():
                assert digest((lane_root/relative).read_bytes()) == sha, (stem, lane, relative)
            for relative, hashes in CHANGED.items():
                assert maps[lane][relative] == hashes[lane_index]
            if lane == 'candidate':
                assert digest((lane_root/TEST_PATH).read_bytes()) == TEST_SHA
                assert maps[lane] == {name: sha for name, sha in plan['source_sha256'].items() if name.startswith('src/')}
            source_observations[lane] = {
                'root': str(lane_root), 'commit': before['commit'],
                'recorded_dirty_state_before': before['status'],
                'recorded_dirty_state_after': after['status'],
                'checked_source_files': len(maps[lane]),
                'source_map_sha256': digest(json.dumps(maps[lane], sort_keys=True).encode()),
            }
        assert maps['baseline'].keys() == maps['candidate'].keys()
        assert sorted(key for key in maps['baseline'] if maps['baseline'][key] != maps['candidate'][key]) == sorted(CHANGED)
        source_maps.append(maps)
        rows, sample_count, proof_count = [], 0, 0
        exact_rows[stem] = {}
        for entry in data['records']:
            spec = entry['spec']
            assert not entry['errors'], spec['id']
            first = entry['baseline'][0]
            reference = (first['proof_sha256'], first['proof_bytes'], first['statuses'])
            assert len(first['proof_sha256']) == len(first['statuses']) == spec['batch_size']
            assert all(type(value) is str and len(value) == 64 and set(value) <= set('0123456789abcdef')
                       for value in first['proof_sha256'])
            elapsed, cpu, summary, cpu_summary, rss = {}, {}, {}, {}, {}
            for lane in ('baseline', 'candidate'):
                samples = entry[lane]
                assert len(samples) == 34
                for index, sample in enumerate(samples):
                    assert sample['trial'] == index
                    assert sample['phase'] == ('first' if index == 0 else 'warmup' if index <= 3 else 'measured')
                    assert 'error' not in sample
                    assert (sample['proof_sha256'], sample['proof_bytes'], sample['statuses']) == reference
                    for key in ('elapsed_ns', 'cpu_ns', 'proof_bytes', 'peak_rss_kib'):
                        assert type(sample[key]) is int and sample[key] > 0
                    if index == 0:
                        assert sample['old_consumer_valid'] is True
                    sample_count += 1
                    proof_count += len(sample['proof_sha256'])
                elapsed[lane] = [sample['elapsed_ns'] for sample in samples[4:]]
                cpu[lane] = [sample['cpu_ns'] for sample in samples[4:]]
                summary[lane], cpu_summary[lane] = {}, {}
                for quantile in (50, 95, 99):
                    value = percentile(elapsed[lane], quantile)/1000000
                    same_number(entry['summary'][lane][f'p{quantile}_ms'], value)
                    summary[lane][f'p{quantile}_ms'] = float(value)
                    cpu_summary[lane][f'p{quantile}_ms'] = float(percentile(cpu[lane], quantile)/1000000)
                assert type(entry['profiles'][lane]['profile']) is str and entry['profiles'][lane]['profile']
                rss[lane] = max(sample['peak_rss_kib'] for sample in samples)
            paired = [1-Fraction(new, old) for old, new in zip(elapsed['baseline'], elapsed['candidate'])]
            assert len(entry['paired_reductions']) == len(paired) == 30
            for observed, recomputed in zip(entry['paired_reductions'], paired):
                same_number(observed, recomputed)
            gain = median(paired)
            same_number(entry['median_paired_reduction'], gain)
            tails = {quantile: percentile(elapsed['candidate'], quantile)/percentile(elapsed['baseline'], quantile)-1
                     for quantile in (50, 95, 99)}
            row = {
                'id': spec['id'], 'target_shape': spec['case'] in TARGET_CASES,
                'paired_median_reduction_pct': float(100*gain),
                'paired_median_reduction_exact': str(gain),
                'p50_increase_pct': float(100*tails[50]),
                'p95_increase_pct': float(100*tails[95]),
                'p95_increase_exact': str(tails[95]),
                'p95_excess_ms': float((percentile(elapsed['candidate'], 95)-percentile(elapsed['baseline'], 95))/1000000),
                'p99_increase_pct': float(100*tails[99]),
                'summary_ms': summary, 'cpu_summary_ms': cpu_summary,
                'cpu_paired_median_reduction_pct': float(100*median([
                    1-Fraction(new, old) for old, new in zip(cpu['baseline'], cpu['candidate'])])),
                'cpu_p95_increase_pct': float(100*(percentile(cpu['candidate'], 95)/percentile(cpu['baseline'], 95)-1)),
                'process_high_water_rss_kib': rss,
            }
            rows.append(row)
            exact_rows[stem][spec['id']] = (gain, tails[95], row)
        stderr = [file_record(evidence/(stem+'.'+lane+'.stderr.txt')) for lane in ('baseline', 'candidate')]
        assert all(item['bytes'] == 0 for item in stderr)
        assert digest(raw_path.read_bytes()) == digest(raw)
        log_records = [json.loads(line) for line in log_bytes.decode().splitlines() if line.strip()]
        assert len(log_records) == len(rows)
        for logged, entry in zip(log_records, data['records']):
            assert logged == {'id': entry['spec']['id'], 'summary': entry['summary'],
                              'paired_reduction': entry['median_paired_reduction'], 'errors': 0}
        result['runs'].append({
            'name': stem, 'report': file_record(raw_path), 'receipt': file_record(receipt_path),
            'log': file_record(log_path), 'stderr': stderr, 'actual_exit_status': receipt['exit_status'],
            'started_at': data['started_at'], 'completed_at': data['completed_at'],
            'runtime_seconds': data['runtime_seconds'], 'logical_cpu': data['cpu'],
            'cpu_model': data['cpu_model'], 'python': data['python'], 'platform': data['platform'],
            'load_before': data['load_before'], 'load_after': data['load_after'],
            'sources': source_observations, 'source_maps': maps,
            'checked_case_observations': len(rows), 'checked_sample_rows': sample_count,
            'checked_proof_hashes': proof_count, 'measured_pairs_per_case': 30,
            'first_rows_per_case_per_lane': 1, 'warmup_rows_per_case_per_lane': 3,
            'median_reduction_range_pct': [min(row['paired_median_reduction_pct'] for row in rows),
                                         max(row['paired_median_reduction_pct'] for row in rows)],
            'negative_medians': [row for row in rows if exact_rows[stem][row['id']][0] < 0],
            'p95_increases_over_5pct': [row for row in rows if exact_rows[stem][row['id']][1] > Fraction(1, 20)],
            'cases': rows,
        })
    assert all(value == source_maps[0] for value in source_maps)
    assert all(before[1] <= after[0] for before, after in zip(receipt_intervals, receipt_intervals[1:]))
    assert all(result['runs'][0][key] == run[key] for run in result['runs'][1:]
               for key in ('logical_cpu', 'cpu_model', 'python', 'platform'))
    assert result['runs'][0]['logical_cpu'] == 0
    assert sum(run['checked_case_observations'] for run in result['runs']) == 108
    cohorts = {}
    for label, names in (('original18', STEMS[:2]), ('supplement36', STEMS[2:])):
        left, right = (exact_rows[name] for name in names)
        assert left.keys() == right.keys()
        pairs = [{'id': name, 'target_shape': left[name][2]['target_shape'],
                  'paired_median_reduction_pct': [left[name][2]['paired_median_reduction_pct'],
                                                  right[name][2]['paired_median_reduction_pct']],
                  'p95_increase_pct': [left[name][2]['p95_increase_pct'], right[name][2]['p95_increase_pct']]}
                 for name in left]
        repeated_gains = [row for row in pairs if min(left[row['id']][0], right[row['id']][0]) >= Fraction(1, 20)]
        cohorts[label] = {
            'all_cases': pairs,
            'repeat_median_gain_at_least_5pct': repeated_gains,
            'repeat_target_median_gain_at_least_5pct': [row for row in repeated_gains if row['target_shape']],
            'repeat_p95_increase_over_5pct': [row for row in pairs if min(left[row['id']][1], right[row['id']][1]) > Fraction(1, 20)],
            'any_p95_increase_over_5pct_for_review': [row for row in pairs if max(left[row['id']][1], right[row['id']][1]) > Fraction(1, 20)],
            'repeat_negative_medians': [row for row in pairs if max(left[row['id']][0], right[row['id']][0]) < 0],
        }
    target_gain = any(group['repeat_target_median_gain_at_least_5pct'] for group in cohorts.values())
    repeated_tail = any(group['repeat_p95_increase_over_5pct'] for group in cohorts.values())
    passed = target_gain and not repeated_tail
    result.update({
        'audit_passed': True, 'cohorts': cohorts,
        'checked_total_case_observations': sum(run['checked_case_observations'] for run in result['runs']),
        'checked_total_sample_rows': sum(run['checked_sample_rows'] for run in result['runs']),
        'checked_total_proof_hashes': sum(run['checked_proof_hashes'] for run in result['runs']),
        'repeat_target_gain_gate_passed': target_gain,
        'repeat_adverse_tail_gate_passed': not repeated_tail,
        'performance_gate_passed': passed,
        'performance_decision': 'thresholds pass, subject to full correctness gate and review of every adverse p95' if passed else 'reject under the predeclared performance gate',
        'interpretation': ('Retain every case, adverse median and adverse tail. No null, lane reversal or '
                           'additional identical timing was predeclared; no such result is used to excuse a tail.'),
    })
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
