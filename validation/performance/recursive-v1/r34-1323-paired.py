"""Separate native status roundtrip, frozen input from R34 diagnostic.

No change to recursive proof drivers. One lane at a time, fresh packing,
canonical status encoding/decoding, independent precomputed Fraction statuses.
"""
import ctypes as C
import datetime, gzip, hashlib, json, math, os, pathlib, platform, resource, statistics, subprocess, sys, time
H=pathlib.Path(__file__).resolve().parent
BASE=H.parents[2]
CAND=BASE.with_name(BASE.name+'-candidate')
FIX=H/'r34-1323-native-profile.json.gz'
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def identity(root):
    tracked=subprocess.check_output(['git','-C',str(root),'ls-files','-z','cpp','src','tests','CMakeLists.txt']).decode().split('\0')
    return {'git':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),
        'files':{p:digest(root/p) for p in tracked if p},
        'library_sha256':digest(root/'_build/native/libdexted_dsp.so')}
def worker(root):
    os.sched_setaffinity(0,{0})
    records=json.load(gzip.open(FIX))['records']
    lib=C.CDLL(str(root/'_build/native/libdexted_dsp.so'))
    functions={}
    for prec,typ in [('f32',C.c_float),('f64',C.c_double)]:
        fn=getattr(lib,'dexted_dsp_batch_'+prec)
        fn.argtypes=[C.POINTER(typ),C.c_size_t,C.c_double,C.POINTER(C.c_int)]
        fn.restype=None;functions[prec]=(typ,fn)
    config=None
    for line in sys.stdin:
        try:
            req=json.loads(line)
            if req['action']=='configure':
                rec=records[req['index']];n=req['n']
                typ,fn=functions[rec['precision']]
                raw=b''.join(bytes.fromhex(x) for x in rec['fixture_bits'][:n*5])
                oracle=rec['oracle_statuses'][:n]
                gamma=float.fromhex(rec['gamma_hex'])
                config=typ,fn,raw,n,oracle,gamma
                result={'configured':True,'fixture_prefix_sha256':sha(raw),'status_sha256':sha(canon(oracle))}
            elif req['action']=='batch':
                typ,fn,raw,n,oracle,gamma=config
                start=time.perf_counter_ns();cpu0=time.process_time_ns()
                buf=(typ*(n*5)).from_buffer_copy(raw)
                out=(C.c_int*n)()
                kernel_start=time.perf_counter_ns();kernel_cpu=time.process_time_ns()
                fn(buf,n,gamma,out)
                kernel_ns=time.perf_counter_ns()-kernel_start
                kernel_cpu_ns=time.process_time_ns()-kernel_cpu
                wire=canon(list(out))
                decoded=json.loads(wire)
                match=decoded==oracle
                elapsed=time.perf_counter_ns()-start;cpu=time.process_time_ns()-cpu0
                result={'elapsed_ns':elapsed,'cpu_ns':cpu,'kernel_ns':kernel_ns,'kernel_cpu_ns':kernel_cpu_ns,
                        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        'status_sha256':sha(wire),'status_bytes':len(wire),'match':match}
                if not match:result['statuses']=decoded
            else:raise ValueError(req)
        except Exception as e:result={'error':repr(e)}
        print(canon(result).decode(),flush=True)
    return 0
def request(p,x):
    p.stdin.write(canon(x).decode()+'\n');p.stdin.flush()
    line=p.stdout.readline()
    if not line:raise RuntimeError('worker pipe closed')
    return json.loads(line)
def quantiles(xs):
    a=sorted(xs)
    def q(p):
        pos=(len(a)-1)*p;i=int(pos)
        return (a[i]+(pos-i)*(a[min(i+1,len(a)-1)]-a[i]))/1e6
    return {'p50_ms':q(.5),'p95_ms':q(.95),'p99_ms':q(.99)}
