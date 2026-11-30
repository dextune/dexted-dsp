"""Audit all 216 observations and the fixed five-case R30c finite diagnosis."""
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


ROOT = Path(__file__).resolve().parent
DECLARED = json.loads((ROOT/'r30c-r32-predeclared.json').read_text())
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
INHERITED_R32 = 'de78c1e7f558c539eb97c8dde90d45b778432253f4e8218a9f021fb3c1839c99'
CHANGED = {name:value for name,value in DECLARED['source_sha256'].items() if name.startswith('src/')}
DIAGNOSIS = json.loads((ROOT/'r30c-finite-diagnosis-predeclared.json').read_text())
INITIAL_BYTES = (ROOT/'r30c-initial-decision.json').read_bytes()
INITIAL = json.loads(INITIAL_BYTES)
FIRST_RAW = json.loads((ROOT/(DECLARED['comparisons'][0]['name']+'.json')).read_text())
SOURCES = {'R32':FIRST_RAW['sources_before']['baseline']['source_sha256'],
           'R30c':FIRST_RAW['sources_before']['candidate']['source_sha256']}


def digest(path):return sha256(path.read_bytes()).hexdigest()


def quantiles(lane):
    values=sorted(row['elapsed_ns'] for row in lane[4:]);result={}
    for key,p in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
        position=(len(values)-1)*p;index=int(position)
        result[key]=(values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6
    return result


def audit(comparison, source_roles, reversed_source=False):
    stem=comparison['name'];raw=(ROOT/(stem+'.json')).read_bytes();report=json.loads(raw)
    receipt=json.loads((ROOT/(stem+'.launcher.json')).read_text())
    assert receipt['status']=='finished' and receipt['exit_status']==0
    assert receipt['log_sha256']==digest(ROOT/(stem+'.log'))
    assert receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']==WRAPPER
    assert receipt['argv'][1:]==report['argv']
    assert report['passed'] and not report['failures'] and report['inputs_unchanged']
    assert report['trials']==30 and report['warmups']==3 and report['cpu']==0
    assert report['fixture_sha256']==FIRST_RAW['fixture_sha256']
    assert report['sources_before']==report['sources_after']
    driver=Path(receipt['cwd'])/report['argv'][0]
    key='tools/'+driver.name
    assert report['driver_sha256']==report['driver_sha256_after']==DECLARED['drivers'][key]
    assert digest(driver)==report['driver_sha256']
    if driver.name=='benchmark_recursive_supplement.py':
        assert report['driver_dependencies_before']==report['driver_dependencies_after']=={
            'tools/benchmark_recursive_optimization.py':DECLARED['drivers']['tools/benchmark_recursive_optimization.py']}
        for name,value in report['driver_dependencies_before'].items():
            assert digest(driver.parents[1]/name)==value
    identities=report['sources_before']
    for lane in ('baseline','candidate'):
        assert identities[lane]['commit']==DECLARED['baseline']
        source_root=Path(DIAGNOSIS['roots'][source_roles[lane]])
        assert identities[lane]['source_sha256']==SOURCES[source_roles[lane]]
        assert report['argv'][report['argv'].index('--'+lane)+1]==str(source_root)
        for name,value in identities[lane]['source_sha256'].items():
            assert digest(source_root/name)==value
        assert identities[lane]['source_sha256']['src/dexted_dsp/verify_hybrid.py']==INHERITED_R32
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
        reference,optimized=(candidate,baseline) if reversed_source else (baseline,candidate)
        old_q,new_q=quantiles(reference),quantiles(optimized)
        source_reductions=[1-new['elapsed_ns']/old['elapsed_ns'] for old,new in zip(reference[4:],optimized[4:])]
        if reversed_source:
            assert all(abs(normalized-(-raw/(1-raw)))<1e-12 for normalized,raw in zip(source_reductions,reductions))
        metrics.append({
            'id':spec['id'],'case':spec['case'],'mode':spec['mode'],'batch_size':spec['batch_size'],
            'median_paired_reduction_pct':100*median(source_reductions),
            'median_paired_cpu_reduction_pct':100*median([1-new['cpu_ns']/old['cpu_ns'] for old,new in zip(reference[4:],optimized[4:])]),
            'p50_increase_pct':100*(new_q['p50_ms']/old_q['p50_ms']-1),
            'p95_increase_pct':100*(new_q['p95_ms']/old_q['p95_ms']-1),
            'p99_increase_pct':100*(new_q['p99_ms']/old_q['p99_ms']-1),
            'summary_ms':record['summary'],
            'summary_ms_by_source':{'reference':old_q,'optimized_or_null_comparison':new_q},
            'process_high_water_rss_kib':{label:max(row['peak_rss_kib'] for row in lane) for label,lane in (('baseline',baseline),('candidate',candidate))},
        })
    return specs,{
        'report':stem+'.json','report_sha256':sha256(raw).hexdigest(),
        'source_roles':source_roles,'source_normalized_reversal':reversed_source,
        'receipt':stem+'.launcher.json','log':stem+'.log','log_sha256':receipt['log_sha256'],'actual_exit_status':0,
        'case_count':len(metrics),'measured_pairs_per_case':30,'first_per_case':1,'warmups_per_case':3,
        'recorded_roundtrips_per_lane':roundtrips,
        'all_source_driver_dependency_proof_status_receipt_quantile_checks_passed':True,
        'median_range_pct':[min(row['median_paired_reduction_pct'] for row in metrics),max(row['median_paired_reduction_pct'] for row in metrics)],
        'all_adverse_medians':[row for row in metrics if row['median_paired_reduction_pct']<0],
        'all_p95_increases_over_5pct':[row for row in metrics if row['p95_increase_pct']>5],
        'metrics':metrics,
    }


for name,value in DECLARED['source_sha256'].items():
    assert digest(Path(DECLARED['candidate_root'])/name)==value
assert INITIAL['candidate_sha256']==DECLARED['source_sha256']
for name,value in CHANGED.items():assert SOURCES['R30c'][name]==value
assert {name:value for name,value in SOURCES['R32'].items() if name not in CHANGED}=={
    name:value for name,value in SOURCES['R30c'].items() if name not in CHANGED}
for prior in INITIAL['runs']:assert digest(ROOT/prior['report'])==prior['report_sha256']
runs=[];specs=[]
for comparison in DECLARED['comparisons']:
    specification,run=audit(comparison,{'baseline':'R32','candidate':'R30c'})
    specs.append(specification);runs.append(run)
for comparison in DIAGNOSIS['comparisons']:
    expected={'name':comparison['name'],'matrix_cases':comparison['cases']}
    specification,run=audit(expected,{lane:comparison[lane] for lane in ('baseline','candidate')},comparison['baseline']=='R30c')
    assert comparison['driver']=='tools/benchmark_recursive_optimization.py' if comparison['cases']==18 else comparison['driver']=='tools/benchmark_recursive_supplement.py'
    specs.append(specification);runs.append(run)
assert specs[0]==specs[1]==specs[4]==specs[5]
assert specs[2]==specs[3]==specs[6]==specs[7]
assert sum(run['case_count'] for run in runs)==216
for old,new in zip(INITIAL['runs'],runs[:4]):
    assert old['report_sha256']==new['report_sha256']
    for a,b in zip(old['metrics'],new['metrics']):
        for key in ('id','median_paired_reduction_pct','p50_increase_pct','p95_increase_pct','p99_increase_pct'):
            assert a[key]==b[key]
flagged={row['id']:row for group in INITIAL['groups'].values() for row in group['repeated_adverse_p95_over_5pct']}
assert set(flagged)==set(DIAGNOSIS['protected_cases']) and len(flagged)==5
null={row['id']:row for index in (4,6) for row in runs[index]['metrics']}
reverse={row['id']:row for index in (5,7) for row in runs[index]['metrics']}
diagnostics=[]
for case in DIAGNOSIS['protected_cases']:
    null_tail=null[case]['p95_increase_pct'];reverse_tail=reverse[case]['p95_increase_pct']
    diagnostics.append({'id':case,
        'primary_p95_increase_pct':flagged[case]['p95_increase_pct'],
        'primary_median_paired_reduction_pct':flagged[case]['median_paired_reduction_pct'],
        'null_p95_increase_pct':null_tail,
        'source_reversed_median_paired_reduction_pct':reverse[case]['median_paired_reduction_pct'],
        'source_reversed_p95_increase_pct':reverse_tail,
        'null_bias_exceeds_5pct':null_tail>5,
        'reversed_candidate_tail_not_over_5pct':reverse_tail<=5,
        'predeclared_exemption_satisfied':null_tail>5 and reverse_tail<=5})
suite=json.loads((ROOT/DECLARED['native_suite']).read_text());suite_log=(ROOT/'r30c-r32-native-suite.log').read_bytes()
assert suite['status']=='finished' and suite['exit_status']==0
assert suite['wrapper_sha256_before']==suite['wrapper_sha256_after']==WRAPPER
assert suite['log_sha256']==sha256(suite_log).hexdigest()==INITIAL['native_full_validation']['log_sha256']
assert suite['cwd']==DECLARED['candidate_root']
assert 'DEXTED_DSP_NATIVE_LIBRARY=/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so' in suite['argv']
assert re.search(rb'Ran 478 tests',suite_log) and re.search(rb'OK \(skipped=3\)',suite_log)
skipped=[line for line in suite_log.decode().splitlines() if ') ... skipped ' in line]
assert len(skipped)==3 and all('cgroup' in line for line in skipped)
pending_path=ROOT/'r30c-decision.json';pending_bytes=pending_path.read_bytes()
assert json.loads(pending_bytes)['decision'].startswith('pending ')
with (ROOT/'r30c-pending-decision.json').open('xb') as out:out.write(pending_bytes)
unresolved=[row for row in diagnostics if not row['predeclared_exemption_satisfied']]
source_following=[row for row in diagnostics if row['source_reversed_p95_increase_pct']>5]
final=dict(INITIAL)
final.update({
    'decision':'rejected' if unresolved else 'qualified under the complete declared finite gate',
    'reason':f"{len(unresolved)} of five protected cases fail the declared AND exemption; {len(source_following)} retain >5% adverse p95 on the optimized source under reversal. The nine repeated primary gains cannot waive unresolved adverse cases. Reject unchanged R30c and perform no further identical reruns." if unresolved else 'All five declared exemptions and primary gain conditions pass.',
    'finite_diagnosis_declaration':'r30c-finite-diagnosis-predeclared.json',
    'finite_diagnostic_results':diagnostics,'all_eight_runs':runs,
    'initial_decision':{'path':'r30c-initial-decision.json','sha256':sha256(INITIAL_BYTES).hexdigest()},
    'pending_decision':{'path':'r30c-pending-decision.json','sha256':sha256(pending_bytes).hexdigest()},
    'final_audit_script':'r30c-final-audit.py','final_audit_script_sha256':digest(Path(__file__)),
    'additional_reruns_authorized':False,
    'limitations':[
        'All eight complete reports and all216 case observations remain retained; the four declared diagnostics are the only additional comparisons.',
        'Each reversed effect is recomputed from matched source samples; p95 uses optimized-source/raw-baseline divided by reference-source/raw-candidate. Rejection concerns R30c in the baseline lane, not R32 in the candidate lane.',
        'Original and supplementary cohorts are evaluated separately; nine m4d8 gains do not waive adverse cases. Sources, drivers, fixtures, cadence and budgets remain unchanged.',
        'Native validation478 means475 pass and3 cgroup skips with actual exit0. Native compilation remains limited to the examined m4 degree8..16 protocols and sufficient exact bounds.',
        'No scheduler, allocator or GC cause is inferred from these observations. Finite agreement cannot establish universal nonregression or global performance exhaustion.',
        'No further identical R30c rerun or automatic retry is authorized.']})
pending_path.write_text(json.dumps(final,indent=2,sort_keys=True)+'\n')
print(json.dumps({'decision':final['decision'],'case_observations':sum(run['case_count'] for run in runs),
    'target_gains':len(final['groups']['supplement36']['repeated_gains_at_least_5pct']),
    'finite_diagnostic_results':diagnostics},indent=2,sort_keys=True))
