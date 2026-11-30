"""Read-only verification of retained R35 evidence; no re-execution of tests."""
from collections import Counter
import gzip,hashlib,json,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def sha(data):return hashlib.sha256(data).hexdigest()
def read(name):return (HERE/name).read_bytes()
def verify(name,digest):assert sha(read(name))==digest,name
def main():
    raw=read('r35-1420-screen.json')
    compressed=read('r35-1420-screen.json.gz')
    assert gzip.decompress(compressed)==raw
    screen=json.loads(raw)
    profile=json.loads(read('r35-1420-profile.json'))
    assert screen['passed'] and profile['passed']
    for stage,report in [('screen',screen),('profile',profile)]:
        receipt=json.loads(read('r35-1420-'+stage+'.launcher.json'))
        assert receipt['status']=='finished' and receipt['exit_status']==0
        verify('r35-1420-'+stage+'.log',receipt['log_sha256'])
        verify('r35-1420-'+stage+'.py',report['script_sha256'])
        assert sha((ROOT/'tools/launch_recursive_benchmark.py').read_bytes())==receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']
        assert sha((ROOT/'tools/benchmark_recursive_optimization.py').read_bytes())==report['driver_sha256']
        assert sha((ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json').read_bytes())==report['fixture_sha256']
        before=report['source_before']['source_sha256'];after=report['source_after']['source_sha256']
        assert before==after
        assert all(sha((ROOT/path).read_bytes())==digest for path,digest in before.items())
    verify('r35-1420-prs.py',screen['kernel_sha256'])
    assert len(profile['records'])==37 and len(profile['workers'])==1
    assert profile['workers'][0]['actual_exit']==0
    verify('r35-1420-profile-original.stderr.txt',profile['workers'][0]['stderr_sha256'])
    counts=Counter(); reasons=Counter()
    for p in screen['polynomials']:
        assert len(p['cases']) in (25,26)
        assert p['cases'][0]['kernel']['admitted']
        for c in p['cases']:
            k=c['kernel'];counts['comparisons']+=1
            assert c['equal'] and c['expected']==c['observed']
            if k['admitted']:
                counts['admitted']+=1
                assert c['expected']['kind']=='value' and k['claim']==c['expected']['claim']
                assert k['work']==c['steps']-c['expected']['remaining']
            else:
                counts['declined']+=1
                counts['declined_literal_'+c['expected']['kind']]+=1
                reasons[k['reason']]+=1
    assert counts['comparisons']==6395 and counts['admitted']==1552 and counts['declined']==4843
    fixtures={}
    for f in screen['fixtures']:
        wire=f['wire'].encode();v=json.loads(wire)
        assert f['valid'] and v['status']==f['expected_status']
        assert len(wire)==f['proof_bytes'] and sha(wire)==f['proof_sha256']
        if 'comparison' in f:
            c=f['comparison'];k=c['kernel']
            assert k['admitted'] and k['claim']==v['proof'] and c['expected']==c['observed']
            turns=[t for r in k['trace'] for t in r['turns']]
            fixtures[f['id']]={'proof_sha256':f['proof_sha256'],'work':k['work'],
                'root_count':k['claim']['roots_open_interval'],
                'remainder_degrees':[[r['dividend_degree'],r['divisor_degree']] for r in k['trace']],
                'largest_raw_numerator_bits':max(t['numerator_bits'] for t in turns),
                'largest_raw_denominator_bits':max(t['denominator_bits'] for t in turns)}
    assert len(fixtures)==3 and len(screen['fixtures'])==37
    names=['plan.md','profile.py','profile.json','profile.log','profile.launcher.json','profile-original.stderr.txt','prs.py','screen.py','screen.log','screen.launcher.json','screen.json.gz']
    artifacts={'r35-1420-'+n:{'bytes':len(read('r35-1420-'+n)),'sha256':sha(read('r35-1420-'+n))} for n in names}
    result={'schema':'dexted-dsp/r35-diagnostic-evidence-map/v1','passed':True,
        'scope':'standalone arithmetic feasibility and read-only evidence audit, not paired benchmark or production qualification',
        'raw_screen':{'bytes':len(raw),'sha256':sha(raw),'archive':'r35-1420-screen.json.gz'},
        'artifacts':artifacts,'counts':dict(counts),'decline_reasons':dict(reasons),
        'sturm_fixture_results':fixtures,'profile_cases':37,'profile_worker_exit':0,
        'launcher_exits':{'profile':0,'screen':0}}
    with (HERE/'r35-1420-evidence-map.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({'passed':True,'counts':dict(counts),'sturm_fixtures':len(fixtures)}))
if __name__=='__main__':main()
