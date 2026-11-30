"""Frozen one-pass correctness screen; no latency measurement or dispatch."""
import datetime,hashlib,importlib.util,json,os,pathlib,platform,random,sys,resource
from fractions import Fraction as F
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'src'))
from dexted_dsp import Biquad
from dexted_dsp import verify_hybrid as checker
from dexted_dsp.hybrid import certify_hybrid_cascade

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
driver=load('frozen_driver',ROOT/'tools/benchmark_recursive_optimization.py')
prs=load('signed_prs',HERE/'r35-1420-prs.py')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def literal(p,bits,steps):
    budget=checker._Budget(bits,steps)
    try:
        v=checker._sturm(p,budget)
        return {'kind':'value','claim':v,'remaining':budget.remaining}
    except Exception as exc:
        return {'kind':'error','type':type(exc).__name__,'message':str(exc),'remaining':budget.remaining}
def compare(p,bits,steps):
    expected=literal(p,bits,steps)
    result=prs.kernel([(v.numerator,v.denominator) for v in p],bits,steps)
    if result['admitted']:
        observed={'kind':'value','claim':result['claim'],'remaining':steps-result['work']}
    else:
        # Deliberately demonstrate that decline spends no caller budget.
        observed=literal(p,bits,steps)
    return {'bits':bits,'steps':steps,'expected':expected,'observed':observed,
            'kernel':result,'equal':expected==observed}
def main():
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    rng=random.Random(202611301420)
    polys=[[F(0)],[F(-3,7)],[F(-1),F(1)],[F(1),F(1)],
           [F(1,16),F(-1,2),F(1)], [F(-1,16),F(1,2),F(-1)]]
    for i in range(240):
        degree=i%12+1
        p=[F(rng.randint(-35,35),rng.randint(1,35)) for _ in range(degree+1)]
        if p[-1]==0:p[-1]=F(1,7)
        polys.append(p)
    out=HERE/'r35-1420-screen.json'
    report={'schema':'dexted-dsp/r35-prs-screen/v1','started_at':stamp(),
            'source_before':driver.source_identity(ROOT),'driver_sha256':sha(ROOT/'tools/benchmark_recursive_optimization.py'),
            'fixture_sha256':sha(ROOT/driver.FIXTURE),'script_sha256':sha(pathlib.Path(__file__)),
            'kernel_sha256':sha(HERE/'r35-1420-prs.py'),'python':sys.version,
            'platform':platform.platform(),'cpu':0,'load_before':os.getloadavg(),
            'polynomials':[],'fixtures':[],'failures':[]}
    with out.open('x') as f:json.dump(report,f)
    for idx,p in enumerate(polys):
        generous=compare(p,262144,100000)
        cases=[generous]+[compare(p,b,100000) for b in (1,2,3,4,8,16,32,64,128,256,512,1024)]
        cases += [compare(p,262144,s) for s in (0,1,2,3,7,15,31,63,127,255)]
        if generous['expected']['kind']=='value':
            w=100000-generous['expected']['remaining']
            cases += [compare(p,262144,s) for s in range(max(0,w-1),w+2)]
        report['polynomials'].append({'index':idx,'ratios':[[v.numerator,v.denominator] for v in p],'cases':cases})
        for j,c in enumerate(cases):
            if not c['equal']:report['failures'].append({'polynomial':idx,'case':j})
    for spec in driver.specifications('hybrid'):
        c=spec['case']
        rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row]) for row in c['sections_hex'])
        gamma=float.fromhex(c['max_gain_hex'])
        # All frozen fixtures exercise complete public roundtrip.
        wire=driver.canonical(certify_hybrid_cascade(rows,gamma,precision=c['precision']))
        report_value=json.loads(wire)
        verify=checker.verify_hybrid_cascade if report_value['certified'] else checker.verify_hybrid_rejection
        valid=verify(report_value,rows,gamma,precision=c['precision'])
        result={'id':c['id'],'wire':wire,'proof_sha256':driver.digest(wire.encode()),
                'proof_bytes':len(wire.encode()),'valid':valid,'expected_status':c['expected']}
        if not valid or report_value['status']!=c['expected']:report['failures'].append({'fixture':c['id']})
        if report_value['proof']['kind']=='sturm':
            p,_=checker._polynomial(rows,gamma,checker._Budget(262144,1000000))
            comp=compare(p,262144,100000)
            result.update(ratios=[[v.numerator,v.denominator] for v in p],comparison=comp)
            if not comp['equal'] or not comp['kernel']['admitted'] or comp['observed']['claim']!=report_value['proof']:
                report['failures'].append({'sturm_fixture':c['id']})
        report['fixtures'].append(result)
    cases=[c for p in report['polynomials'] for c in p['cases']]
    report['counts']={'polynomials':len(polys),'comparisons':len(cases),
       'admitted':sum(c['kernel']['admitted'] for c in cases),
       'declined':sum(not c['kernel']['admitted'] for c in cases),
       'generous_admitted':sum(p['cases'][0]['kernel']['admitted'] for p in report['polynomials']),
       'fixtures':len(report['fixtures']),
       'sturm_fixtures':sum('comparison' in r for r in report['fixtures'])}
    report['source_after']=driver.source_identity(ROOT)
    report['load_after']=os.getloadavg();report['completed_at']=stamp()
    report['passed']=not report['failures'] and report['source_before']['source_sha256']==report['source_after']['source_sha256']
    out.write_text(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps({'passed':report['passed'],'counts':report['counts'],'failures':report['failures']}))
    return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(main())
