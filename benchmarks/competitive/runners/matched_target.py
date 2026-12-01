"""Fixed-target exact norm comparison; see matched-target-protocol-v1.md."""
from fractions import Fraction
from math import lcm
import json, sys, time, resource, signal, os, subprocess
from pathlib import Path
import exact_compare as h
import matrix_external_compare as m
ROOT=h.ROOT
PREVIOUS=ROOT/"validation/competitive-exact/external-20261130-7fa2/summary.json"
METHODS=("quotient-target","flint-target")
def cases():
    old=json.loads(PREVIOUS.read_bytes())["expanded"]["cases"]
    rows=[]
    for case, entry in zip(m.cases(),old,strict=True):
        assert case["id"]==entry["id"]
        u=m.unpack(entry["methods"]["flint-direct"]["norm_upper"])
        for i,target in enumerate((u,8*u if u else Fraction(1,1024))):
            rows.append({**case,"id":case["id"]+f"/target{i}","target":m.pack(target)})
    return rows

def gram(t,u):
    from flint import fmpq,fmpq_mat
    r,i=t;n=r.nrows();d=2*n
    real=fmpq_mat(d,d,[r[x%n,y%n] if (x<n)==(y<n) else
                       (-i[x%n,y%n] if x<n else i[x%n,y%n])
                       for x in range(d) for y in range(d)])
    g=real.transpose()*real
    q=fmpq(u.numerator,u.denominator)**2
    return fmpq_mat(d,d,[(q if x==y else 0)-g[x,y] for x in range(d) for y in range(d)])

def bareiss(g):
    d=g.nrows()
    den=lcm(*(int(x.denominator) for x in g.entries()))
    a=[[int(g[i,j].numerator)*(den//int(g[i,j].denominator)) for j in range(d)] for i in range(d)]
    prev=1
    for k in range(d):
        p=a[k][k]
        if p<0:return False
        if p==0:
            if any(a[k][j] for j in range(k+1,d)):return False
            continue
        for i in range(k+1,d):
            for j in range(i,d):
                v,rem=divmod(p*a[i][j]-a[i][k]*a[k][j],prev)
                if rem:raise ArithmeticError("nonexact Bareiss division")
                a[i][j]=a[j][i]=v
        prev=p
    return True

def characteristic(g):
    cp=g.charpoly()
    d=g.nrows()
    return all(((-1)**(d-i))*cp[i]>=0 for i in range(d+1))

def flint_result(raw):
    case=json.loads(raw);u=m.unpack(case["target"])
    a,b=m.inputs(raw)
    pa,pb,_,_=m.exact_inputs(a,b)
    t0=time.perf_counter_ns()
    result=bareiss(gram(m.powers(pa,pb),u))
    t1=time.perf_counter_ns()
    proof=dict(schema="research/matched-target/v1",input_sha256=h.sha(raw),target=case["target"],positive=result)
    payload=h.canonical(proof);p=json.loads(payload)
    t2=time.perf_counter_ns()
    a2,b2=m.inputs(raw)
    pa2,pb2,_,_=m.exact_inputs(a2,b2)
    truth=characteristic(gram(m.horner(pa2,pb2),m.unpack(p["target"])))
    checked=p["input_sha256"]==h.sha(raw) and p["target"]==case["target"] and p["positive"]==truth
    return dict(status="positive" if result else "negative",verified=checked,payload_hex=payload.hex(),payload_sha256=h.sha(payload),
                producer_ns=t1-t0,json_ns=t2-t1,independent_ns=time.perf_counter_ns()-t2)

def call(method,raw):
    if method=="flint-target":return flint_result(raw)
    r=m.run_call("quotient",raw)
    r["bound_status"]=r["status"]
    r["status"]="positive" if r["status"]=="certified" and r["verified"] and m.unpack(r["norm_upper"])<=m.unpack(json.loads(raw)["target"]) else "unknown"
    return r

def worker(method,idx):
    resource.setrlimit(resource.RLIMIT_AS,(h.MEMORY,h.MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(h.CPU_SECONDS,h.CPU_SECONDS))
    signal.alarm(h.WALL_SECONDS)
    assert os.sched_getaffinity(0)=={h.CPU}
    m.preload("quotient")
    case=cases()[idx];raw=h.canonical(case)
    h.emit(dict(event="begin",method=method,id=case["id"],input_sha256=h.sha(raw),limits=[h.MEMORY,h.CPU_SECONDS,h.WALL_SECONDS],affinity=[h.CPU]))
    for trial in range(-1,h.REPEAT):
        t,c=time.perf_counter_ns(),time.process_time_ns()
        try:r=call(method,raw)
        except Exception as e:r=dict(status="error",exception=type(e).__name__,message=str(e))
        h.emit(dict(event="trial",trial=trial,wall_ns=time.perf_counter_ns()-t,cpu_ns=time.process_time_ns()-c,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**r))
    h.emit(dict(event="end"))

def identity():
    return {**m.source_identity(),**{str(p.relative_to(ROOT)):h.file_sha(p) for p in (PREVIOUS,Path(__file__).resolve(),ROOT/"benchmarks/competitive/matched-target-protocol-v1.md")}}
def screen():
    from flint import fmpq_mat
    import random
    rng=random.Random(20261201)
    out=[]
    for rows,expected in [([[0,0],[0,1]],True),([[0,1],[1,0]],False),([[1,1],[1,1]],True),([[-1]],False),([[1,2],[2,1]],False),([[0,0,0],[0,1,1],[0,1,1]],True)]:
        g=fmpq_mat(rows)
        out.append(dict(rows=rows,truth=expected,bareiss=bareiss(g),characteristic=characteristic(g)))
    for d in range(1,7):
        for rep in range(20):
            x=fmpq_mat([[rng.randint(-5,5) for _ in range(d)] for _ in range(d)])
            g=x.transpose()*x
            if rep%2:
                g[0,0]-=g[0,0]+1
            expected=rep%2==0
            out.append(dict(rows=str(g),truth=expected,bareiss=bareiss(g),characteristic=characteristic(g)))
    h.emit(dict(observations=out,passed=all(x["truth"]==x["bareiss"]==x["characteristic"] for x in out)))
    return int(not all(x["truth"]==x["bareiss"]==x["characteristic"] for x in out))
if __name__=="__main__":
    if sys.argv[1:]==["--screen"]:sys.exit(screen())
    h.DRIVER=Path(__file__).resolve();h.SCHEMA="dexted-dsp/matched-target/v1"
    h.FIXTURE=m.FIXTURE;h.FIX_SHA=m.FIX_SHA;h.METHODS=METHODS;h.REPEAT=5
    h.cases=cases;h.worker=worker;h.source_identity=identity
    # Existing harness rotates modulo 4; use modulo 2 explicitly for balanced ordering.
    # For two methods slicing at 2/3 would otherwise yield original order, still reversed in block 2.
    sys.exit(h.main() or 0)
