"""Finite reference-attestation and literal/prototype compatibility screen.
Separate isolated processes, original canonical corpus, no paired timing.
"""
import abc
import _abc
import datetime
import fractions
import hashlib
import importlib.util
import json
import numbers
import operator
import os
import pathlib
import platform
import resource
import subprocess
import sys
import types

HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=HERE/'r35b-1522-screen.json'
sys.path.insert(0,str(ROOT/'src'))
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
gate=load('admission',HERE/'r35b-1522-admission.py')
prs=load('prs',HERE/'r35-1420-prs.py')
F=fractions.Fraction
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def setup():
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))

def child(mode,case,reference):
    setup()
    trace=[]
    if case=='preimport-code':
        def hook(a,b):
            raise ArithmeticError('preimport comparison hook')
        F.__lt__.__code__=hook.__code__
    from dexted_dsp import verify_hybrid as checker
    literal=checker._sturm
    if mode=='reference':
        return {'signature':gate.signature(checker,literal)}
    decisions=[]
    def run(p,b):
        if mode=='candidate':
            accepted,reason,mismatches,result=gate.dispatch(checker,literal,prs.kernel,reference,p,b)
            decisions.append({'admitted':accepted,'reason':reason,'mismatches':mismatches,
                              'work':result['work'] if accepted else None})
            if accepted:
                b.charge(result['work'])
                return result['claim']
        return literal(p,b)
    if case=='fixtures':
        driver=load('driver',ROOT/'tools/benchmark_recursive_optimization.py')
        from dexted_dsp import Biquad
        from dexted_dsp.hybrid import certify_hybrid_cascade
        records=[]
        if mode=='candidate': checker._sturm=run
        for spec in driver.specifications('hybrid'):
            c=spec['case']
            rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row]) for row in c['sections_hex'])
            gamma=float.fromhex(c['max_gain_hex'])
            wire=driver.canonical(certify_hybrid_cascade(rows,gamma,precision=c['precision']))
            data=json.loads(wire)
            verify=checker.verify_hybrid_cascade if data['certified'] else checker.verify_hybrid_rejection
            decisions.clear()
            valid=verify(data,rows,gamma,precision=c['precision'])
            records.append({'id':c['id'],'wire':wire,'proof_sha256':driver.digest(wire.encode()),
                            'valid':valid,'status':data['status'],'expected_status':c['expected'],
                            'decisions':decisions[:]})
        return {'fixtures':records}
    p=[F(1,16),F(-1,2),F(1)]
    if case=='endpoint-zero':p=[F(-1),F(1)]
    if case=='zero':p=[F(0)]
    bits,steps=262144,100000
    if case=='tight-bits':bits=4
    if case=='tight-work':steps=9
    if case=='exact-work':steps=60
    b=checker._Budget(bits,steps)
    # Explicit warming is done symmetrically before all mutation cases.
    # Cold cases reset only the Rational cache, not registrations.
    if case=='cold':
        _abc._reset_caches(numbers.Rational)
    else:
        isinstance(F(1),numbers.Rational)
        isinstance(1,numbers.Rational)
        # The negative cache version is updated through an unrelated miss.
        isinstance(object(),numbers.Rational)
    if case=='invalid-token':
        class Other(metaclass=abc.ABCMeta):pass
        class OtherImpl:pass
        Other.register(OtherImpl)
    if case=='postimport-code':
        def hook(a,b):raise ArithmeticError('postimport comparison hook')
        F.__lt__.__code__=hook.__code__
    if case=='forward-code':
        orig=types.FunctionType(F.__lt__.__code__,F.__lt__.__globals__,F.__lt__.__name__,
                                F.__lt__.__defaults__,F.__lt__.__closure__)
        fractions._r35b_saved_lt=orig
        fractions._r35b_trace=trace
        def hook(a,b):
            _r35b_trace.append('lt')
            return _r35b_saved_lt(a,b)
        F.__lt__.__code__=hook.__code__
    if case=='closure':
        # Mutate the captured monomorphic operator, not the slot's identity.
        def mul_hook(a,b):
            trace.append('mul-cell')
            raise ArithmeticError('closure hook')
        i=F.__mul__.__code__.co_freevars.index('monomorphic_operator')
        F.__mul__.__closure__[i].cell_contents=mul_hook
    if case=='operator':
        def lt(a,b):
            trace.append('operator.lt')
            raise ArithmeticError('operator hook')
        operator.lt=lt
    if case=='abc-hook':
        def subclasshook(cls,sub):
            trace.append('Rational.subclasshook')
            raise ArithmeticError('ABC hook')
        numbers.Rational.__subclasshook__=classmethod(subclasshook)
        _abc._reset_caches(numbers.Rational)
    if case=='budget-instance':
        original=b.multiply
        def multiply(a,c):
            trace.append('budget.multiply')
            return original(a,c)
        b.multiply=multiply
    if case=='foreign-math':
        original=fractions.math
        class Foreign(types.ModuleType):
            def __getattribute__(self,name):
                if name=='gcd':trace.append('foreign.gcd')
                return getattr(original,name)
        fractions.math=Foreign('foreign-math')
    before=gate.cache_state()
    try:
        claim=run(p,b)
        observed={'kind':'value','claim':claim,'remaining':b.remaining}
    except Exception as exc:
        observed={'kind':'error','type':type(exc).__name__,'message':str(exc),'remaining':b.remaining}
    after=gate.cache_state()
    return {'case':case,'observed':observed,'trace':trace,'cache_before':before,
            'cache_after':after,'decisions':decisions}

