import gzip,hashlib,json,statistics,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
ROOT=D.parents[2];CAND=ROOT.with_name(ROOT.name+'-candidate')
BASELIB=Path('/home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so')
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def load(name):return json.loads((D/name).read_text())
def q(xs,p):
    xs=sorted(xs);pos=(len(xs)-1)*p;i=int(pos)
    return (xs[i]+(pos-i)*(xs[min(i+1,len(xs)-1)]-xs[i]))/1e6
profile=load('r38-1822-profile.json')
phase=load('r38-1822-native-phase.json')
screen=load('r38-1822-screen.json')
assert profile['passed'] and len(profile['records'])==66 and all(r['equal'] for r in profile['records'])
assert profile['source_before']==profile['source_after'] and all(digest(ROOT/p)==h for p,h in profile['source_before'].items())
assert profile['fixture_sha256']==profile['fixture_after']==digest(D/'r37-1735-profile.json')
assert profile['driver_sha256']==profile['driver_after']==digest(D/'r38-1822-profile.py')
assert profile['library_sha256']==profile['library_after']==digest(BASELIB)
assert phase['passed'] and phase['child_exit']==0 and len(phase['records'])==66
assert len(screen['records'])==66 and all(r['equal'] for r in screen['records'])
assert sum(len(r['limits']) for r in screen['records'])==468
assert screen['fixture_sha256']==phase['fixture_sha256']==digest(D/'r38-1822-profile.json')
assert screen['phase_sha256']==digest(D/'r38-1822-native-phase.json')
assert screen['baseline_library_sha256']==digest(BASELIB)
assert screen['candidate_library_sha256']==digest(CAND/'_build/native/libdexted_dsp.so')
exact=(D/'r38-1822-exact-recovery.log').read_text().splitlines()
assert len(exact)==2693 and exact[-1]=='comparisons 2692 admitted 236 fallback 212 failures 0'
for i,line in enumerate(exact[:-1],1):
    label,j,n,cap,a,ua,b,ub=line.split()
    assert label=='case' and int(j)==i and a==b and ua==ub
initial=(D/'r38-1822-exact.log').read_text().splitlines()
assert len(initial)==709 and initial[-1]=='comparisons 2692 admitted 236 fallback 212 failures 708'
for l in initial[:-1]:
    label,n,cap,a,ua,b,ub=l.split()
    assert label=='mismatch' and a=='-1' and b=='-3' and ua==ub
exits={}
for p in sorted(D.glob('r38-1822-*.launcher.json')):
    if p.name=='r38-1822-audit.launcher.json':continue
    record=json.loads(p.read_text());log=p.with_name(p.name.replace('.launcher.json','.log'))
    assert record['status']=='finished' and record['log_sha256']==digest(log)
    exits[p.name]=record['exit_status']
