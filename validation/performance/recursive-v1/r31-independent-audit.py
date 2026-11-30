"""Audit all 108 observations in the four predeclared R31 comparisons."""
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


ROOT = Path(__file__).resolve().parent
DECLARED = json.loads((ROOT/'r31-r32-predeclared.json').read_text())
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
INHERITED_R32 = 'de78c1e7f558c539eb97c8dde90d45b778432253f4e8218a9f021fb3c1839c99'
CHANGED = {name:value for name,value in DECLARED['sha256'].items() if name.startswith('src/')}


def digest(path):return sha256(path.read_bytes()).hexdigest()


def quantiles(lane):
    values=sorted(row['elapsed_ns'] for row in lane[4:]);result={}
    for key,p in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
        position=(len(values)-1)*p;index=int(position)
        result[key]=(values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6
    return result


def audit(comparison):
    stem=comparison['name'];raw=(ROOT/(stem+'.json')).read_bytes();report=json.loads(raw)
    receipt=json.loads((ROOT/(stem+'.launcher.json')).read_text())
    assert receipt['status']=='finished' and receipt['exit_status']==0
    assert receipt['log_sha256']==digest(ROOT/(stem+'.log'))
    assert receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']==WRAPPER
    assert receipt['argv'][1:]==report['argv']
    assert report['passed'] and not report['failures'] and report['inputs_unchanged']
    assert report['trials']==30 and report['warmups']==3 and report['cpu']==0
    assert report['sources_before']==report['sources_after']
    driver=Path(receipt['cwd'])/report['argv'][0]
    key='tools/'+driver.name
    assert report['driver_sha256']==report['driver_sha256_after']==DECLARED['driver_sha256'][key]
    assert digest(driver)==report['driver_sha256']
    if driver.name=='benchmark_recursive_supplement.py':
        assert report['driver_dependencies_before']==report['driver_dependencies_after']=={
            'tools/benchmark_recursive_optimization.py':DECLARED['driver_sha256']['tools/benchmark_recursive_optimization.py']}
        for name,value in report['driver_dependencies_before'].items():
            assert digest(driver.parents[1]/name)==value
    identities=report['sources_before']
    for lane in ('baseline','candidate'):
        assert identities[lane]['commit']==DECLARED['baseline']
        source_root=Path(DECLARED[lane+'_root'])
        assert report['argv'][report['argv'].index('--'+lane)+1]==str(source_root)
        for name,value in identities[lane]['source_sha256'].items():
            assert digest(source_root/name)==value
        assert identities[lane]['source_sha256']['src/dexted_dsp/verify_hybrid.py']==INHERITED_R32
    for name,value in CHANGED.items():assert identities['candidate']['source_sha256'][name]==value
    assert {name:value for name,value in identities['baseline']['source_sha256'].items() if name not in CHANGED}=={
        name:value for name,value in identities['candidate']['source_sha256'].items() if name not in CHANGED}
    assert len(report['records'])==comparison['matrix_cases']
    specs,metrics=[],[];roundtrips=0
    for record in report['records']:
        spec=record['spec'];specs.append(spec)
        assert spec['family']=='matrix' and spec['batch_size'] in (8,32,128) and not record['errors']
        baseline,candidate=record['baseline'],record['candidate']
        for lane in (baseline,candidate):
            assert len(lane)==34 and [row['trial'] for row in lane]==list(range(34))
            assert [row['phase'] for row in lane]==['first']+['warmup']*3+['measured']*30
            assert lane[0]['old_consumer_valid'] is True
        for old,new in zip(baseline,candidate):
            assert old['statuses']==new['statuses'] and len(old['statuses'])==spec['batch_size']
            assert old['proof_sha256']==new['proof_sha256'] and old['proof_bytes']==new['proof_bytes']
            roundtrips+=len(old['proof_sha256'])
        reductions=[1-new['elapsed_ns']/old['elapsed_ns'] for old,new in zip(baseline[4:],candidate[4:])]
        assert reductions==record['paired_reductions'] and median(reductions)==record['median_paired_reduction']
        for label,lane in (('baseline',baseline),('candidate',candidate)):
            for key,value in quantiles(lane).items():assert abs(value-record['summary'][label][key])<1e-9
        old_q,new_q=quantiles(baseline),quantiles(candidate)
        metrics.append({
            'id':spec['id'],'case':spec['case'],'mode':spec['mode'],'batch_size':spec['batch_size'],
            'median_paired_reduction_pct':100*median(reductions),
            'median_paired_cpu_reduction_pct':100*median([1-new['cpu_ns']/old['cpu_ns'] for old,new in zip(baseline[4:],candidate[4:])]),
            'p50_increase_pct':100*(new_q['p50_ms']/old_q['p50_ms']-1),
            'p95_increase_pct':100*(new_q['p95_ms']/old_q['p95_ms']-1),
            'p99_increase_pct':100*(new_q['p99_ms']/old_q['p99_ms']-1),
            'summary_ms':record['summary'],
            'process_high_water_rss_kib':{label:max(row['peak_rss_kib'] for row in lane) for label,lane in (('baseline',baseline),('candidate',candidate))},
        })
    return specs,{
        'report':stem+'.json','report_sha256':sha256(raw).hexdigest(),
        'receipt':stem+'.launcher.json','log':stem+'.log','log_sha256':receipt['log_sha256'],'actual_exit_status':0,
        'case_count':len(metrics),'measured_pairs_per_case':30,'first_per_case':1,'warmups_per_case':3,
        'recorded_roundtrips_per_lane':roundtrips,
        'all_source_driver_dependency_proof_status_receipt_quantile_checks_passed':True,
        'median_range_pct':[min(row['median_paired_reduction_pct'] for row in metrics),max(row['median_paired_reduction_pct'] for row in metrics)],
        'all_adverse_medians':[row for row in metrics if row['median_paired_reduction_pct']<0],
        'all_p95_increases_over_5pct':[row for row in metrics if row['p95_increase_pct']>5],
        'metrics':metrics,
    }


for name,value in DECLARED['sha256'].items():assert digest(Path(DECLARED['candidate_root'])/name)==value
runs=[];spec_sets=[]
for comparison in DECLARED['comparisons']:
    specs,run=audit(comparison);spec_sets.append(specs);runs.append(run)
assert spec_sets[0]==spec_sets[1] and spec_sets[2]==spec_sets[3]
assert sum(run['case_count'] for run in runs)==108
groups={}
for group,index in (('original18',0),('supplement36',2)):
    gains,negative,tails=[],[],[]
    for first,second in zip(runs[index]['metrics'],runs[index+1]['metrics']):
        assert first['id']==second['id']
        record={'id':first['id'],'median_paired_reduction_pct':[first['median_paired_reduction_pct'],second['median_paired_reduction_pct']],
                'p95_increase_pct':[first['p95_increase_pct'],second['p95_increase_pct']]}
        if min(record['median_paired_reduction_pct'])>=5:gains.append(record)
        if max(record['median_paired_reduction_pct'])<0:negative.append(record)
        if min(record['p95_increase_pct'])>5:tails.append(record)
    groups[group]={'repeated_gains_at_least_5pct':gains,'repeated_negative_medians':negative,'repeated_adverse_p95_over_5pct':tails}
suite=json.loads((ROOT/DECLARED['native_suite']).read_text())
suite_log=(ROOT/'r31-r32-native-suite.log').read_bytes()
assert suite['status']=='finished' and suite['exit_status']==0
assert suite['wrapper_sha256_before']==suite['wrapper_sha256_after']==WRAPPER
assert suite['log_sha256']==sha256(suite_log).hexdigest()
assert suite['cwd']==DECLARED['candidate_root']
assert 'DEXTED_DSP_NATIVE_LIBRARY=/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so' in suite['argv']
assert re.search(rb'Ran 483 tests',suite_log) and re.search(rb'OK \(skipped=3\)',suite_log)
skipped=[line for line in suite_log.decode().splitlines() if ') ... skipped ' in line]
assert len(skipped)==3 and all('cgroup' in line for line in skipped)
accepted=any(group['repeated_gains_at_least_5pct'] for group in groups.values()) and not any(group['repeated_adverse_p95_over_5pct'] for group in groups.values())
record={
    'schema':'dexted-dsp/recursive-performance-decision/v1',
    'candidate':'R31 producer bulk norm squares on adopted R32',
    'decision':'qualified for adoption' if accepted else 'rejected',
    'reason':'Reject for insufficient material gain: neither original18 nor supplement36 has any repeated >=5% paired median improvement. Neither family has a repeated >5% adverse p95, but absence of that regression does not meet the gain gate. No null, reversal or further identical timing is authorized.',
    'baseline_commit':DECLARED['baseline'],'candidate_sha256':DECLARED['sha256'],
    'inherited_R32_source_sha256':INHERITED_R32,
    'groups':groups,'runs':runs,
    'native_full_validation':{'receipt':DECLARED['native_suite'],'log':'r31-r32-native-suite.log',
        'actual_exit_status':0,'log_sha256':suite['log_sha256'],'total_tests':483,'passed':480,'skipped':3,
        'native_library_in_recorded_argv':True,'skips':'explicit delegated-cgroup requirements only'},
    'predeclared_comparisons':'r31-r32-predeclared.json','independent_audit_script':'r31-independent-audit.py',
    'limitations':['All108 case observations and all adverse p50/p95/p99/paired medians remain retained; no benchmark condition changed.',
        'Original and supplementary workloads are not pooled; no other candidate or previous context timing qualifies this source.',
        'The candidate changes only producer coefficient norms for dimension3/4 under examined native protocols; the consumer and dimension1/2 paths remain unchanged. Other contexts retain the literal fallback.',
        'RSS values are whole-process high-water observations, not isolated live allocations.',
        'No automatic retry, null or reversed comparison is authorized. Finite agreement does not establish universal nonregression or global exhaustion.'],
}

assert not accepted and all(not group['repeated_gains_at_least_5pct'] and not group['repeated_adverse_p95_over_5pct'] for group in groups.values())
activation_path=ROOT/'r31-native-admission-diagnostic.json'
activation=json.loads(activation_path.read_text())
activation_receipt=json.loads((ROOT/'r31-native-admission-diagnostic.launcher.json').read_text())
assert activation_receipt['status']=='finished' and activation_receipt['exit_status']==0
assert activation_receipt['log_sha256']==digest(ROOT/'r31-native-admission-diagnostic.log')
assert activation_receipt['wrapper_sha256_before']==activation_receipt['wrapper_sha256_after']==WRAPPER
activation_rows=[]
for child in activation['children']:
    assert child['observed_exit_status']==0 and child['stderr']==''
    result=child['result']
    assert result['initial_dependencies_native'] and result['source_unchanged']
    assert not result['timers_used'] and not result['production_bindings_replaced']
    assert result['candidate_source_sha256']==CHANGED['src/dexted_dsp/experimental/matrix_tail.py']
    assert result['candidate_test_sha256']==DECLARED['sha256']['tests/test_matrix_norm_bulk_squares.py']
    assert result['retained_report_sha256']==digest(ROOT/result['retained_report'])
    timed=json.loads((ROOT/result['retained_report']).read_text())
    for observed in result['observations']:
        recorded=next(row for row in timed['records'] if row['spec']['id']==observed['id'])
        assert observed['matches_retained_first_proofs']
        assert observed['proof_sha256']==recorded['candidate'][0]['proof_sha256']
        counts=observed['counts']
        if observed['coefficient_dimension']==4:
            assert counts['parts_attempted']==counts['parts_accepted']==counts['bulk_called']==counts['bulk_returned_pair']==16
            assert counts['parts_returned_none']==counts['bulk_returned_none']==counts['bulk_other_return']==0
        else:
            assert observed['coefficient_dimension']==2 and counts['parts_attempted']==counts['bulk_called']==0
        activation_rows.append({key:observed[key] for key in ('id','base_dimension','coefficient_dimension','counts')})
record['activation_diagnostic']={'report':activation_path.name,'report_sha256':digest(activation_path),
    'receipt':'r31-native-admission-diagnostic.launcher.json','actual_exit_status':0,
    'all_selected_proofs_match_timed_first_calls':True,'observations':activation_rows,
    'scope':'Untimed call/return observation only. Original dense3/dense4/zero names refer to base dimensions; coefficient dimension2 intentionally retains Gram. Supplement m4d8 admits16/16 and returns16 pairs.'}
record['profile_interpretation']='Retained instrumented rounded cumulative producer norm times0.118s to0.115s are diagnostic only, not an additional performance claim or an isolated causal explanation.'
record['initial_setup_failure_preserved']='r31-r32-native-source-after actual exit2 (audit path typo); corrected after-v2 actual exit0, no source change.'
record['additional_diagnostics_authorized']=False
record['independent_audit_script_sha256']=digest(Path(__file__))

with (ROOT/'r31-decision.json').open('x') as stream:json.dump(record,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'decision':record['decision'],'groups':groups,'median_ranges_pct':[run['median_range_pct'] for run in runs],
                  'isolated_adverse_p95_counts':[len(run['all_p95_increases_over_5pct']) for run in runs]},indent=2,sort_keys=True))
