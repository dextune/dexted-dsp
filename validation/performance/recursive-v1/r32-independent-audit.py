"""Independently audit the exact restored-baseline R32 source and two runs."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


ROOT = Path(__file__).resolve().parent
DECLARED = json.loads((ROOT/'r32-restored-predeclared.json').read_text())
SOURCE = 'src/dexted_dsp/verify_hybrid.py'
BASELINE_SHA = 'e95d8c8d93e9eebc40cab26a2764dc51619e8bed85c137de71c43f75d22aa88b'
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
FIXTURE = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def quantiles(lane):
    values = sorted(item['elapsed_ns'] for item in lane[4:])
    result = {}
    for key,p in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
        position=(len(values)-1)*p;index=int(position)
        result[key]=(values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6
    return result


def audit(stem):
    raw=(ROOT/(stem+'.json')).read_bytes();report=json.loads(raw)
    receipt=json.loads((ROOT/(stem+'.launcher.json')).read_text())
    assert receipt['status']=='finished' and receipt['exit_status']==0
    assert receipt['log_sha256']==digest(ROOT/(stem+'.log'))
    assert receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']==WRAPPER
    assert receipt['argv'][1:]==report['argv']
    assert report['passed'] and not report['failures'] and report['inputs_unchanged']
    assert report['sources_before']==report['sources_after']
    assert report['driver_sha256']==report['driver_sha256_after']==DECLARED['driver_sha256']
    assert report['fixture_sha256']==FIXTURE
    assert report['trials']==30 and report['warmups']==3 and report['cpu']==0
    identities=report['sources_before']
    for lane in ('baseline','candidate'):
        assert identities[lane]['commit']==DECLARED['baseline_commit']
        source_root=Path(DECLARED[lane+'_root'])
        assert report['argv'][report['argv'].index('--'+lane)+1]==str(source_root)
        for name,value in identities[lane]['source_sha256'].items():
            assert digest(source_root/name)==value
    assert identities['baseline']['source_sha256'][SOURCE]==BASELINE_SHA
    assert identities['candidate']['source_sha256'][SOURCE]==DECLARED['source_sha256'][SOURCE]
    assert {name:value for name,value in identities['baseline']['source_sha256'].items() if name!=SOURCE}=={
        name:value for name,value in identities['candidate']['source_sha256'].items() if name!=SOURCE}
    assert len(report['records'])==37
    metrics,specs=[],[]
    for record in report['records']:
        spec=record['spec'];specs.append(spec)
        assert spec['family']=='hybrid' and spec['batch_size']==8 and not record['errors']
        baseline,candidate=record['baseline'],record['candidate']
        for lane in (baseline,candidate):
            assert len(lane)==34 and [row['trial'] for row in lane]==list(range(34))
            assert [row['phase'] for row in lane]==['first']+['warmup']*3+['measured']*30
            assert lane[0]['old_consumer_valid'] is True
        for old,new in zip(baseline,candidate):
            assert old['statuses']==new['statuses'] and len(old['statuses'])==8
            assert old['proof_sha256']==new['proof_sha256'] and old['proof_bytes']==new['proof_bytes']
        changes=[1-new['elapsed_ns']/old['elapsed_ns'] for old,new in zip(baseline[4:],candidate[4:])]
        assert changes==record['paired_reductions'] and median(changes)==record['median_paired_reduction']
        for label,lane in (('baseline',baseline),('candidate',candidate)):
            for key,value in quantiles(lane).items():
                assert abs(value-record['summary'][label][key])<1e-10
        old_q,new_q=quantiles(baseline),quantiles(candidate)
        metrics.append({
            'id':spec['id'],'precision':spec['case']['precision'],
            'section_count':len(spec['case']['sections_hex']),
            'median_paired_reduction_pct':100*median(changes),
            'median_paired_cpu_reduction_pct':100*median([1-new['cpu_ns']/old['cpu_ns'] for old,new in zip(baseline[4:],candidate[4:])]),
            'p50_increase_pct':100*(new_q['p50_ms']/old_q['p50_ms']-1),
            'p95_increase_pct':100*(new_q['p95_ms']/old_q['p95_ms']-1),
            'p99_increase_pct':100*(new_q['p99_ms']/old_q['p99_ms']-1),
            'summary_ms':record['summary'],
            'process_high_water_rss_kib':{label:max(row['peak_rss_kib'] for row in lane)
                                        for label,lane in (('baseline',baseline),('candidate',candidate))},
        })
    return specs,{
        'report':stem+'.json','report_sha256':sha256(raw).hexdigest(),
        'launcher_receipt':stem+'.launcher.json','actual_exit_status':0,
        'log':stem+'.log','log_sha256':receipt['log_sha256'],
        'all_37_proof_status_bytes_source_receipt_quantile_checks_passed':True,
        'case_count':37,'paired_trials_per_case':30,'batch_size':8,
        'first_per_case':1,'warmups_per_case':3,'recorded_roundtrips_per_lane':37*34*8,
        'median_range_pct':[min(row['median_paired_reduction_pct'] for row in metrics),max(row['median_paired_reduction_pct'] for row in metrics)],
        'all_adverse_medians':[row for row in metrics if row['median_paired_reduction_pct']<0],
        'all_p95_increases_over_5pct':[row for row in metrics if row['p95_increase_pct']>5],
        'metrics':metrics,
    }


for name,value in DECLARED['source_sha256'].items():
    assert digest(Path(DECLARED['candidate_root'])/name)==value
baseline=ast.parse((Path(DECLARED['baseline_root'])/SOURCE).read_text())
candidate=ast.parse((Path(DECLARED['candidate_root'])/SOURCE).read_text())
def definitions(tree):return {node.name:node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
def same(left,right):return ast.dump(left,include_attributes=False)==ast.dump(right,include_attributes=False)
old,new=definitions(baseline),definitions(candidate)
assert [name for name in old if not same(old[name],new[name])]==['_bernstein']
old['_bernstein'].name='_bernstein_fraction'
assert same(old['_bernstein'],new['_bernstein_fraction'])
assert not any(name.startswith('_jury') or name=='_denominator_jury' for name in new)
runs=[];specifications=None
for stem in DECLARED['comparisons']:
    specs,run=audit(stem)
    if specifications is None:specifications=specs
    assert specs==specifications
    runs.append(run)
assert len(runs)==2
gains,negatives,tails=[],[],[]
for first,second in zip(runs[0]['metrics'],runs[1]['metrics']):
    assert first['id']==second['id']
    pair={'id':first['id'],'median_paired_reduction_pct':[first['median_paired_reduction_pct'],second['median_paired_reduction_pct']],
          'p95_increase_pct':[first['p95_increase_pct'],second['p95_increase_pct']]}
    if min(pair['median_paired_reduction_pct'])>=5:gains.append(pair)
    if max(pair['median_paired_reduction_pct'])<0:negatives.append(pair)
    if min(pair['p95_increase_pct'])>5:tails.append(pair)
suite=json.loads((ROOT/DECLARED['native_suite_receipt']).read_text())
suite_log=(ROOT/'r32-restored-native-suite.log').read_bytes()
assert suite['status']=='finished' and suite['exit_status']==0
assert suite['wrapper_sha256_before']==suite['wrapper_sha256_after']==WRAPPER
assert suite['log_sha256']==sha256(suite_log).hexdigest()
assert suite['cwd']==DECLARED['candidate_root']
assert 'DEXTED_DSP_NATIVE_LIBRARY=/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so' in suite['argv']
assert re.search(rb'Ran 456 tests',suite_log) and re.search(rb'OK \(skipped=3\)',suite_log)
skips=[line for line in suite_log.decode().splitlines() if ') ... skipped ' in line]
assert len(skips)==3 and all('cgroup' in line for line in skips)
record={
    'schema':'dexted-dsp/recursive-performance-decision/v1',
    'candidate':'R32 independently derived integer Bernstein, restored R25 context',
    'decision':'adopted' if gains and not tails else 'rejected',
    'reason':'The exact frozen source passes native validation and both complete original hybrid37 equality/source/receipt gates, with repeated >=5% target gains and no repeated >5% adverse p95. Every isolated adverse tail and negative median is retained.',
    'baseline_commit':DECLARED['baseline_commit'],'baseline_production_byte_equivalent_to':'d7013e0',
    'source_sha256':DECLARED['source_sha256'],
    'source_scope':{'only_changed_existing_definition':'_bernstein','literal_fallback_ast_identical':True,
                    'evaluate_remainder_sturm_unchanged':True,'withdrawn_R27_absent':True},
    'repeated_gains_at_least_5pct':gains,'repeated_negative_medians':negatives,
    'repeated_adverse_p95_over_5pct':tails,'runs':runs,
    'native_full_validation':{'receipt':DECLARED['native_suite_receipt'],'log':'r32-restored-native-suite.log',
        'actual_exit_status':0,'log_sha256':suite['log_sha256'],'total_tests':456,'passed':453,'skipped':3,
        'native_library_in_recorded_argv':True,'skips':'explicit delegated-cgroup requirements only'},
    'predeclared_comparisons':'r32-restored-predeclared.json',
    'independent_audit_script':'r32-independent-audit.py',
    'limitations':['Results are full internal same-language exact-proof roundtrips on the recorded host and fixed corpus, not external-library or release qualification.',
        'Optimization admits only the bounded degree, canonical native Fraction, native protocol and sufficient logical budget conditions; other cases retain original checked Fraction work.',
        'Per-case isolated adverse p95/p99 and negative medians remain observations. Absence of repeated >5% p95 here is not universal nonregression.',
        'RSS records are process high-water values, not isolated live allocation sizes.',
        'No R22 Horner/remainder or withdrawn R27/R29 change is included; their earlier gains do not qualify this source.',
        'Only the exact two declared comparisons are used. No extra favorable-run search, null or reversal was needed.',
        'The earlier failed protocol revisions and observed counterexamples remain retained. Finite validation does not prove global correctness or performance exhaustion.'],
}
with (ROOT/'r32-decision.json').open('x') as stream:
    json.dump(record,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'decision':record['decision'],'repeated_gain_count':len(gains),
    'repeated_gains':gains,'repeated_negative_medians':negatives,'repeated_adverse_p95':tails,
    'isolated_adverse_p95':[[{'id':row['id'],'p95_increase_pct':row['p95_increase_pct']} for row in run['all_p95_increases_over_5pct']] for run in runs],
    'median_ranges_pct':[run['median_range_pct'] for run in runs]},indent=2,sort_keys=True))
