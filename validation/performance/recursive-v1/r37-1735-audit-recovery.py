import gzip,hashlib,json,statistics,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
ROOT=D.parents[2];CAND=ROOT.with_name(ROOT.name+'-candidate')
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def load(name):return json.loads((D/name).read_text())
def q(xs,p):
    xs=sorted(xs);pos=(len(xs)-1)*p;i=int(pos)
    return (xs[i]+(pos-i)*(xs[min(i+1,len(xs)-1)]-xs[i]))/1e6
profile=load('r37-1735-profile.json')
screen=load('r37-1735-screen.json')
assert len(profile['records'])==66 and all(r['equal'] for r in profile['records']) and profile['probe_exit']==0
assert len(profile['probe_stdout'].splitlines())==66
assert len(screen['records'])==330 and all(r['equal'] for r in screen['records'])
fixture=[r['input'] for r in profile['records']]
assert sha(json.dumps(fixture,sort_keys=True,separators=(',',':')).encode())==profile['fixture_sha256']==screen['fixture_sha256']
exact=(D/'r37-1735-exact.log').read_text().splitlines()
assert len(exact)==1029 and exact[-1]=='errors 0' and all(l.split()[-1]=='1' for l in exact[:-1])
exits={}
for p in sorted(D.glob('r37-1735-*.launcher.json')):
    if p.name=='r37-1735-audit-recovery.launcher.json':continue
    record=json.loads(p.read_text());log=p.with_name(p.name.replace('.launcher.json','.log'))
    assert record['status']=='finished' and record['log_sha256']==digest(log)
    exits[p.name]=record['exit_status']
assert exits['r37-1735-build.launcher.json']==127 and exits['r37-1735-audit.launcher.json']==1 and all(v==0 for k,v in exits.items() if k not in ('r37-1735-build.launcher.json','r37-1735-audit.launcher.json'))
reports=[];archives={}
for tag in ('pair-a','pair-b'):
    raw=D/f'r37-1735-{tag}.json';arc=raw.with_suffix('.json.gz')
    data=raw.read_bytes()
    with arc.open('xb') as f:f.write(gzip.compress(data,mtime=0))
    assert gzip.decompress(arc.read_bytes())==data
    archives[arc.name]={'raw_sha256':sha(data),'raw_bytes':len(data),'archive_sha256':digest(arc),'archive_bytes':arc.stat().st_size}
    report=json.loads(data);reports.append(report)
    assert report['passed'] and not report['failures'] and len(report['records'])==66
    assert report['sources_before']==report['sources_after']
    assert report['driver_sha256']==report['driver_sha256_after']==digest(D/'r37-1735-paired.py')
    assert report['fixture_sha256']==report['fixture_sha256_after']==digest(D/'r37-1735-profile.json')
    for lane,root in (('baseline',ROOT),('candidate',CAND)):
        w=report['workers'][lane];ident=report['sources_before'][lane]
        assert w['exit_status']==0 and w['stderr_sha256']==digest(D/f'r37-1735-{tag}.{lane}.stderr.txt')
        assert all(digest(root/p)==h for p,h in ident['files'].items())
        assert digest(root/'_build/native/libdexted_dsp.so')==ident['library']
    for i,row in enumerate(report['records']):
        assert row['index']==i and len(row['warmups'])==3 and len(row['pairs'])==30
        for pair in [row['first'],*row['warmups'],*row['pairs']]:
            for lane in ('baseline','candidate'):
                x=pair[lane];assert x['match'] and x['proof_sha256']==profile['records'][i]['proof_sha256']
                assert x['proof_bytes']==len(profile['records'][i]['proof'].encode()) and x['peak_rss_kib']>0
        for field in ('elapsed_ns','cpu_ns','producer_ns','producer_cpu_ns'):
            a=[p['baseline'][field] for p in row['pairs']];b=[p['candidate'][field] for p in row['pairs']]
            s=row['stats'][field]
            for lane,vals in [('baseline',a),('candidate',b)]:
                for label,p in [('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)]:assert s[lane][label]==q(vals,p)
            assert s['paired_median_reduction']==statistics.median(1-y/x for x,y in zip(a,b))
            assert s['p95_change']==q(b,.95)/q(a,.95)-1
a,b=reports
rows=[]
for x,y in zip(a['records'],b['records']):
    rows.append({'precision':x['precision'],'id':x['id'],'full_median_reduction':[r['stats']['elapsed_ns']['paired_median_reduction'] for r in (x,y)],'full_p95_change':[r['stats']['elapsed_ns']['p95_change'] for r in (x,y)],'producer_median_reduction':[r['stats']['producer_ns']['paired_median_reduction'] for r in (x,y)]})
assert not any(min(r['full_median_reduction'])>=.05 for r in rows)
assert not any(min(r['full_p95_change'])>.05 or max(r['full_median_reduction'])<-.05 for r in rows)
subprocess.run(['git','diff','--exit-code','06d1167042500e537c9628a736c3c391b18dddd1','--','cpp','src','tests','tools','CMakeLists.txt'],cwd=ROOT,check=True)
out={'decision':'rejected: no repeatable material full-roundtrip gain','scope':'separate native proof; historical paired archive adapter only accepts original frozen Python driver, not this schema','profile_cases':66,'proof_limit_comparisons':330,'normalization_comparisons':1028,'timed_sample_rows':66*30*2*2,'first_warmup_rows':66*4*2*2,'repeated_full_median_gain_cases':0,'repeated_full_median_regression_cases':0,'repeated_full_p95_regression_cases':0,'launcher_exits':exits,'archives':archives,'rows':rows,'artifact_hashes':{p.name:digest(p) for p in sorted(D.glob('r37-1735-*')) if p.is_file() and not p.name.endswith(('-evidence-map.json','-audit.log','-audit.launcher.json','-audit-recovery.log','-audit-recovery.launcher.json'))}}
with (D/'r37-1735-evidence-map.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
print('R37 audit passed: 2 lossless reports, 7920 measured rows, 1056 first/warmup rows; all source and proof hashes checked; no repeated material gain')
