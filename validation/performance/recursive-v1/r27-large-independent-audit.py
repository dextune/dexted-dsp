"""Read-only independent audit of the six declared R27-large comparisons."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent
ORIGINAL = 'e95d8c8d93e9eebc40cab26a2764dc51619e8bed85c137de71c43f75d22aa88b'
PREVIOUS = '3159c792a30ec4b2343518288cb0bf2ca79125c8484e09f30d2f361102f282ca'
CANDIDATE = '44a04f024454f3c6aa8694ff810f6d17eb1bcfd85c943fad77b158e753dbb917'
DRIVER = '086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5'
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
FIXTURE = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
SOURCE = 'src/dexted_dsp/verify_hybrid.py'
SPECS = (
    ('original', ORIGINAL, CANDIDATE),
    ('original-confirm', ORIGINAL, CANDIDATE),
    ('previous', PREVIOUS, CANDIDATE),
    ('previous-confirm', PREVIOUS, CANDIDATE),
    ('null', ORIGINAL, ORIGINAL),
    ('reversed', CANDIDATE, ORIGINAL),
)


def quantile(lane, probability):
    values = sorted(item['elapsed_ns'] for item in lane[4:])
    position = (len(values)-1)*probability
    index = int(position)
    return (values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6


def audit_report(suffix, baseline_hash, candidate_hash):
    stem = 'r27-large-'+suffix
    raw = (ROOT/(stem+'.json')).read_bytes()
    report = json.loads(raw)
    receipt = json.loads((ROOT/(stem+'.launcher.json')).read_text())
    assert receipt['status'] == 'finished' and receipt['exit_status'] == 0
    assert receipt['wrapper_sha256_before'] == receipt['wrapper_sha256_after'] == WRAPPER
    assert receipt['log_sha256'] == sha256((ROOT/(stem+'.log')).read_bytes()).hexdigest()
    assert report['passed'] is True and not report['failures'] and report['inputs_unchanged']
    assert report['driver_sha256'] == report['driver_sha256_after'] == DRIVER
    assert report['fixture_sha256'] == FIXTURE
    assert report['trials'] == 30 and report['warmups'] == 3 and report['cpu'] == 0
    assert report['sources_before'] == report['sources_after']
    identities = report['sources_before']
    assert identities['baseline']['source_sha256'][SOURCE] == baseline_hash
    assert identities['candidate']['source_sha256'][SOURCE] == candidate_hash
    assert {name:value for name,value in identities['baseline']['source_sha256'].items() if name != SOURCE} == {
        name:value for name,value in identities['candidate']['source_sha256'].items() if name != SOURCE}
    assert len(report['records']) == 37
    metrics, specs = {}, []
    for record in report['records']:
        spec = record['spec']
        specs.append(spec)
        assert spec['batch_size'] == 8 and not record['errors']
        baseline, candidate = record['baseline'], record['candidate']
        assert len(baseline) == len(candidate) == 34
        for lane in (baseline, candidate):
            assert [item['trial'] for item in lane] == list(range(34))
            assert [item['phase'] for item in lane] == ['first']+['warmup']*3+['measured']*30
            assert lane[0]['old_consumer_valid'] is True
        for old, new in zip(baseline,candidate):
            assert old['statuses'] == new['statuses'] and len(old['statuses']) == 8
            assert old['proof_sha256'] == new['proof_sha256'] and old['proof_bytes'] == new['proof_bytes']
        reductions = [1-new['elapsed_ns']/old['elapsed_ns'] for old,new in zip(baseline[4:],candidate[4:])]
        assert reductions == record['paired_reductions']
        assert median(reductions) == record['median_paired_reduction']
        for label,lane in (('baseline',baseline),('candidate',candidate)):
            for field,probability in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
                assert abs(quantile(lane,probability)-record['summary'][label][field]) < 1e-10
        # Reversal changes which process carries the optimized source. Compare
        # source-matched samples, rather than negating an aggregate percentage.
        if suffix == 'reversed':
            old,new = candidate,baseline
        else:
            old,new = baseline,candidate
        source_reductions = [1-y['elapsed_ns']/x['elapsed_ns'] for x,y in zip(old[4:],new[4:])]
        metrics[spec['id']] = {
            'section_count': len(spec['case']['sections_hex']),
            'source_normalized_median_reduction_pct': 100*median(source_reductions),
            'source_normalized_p95_increase_pct': 100*(quantile(new,.95)/quantile(old,.95)-1),
            'source_normalized_p99_increase_pct': 100*(quantile(new,.99)/quantile(old,.99)-1),
        }
    return specs, {
        'report': stem+'.json', 'report_sha256':sha256(raw).hexdigest(),
        'receipt':stem+'.launcher.json', 'log_sha256':receipt['log_sha256'],
        'actual_exit_status':0, 'cases':37, 'pairs_per_case':30,
        'all_proof_status_cadence_quantile_and_source_checks_passed': True,
        'metrics':metrics,
    }


runs = {}
reference_specs = None
for suffix,baseline,candidate in SPECS:
    specs,record = audit_report(suffix,baseline,candidate)
    if reference_specs is None:
        reference_specs = specs
    assert specs == reference_specs, 'workload order or definition changed'
    runs[suffix] = record
first = runs['original']['metrics']
confirm = runs['original-confirm']['metrics']
null = runs['null']['metrics']
reversed_source = runs['reversed']['metrics']
repeated_gains = []
repeated_negative_medians = []
repeated_adverse_tails = []
for case in first:
    gains = [first[case]['source_normalized_median_reduction_pct'],
             confirm[case]['source_normalized_median_reduction_pct']]
    tails = [first[case]['source_normalized_p95_increase_pct'],
             confirm[case]['source_normalized_p95_increase_pct']]
    if min(gains) >= 5:
        repeated_gains.append({'id':case,'median_reduction_pct':gains})
    if max(gains) < 0:
        repeated_negative_medians.append({'id':case,'median_reduction_pct':gains})
    if min(tails) > 5:
        null_bias = null[case]['source_normalized_p95_increase_pct']
        reverse_adverse = reversed_source[case]['source_normalized_p95_increase_pct']
        repeated_adverse_tails.append({
            'id':case, 'section_count':first[case]['section_count'],
            'initial_confirmation_p95_increase_pct':tails,
            'initial_confirmation_median_reduction_pct':gains,
            'null_p95_increase_pct':null_bias,
            'source_reversed_p95_increase_pct':reverse_adverse,
            'source_reversed_median_reduction_pct':reversed_source[case]['source_normalized_median_reduction_pct'],
            'predeclared_lane_noise_exemption_satisfied':null_bias > 5 and reverse_adverse <= 5,
        })
rejected = any(not item['predeclared_lane_noise_exemption_satisfied'] for item in repeated_adverse_tails)
record = {
    'schema':'dexted-dsp/independent-performance-audit/v1',
    'candidate_source_sha256':CANDIDATE,
    'verdict':'reject' if rejected else 'no unresolved repeated p95 in this declared audit',
    'basis':'Evaluate all four fixed comparisons and the exactly one predeclared full-corpus null plus one full-corpus source reversal. Do not pool baseline identities or excuse a candidate-linked adverse effect.',
    'repeated_material_gains_against_original':repeated_gains,
    'repeated_negative_medians_against_original':repeated_negative_medians,
    'repeated_adverse_tails_against_original':repeated_adverse_tails,
    'runs':runs,
}
with (ROOT/'r27-large-independent-audit.json').open('x') as stream:
    json.dump(record,stream,indent=2,sort_keys=True)
    stream.write('\n')
print(json.dumps({key:value for key,value in record.items() if key != 'runs'},indent=2,sort_keys=True))
