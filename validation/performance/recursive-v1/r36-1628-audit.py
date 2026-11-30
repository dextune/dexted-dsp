"""Read-only audit of diagnostics, not new math execution."""
import gzip,hashlib,json,pathlib,subprocess
from collections import Counter
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P='r36-1628-'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return (HERE/(P+name)).read_bytes()
def main():
    reports={};archive={};exits={};workers={}
    for stage,exit_status,expected in [('profile',0,2),('screen',0,3),('review',1,11)]:
        raw=read(stage+'.json')
        if stage!='profile':
            gz=read(stage+'.json.gz')
            assert gzip.decompress(gz)==raw
            archive[stage]={'archive':P+stage+'.json.gz','gzip_bytes':len(gz),'gzip_sha256':sha(gz)}
        else:archive[stage]={'archive':P+stage+'.json'}
        archive[stage].update(raw_bytes=len(raw),raw_sha256=sha(raw))
        r=json.loads(raw);reports[stage]=r
        receipt=json.loads(read(stage+'.launcher.json'))
        assert receipt['status']=='finished' and receipt['exit_status']==exit_status
        assert receipt['log_sha256']==sha(read(stage+'.log'))
        assert receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']==sha((ROOT/'tools/launch_recursive_benchmark.py').read_bytes())
        assert r['source_before']['source_sha256']==r['source_after']['source_sha256']
        for path,digest in {**r['source_before']['source_sha256'],**r.get('hashes',{})}.items():
            assert sha((ROOT/path).read_bytes())==digest,path
        if stage=='profile':
            for field,path in [('driver_sha256',ROOT/'tools/benchmark_recursive_optimization.py'),('supplement_sha256',ROOT/'tools/benchmark_recursive_supplement.py'),('fixture_sha256',ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'),('script_sha256',HERE/(P+'profile.py'))]:
                assert r[field]==sha(path.read_bytes())
        assert len(r['workers'])==expected
        workers[stage]=dict(Counter(str(w['actual_exit']) for w in r['workers']))
        assert workers[stage]=={'0':expected}
        for w in r['workers']:
            suffix=(w['cohort'] if stage=='profile' else w['name'] if stage=='screen' else w['name']+'-'+w['side'])
            assert sha(read(stage+'-'+suffix+'.stderr.txt'))==w['stderr_sha256']
        exits[stage]=exit_status
    p,s,r=reports['profile'],reports['screen'],reports['review']
    assert p['passed'] and len(p['records'])==54 and not p['failures']
    assert s['passed'] and not s['failures'] and not r['failures']
    assert not r['passed'] and r['cap_passed'] and not r['callback_passed']
    assert p['source_before']['source_sha256']==s['source_before']['source_sha256']==r['source_before']['source_sha256']
    proofs=0;counts=Counter()
    for name,num in [('original',18),('supplement',36)]:
        assert len(s['records'][name])==num
        for group in s['records'][name]:
            assert group['equal'] and len(group['rows'])==group['spec']['batch_size']
            counts.update(group['counts'])
            for row in group['rows']:
                assert row['equal'] and row['baseline_valid'] and row['candidate_valid'] and row['baseline_sha']==row['candidate_sha']
                proofs+=1
    assert proofs==3024 and counts=={'raw_input':2688,'literal_input':336,'gram_raw':3024,'square_raw':2520}
    assert len(s['records']['synthetic'])==792 and all(x['equal'] and x['baseline']==x['candidate'] for x in s['records']['synthetic'])
    assert len(r['caps'])==480 and all(x['equal'] and x['baseline']==x['candidate'] for x in r['caps'])
    callbacks={}
    for row in r['callbacks']:
        a,b=row['baseline'][0],row['candidate'][0]
        same=a['result']==b['result'] and a['events']==b['events']
        assert same==row['equal']
        for value in (a['result'],b['result']):
            if 'wire' in value:assert sha(value['wire'].encode())==value['sha256']
        callbacks[row['id']]={'equal':same,'baseline_events':len(a['events']),'candidate_events':len(b['events']),'baseline_error':a['result'].get('error'),'candidate_error':b['result'].get('error')}
    assert {k for k,v in callbacks.items() if not v['equal']}=={'bounded-forward','norm-forward','norm-raise'}
    assert callbacks['bounded-forward']['baseline_events']==41 and callbacks['bounded-forward']['candidate_events']==14
    assert callbacks['norm-forward']['baseline_events']==9 and callbacks['norm-forward']['candidate_events']==0
    assert callbacks['norm-raise']['baseline_error']=='ArithmeticError' and callbacks['norm-raise']['candidate_error'] is None
    assert not subprocess.check_output(['git','-C',str(ROOT),'diff','--name-only','a4c0229','--','src','tests','cpp','tools'])
    names=[x for x in HERE.glob(P+'*') if x.is_file() and x.name not in (P+'screen.json',P+'review.json',P+'evidence-map.json',P+'audit.launcher.json',P+'audit.log')]
    result={'schema':'dexted-dsp/r36-evidence-map/v1','passed':True,'scope':'evidence integrity only; arithmetic screen passes, runtime integration not qualified','archive':archive,'launcher_exits':exits,'worker_exits':workers,'fixture_proof_observations':proofs,'path_counts':dict(counts),'synthetic_norm_comparisons':792,'late_cap_comparisons':480,'callback_review':callbacks,'artifacts':{x.name:{'bytes':x.stat().st_size,'sha256':sha(x.read_bytes())} for x in sorted(names)}}
    with (HERE/(P+'evidence-map.json')).open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({'passed':True,'proofs':proofs,'path_counts':dict(counts),'synthetic':792,'caps':480,'callback_mismatches':3,'launcher_exits':exits,'worker_exits':workers}))
if __name__=='__main__':main()
