import hashlib,json,os,platform,resource,subprocess,sys,time
from pathlib import Path
from dexted_dsp import Biquad,parse_certificate_json,verify_cascade
from dexted_dsp.native import NativeCascade,NativeCascadeVerifier
from native_precision_audit import fixtures
root=Path.cwd()
out=Path(sys.argv[1]); lib=Path(sys.argv[2]).resolve(); probe=Path(sys.argv[3]).resolve()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def timing(fn):
    t=time.perf_counter_ns();c=time.process_time_ns();v=fn()
    return v,{'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-c,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
cases=[]
for prec in ('float32','float64'):
    for name,rows,g in fixtures(prec,16,20261129):
        cases.append((prec,name,rows,g))
    for n in (8,16,32):
        rows=tuple(Biquad.from_coefficients([.125,.0625,.03125,-.25,.125],precision=prec) for _ in range(n))
        cases.append((prec,'dense-'+str(n),rows,1.))
assert len(cases)==66
inputs=[dict(precision=p,id=n,rows=[r.hex_coefficients() for r in rows],gamma=g.hex()) for p,n,rows,g in cases]
fixture_bytes=json.dumps(inputs,sort_keys=True,separators=(',',':')).encode()
lines=[' '.join([str(i),p,str(len(rows)),g.hex(),*(x for r in rows for x in r.hex_coefficients())]) for i,(p,n,rows,g) in enumerate(cases)]
child=subprocess.run([str(probe)],input='\n'.join(lines)+'\n',text=True,capture_output=True)
records=[]
for i,(p,n,rows,g) in enumerate(cases):
    try:
        def produce():return NativeCascade(lib,precision=p).certify_bytes(rows,g)
        proof,pt=timing(produce)
        def consume():
            parsed=parse_certificate_json(proof)
            return parsed,NativeCascadeVerifier(lib,precision=p).verify(parsed,rows,g),verify_cascade(parsed,rows,g)
        (parsed,native,python),ct=timing(consume)
        records.append(dict(input=inputs[i],proof=proof.decode(),proof_sha256=hashlib.sha256(proof).hexdigest(),producer=pt,consumer=ct,status=parsed['status'],nodes=parsed['nodes'],degree=parsed['degree'],native=native,python=python,equal=(native==python==parsed['certified'])))
    except Exception as e:records.append(dict(input=inputs[i],error=repr(e),equal=False))
paths=[*Path('cpp').rglob('*.hpp'),*Path('cpp').rglob('*.h'),Path('cpp/src/c_api.cpp'),*Path('src/dexted_dsp').rglob('*.py'),Path(__file__),Path(__file__).with_name('r37-1735-probe.cpp'),Path('tools/native_precision_audit.py')]
report=dict(source_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),source_hashes={str(p):sha(p) for p in paths},fixture_sha256=hashlib.sha256(fixture_bytes).hexdigest(),library_sha256=sha(lib),probe_sha256=sha(probe),platform=platform.platform(),python=sys.version,affinity=sorted(os.sched_getaffinity(0)),load=os.getloadavg(),probe_exit=child.returncode,probe_stdout=child.stdout,probe_stderr=child.stderr,records=records)
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print('cases',len(records),'mismatches',sum(not r['equal'] for r in records),'probe exit',child.returncode)
sys.exit(int(child.returncode!=0 or any(not r['equal'] for r in records)))