assert exits['r38-1822-exact.launcher.json']==1 and all(v==0 for k,v in exits.items() if k!='r38-1822-exact.launcher.json')
reports=[];archives={}
for tag in ('pair-a','pair-b'):
    raw=D/f'r38-1822-{tag}.json';arc=raw.with_suffix('.json.gz')
    data=raw.read_bytes()
    with arc.open('xb') as f:f.write(gzip.compress(data,mtime=0))
    assert gzip.decompress(arc.read_bytes())==data
    archives[arc.name]={'raw_sha256':sha(data),'raw_bytes':len(data),'archive_sha256':digest(arc),'archive_bytes':arc.stat().st_size}
    report=json.loads(data);reports.append(report)
    assert report['passed'] and not report['failures'] and len(report['records'])==66
    assert report['sources_before']==report['sources_after']
    assert report['driver_sha256']==report['driver_sha256_after']==digest(D/'r38-1822-paired.py')
    assert report['fixture_sha256']==report['fixture_sha256_after']==digest(D/'r38-1822-profile.json')
    for lane,root,lib in (('baseline',ROOT,BASELIB),('candidate',CAND,CAND/'_build/native/libdexted_dsp.so')):
        w=report['workers'][lane];ident=report['sources_before'][lane]
        assert w['exit_status']==0 and w['stderr_sha256']==digest(D/f'r38-1822-{tag}.{lane}.stderr.txt')
        assert all(digest(root/p)==h for p,h in ident['files'].items())
        assert digest(lib)==ident['library']
    for i,row in enumerate(report['records']):
        assert row['index']==i and len(row['warmups'])==3 and len(row['pairs'])==30
        for trial,pair in enumerate([row['first'],*row['warmups'],*row['pairs']]):
            order=['baseline','candidate']
            if (trial+(tag=='pair-b'))%2:order.reverse()
            assert pair['order']==order
            for lane in ('baseline','candidate'):
                x=pair[lane];assert x['match'] and x['proof_sha256']==profile['records'][i]['proof_sha256']
                assert x['proof_bytes']==len(profile['records'][i]['proof'].encode()) and x['peak_rss_kib']>0
        for field in ('elapsed_ns','cpu_ns','producer_ns','producer_cpu_ns','native_ns','native_cpu_ns','python_ns','python_cpu_ns'):
            a=[p['baseline'][field] for p in row['pairs']];b=[p['candidate'][field] for p in row['pairs']]
            s=row['stats'][field]
            for lane,vals in [('baseline',a),('candidate',b)]:
                for label,p in [('p50_ms',.5),('p95_ms',.95),('p99_ms',.99)]:assert s[lane][label]==q(vals,p)
            assert s['paired_median_reduction']==statistics.median(1-y/x for x,y in zip(a,b))
            assert s['p95_change']==q(b,.95)/q(a,.95)-1
a,b=reports
rows=[]
for x,y in zip(a['records'],b['records']):
    rows.append({'precision':x['precision'],'id':x['id'],'full_median_reduction':[r['stats']['elapsed_ns']['paired_median_reduction'] for r in (x,y)],'full_p95_change':[r['stats']['elapsed_ns']['p95_change'] for r in (x,y)],'native_median_reduction':[r['stats']['native_ns']['paired_median_reduction'] for r in (x,y)]})
gain=[r for r in rows if min(r['full_median_reduction'])>=.05]
reg=[r for r in rows if max(r['full_median_reduction'])<-.05]
tail=[r for r in rows if min(r['full_p95_change'])>.05]
assert len(gain)==4 and len(reg)==0 and len(tail)==3
subprocess.run(['git','diff','--exit-code','df30b4c','--','cpp','src','tests','tools','CMakeLists.txt'],cwd=ROOT,check=True)
assert subprocess.check_output(['git','diff','HEAD^','HEAD'],cwd=CAND)==(D/'r38-1822-candidate.patch').read_bytes()
out={'decision':'rejected: repeated full-roundtrip p95 regression in 3 cases despite material dense gains','scope':'separate native proof roundtrip; original frozen Python archive adapter does not accept this schema; lossless native side ledger','profile_cases':66,'native_phase_cases':66,'proof_cases':66,'abi_cap_tamper_comparisons':468,'exact_comparisons':2692,'exact_initial_harness_failures':708,'timed_sample_rows':66*30*2*2,'first_warmup_rows':66*4*2*2,'repeated_full_median_gain_cases':gain,'repeated_full_median_regression_cases':reg,'repeated_full_p95_regression_cases':tail,'launcher_exits':exits,'archives':archives,'rows':rows,'artifact_hashes':{p.name:digest(p) for p in sorted(D.glob('r38-1822-*')) if p.is_file() and not p.name.endswith(('-evidence-map.json','-audit.log','-audit.launcher.json'))}}
with (D/'r38-1822-evidence-map.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
print('R38 audit passed: two lossless paired reports; 7920 measured rows; 1056 first/warmup rows; exact and ABI screens; 4 repeated material gains, 3 repeated tail regressions')
