"""Independently close the unchanged R29 candidate's finite four-run audit."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent
PRIMARY = json.loads((ROOT/'r29-restored-predeclared.json').read_text())
DIAGNOSIS = json.loads((ROOT/'r29-finite-diagnosis-predeclared.json').read_text())
INITIAL_BYTES = (ROOT/'r29-initial-decision.json').read_bytes()
INITIAL = json.loads(INITIAL_BYTES)
DRIVER = '086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5'
WRAPPER = 'd82aadbd92c97dbe9b457b0ce643f6264ff7000629a0b7cdf50bbb00eb44bb37'
first_raw = json.loads((ROOT/(PRIMARY['comparisons'][0]+'.json')).read_text())
SOURCES = {lane:first_raw['sources_before'][lane]['source_sha256']
           for lane in ('baseline','candidate')}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def quantiles(lane):
    values = sorted(row['elapsed_ns'] for row in lane[4:])
    result = {}
    for key,probability in (('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)):
        position = (len(values)-1)*probability
        index = int(position)
        result[key] = (values[index]+(position-index)*(values[min(index+1,len(values)-1)]-values[index]))/1e6
    return result


def audit(stem, baseline_source, candidate_source, reversed_source=False):
    raw = (ROOT/(stem+'.json')).read_bytes()
    report = json.loads(raw)
    receipt = json.loads((ROOT/(stem+'.launcher.json')).read_text())
    assert receipt['status']=='finished' and receipt['exit_status']==0
    assert receipt['log_sha256']==digest(ROOT/(stem+'.log'))
    assert receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']==WRAPPER
    assert receipt['argv'][1:]==report['argv']
    assert report['passed'] and not report['failures'] and report['inputs_unchanged']
    assert report['sources_before']==report['sources_after']
    assert report['driver_sha256']==report['driver_sha256_after']==DRIVER
    assert report['trials']==30 and report['warmups']==3 and report['cpu']==0
    assert report['fixture_sha256']==first_raw['fixture_sha256']
    for lane,source in (('baseline',baseline_source),('candidate',candidate_source)):
        assert report['sources_before'][lane]['source_sha256']==SOURCES[source]
        expected_root = PRIMARY[source+'_root']
        assert report['argv'][report['argv'].index('--'+lane)+1]==expected_root
        for name,value in SOURCES[source].items():
            assert digest(Path(expected_root)/name)==value
    assert len(report['records'])==37
    metrics,specs=[],[]
    for record in report['records']:
        spec=record['spec'];specs.append(spec)
        assert spec['batch_size']==8 and not record['errors']
        baseline,candidate=record['baseline'],record['candidate']
        for lane in (baseline,candidate):
            assert len(lane)==34 and [row['trial'] for row in lane]==list(range(34))
            assert [row['phase'] for row in lane]==['first']+['warmup']*3+['measured']*30
            assert lane[0]['old_consumer_valid'] is True
        for old,new in zip(baseline,candidate):
            assert len(old['statuses'])==8 and old['statuses']==new['statuses']
            assert old['proof_sha256']==new['proof_sha256'] and old['proof_bytes']==new['proof_bytes']
        reductions=[1-new['elapsed_ns']/old['elapsed_ns'] for old,new in zip(baseline[4:],candidate[4:])]
        assert reductions==record['paired_reductions'] and median(reductions)==record['median_paired_reduction']
        for label,lane in (('baseline',baseline),('candidate',candidate)):
            for key,value in quantiles(lane).items():
                assert abs(value-record['summary'][label][key])<1e-10
        old,new=(candidate,baseline) if reversed_source else (baseline,candidate)
        old_q,new_q=quantiles(old),quantiles(new)
        metrics.append({
            'id':spec['id'],'precision':spec['case']['precision'],
            'median_paired_reduction_pct':100*median([1-y['elapsed_ns']/x['elapsed_ns'] for x,y in zip(old[4:],new[4:])]),
            'p50_increase_pct':100*(new_q['p50_ms']/old_q['p50_ms']-1),
            'p95_increase_pct':100*(new_q['p95_ms']/old_q['p95_ms']-1),
            'p99_increase_pct':100*(new_q['p99_ms']/old_q['p99_ms']-1),
            'summary_ms_by_source':{'reference':old_q,'optimized_or_null_comparison':new_q},
        })
    return specs,{
        'report':stem+'.json','report_sha256':sha256(raw).hexdigest(),
        'launcher_receipt':stem+'.launcher.json','actual_exit_status':0,
        'log':stem+'.log','log_sha256':receipt['log_sha256'],
        'source_normalized_reversal':reversed_source,
        'all_37_proof_status_bytes_source_receipt_and_quantile_checks_passed':True,
        'case_count':37,'measured_pairs_per_case':30,'batch_size':8,
        'first_per_case':1,'warmups_per_case':3,'metrics':metrics,
    }


for name,value in PRIMARY['candidate_sha256'].items():
    assert digest(Path(PRIMARY['candidate_root'])/name)==value
assert INITIAL['candidate_sha256']==PRIMARY['candidate_sha256']
for item in INITIAL['runs']:
    assert digest(ROOT/item['report'])==item['report_sha256']
runs=[];reference_specs=None
specifications=[(name,'baseline','candidate',False) for name in PRIMARY['comparisons']]
specifications.extend(((DIAGNOSIS['comparisons'][0]['name'],'baseline','baseline',False),
                       (DIAGNOSIS['comparisons'][1]['name'],'candidate','baseline',True)))
for specification in specifications:
    specs,result=audit(*specification)
    if reference_specs is None: reference_specs=specs
    assert specs==reference_specs
    runs.append(result)
null={row['id']:row for row in runs[2]['metrics']}
reverse={row['id']:row for row in runs[3]['metrics']}
assert set(DIAGNOSIS['cases'])=={row['id'] for row in INITIAL['repeated_adverse_p95_over_5pct']}
diagnostics=[]
for case in DIAGNOSIS['cases']:
    null_tail=null[case]['p95_increase_pct']
    reverse_tail=reverse[case]['p95_increase_pct']
    diagnostics.append({
        'id':case,'null_p95_increase_pct':null_tail,
        'source_reversed_median_paired_reduction_pct':reverse[case]['median_paired_reduction_pct'],
        'source_reversed_p95_increase_pct':reverse_tail,
        'null_bias_exceeds_5pct':null_tail>5,
        'reversed_candidate_tail_not_over_5pct':reverse_tail<=5,
        'predeclared_exemption_satisfied':null_tail>5 and reverse_tail<=5,
    })
suite=json.loads((ROOT/'r29-restored-native-suite.launcher.json').read_text())
assert suite['exit_status']==0 and suite['log_sha256']==digest(ROOT/'r29-restored-native-suite.log')
assert suite['log_sha256']==INITIAL['native_full_validation']['log_sha256']
pending_path=ROOT/'r29-decision.json'
pending_bytes=pending_path.read_bytes()
assert json.loads(pending_bytes)['decision'].startswith('pending ')
with (ROOT/'r29-pending-decision.json').open('xb') as stream: stream.write(pending_bytes)
rejected=any(not row['predeclared_exemption_satisfied'] for row in diagnostics)
final=dict(INITIAL)
final.update({
    'decision':'rejected' if rejected else 'qualified under the complete declared finite gate',
    'reason':'Reject unchanged R29: none of the three repeated adverse cases has >5% comparable null bias, and tangent-one-ulp-below retains a >5% candidate-source p95 increase under reversal. No additional identical reruns are permitted.' if rejected else 'All declared primary and finite diagnostic conditions passed.',
    'finite_diagnosis_declaration':'r29-finite-diagnosis-predeclared.json',
    'finite_diagnostic_results':diagnostics,
    'all_four_runs':runs,
    'initial_decision':{'path':'r29-initial-decision.json','sha256':sha256(INITIAL_BYTES).hexdigest()},
    'pending_decision':{'path':'r29-pending-decision.json','sha256':sha256(pending_bytes).hexdigest()},
    'final_audit_script':'r29-final-audit.py',
    'limitations':[
        'Native admission only on the examined default stdlib numeric ABC configuration; foreign or later registrations retain the literal path.',
        'All four complete runs and all adverse observations are retained. Exactly the two explicitly declared diagnostics were added; no candidate source or workload changed.',
        'Reversal effects are normalized per paired source sample, with optimized-source p95 divided by reference-source p95. Rejection concerns R29 in the baseline lane, not R25 in the candidate lane.',
        'R27 and both repairs are withdrawn and contribute no adopted gain or source to these comparisons.',
        'Native full validation is 467 methods, 464 pass/3 cgroup skips, actual exit0. Finite agreement does not imply universal correctness or global performance exhaustion.',
        'No further identical R29 rerun or automatic retry is authorized.'],
})
pending_path.write_text(json.dumps(final,indent=2,sort_keys=True)+'\n')
print(json.dumps({'decision':final['decision'],'target_gain_count':len(final['repeated_target_gains_at_least_5pct']),
                  'finite_diagnostic_results':diagnostics,'native_full':final['native_full_validation']},indent=2,sort_keys=True))
