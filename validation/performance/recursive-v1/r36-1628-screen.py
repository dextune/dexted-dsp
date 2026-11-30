"""Frozen finite arithmetic/fixture screen, not a benchmark."""
import datetime, hashlib, importlib.util, json, os, pathlib, platform, random, resource, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
DRIVER=ROOT/'tools/benchmark_recursive_optimization.py'
SUPPLEMENT=ROOT/'tools/benchmark_recursive_supplement.py'
KERNEL=HERE/'r36-1628-raw.py'
OUT=HERE/'r36-1628-screen.json'
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def child(name):
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    sys.path.insert(0,str(ROOT/'src'))
    from dexted_dsp.experimental import matrix_quotient as mq, matrix_tail as mt, _matrix_exact as exact
    from dexted_dsp.experimental import prepare_quotient_verifier,verify_quotient_matrix_certificate
    k=load('r36raw',KERNEL)
    b=load('bench',DRIVER)
    if name=='synthetic':
        rng=random.Random(202611301628)
        matrices=[]
        for n in range(1,5):
            for j in range(16):
                matrix=tuple(tuple((rng.randint(-2**(j+1),2**(j+1)),rng.randint(-2**(j+1),2**(j+1)),rng.randint(1,2**(j+1))) for _ in range(n)) for _ in range(n))
                matrices.append((f'n{n}-seed{j}',matrix))
            matrices.append((f'n{n}-zero',tuple(tuple((0,0,1) for _ in range(n)) for _ in range(n))))
            # Unreduced large common factors, and cancellation/signed components.
            f=2**1024
            matrices.append((f'n{n}-extreme',tuple(tuple(((-1)**(i+j)*f,(-1)**j*f,f*3) for j in range(n)) for i in range(n))))
        caps=(1,2,4,8,16,32,64,128,256,1024,32768)
        old=exact.MAX_BITS
        def outcome(fn):
            try:
                v=fn();return {'value':[str(v.numerator),str(v.denominator)]}
            except Exception as e:return {'error':type(e).__name__,'message':str(e)}
        try:
            for label,m in matrices:
                for cap in caps:
                    exact.MAX_BITS=cap
                    k.COUNTS.clear()
                    a=outcome(lambda:mt._norm_upper(k.materialize(m)))
                    def proposed():
                        for row in m:
                            for r,i,d in row:k.check_components(r,i,d)
                        return k.raw_norm(m)
                    c=outcome(proposed)
                    print(json.dumps({'id':label,'cap':cap,'baseline':a,'candidate':c,'equal':a==c,'counts':dict(k.COUNTS)}),flush=True)
        finally:exact.MAX_BITS=old
        return 0
    if name=='supplement':
        s=load('supplement',SUPPLEMENT);b=s.bench
    corpus=b.corpus()
    for spec in b.specifications('matrix'):
        a,polys,d=corpus[spec['case']]
        k.COUNTS.clear()
        rows=[]
        try:
            # Preparation is fresh on both sides; no shared producer witness.
            mq._certify=k.LITERAL_CERTIFY
            p0=mq.prepare_quotient_matrix(a,d) if spec['mode']=='prepared' else None
            mq._certify=k.candidate_certify
            p1=mq.prepare_quotient_matrix(a,d) if spec['mode']=='prepared' else None
            ver0=ver1=None
            for i,p in enumerate(polys[:spec['batch_size']]):
                mq._certify=k.LITERAL_CERTIFY
                x=p0.bound(p) if p0 else mq.bound_quotient_matrix_polynomial(a,p)
                mq._certify=k.candidate_certify
                y=p1.bound(p) if p1 else mq.bound_quotient_matrix_polynomial(a,p)
                mq._certify=k.LITERAL_CERTIFY
                w0=b.canonical(x);w1=b.canonical(y)
                x=json.loads(w0);y=json.loads(w1)
                if p0:
                    if ver0 is None:ver0=prepare_quotient_verifier(a,x,d)
                    if ver1 is None:ver1=prepare_quotient_verifier(a,y,d)
                    ok0=ver0.verify(x,p);ok1=ver1.verify(y,p)
                else:
                    ok0=verify_quotient_matrix_certificate(x,a,p)
                    ok1=verify_quotient_matrix_certificate(y,a,p)
                row={'i':i,'baseline_sha':b.digest(w0.encode()),'candidate_sha':b.digest(w1.encode()),'equal':w0==w1,'baseline_valid':ok0,'candidate_valid':ok1,'baseline_status':x['status'],'candidate_status':y['status']}
                if w0!=w1:row.update(baseline_wire=w0,candidate_wire=w1)
                rows.append(row)
        except Exception as e:
            rows.append({'error':repr(e),'equal':False})
        finally:mq._certify=k.LITERAL_CERTIFY
        print(json.dumps({'spec':spec,'rows':rows,'counts':dict(k.COUNTS),'equal':len(rows)==spec['batch_size'] and all(r['equal'] and r.get('baseline_valid') and r.get('candidate_valid') for r in rows)}),flush=True)
    return 0
def main():
    b=load('bench',DRIVER)
    before=b.source_identity(ROOT)
    report={'schema':'dexted-dsp/r36-raw-quotient-screen/v1','scope':'standalone native Python protocol arithmetic; no timing or production admission','started_at':stamp(),'python':sys.version,'platform':platform.platform(),'cpu':0,'source_before':before,'hashes':{str(p.relative_to(ROOT)):sha(p) for p in [DRIVER,SUPPLEMENT,KERNEL,pathlib.Path(__file__),ROOT/b.FIXTURE]},'workers':[],'records':{},'failures':[]}
    with OUT.open('x') as f:json.dump(report,f)
    def save():OUT.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONHASHSEED':'0'}
    for name in ('original','supplement','synthetic'):
        cmd=[sys.executable,str(pathlib.Path(__file__)),'--child',name]
        log=HERE/('r36-1628-screen-'+name+'.stderr.txt')
        records=[]
        with log.open('x') as f:
            p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=f,text=True,env=env)
            for line in p.stdout:
                try:records.append(json.loads(line))
                except Exception as e:report['failures'].append({'worker':name,'line':line,'error':repr(e)})
            p.wait()
        report['workers'].append({'name':name,'argv':cmd,'actual_exit':p.returncode,'stderr_sha256':sha(log)})
        report['records'][name]=records;save()
    report['source_after']=b.source_identity(ROOT)
    report['completed_at']=stamp()
    expected={'original':18,'supplement':36,'synthetic':792}
    report['passed']=(not report['failures'] and all(w['actual_exit']==0 for w in report['workers']) and all(len(report['records'][n])==v and all(r['equal'] for r in report['records'][n]) for n,v in expected.items()) and before['source_sha256']==report['source_after']['source_sha256'])
    save();print(json.dumps({'passed':report['passed'],'groups':{n:len(v) for n,v in report['records'].items()},'mismatches':{n:sum(not r['equal'] for r in v) for n,v in report['records'].items()}}))
    return 0 if report['passed'] else 1
if __name__=='__main__':
    sys.exit(child(sys.argv[2]) if len(sys.argv)>1 and sys.argv[1]=='--child' else main())
