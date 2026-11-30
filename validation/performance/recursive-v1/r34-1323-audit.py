"""Independent post-run audit; no timed experiments or candidate imports."""
import gzip, hashlib, json, math, pathlib, statistics, subprocess
H=pathlib.Path(__file__).resolve().parent
BASE=H.parents[2]
CAND=BASE.with_name(BASE.name+'-candidate')
P='r34-1323-'
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(p.read_bytes())
def load(name): return json.loads((H/(P+name)).read_bytes())
def receipt(tag):
    r=load(tag+'.launcher.json')
    assert r['exit_status']==0 and r['status']=='finished'
    assert r['log_sha256']==digest(H/(P+tag+'.log'))
    assert r['wrapper_sha256_before']==r['wrapper_sha256_after']==digest(BASE/'tools/launch_recursive_benchmark.py')
    return r
def checkclose(a,b):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12),(a,b)
def q(xs,p):
    lo,frac=divmod((len(xs)-1)*p,1)
    a=sorted(xs);i=int(lo)
    return ((1-frac)*a[i]+frac*a[min(i+1,len(a)-1)])/1e6
def ident(root,record):
    assert subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==record['git']
    assert all(digest(root/p)==v for p,v in record['files'].items())
    assert digest(root/'_build/native/libdexted_dsp.so')==record['library_sha256']
    paths=subprocess.check_output(['git','-C',str(root),'ls-files','-z','cpp','src','tests','CMakeLists.txt']).decode().split('\0')
    assert set(record['files'])==set(filter(None,paths))
fixfile=H/(P+'native-profile.json.gz')
fix=json.loads(gzip.decompress(fixfile.read_bytes()))
assert fix['passed'] and len(fix['records'])==18
assert all(r['oracle_statuses']==r['statuses']==r['diagnostic_statuses'] and not r['mismatch_indices'] for r in fix['records'])
runs=[];raws={};sample_count=0
for tag in ('pair-a','pair-b'):
    raw=gzip.decompress((H/(P+tag+'.json.gz')).read_bytes())
    assert raw==(H/(P+tag+'.json')).read_bytes()
    raws[tag]={'raw_sha256':sha(raw),'raw_bytes':len(raw),'gzip_sha256':digest(H/(P+tag+'.json.gz'))}
    assert load(tag+'.log')['raw_sha256']==sha(raw)
    receipt(tag)
    d=json.loads(raw);runs.append(d)
    assert d['passed'] and not d['failures'] and d['cpu']==[0]
    assert d['driver_sha256']==d['driver_sha256_after']==digest(H/(P+'paired.py'))
    assert d['fixture_archive_sha256']==d['fixture_archive_sha256_after']==digest(fixfile)
    assert d['sources_before']==d['sources_after']
    for lane,root in [('baseline',BASE),('candidate',CAND)]:
        ident(root,d['sources_before'][lane])
        w=d['workers'][lane];assert w['actual_exit']==0 and w['stderr_sha256']==digest(H/w['stderr'])
    assert len(d['records'])==54
    for i,r in enumerate(d['records']):
        f=fix['records'][i//3];n=(1,32,4096)[i%3]
        assert (r['case_index'],r['count'],r['precision'],r['group'],r['gamma_hex'])==(i//3,n,f['precision'],f['group'],f['gamma_hex'])
        expected=json.dumps(f['oracle_statuses'][:n],separators=(',',':')).encode()
        h=sha(expected);prefix=sha(b''.join(bytes.fromhex(x) for x in f['fixture_bits'][:n*5]))
        assert len(r['warmups'])==3 and len(r['pairs'])==30
        for j,p in enumerate(r['pairs']):
            assert p['index']==j and p['order']==(['baseline','candidate'] if j%2==0 else ['candidate','baseline'])
        for lane in ('baseline','candidate'):
            assert r['configured'][lane]=={'configured':True,'fixture_prefix_sha256':prefix,'status_sha256':h}
            for s in [r['first'],*r['warmups'],*r['pairs']]:
                a=s[lane];sample_count+=1
                assert a['match'] is True and a['status_sha256']==h and a['status_bytes']==len(expected)
                assert all(a[k]>0 for k in ('elapsed_ns','cpu_ns','kernel_ns','kernel_cpu_ns','peak_rss_kib'))
                assert a['kernel_ns']<=a['elapsed_ns'] and a['kernel_cpu_ns']<=a['cpu_ns']
            assert r['max_rss_kib'][lane]==max(p[lane]['peak_rss_kib'] for p in r['pairs'])
        for field in ('elapsed_ns','cpu_ns','kernel_ns','kernel_cpu_ns'):
            a=[p['baseline'][field] for p in r['pairs']];b=[p['candidate'][field] for p in r['pairs']]
            s=r['stats'][field]
            for lane,ls in [('baseline',a),('candidate',b)]:
                for pp in (50,95,99): checkclose(q(ls,pp/100),s[lane][f'p{pp}_ms'])
            checkclose(statistics.median(100*(1-y/x) for x,y in zip(a,b)),s['paired_median_reduction_pct'])
            checkclose(100*(q(b,.95)/q(a,.95)-1),s['p95_increase_pct'])
assert sample_count==7344
assert runs[0]['sources_before']==runs[1]['sources_before']
for tag in ('setup','compile-paths','native-profile','candidate-build','exact-gate','fault','python-gate'): receipt(tag)
assert subprocess.check_output(['git','-C',str(CAND),'diff','6d04ab87dc196d49d1dc41497bbcd2df20240c93','HEAD'])==(H/(P+'v1.patch')).read_bytes()
for line in (H/(P+'v1.sha256')).read_text().splitlines():
    h,p=line.split(maxsplit=1);assert digest(CAND/p)==h
cases=[]
for a,b in zip(*[d['records'] for d in runs]):
    case={k:a[k] for k in ('case_index','precision','group','gamma_hex','count')}
    case['elapsed_reduction_pct']=[x['stats']['elapsed_ns']['paired_median_reduction_pct'] for x in (a,b)]
    case['elapsed_p95_increase_pct']=[x['stats']['elapsed_ns']['p95_increase_pct'] for x in (a,b)]
    case['kernel_reduction_pct']=[x['stats']['kernel_ns']['paired_median_reduction_pct'] for x in (a,b)]
    cases.append(case)
gains=[c for c in cases if min(c['elapsed_reduction_pct'])>=5]
regressions=[c for c in cases if min(c['elapsed_p95_increase_pct'])>5]
report={'schema':'dexted-dsp/r34-native-decision/v1','decision':'rejected','reason':'Repeated protected full status-roundtrip p95 >5%; ordinary gamma kernel regressions; no additional timing authorized','scope':'native C ABI predicate status transport only; not canonical proof or audio performance','baseline':runs[0]['sources_before']['baseline']['git'],'candidate':runs[0]['sources_before']['candidate']['git'],'raw_archives':raws,'logical_cases':54,'report_case_observations':108,'paired_sample_rows':6480,'all_sample_rows':sample_count,'repeated_gains':gains,'repeated_protected_p95_regressions':regressions,'cases':cases,'validation_limits':['candidate Python 3.10/3.13 and candidate CI not run after rejection','original frozen proof benchmark not rerun; separate diagnostic only','fault injection finite, not general allocation equivalence']}
assert len(gains)==12 and len(regressions)==3
out=H/(P+'decision.json')
with out.open('x') as f: json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({k:report[k] for k in ('decision','all_sample_rows','repeated_gains','repeated_protected_p95_regressions','raw_archives')},indent=2))
