import datetime,hashlib,json,os,platform,resource,select,statistics,subprocess,sys,time
from pathlib import Path
from dexted_dsp import Biquad,parse_certificate_json,verify_cascade
from dexted_dsp.native import NativeCascade,NativeCascadeVerifier
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
CAND=ROOT.with_name(ROOT.name+'-candidate')
FIX=D/'r39-1919-profile.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def library(root):return Path('/home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so') if root==ROOT else root/'_build/native/libdexted_dsp.so'
def identity(root):
    files=subprocess.check_output(['git','-C',str(root),'ls-files','-z','cpp','src','tests','CMakeLists.txt']).decode().split('\0')
    return dict(commit=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),files={p:sha(root/p) for p in files if p},library=sha(library(root)))
def quantiles(a):
    a=sorted(a)
    def q(p):
        pos=(len(a)-1)*p;i=int(pos)
        return (a[i]+(pos-i)*(a[min(i+1,len(a)-1)]-a[i]))/1e6
    return dict(p50_ms=q(.5),p95_ms=q(.95),p99_ms=q(.99))
def worker(root):
    records=json.loads(FIX.read_text())['records']
    for line in sys.stdin:
        try:
            i=json.loads(line);f=records[i]['input'];p=f['precision'];g=float.fromhex(f['gamma'])
            start=time.perf_counter_ns();cpu=time.process_time_ns()
            rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row],precision=p) for row in f['rows'])
            payload=NativeCascade(library(ROOT),precision=p).certify_bytes(rows,g)
            producer_ns=time.perf_counter_ns()-start
            producer_cpu_ns=time.process_time_ns()-cpu
            proof=parse_certificate_json(payload)
            nt=time.perf_counter_ns();nc=time.process_time_ns()
            native=NativeCascadeVerifier(library(root),precision=p).verify(proof,rows,g)
            native_ns=time.perf_counter_ns()-nt;native_cpu_ns=time.process_time_ns()-nc
            pt=time.perf_counter_ns();pc=time.process_time_ns()
            python=verify_cascade(proof,rows,g)
            python_ns=time.perf_counter_ns()-pt;python_cpu_ns=time.process_time_ns()-pc
            elapsed=time.perf_counter_ns()-start;cpu_ns=time.process_time_ns()-cpu
            result=dict(elapsed_ns=elapsed,cpu_ns=cpu_ns,producer_ns=producer_ns,producer_cpu_ns=producer_cpu_ns,native_ns=native_ns,native_cpu_ns=native_cpu_ns,python_ns=python_ns,python_cpu_ns=python_cpu_ns,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,proof_sha256=hashlib.sha256(payload).hexdigest(),proof_bytes=len(payload),match=native==python==proof['certified'],status=proof['status'])
            if not result['match'] or result['proof_sha256']!=records[i]['proof_sha256']:result['payload']=payload.decode()
        except Exception as e:result=dict(error=repr(e))
        print(json.dumps(result,separators=(',',':')),flush=True)
def main(tag):
    assert tag in ('pair-a','pair-b')
    out=D/f'r39-1919-{tag}.json'
    assert not out.exists() and not out.with_suffix('.json.gz').exists()
    records=json.loads(FIX.read_text())['records']
    roots={'baseline':ROOT,'candidate':CAND}
    report=dict(schema='dexted-dsp/r39-native-proof-paired/v1',scope='unchanged native producer canonical bytes plus lane native verifier and unchanged independent Python consumption',started_at=stamp(),argv=sys.argv,python=sys.version,platform=platform.platform(),cpu=sorted(os.sched_getaffinity(0)),load_before=os.getloadavg(),driver_sha256=sha(__file__),fixture_sha256=sha(FIX),sources_before={k:identity(v) for k,v in roots.items()},records=[],failures=[],workers={})
    procs={};logs={}
    def save():
        tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(report,separators=(',',':'))+'\n');os.replace(tmp,out)
    with out.open('x') as f:f.write('{}\n')
    try:
        for lane,root in roots.items():
            logs[lane]=(D/f'r39-1919-{tag}.{lane}.stderr.txt').open('x')
            cmd=[sys.executable,str(Path(__file__).resolve()),'--worker',str(root)]
            procs[lane]=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=logs[lane],text=True,bufsize=1)
            report['workers'][lane]={'argv':cmd}
        for i,fixture in enumerate(records):
            row=dict(index=i,precision=fixture['input']['precision'],id=fixture['input']['id'],first={},warmups=[],pairs=[])
            report['records'].append(row)
            def call(lane):
                proc=procs[lane]
                proc.stdin.write(str(i)+'\n');proc.stdin.flush()
                if not select.select([proc.stdout],[],[],240)[0]:raise TimeoutError(lane)
                line=proc.stdout.readline()
                if not line:raise RuntimeError('closed worker '+lane)
                val=json.loads(line)
                if val.get('match') is not True or val.get('proof_sha256')!=fixture['proof_sha256']:
                    report['failures'].append(dict(index=i,lane=lane,response=val))
                return val
            for trial in range(34):
                order=list(roots)
                if (trial+(tag=='pair-b'))%2:order.reverse()
                vals={lane:call(lane) for lane in order}
                if trial==0:row['first']=dict(order=order,**vals)
                elif trial<=3:row['warmups'].append(dict(order=order,**vals))
                else:row['pairs'].append(dict(order=order,index=trial-4,**vals))
            row['stats']={}
            if not any('error' in p[lane] for p in row['pairs'] for lane in roots):
                for field in ('elapsed_ns','cpu_ns','producer_ns','producer_cpu_ns','native_ns','native_cpu_ns','python_ns','python_cpu_ns'):
                    a=[p['baseline'][field] for p in row['pairs']];b=[p['candidate'][field] for p in row['pairs']]
                    row['stats'][field]=dict(baseline=quantiles(a),candidate=quantiles(b),paired_median_reduction=statistics.median(1-y/x for x,y in zip(a,b)),p95_change=quantiles(b)['p95_ms']/quantiles(a)['p95_ms']-1)
            save()
            print(i,row['id'],row['stats'].get('elapsed_ns'),flush=True)
    except Exception as e:report['failures'].append(dict(error=repr(e)))
    finally:
        for lane,p in procs.items():
            if p.poll() is None:
                p.stdin.close()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            report['workers'][lane]['exit_status']=p.returncode
            logs[lane].close()
            report['workers'][lane]['stderr_sha256']=sha(logs[lane].name)
        report['completed_at']=stamp();report['load_after']=os.getloadavg()
        report['driver_sha256_after']=sha(__file__);report['fixture_sha256_after']=sha(FIX)
        report['sources_after']={k:identity(v) for k,v in roots.items()}
        report['passed']=not report['failures'] and len(report['records'])==len(records) and all(len(r['pairs'])==30 for r in report['records']) and all(w['exit_status']==0 for w in report['workers'].values()) and report['sources_before']==report['sources_after'] and report['driver_sha256']==report['driver_sha256_after'] and report['fixture_sha256']==report['fixture_sha256_after']
        save()
    return int(not report['passed'])
if __name__=='__main__':
    if sys.argv[1]=='--worker':worker(Path(sys.argv[2]))
    else:sys.exit(main(sys.argv[1]))
