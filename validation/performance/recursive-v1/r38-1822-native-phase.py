import hashlib,json,os,platform,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent;fix=D/'r38-1822-profile.json';exe=Path(sys.argv[1]);out=Path(sys.argv[2])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
r=json.loads(fix.read_text())['records'];lines=[]
for i,x in enumerate(r):
    f=x['input'];proof=json.loads(x['proof']);leaves=proof['cover'] if proof['certified'] else []
    lines.append(' '.join(map(str,[i,f['precision'],len(f['rows']),f['gamma'],proof['degree'],len(leaves),*(s for row in f['rows'] for s in row),*(v for idx,dep in leaves for v in (idx>>64,idx&((1<<64)-1),dep))])))
inp='\n'.join(lines)+'\n';child=subprocess.run([str(exe)],input=inp,text=True,capture_output=True)
parsed=[]
for line in child.stdout.splitlines():
    a=line.split();i=int(a[0]);v=dict(index=i,id=r[i]['input']['id'],precision=r[i]['input']['precision'],proof_sha256=r[i]['proof_sha256'])
    if a[1]=='skipped':v['skipped']=True;v['equal']=not json.loads(r[i]['proof'])['certified']
    else:
        v.update(dict(zip(('cover_ns','reconstruct_ns','choose_ns','powers_ns','translate_ns','basis_ns','budget_used','probe','literal'),map(int,a[1:]))));v['equal']=v['probe']==v['literal']==1
    parsed.append(v)
report=dict(platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),fixture_sha256=sha(fix),input_sha256=hashlib.sha256(inp.encode()).hexdigest(),driver_sha256=sha(__file__),cpp_sha256=sha(D/'r38-1822-native-phase.cpp'),header_sha256=sha('cpp/include/dexted_dsp/verify.hpp'),exe_sha256=sha(exe),child_exit=child.returncode,stdout=child.stdout,stderr=child.stderr,records=parsed)
report['passed']=child.returncode==0 and len(parsed)==66 and all(v['equal'] for v in parsed)
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print('cases',len(parsed),'passed',report['passed'])
for v in parsed:
    if v['id'].startswith('dense-'):print(v)
sys.exit(int(not report['passed']))
