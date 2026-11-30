"""Independent raw-super dependency review of frozen 2299033 admission."""
import _abc,datetime,fractions,hashlib,importlib.util,json,numbers,os,pathlib,platform,resource,subprocess,sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'src'))
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
gate=load('gate',HERE/'r35b-1522-admission.py')
prs=load('prs',HERE/'r35-1420-prs.py')
F=fractions.Fraction
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def child(mode,case,reference):
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    from dexted_dsp import verify_hybrid as checker
    p=[F(1,16),F(-1,2),F(1)]
    b=checker._Budget(262144,100000)
    isinstance(F(1),numbers.Rational);isinstance(1,numbers.Rational);isinstance(object(),numbers.Rational)
    trace=[]
    if case!='clean':
        def inherited_new(cls,*args,**kwargs):
            trace.append('Rational.__new__')
            if case=='raise':raise ArithmeticError('inherited constructor hook')
            return object.__new__(cls)
        numbers.Rational.__new__=staticmethod(inherited_new)
    before=gate.cache_state()
    decision=None
    try:
        if mode=='candidate':
            ok,reason,mismatches,result=gate.dispatch(checker,checker._sturm,prs.kernel,reference,p,b)
            decision={'admitted':ok,'reason':reason,'mismatches':mismatches}
            if ok:
                b.charge(result['work']);claim=result['claim']
            else:claim=checker._sturm(p,b)
        else:claim=checker._sturm(p,b)
        observed={'kind':'value','claim':claim,'remaining':b.remaining}
    except Exception as exc:
        observed={'kind':'error','type':type(exc).__name__,'message':str(exc),'remaining':b.remaining}
    return {'observed':observed,'trace':trace,'cache_before':before,
            'cache_after':gate.cache_state(),'decision':decision}
def main():
    driver=load('driver',ROOT/'tools/benchmark_recursive_optimization.py')
    initial=HERE/'r35b-1522-screen.json'
    reference=json.loads(initial.read_text())['reference']
    out=HERE/'r35b-1522-review.json'
    report={'schema':'dexted-dsp/r35b-super-resolution-review/v1','started_at':stamp(),
            'python':sys.version,'platform':platform.platform(),'cpu':0,
            'source_before':driver.source_identity(ROOT),
            'hashes':{str(p.relative_to(ROOT)):sha(p) for p in
                (ROOT/'tools/benchmark_recursive_optimization.py',ROOT/driver.FIXTURE,
                 initial,HERE/'r35b-1522-admission.py',HERE/'r35-1420-prs.py',pathlib.Path(__file__))},
            'rows':[],'workers':[],'failures':[]}
    with out.open('x') as f:json.dump(report,f)
    def save():out.write_text(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n')
    for case in ('clean','forward','raise'):
        results={}
        for mode in ('literal','candidate'):
            cmd=[sys.executable,'-I','-S',str(pathlib.Path(__file__)),'--child',mode,case,json.dumps(reference)]
            cp=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
            report['workers'].append({'case':case,'mode':mode,'argv':cmd,'exit_status':cp.returncode,
                                      'stdout':cp.stdout,'stderr':cp.stderr})
            if cp.returncode:report['failures'].append({'case':case,'mode':mode,'reason':'child-exit'})
            else:results[mode]=json.loads(cp.stdout)
            save()
        equal=len(results)==2 and all(results['literal'][k]==results['candidate'][k]
                         for k in ('observed','trace','cache_before','cache_after'))
        report['rows'].append({'case':case,'equal':equal,**results})
        if not equal:report['failures'].append({'case':case,'reason':'observation-mismatch'})
        save()
    report['source_after']=driver.source_identity(ROOT);report['completed_at']=stamp()
    report['passed']=not report['failures'] and report['source_before']['source_sha256']==report['source_after']['source_sha256']
    save();print(json.dumps({'passed':report['passed'],'rows':len(report['rows']),'failures':report['failures']}))
    return 0 if report['passed'] else 1
if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(child(sys.argv[2],sys.argv[3],json.loads(sys.argv[4]))))
    else:sys.exit(main())
