import ctypes,hashlib,json,os,platform,subprocess,sys
from pathlib import Path
from dexted_dsp import Biquad,parse_certificate_json,verify_cascade
from dexted_dsp.native import NativeCascade,NativeCascadeVerifier,_DyadicLeaf
D=Path(__file__).resolve().parent
base,cand,out=map(Path,sys.argv[1:]);base=base.resolve();cand=cand.resolve()
fix=D/'r39-1919-profile.json';phase=D/'r39-1919-native-phase.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def raw(obj,rows,g,leaves,degree,cap):
    ctype=ctypes.c_float if obj.precision=='float32' else ctypes.c_double
    arr=(ctype*(5*len(rows)))(*(x for r in rows for x in r.coefficients))
    cover=(_DyadicLeaf*len(leaves))(*[_DyadicLeaf(i>>64,i&((1<<64)-1),d,0) for i,d in leaves])
    return obj._call(arr,len(rows),g,cover,len(leaves),degree,cap)
cases=json.loads(fix.read_text())['records'];phases=json.loads(phase.read_text())['records']
records=[]
for entry,ph in zip(cases,phases):
    f=entry['input'];p=f['precision'];g=float.fromhex(f['gamma'])
    rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row],precision=p) for row in f['rows'])
    old=NativeCascadeVerifier(base,precision=p);new=NativeCascadeVerifier(cand,precision=p)
    payload=NativeCascade(base,precision=p).certify_bytes(rows,g)
    candidate_payload=NativeCascade(cand,precision=p).certify_bytes(rows,g)
    proof=parse_certificate_json(payload);python=verify_cascade(proof,rows,g)
    n0=old.verify(proof,rows,g);n1=new.verify(proof,rows,g)
    row=dict(input=f,proof=payload.decode(),proof_sha256=hashlib.sha256(payload).hexdigest(),candidate_proof=candidate_payload.decode(),native_baseline=n0,native_candidate=n1,python=python,limits=[])
    row['equal']=payload==candidate_payload and row['proof_sha256']==entry['proof_sha256'] and n0==n1==python==proof['certified']
    if proof['certified']:
        edge=ph['budget_used'];leaves=proof['cover'];degree=proof['degree']
        for cap in sorted({1,2,3,edge//2,edge-2,edge-1,edge,edge+1,2000000,20000000}):
            if cap<1:continue
            a=raw(old,rows,g,leaves,degree,cap);b=raw(new,rows,g,leaves,degree,cap)
            expected=1 if cap>=edge else -3
            row['limits'].append(dict(cap=cap,baseline=a,candidate=b,expected=expected,equal=a==b==expected))
        for kind,ls,deg in [('wrong-degree',leaves,(degree+1)%65),('empty-cover',[],degree),('duplicate-leaf',leaves+leaves[:1],degree)]:
            a=raw(old,rows,g,ls,deg,2000000);b=raw(new,rows,g,ls,deg,2000000)
            row['limits'].append(dict(kind=kind,baseline=a,candidate=b,equal=a==b==0))
        row['equal']=row['equal'] and all(v['equal'] for v in row['limits'])
    records.append(row)
report=dict(fixture_sha256=sha(fix),phase_sha256=sha(phase),driver_sha256=sha(__file__),baseline_library_sha256=sha(base),candidate_library_sha256=sha(cand),python=sys.version,platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),records=records)
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print('proof cases',len(records),'ABI boundary/tamper comparisons',sum(len(r['limits']) for r in records),'mismatch cases',sum(not r['equal'] for r in records))
sys.exit(int(any(not r['equal'] for r in records)))
