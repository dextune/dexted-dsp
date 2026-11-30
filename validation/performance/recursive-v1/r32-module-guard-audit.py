#!/usr/bin/env python3
"""Read-only independent audit of the two R32 module-guard comparisons.

Run on the original measurement host while its source trees are preserved:
  python3 r32-module-guard-audit.py --root /home/dextune/project/dexted-dsp-continue-20261130

Only existing reports, receipts, logs, fixtures and source files are read.
No benchmark, test, evidence command, source change or report rewrite occurs.
The JSON result is emitted on stdout for explicit capture by the operator.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys


DRIVER = '086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5'
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
FIXTURE = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
COMMIT = '0221839cc2439d56c9c204b01403564b4258bc6a'
CHECKER = 'src/dexted_dsp/verify_hybrid.py'
SOURCES = {
    'baseline': 'de78c1e7f558c539eb97c8dde90d45b778432253f4e8218a9f021fb3c1839c99',
    'candidate': 'da0ed302ce6dfffe4edc5029dc2cb909f7ddaf0857c48a1068bcf98ef54a426a',
}
NAMES = ('r32-module-guard-compare', 'r32-module-guard-confirm')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_record(path):
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': digest(raw), 'bytes': len(raw)}


def quantiles(values):
    values = sorted(values)
    answer = {}
    for key, fraction in (('p50_ms', .5), ('p95_ms', .95), ('p99_ms', .99)):
        position = (len(values)-1)*fraction
        index = int(position)
        answer[key] = (values[index]+(position-index)*
                       (values[min(index+1, len(values)-1)]-values[index]))/1e6
    return answer


def same_number(left, right):
    assert math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12), (left, right)


def option(argv, key):
    assert argv.count(key) == 1, (key, argv)
    return argv[argv.index(key)+1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    evidence = root/'validation/performance/recursive-v1'
    fixture_path = root/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
    assert digest(fixture_path.read_bytes()) == FIXTURE
    cases = json.loads(fixture_path.read_text())['cases']
    expected_specs = [{'id': 'hybrid/'+case['id'], 'family': 'hybrid',
                       'case': case, 'batch_size': 8} for case in cases]
    assert len(cases) == 37
    result = {
        'schema': 'dexted-dsp/r32-module-guard-independent-audit/v1',
        'recorded_at': datetime.now(timezone.utc).isoformat(),
        'measurement_root': str(root), 'audit_python': sys.version,
        'assertion_tested': ('All samples, fixed workload coverage, proof/status hashes, '
                            'old-consumer flags, source/driver identities, launcher receipts '
                            'and timing statistics in the two declared hybrid37 comparisons.'),
        'non_claims': ['No new performance measurement or correctness test is executed.',
                       'Recorded proof-hash agreement is finite evidence, not a universal proof.',
                       'This is a correctness repair; a five-percent speedup is not required.',
                       'No scheduler/GC cause or universal nonregression is inferred.'],
        'fixture': file_record(fixture_path), 'runs': [],
    }
    source_code_hash = globals().get('AUDIT_SOURCE_SHA256')
    if source_code_hash is None:
        source_code_hash = digest(Path(__file__).read_bytes())
    result['audit_script_sha256'] = source_code_hash
    all_stats = []
    source_maps = []
    for name in NAMES:
        raw_path = evidence/(name+'.json')
        receipt_path = evidence/(name+'.launcher.json')
        log_path = evidence/(name+'.log')
        raw_bytes = raw_path.read_bytes()
        report = json.loads(raw_bytes)
        receipt = json.loads(receipt_path.read_text())
        assert report['schema'] == 'dexted-dsp/recursive-optimization/v1'
        assert report['passed'] is True and not report['failures']
        assert report['inputs_unchanged'] is True
        assert (report['seed'], report['trials'], report['warmups']) == (20261130, 30, 3)
        assert report['driver_sha256'] == report['driver_sha256_after'] == DRIVER
        assert report['fixture_sha256'] == FIXTURE
        assert [row['spec'] for row in report['records']] == expected_specs
        assert receipt['status'] == 'finished' and receipt['exit_status'] == 0
        assert receipt['cwd'] == str(root)
        assert receipt['argv'][1:] == report['argv']
        assert receipt['log_sha256'] == digest(log_path.read_bytes())
        assert receipt['wrapper_sha256_before'] == receipt['wrapper_sha256_after'] == WRAPPER
        assert digest(Path(receipt['wrapper']).read_bytes()) == WRAPPER
        driver_path = root/report['argv'][0]
        assert digest(driver_path.read_bytes()) == DRIVER
        assert option(report['argv'], '--family') == 'hybrid'
        assert root/option(report['argv'], '--output') == raw_path
        times = [datetime.fromisoformat(value) for value in
                 (receipt['started_at'], report['started_at'],
                  report['completed_at'], receipt['completed_at'])]
        assert times == sorted(times)
        maps = {}
        source_observations = {}
        for lane in ('baseline', 'candidate'):
            before, after = report['sources_before'][lane], report['sources_after'][lane]
            assert before['commit'] == after['commit'] == COMMIT
            assert before['source_sha256'] == after['source_sha256']
            assert before['source_sha256'][CHECKER] == SOURCES[lane]
            lane_root = Path(option(report['argv'], '--'+lane))
            for relative, sha in before['source_sha256'].items():
                assert digest((lane_root/relative).read_bytes()) == sha, (name, lane, relative)
            maps[lane] = before['source_sha256']
            source_observations[lane] = {
                'root': str(lane_root), 'commit': before['commit'],
                'recorded_dirty_state': before['status'],
                'checked_source_files': len(maps[lane]), 'checker_sha256': SOURCES[lane],
                'source_map_sha256': digest(json.dumps(maps[lane], sort_keys=True).encode()),
            }
        assert maps['baseline'].keys() == maps['candidate'].keys()
        assert [key for key in maps['baseline']
                if maps['baseline'][key] != maps['candidate'][key]] == [CHECKER]
        source_maps.append(maps)
        stats = []
        sample_count, proof_count = 0, 0
        for row in report['records']:
            assert not row['errors'], row['spec']['id']
            first = row['baseline'][0]
            for lane in ('baseline', 'candidate'):
                observations = row[lane]
                assert len(observations) == 34
                for index, item in enumerate(observations):
                    assert item['trial'] == index
                    assert item['phase'] == ('first' if index == 0 else
                                             'warmup' if index <= 3 else 'measured')
                    assert 'error' not in item
                    for field in ('elapsed_ns', 'cpu_ns', 'peak_rss_kib', 'proof_bytes'):
                        assert type(item[field]) is int and item[field] > 0, field
                    assert item['proof_sha256'] == first['proof_sha256']
                    assert len(item['proof_sha256']) == 8
                    assert item['proof_bytes'] == first['proof_bytes']
                    assert item['statuses'] == [row['spec']['case']['expected']]*8
                    if index == 0:
                        assert item['old_consumer_valid'] is True
                    sample_count += 1
                    proof_count += len(item['proof_sha256'])
                recomputed = quantiles([item['elapsed_ns'] for item in observations[4:]])
                for key, value in recomputed.items():
                    same_number(value, row['summary'][lane][key])
            reductions = [1-b['elapsed_ns']/a['elapsed_ns']
                          for a, b in zip(row['baseline'][4:], row['candidate'][4:])]
            assert len(reductions) == len(row['paired_reductions']) == 30
            for left, right in zip(reductions, row['paired_reductions']):
                same_number(left, right)
            median = statistics.median(reductions)
            same_number(median, row['median_paired_reduction'])
            stats.append({'id': row['spec']['id'], 'paired_median_reduction_pct': 100*median,
                          'p95_increase_pct': 100*(row['summary']['candidate']['p95_ms']/
                                                   row['summary']['baseline']['p95_ms']-1),
                          'baseline': row['summary']['baseline'],
                          'candidate': row['summary']['candidate']})
        stderr = [file_record(evidence/(name+'.'+lane+'.stderr.txt'))
                  for lane in ('baseline', 'candidate')]
        assert all(item['bytes'] == 0 for item in stderr)
        assert digest(raw_path.read_bytes()) == digest(raw_bytes)
        result['runs'].append({'name': name, 'report': file_record(raw_path),
                               'receipt': file_record(receipt_path), 'log': file_record(log_path),
                               'stderr': stderr, 'actual_exit_status': receipt['exit_status'],
                               'started_at': report['started_at'], 'completed_at': report['completed_at'],
                               'runtime_seconds': report['runtime_seconds'],
                               'hardware': report['cpu_model'], 'logical_cpu': report['cpu'],
                               'python': report['python'], 'sources': source_observations,
                               'checked_workloads': len(stats), 'checked_sample_rows': sample_count,
                               'checked_proof_hashes': proof_count,
                               'adverse_p95_over_5pct': [r for r in stats if r['p95_increase_pct'] > 5],
                               'median_reduction_range_pct': [min(r['paired_median_reduction_pct'] for r in stats),
                                                              max(r['paired_median_reduction_pct'] for r in stats)]})
        all_stats.append(stats)
    assert source_maps[0] == source_maps[1]
    assert result['runs'][0]['completed_at'] <= result['runs'][1]['started_at']
    assert all(result['runs'][0][key] == result['runs'][1][key]
               for key in ('hardware', 'logical_cpu', 'python'))
    cases = [{'id': a['id'],
              'paired_median_reduction_pct': [a['paired_median_reduction_pct'], b['paired_median_reduction_pct']],
              'p95_increase_pct': [a['p95_increase_pct'], b['p95_increase_pct']],
              'baseline_quantiles': [a['baseline'], b['baseline']],
              'candidate_quantiles': [a['candidate'], b['candidate']]}
             for a, b in zip(*all_stats)]
    repeated_tails = [row for row in cases if min(row['p95_increase_pct']) > 5]
    repeated_slowdowns = [row for row in cases if max(row['paired_median_reduction_pct']) < -5]
    result.update({'all_cases': cases, 'repeat_p95_increase_over_5pct': repeated_tails,
                   'repeat_paired_median_regression_over_5pct': repeated_slowdowns,
                   'repeat_negative_paired_medians': [row for row in cases
                                                      if max(row['paired_median_reduction_pct']) < 0],
                   'audit_passed': True,
                   'finite_nonregression_gate_passed': not repeated_tails and not repeated_slowdowns,
                   'interpretation': 'Correctness-repair qualification; retain every adverse median and tail.'})
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