def main(tag):
    os.sched_setaffinity(0,{0})
    out=H/f'r34-1323-{tag}.json'
    assert not out.exists() and not out.with_suffix('.json.gz').exists()
    roots={'baseline':BASE,'candidate':CAND}
    recs=json.load(gzip.open(FIX))['records']
    report={'schema':'dexted-dsp/r34-native-paired/v1','scope':'native predicate-only status roundtrip; not canonical proof benchmark',
        'started_at':stamp(),'argv':sys.argv,'python':sys.version,'platform':platform.platform(),
        'cpu':list(os.sched_getaffinity(0)),'load_before':os.getloadavg(),'driver_sha256':digest(pathlib.Path(__file__)),
        'fixture_archive_sha256':digest(FIX),'sources_before':{k:identity(v) for k,v in roots.items()},
        'records':[],'failures':[],'workers':{}}
    def save():
        tmp=out.with_suffix('.tmp')
        tmp.write_bytes(canon(report));os.replace(tmp,out)
    with out.open('x') as f:f.write('{}')
    save()
    procs={};logs={}
    try:
        for lane,root in roots.items():
            log=H/f'r34-1323-{tag}.{lane}.stderr.txt'
            logs[lane]=log.open('x')
            cmd=[sys.executable,str(pathlib.Path(__file__)),'--worker',str(root)]
            env={**os.environ,'PYTHONHASHSEED':'0','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
            procs[lane]=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=logs[lane],text=True,bufsize=1,env=env)
            report['workers'][lane]={'argv':cmd,'stderr':log.name}
        for idx,fixture in enumerate(recs):
            for n in (1,32,4096):
                row={'case_index':idx,'precision':fixture['precision'],'group':fixture['group'],'gamma_hex':fixture['gamma_hex'],'count':n,'configured':{},'first':{},'warmups':[],'pairs':[]}
                report['records'].append(row)
                for lane,p in procs.items():
                    row['configured'][lane]=request(p,{'action':'configure','index':idx,'n':n})
                expected=sha(canon(fixture['oracle_statuses'][:n]))
                def batch(lane):
                    val=request(procs[lane],{'action':'batch'})
                    if 'error' in val or val.get('match') is not True or val.get('status_sha256')!=expected:
                        report['failures'].append({'case_index':idx,'count':n,'lane':lane,'response':val})
                    return val
                for lane in roots:row['first'][lane]=batch(lane)
                for i in range(3):row['warmups'].append({lane:batch(lane) for lane in roots})
                for i in range(30):
                    order=list(roots) if i%2==0 else list(reversed(roots))
                    row['pairs'].append({'index':i,'order':order,**{lane:batch(lane) for lane in order}})
                if not any('error' in p[lane] for p in row['pairs'] for lane in roots):
                    row['stats']={}
                    for field in ('elapsed_ns','cpu_ns','kernel_ns','kernel_cpu_ns'):
                        a=[p['baseline'][field] for p in row['pairs']]
                        b=[p['candidate'][field] for p in row['pairs']]
                        qa,qb=quantiles(a),quantiles(b)
                        row['stats'][field]={'baseline':qa,'candidate':qb,
                          'paired_median_reduction_pct':statistics.median((x-y)*100/x for x,y in zip(a,b)),
                          'p95_increase_pct':100*(qb['p95_ms']/qa['p95_ms']-1)}
                    row['max_rss_kib']={lane:max(p[lane]['peak_rss_kib'] for p in row['pairs']) for lane in roots}
                save()
    except Exception as e:
        report['failures'].append({'fatal':repr(e)})
    finally:
        for lane,p in procs.items():
            try:p.stdin.close()
            except BrokenPipeError:pass
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:p.kill();p.wait()
            logs[lane].close()
            report['workers'][lane].update(actual_exit=p.returncode,stderr_sha256=digest(H/report['workers'][lane]['stderr']))
        report['sources_after']={k:identity(v) for k,v in roots.items()}
        report['driver_sha256_after']=digest(pathlib.Path(__file__))
        report['fixture_archive_sha256_after']=digest(FIX)
        report['load_after']=os.getloadavg();report['completed_at']=stamp()
        report['passed']=not report['failures'] and len(report['records'])==54 and all(len(r['pairs'])==30 for r in report['records']) and all(w['actual_exit']==0 for w in report['workers'].values()) and report['sources_before']==report['sources_after'] and report['driver_sha256']==report['driver_sha256_after'] and report['fixture_archive_sha256']==report['fixture_archive_sha256_after']
        save()
        raw=out.read_bytes()
        with out.with_suffix('.json.gz').open('xb') as f:f.write(gzip.compress(raw,mtime=0))
        print(json.dumps({'passed':report['passed'],'records':len(report['records']),'failures':report['failures'],'raw_sha256':sha(raw)},indent=2))
    return int(not report['passed'])
if __name__=='__main__':
    if sys.argv[1]=='--worker':sys.exit(worker(pathlib.Path(sys.argv[2])))
    if sys.argv[1] not in ('pair-a','pair-b'):raise ValueError('only two predeclared comparisons')
    sys.exit(main(sys.argv[1]))
