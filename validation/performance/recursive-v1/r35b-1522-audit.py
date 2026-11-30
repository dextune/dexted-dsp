"""Read-only evidence verification; never re-execute the screen/review."""
import gzip,hashlib,json,pathlib
from collections import Counter
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P='r35b-1522-'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(s):return (HERE/(P+s)).read_bytes()
def main():
    reports={}
    archive={}
    exits={}
    workers={}
    for stage,expected,nworkers in [('screen',0,35),('review',1,6)]:
        raw=read(stage+'.json')
        gz=read(stage+'.json.gz')
        assert gzip.decompress(gz)==raw
        archive[stage]={'archive':P+stage+'.json.gz','raw_bytes':len(raw),'raw_sha256':sha(raw),
                        'gzip_bytes':len(gz),'gzip_sha256':sha(gz)}
        r=json.loads(raw);reports[stage]=r
        receipt=json.loads(read(stage+'.launcher.json'))
        assert receipt['status']=='finished' and receipt['exit_status']==expected
        assert receipt['log_sha256']==sha(read(stage+'.log'))
        launcher=sha((ROOT/'tools/launch_recursive_benchmark.py').read_bytes())
        assert launcher==receipt['wrapper_sha256_before']==receipt['wrapper_sha256_after']
        assert r['source_before']['source_sha256']==r['source_after']['source_sha256']
        for path,digest in {**r['source_before']['source_sha256'],**r['hashes']}.items():
            assert sha((ROOT/path).read_bytes())==digest,path
        assert len(r['workers'])==nworkers
        workers[stage]=dict(Counter(str(w['exit_status']) for w in r['workers']))
        assert workers[stage]=={'0':nworkers}
        exits[stage]=expected
    s,re=reports['screen'],reports['review']
    assert s['source_before']['commit']=='2299033c3ac1aa9a6062117903134a887a46a62f'
    assert re['source_before']['commit']=='a28f8dae45ffd1b654d3fe1027c2437943295baa'
    assert s['source_before']['source_sha256']==re['source_before']['source_sha256']
    assert s['passed'] and not s['failures'] and len(s['cases'])==17
    assert not re['passed'] and len(re['rows'])==3 and len(re['failures'])==2
    raw_workers={(w['mode'],w['case']):json.loads(w['stdout']) for w in s['workers']}
    assert raw_workers['reference','clean']['signature']==s['reference']
    counts=Counter();tangents={}
    for c in s['cases']:
        name=c['case']
        a,b=c['literal'],c['candidate']
        assert a==raw_workers['literal',name] and b==raw_workers['candidate',name] and c['equal']
        if name=='fixtures':
            assert len(a['fixtures'])==len(b['fixtures'])==37
            for x,y in zip(a['fixtures'],b['fixtures']):
                assert {k:v for k,v in x.items() if k!='decisions'}=={k:v for k,v in y.items() if k!='decisions'}
                assert y['valid'] and y['status']==y['expected_status']
                assert sha(y['wire'].encode())==y['proof_sha256']
                if y['decisions']:
                    d=y['decisions'][0]
                    assert d['admitted']
                    tangents[y['id']]={'work':d['work'],'proof_sha256':y['proof_sha256']}
        else:
            assert all(a[k]==b[k] for k in ('observed','trace','cache_before','cache_after'))
            d=b['decisions'][0]
            counts['admitted' if d['admitted'] else 'declined']+=1
    assert counts=={'admitted':4,'declined':12} and len(tangents)==3
    raw_review={(w['mode'],w['case']):json.loads(w['stdout']) for w in re['workers']}
    failures={}
    for row in re['rows']:
        a,b=row['literal'],row['candidate']
        assert a==raw_review['literal',row['case']] and b==raw_review['candidate',row['case']]
        same=all(a[k]==b[k] for k in ('observed','trace','cache_before','cache_after'))
        assert same==row['equal'] and b['decision']['admitted']
        if not same:failures[row['case']]={'literal':a['observed'],'candidate':b['observed'],
            'literal_callbacks':len(a['trace']),'candidate_callbacks':len(b['trace'])}
    assert set(failures)=={'forward','raise'}
    assert failures['forward']['literal_callbacks']==86 and failures['forward']['candidate_callbacks']==0
    assert failures['raise']['literal']['remaining']==100000 and failures['raise']['candidate']['remaining']==99951
    names=['plan.md','admission.py','screen.py','screen.json.gz','screen.launcher.json','screen.log',
           'review-plan.md','review.py','review.json.gz','review.launcher.json','review.log','audit.py']
    result={'schema':'dexted-dsp/r35b-protocol-evidence-map/v1','passed':True,
            'scope':'evidence integrity only; admission rejected after independent review',
            'archive':archive,'launcher_exits':exits,'worker_exit_counts':workers,
            'synthetic_counts':dict(counts),'fixtures':37,'tangents':tangents,
            'review_failures':failures,'artifacts':{P+n:{'bytes':len(read(n)),'sha256':sha(read(n))} for n in names}}
    with (HERE/(P+'evidence-map.json')).open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({'passed':True,'screen_groups':17,'review_mismatches':len(failures),
                      'worker_exits':workers,'launcher_exits':exits}))
if __name__=='__main__':main()
