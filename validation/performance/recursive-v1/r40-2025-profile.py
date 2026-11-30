import cProfile, hashlib, json, os, platform, pstats, resource, subprocess, sys, time
from pathlib import Path
from dexted_dsp import Biquad, parse_certificate_json, verify_cascade
from dexted_dsp.native import NativeCascade, NativeCascadeVerifier
D=Path(__file__).resolve().parent
fix=D/'r37-1735-profile.json'
lib=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def identity():
    files=subprocess.check_output(['git','ls-files','-z','cpp','src','tests','CMakeLists.txt']).decode().split('\0')
    return {f:sha(f) for f in files if f}
def measure(fn):
    t=time.perf_counter_ns(); c=time.process_time_ns(); v=fn()
    return v,dict(wall_ns=time.perf_counter_ns()-t,cpu_ns=time.process_time_ns()-c,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
old=json.loads(fix.read_text()); assert len(old['records'])==66
before=identity()
assert all(sha(p)==h for p,h in old['source_hashes'].items() if p.startswith(('src/','cpp/')))
assert sha(lib)==old['library_sha256']
report=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),platform=platform.platform(),python=sys.version,affinity=sorted(os.sched_getaffinity(0)),load_before=os.getloadavg(),fixture_sha256=sha(fix),driver_sha256=sha(__file__),library_sha256=sha(lib),source_before=before,records=[])
for rec in old['records']:
    f=rec['input']; p=f['precision']; g=float.fromhex(f['gamma'])
    row=dict(input=f);report['records'].append(row)
    try:
        rows,row['prepare']=measure(lambda:tuple(Biquad.from_coefficients([float.fromhex(x) for x in v],precision=p) for v in f['rows']))
        proof,row['producer']=measure(lambda:NativeCascade(lib,precision=p).certify_bytes(rows,g))
        parsed,row['parse']=measure(lambda:parse_certificate_json(proof))
        native,row['native']=measure(lambda:NativeCascadeVerifier(lib,precision=p).verify(parsed,rows,g))
        python,row['python']=measure(lambda:verify_cascade(parsed,rows,g))
        prof=cProfile.Profile(); profiled=prof.runcall(verify_cascade,parsed,rows,g)
        stats=pstats.Stats(prof).stats
        row.update(proof=proof.decode(),proof_sha256=hashlib.sha256(proof).hexdigest(),status=parsed['status'],degree=parsed['degree'],nodes=parsed['nodes'],native_decision=native,python_decision=python,profiled_decision=profiled,profile=[dict(file=k[0],line=k[1],function=k[2],primitive_calls=v[0],calls=v[1],self_s=v[2],cumulative_s=v[3]) for k,v in sorted(stats.items(),key=lambda x:-x[1][3])],equal=(native==python==profiled==parsed['certified'] and hashlib.sha256(proof).hexdigest()==rec['proof_sha256']))
    except Exception as e:row.update(equal=False,error=repr(e))
report.update(source_after=identity(),fixture_after=sha(fix),driver_after=sha(__file__),library_after=sha(lib),load_after=os.getloadavg())
report['passed']=all(r['equal'] for r in report['records']) and report['source_before']==report['source_after'] and report['fixture_sha256']==report['fixture_after'] and report['driver_sha256']==report['driver_after'] and report['library_sha256']==report['library_after']
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print('cases',len(report['records']),'passed',report['passed'])
for r in report['records']:
    if r['input']['id'].startswith('dense-'):print(r['input']['precision'],r['input']['id'],{k:round(r[k]['wall_ns']/1e6,3) for k in ('prepare','producer','parse','native','python')})
sys.exit(int(not report['passed']))
