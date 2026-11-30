import hashlib,json,os,platform,subprocess,sys
from pathlib import Path
from dexted_dsp import Biquad,parse_certificate_json,verify_cascade
from dexted_dsp.native import NativeCascade,NativeCascadeVerifier
base,cand,fixture,out=map(Path,sys.argv[1:])
base=base.resolve();cand=cand.resolve()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
profile=json.loads(fixture.read_text())
records=[]
limits=((48,20000),(0,20000),(48,1),(1,2),(1,3))
for entry in profile['records']:
    f=entry['input'];p=f['precision'];g=float.fromhex(f['gamma'])
    rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row],precision=p) for row in f['rows'])
    old=NativeCascade(base,precision=p);new=NativeCascade(cand,precision=p);ver=NativeCascadeVerifier(base,precision=p)
    for depth,nodes in limits:
        def call(obj):
            try:
                payload=obj.certify_bytes(rows,g,max_depth=depth,max_nodes=nodes)
                return dict(payload=payload.decode(),predicate=obj.check(rows,g,max_depth=depth,max_nodes=nodes))
            except Exception as e:return dict(error=repr(e))
        a,b=call(old),call(new)
        valid=False;nv=pv=None
        if 'payload' in b:
            proof=parse_certificate_json(b['payload'].encode())
            nv=ver.verify(proof,rows,g);pv=verify_cascade(proof,rows,g)
            valid=nv==pv==proof['certified']
        equal=a==b and valid
        records.append(dict(input=f,depth=depth,nodes=nodes,baseline=a,candidate=b,native=nv,python=pv,equal=equal))
result=dict(baseline_library_sha256=sha(base),candidate_library_sha256=sha(cand),fixture_sha256=profile['fixture_sha256'],profile_sha256=sha(fixture),driver_sha256=sha(__file__),python=sys.version,platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),records=records)
with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print('cases',len(records),'mismatches',sum(not r['equal'] for r in records))
sys.exit(int(any(not r['equal'] for r in records)))
