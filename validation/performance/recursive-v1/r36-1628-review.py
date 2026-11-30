"""Independent cap and callback observations of frozen R36, no timing."""
import datetime, hashlib, importlib.util, json, os, pathlib, resource, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
KERNEL=HERE/'r36-1628-raw.py'
DRIVER=ROOT/'tools/benchmark_recursive_optimization.py'
SUP=ROOT/'tools/benchmark_recursive_supplement.py'
OUT=HERE/'r36-1628-review.json'
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def child(name,side):
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    sys.path.insert(0,str(ROOT/'src'))
    from dexted_dsp.experimental import matrix_quotient as mq, _matrix_exact as exact, matrix_disk as disk
    k=load('r36raw',KERNEL)
    b=load('bench',DRIVER)
    def inputs(a,p,prepared):
        am,binding=exact.matrix_input(a)
        raw,bb=exact._quotient_coefficient_input(p)
        assert type(raw) is exact._CoefficientRatios
        center,radius=mq._disk(am)
        scale,c,q=mq._characteristic(am,center)
        weights=mq._quotient_weights(scale,c,q,len(p)-1) if prepared else None
        witness=mq._prepared_witness(center,radius,scale,q) if prepared else None
        return mq._report(binding,bb),raw,center,radius,scale,c,q,weights,witness
    def outcome(fn,args):
        k.COUNTS.clear()
        try:
            w=b.canonical(fn(*args))
            result={'sha256':b.digest(w.encode()),'wire':w}
        except Exception as e:result={'error':type(e).__name__,'message':str(e)}
        return result,dict(k.COUNTS)
    if name=='caps':
        s=load('supplement',SUP)
        corpus=[(cohort+':'+label,a,ps[0]) for cohort,items in [('original',b.corpus()),('supplement',s.corpus())] for label,(a,ps,d) in items.items() if d>0]
        largest=float.fromhex('0x1.fffffffffffffp+1023')
        tiny=float.fromhex('0x0.0000000000001p-1022')
        corpus.extend((label,[[.25]],p) for label,p in [
            ('subnormal',[[[tiny]],[[tiny]]]),
            ('maximum',[[[largest]],[[largest]]]),
            ('cancellation',[[[.25]], [[-1.0]]]),
            ('zero',[[[0.]], [[-0.]]])])
        old=(disk.MAX_BITS,exact.MAX_BITS)
        caps=[(0,0),(1,1),(8,8),(32,32),(64,64),(128,128),(256,256),(1024,1024),(1075,1075),(32768,8),(8,32768),(32768,32768)]
        for label,a,p in corpus:
            for prepared in (False,True):
                args=inputs(a,p,prepared)
                for dc,ec in caps:
                    try:
                        disk.MAX_BITS,exact.MAX_BITS=dc,ec
                        x,_=outcome(k.LITERAL_CERTIFY,args)
                        y,counts=outcome(k.candidate_certify,args)
                    finally:disk.MAX_BITS,exact.MAX_BITS=old
                    equal=x==y
                    if equal and 'wire' in x:
                        x.pop('wire');y.pop('wire')
                    print(json.dumps({'id':label,'prepared':prepared,'disk_cap':dc,'exact_cap':ec,'baseline':x,'candidate':y,'counts':counts,'equal':equal}),flush=True)
        return 0
    # A 3x3 coefficient matrix is essential to exercise norm_squared.
    a=[[.25]]
    p=[[[.125,0,.25],[.5,.25,0],[0,.125,.375]],[[.25,.125,.5],[.125,0,.25],[.25,.375,.125]]]
    args=inputs(a,p,True)
    events=[]
    fn=k.LITERAL_CERTIFY if side=='baseline' else k.candidate_certify
    if name.startswith('bounded-'):
        old=exact.bounded
        def hook(v):
            events.append([str(v.numerator),str(v.denominator)])
            if name.endswith('raise'):raise exact.MatrixBudgetError('late bounded callback')
            return old(v)
        exact.bounded=hook
    elif name.startswith('norm-'):
        old=exact.Q.norm_squared
        def hook(v):
            events.append([str(v.real),str(v.imag)])
            if name.endswith('raise'):raise ArithmeticError('late norm callback')
            return old(v)
        exact.Q.norm_squared=hook
    result,counts=outcome(fn,args)
    print(json.dumps({'id':name,'side':side,'result':result,'events':events,'counts':counts}),flush=True)
    return 0
def main():
    b=load('bench',DRIVER)
    before=b.source_identity(ROOT)
    report={'schema':'dexted-dsp/r36-independent-review/v1','started_at':stamp(),'source_before':before,'hashes':{str(p.relative_to(ROOT)):sha(p) for p in [KERNEL,DRIVER,SUP,pathlib.Path(__file__),ROOT/b.FIXTURE]},'python':sys.version,'cpu':0,'workers':[],'caps':[],'callbacks':[],'failures':[]}
    with OUT.open('x') as f:json.dump(report,f)
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONHASHSEED':'0'}
    def run(name,side):
        cmd=[sys.executable,str(pathlib.Path(__file__)),'--child',name,side]
        err=HERE/f'r36-1628-review-{name}-{side}.stderr.txt'
        with err.open('x') as stderr:
            p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=stderr,text=True,env=env)
        report['workers'].append({'name':name,'side':side,'argv':cmd,'actual_exit':p.returncode,'stderr_sha256':sha(err)})
        rows=[]
        for line in p.stdout.splitlines():
            try:rows.append(json.loads(line))
            except Exception as e:report['failures'].append({'name':name,'line':line,'error':repr(e)})
        return rows
    report['caps']=run('caps','both')
    for name in ('clean','bounded-forward','bounded-raise','norm-forward','norm-raise'):
        x=run(name,'baseline');y=run(name,'candidate')
        equal=len(x)==len(y)==1 and x[0]['result']==y[0]['result'] and x[0]['events']==y[0]['events']
        report['callbacks'].append({'id':name,'baseline':x,'candidate':y,'equal':equal})
    report['source_after']=b.source_identity(ROOT)
    report['completed_at']=stamp()
    report['cap_passed']=len(report['caps'])==480 and all(r['equal'] for r in report['caps'])
    report['callback_passed']=all(r['equal'] for r in report['callbacks'])
    report['passed']=report['cap_passed'] and report['callback_passed'] and not report['failures'] and all(w['actual_exit']==0 for w in report['workers']) and before['source_sha256']==report['source_after']['source_sha256']
    OUT.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':report['passed'],'cap_passed':report['cap_passed'],'caps':len(report['caps']),'cap_mismatches':sum(not r['equal'] for r in report['caps']),'callbacks':{r['id']:r['equal'] for r in report['callbacks']},'actual_child_exits':[w['actual_exit'] for w in report['workers']]}))
    return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(child(sys.argv[2],sys.argv[3]) if len(sys.argv)>1 and sys.argv[1]=='--child' else main())