def main():
    driver=load('driver',ROOT/'tools/benchmark_recursive_optimization.py')
    report={'schema':'dexted-dsp/r35b-admission-screen/v1','started_at':stamp(),
            'source_before':driver.source_identity(ROOT),'python':sys.version,
            'platform':platform.platform(),'cpu':0,'load_before':os.getloadavg(),
            'hashes':{str(p.relative_to(ROOT)):sha(p) for p in
                (ROOT/'tools/benchmark_recursive_optimization.py',ROOT/driver.FIXTURE,
                 HERE/'r35b-1522-admission.py',HERE/'r35b-1522-screen.py',HERE/'r35-1420-prs.py')},
            'workers':[],'cases':[],'failures':[]}
    with OUT.open('x') as f:json.dump(report,f)
    def save():OUT.write_text(canonical(report)+'\n')
    def worker(mode,case,reference):
        cmd=[sys.executable,'-I','-S',str(pathlib.Path(__file__)),'--child',mode,case,canonical(reference)]
        cp=subprocess.run(cmd,capture_output=True,text=True,timeout=90,
                          env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1',
                               'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
        item={'mode':mode,'case':case,'argv':cmd,'exit_status':cp.returncode,
              'stdout':cp.stdout,'stderr':cp.stderr}
        report['workers'].append(item);save()
        if cp.returncode:
            report['failures'].append({'mode':mode,'case':case,'reason':'child-exit'});save()
            return None
        try:return json.loads(cp.stdout)
        except ValueError:
            report['failures'].append({'mode':mode,'case':case,'reason':'child-json'});save();return None
    ref=worker('reference','clean',{})
    if ref is not None:
        reference=ref['signature']
        report['reference']=reference
        for case in ('warm','cold','invalid-token','preimport-code','postimport-code','forward-code',
                     'closure','operator','abc-hook','budget-instance','foreign-math',
                     'tight-bits','tight-work','exact-work','endpoint-zero','zero','fixtures'):
            old=worker('literal',case,reference)
            new=worker('candidate',case,reference)
            equal=False
            if old is not None and new is not None:
                if case=='fixtures':
                    strip=lambda r:{k:v for k,v in r.items() if k!='decisions'}
                    equal=([strip(r) for r in old['fixtures']]==[strip(r) for r in new['fixtures']]
                           and len(old['fixtures'])==37 and all(r['valid'] and r['status']==r['expected_status'] for r in new['fixtures']))
                else:
                    equal=all(old[k]==new[k] for k in ('observed','trace','cache_before','cache_after'))
            report['cases'].append({'case':case,'equal':equal,'literal':old,'candidate':new})
            if not equal:report['failures'].append({'case':case,'reason':'observation-mismatch'})
            save()
    report['source_after']=driver.source_identity(ROOT)
    report['load_after']=os.getloadavg();report['completed_at']=stamp()
    report['passed']=not report['failures'] and len(report['cases'])==17 and report['source_before']['source_sha256']==report['source_after']['source_sha256']
    save()
    print(canonical({'passed':report['passed'],'cases':len(report['cases']),'workers':len(report['workers']),'failures':report['failures']}))
    return 0 if report['passed'] else 1

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--child':
        print(canonical(child(sys.argv[2],sys.argv[3],json.loads(sys.argv[4]))))
    else:
        sys.exit(main())
