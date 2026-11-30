"""Audit both predeclared R29 comparisons without running another workload."""
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


EVIDENCE = Path(__file__).resolve().parent
DECLARATION = json.loads((EVIDENCE/'r29-restored-predeclared.json').read_text())
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
DRIVER = '086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5'
FIXTURE = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
BASELINE_CHECKER = 'e95d8c8d93e9eebc40cab26a2764dc51619e8bed85c137de71c43f75d22aa88b'
PRODUCTION = {name:digest for name,digest in DECLARATION['candidate_sha256'].items()
              if name.startswith('src/')}


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


def quantile(samples, probability):
    values = sorted(samples)
    position = (len(values)-1)*probability
    index = int(position)
    return (values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6


def audit_run(stem):
    raw = (EVIDENCE/(stem+'.json')).read_bytes()
    report = json.loads(raw)
    receipt = json.loads((EVIDENCE/(stem+'.launcher.json')).read_text())
    assert receipt['status'] == 'finished' and receipt['exit_status'] == 0
    assert receipt['wrapper_sha256_before'] == receipt['wrapper_sha256_after'] == WRAPPER
    assert receipt['log_sha256'] == digest_file(EVIDENCE/(stem+'.log'))
    assert receipt['argv'][1:] == report['argv']
    assert report['passed'] and not report['failures'] and report['inputs_unchanged']
    assert report['driver_sha256'] == report['driver_sha256_after'] == DRIVER
    assert report['fixture_sha256'] == FIXTURE
    assert report['trials'] == 30 and report['warmups'] == 3 and report['cpu'] == 0
    assert report['sources_before'] == report['sources_after']
    sources = report['sources_before']
    assert sources['baseline']['commit'] == DECLARATION['baseline_commit']
    assert sources['baseline']['source_sha256']['src/dexted_dsp/verify_hybrid.py'] == BASELINE_CHECKER
    for name,digest in PRODUCTION.items():
        assert sources['candidate']['source_sha256'][name] == digest
    assert {name:digest for name,digest in sources['baseline']['source_sha256'].items() if name not in PRODUCTION} == {
        name:digest for name,digest in sources['candidate']['source_sha256'].items() if name not in PRODUCTION}
    for lane in ('baseline','candidate'):
        source_root = Path(DECLARATION[lane+'_root'])
        for name,digest in sources[lane]['source_sha256'].items():
            assert digest_file(source_root/name) == digest
    assert len(report['records']) == 37
    specs,metrics = [],[]
    for record in report['records']:
        spec = record['spec']
        specs.append(spec)
        assert spec['family'] == 'hybrid' and spec['batch_size'] == 8
        assert not record['errors']
        baseline,candidate = record['baseline'],record['candidate']
        assert len(baseline) == len(candidate) == 34
        for lane in (baseline,candidate):
            assert [item['trial'] for item in lane] == list(range(34))
            assert [item['phase'] for item in lane] == ['first']+['warmup']*3+['measured']*30
            assert lane[0]['old_consumer_valid'] is True
        for old,new in zip(baseline,candidate):
            assert old['statuses'] == new['statuses'] and len(old['statuses']) == 8
            assert old['proof_sha256'] == new['proof_sha256']
            assert old['proof_bytes'] == new['proof_bytes']
        reductions = [1-new['elapsed_ns']/old['elapsed_ns']
                      for old,new in zip(baseline[4:],candidate[4:])]
        assert reductions == record['paired_reductions']
        assert median(reductions) == record['median_paired_reduction']
        for label,lane in (('baseline',baseline),('candidate',candidate)):
            samples = [item['elapsed_ns'] for item in lane[4:]]
            for key,probability in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
                assert abs(quantile(samples,probability)-record['summary'][label][key]) < 1e-10
        summary = record['summary']
        metrics.append({
            'id':spec['id'], 'precision':spec['case']['precision'],
            'section_count':len(spec['case']['sections_hex']),
            'median_paired_reduction_pct':100*median(reductions),
            'median_paired_cpu_reduction_pct':100*median([
                1-new['cpu_ns']/old['cpu_ns'] for old,new in zip(baseline[4:],candidate[4:])]),
            'p50_increase_pct':100*(summary['candidate']['p50_ms']/summary['baseline']['p50_ms']-1),
            'p95_increase_pct':100*(summary['candidate']['p95_ms']/summary['baseline']['p95_ms']-1),
            'p99_increase_pct':100*(summary['candidate']['p99_ms']/summary['baseline']['p99_ms']-1),
            'summary_ms':summary,
            'process_high_water_rss_kib':{label:max(row['peak_rss_kib'] for row in lane)
                                        for label,lane in (('baseline',baseline),('candidate',candidate))},
        })
    return specs,{
        'report':stem+'.json', 'report_sha256':sha256(raw).hexdigest(),
        'launcher_receipt':stem+'.launcher.json','actual_exit_status':receipt['exit_status'],
        'log':stem+'.log','log_sha256':receipt['log_sha256'],
        'source_checks':'All captured production files match current executed clones and captured before/after hashes. Only the three declared R29 files differ between lanes.',
        'case_count':37,'batch_size':8,'measured_pairs_per_case':30,
        'first_per_case':1,'warmups_per_case':3,'recorded_roundtrips_per_lane':37*34*8,
        'all_proof_status_and_bytes_equal':True,'all_paired_and_quantile_statistics_recomputed':True,
        'single_run_adverse_p95_cases':[item['id'] for item in metrics if item['p95_increase_pct']>5],
        'metrics':metrics,
    }


for name,digest in DECLARATION['candidate_sha256'].items():
    assert digest_file(Path(DECLARATION['candidate_root'])/name) == digest
runs = []
reference_specs = None
for stem in DECLARATION['comparisons']:
    specs,run = audit_run(stem)
    if reference_specs is None:
        reference_specs = specs
    assert specs == reference_specs
    runs.append(run)
assert len(runs) == 2
first = {item['id']:item for item in runs[0]['metrics']}
confirm = {item['id']:item for item in runs[1]['metrics']}
gains,negative,adverse = [],[],[]
for case,item in first.items():
    second = confirm[case]
    medians = [item['median_paired_reduction_pct'],second['median_paired_reduction_pct']]
    tails = [item['p95_increase_pct'],second['p95_increase_pct']]
    entry = {'id':case,'precision':item['precision'],'median_paired_reduction_pct':medians,
             'p95_increase_pct':tails}
    if min(medians)>=5:
        gains.append(entry)
    if max(medians)<0:
        negative.append(entry)
    if min(tails)>5:
        adverse.append(entry)
target_gains = [item for item in gains if item['precision']=='float32']

suite = json.loads((EVIDENCE/'r29-restored-native-suite.launcher.json').read_text())
suite_log = (EVIDENCE/'r29-restored-native-suite.log').read_bytes()
assert suite['status']=='finished' and suite['exit_status']==0
assert suite['wrapper_sha256_before']==suite['wrapper_sha256_after']==WRAPPER
assert suite['log_sha256']==sha256(suite_log).hexdigest()
assert suite['cwd']==DECLARATION['candidate_root']
assert 'DEXTED_DSP_NATIVE_LIBRARY=/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so' in suite['argv']
assert re.search(rb'Ran 467 tests',suite_log) and re.search(rb'OK \(skipped=3\)',suite_log)
skipped = [line for line in suite_log.decode().splitlines() if ') ... skipped ' in line]
assert len(skipped)==3 and all('cgroup' in line for line in skipped)

accepted = bool(target_gains) and not adverse
record = {
    'schema':'dexted-dsp/recursive-performance-decision/v1',
    'candidate':'R29 native float32 membership alone on restored R25',
    'candidate_sha256':DECLARATION['candidate_sha256'],
    'baseline_commit':DECLARATION['baseline_commit'],
    'decision':'qualified for adoption' if accepted else 'rejected',
    'reason':('Both fixed full37 comparisons pass exact equality/source/receipt checks and show repeated >=5% target gains without repeated >5% adverse p95.' if accepted else
              'The fixed comparisons do not meet the complete predeclared performance gate. Repeated adverse p95 cases or absence of repeated target gains remain disqualifying; no additional run is authorized by this audit.'),
    'repeated_target_gains_at_least_5pct':target_gains,
    'repeated_all_case_gains_at_least_5pct':gains,
    'repeated_negative_medians':negative,
    'repeated_adverse_p95_over_5pct':adverse,
    'runs':runs,
    'native_full_validation':{
        'receipt':'r29-restored-native-suite.launcher.json','log':'r29-restored-native-suite.log',
        'actual_exit_status':0,'log_sha256':suite['log_sha256'],'total_tests':467,
        'passed':464,'skipped':3,'skips':'explicit delegated-cgroup requirements only',
        'native_library_in_recorded_argv':True},
    'predeclared_comparisons':'r29-restored-predeclared.json',
    'limitations':[
        'Native admission is limited to the examined default stdlib numeric ABC configuration; foreign or later registrations conservatively retain literal validation.',
        'No R27 source or gain is included. Earlier R27 integration evidence cannot qualify this standalone candidate.',
        'Exactly two complete measurements are analyzed. No automatic retry, null, reversal or conditional diagnostic is authorized.',
        'RSS values are process high-water observations, not isolated live allocation measurements.',
        'Finite proof agreement and these performance comparisons do not prove universal correctness, global nonregression or performance exhaustion.'],
}
with (EVIDENCE/'r29-decision.json').open('x') as stream:
    json.dump(record,stream,indent=2,sort_keys=True)
    stream.write('\n')
print(json.dumps({key:value for key,value in record.items() if key not in ('runs','candidate_sha256')},indent=2,sort_keys=True))
