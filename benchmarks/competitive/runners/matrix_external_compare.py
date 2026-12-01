#!/usr/bin/env python3
"""Public FLINT checked exact matrix-polynomial comparison; no production edits."""
from __future__ import annotations
from fractions import Fraction as F
from math import isqrt, isfinite
from pathlib import Path
import json
import os
import random
import resource
import signal
import sys
import time
import subprocess
import exact_compare as h

ROOT=h.ROOT
FIXTURE=ROOT/"benchmarks/mathematics/matrix_polynomial_centered_cases_v1.json"
FIX_SHA="08ac86f84bb2e42cc69182c39c4d28b7ff03eb0234e31fa5fe042c21c72c346a"
METHODS=("disk","quotient","flint-direct","flint-independent")

def cases():
    if h.file_sha(FIXTURE)!=FIX_SHA:
        raise ValueError("fixture digest mismatch")
    rows=list(json.loads(FIXTURE.read_bytes())["cases"])
    assert len(rows)==9
    rng=random.Random(20261130)
    def matrix(n):
        return [[[rng.randint(-4,4)/8,rng.randint(-4,4)/8] for _ in range(n)] for _ in range(n)]
    for n,m,d in ((2,2,4),(3,3,8),(4,4,16)):
        rows.append(dict(id=f"dense-dyadic-n{n}-m{m}-d{d}",a=matrix(n),
                         polynomial=dict(kind="explicit",coefficients=[matrix(m) for _ in range(d+1)])))
    rows.extend([
        dict(id="signed-zero-control",a=[[[.5,-0.0],[0.,.25]],[[-0.,0.],[-.25,0.]]],
             polynomial=dict(kind="explicit",coefficients=[[[[.125,-0.0],[0.,0.]],[[0.,-0.0],[.25,0.]]]])),
        dict(id="nonnormal-nilpotent-control",a=[[[.5,0.],[.25,0.]],[[0.,0.],[.5,0.]]],
             polynomial=dict(kind="shift-power",center=[.5,0.],degree=4,b=[[[1.,0.],[0.,0.]],[[0.,0.],[1.,0.]]]),
             expected_zero=True)])
    assert len(rows)==14 and len({r["id"] for r in rows})==14
    return rows

def pair_input(matrix):
    from flint import fmpq,fmpq_mat
    n=len(matrix)
    if not 1<=n<=4 or any(len(row)!=n for row in matrix):
        raise ValueError("matrix must be square dimension 1..4")
    real,imag,binding=[],[],[]
    for row in matrix:
        hexrow=[]
        for val in row:
            if type(val) is not complex or not isfinite(val.real) or not isfinite(val.imag):
                raise ValueError("finite represented complex input required")
            real.append(fmpq(*val.real.as_integer_ratio()))
            imag.append(fmpq(*val.imag.as_integer_ratio()))
            hexrow.append([val.real.hex(),val.imag.hex()])
        binding.append(hexrow)
    return (fmpq_mat(n,n,real),fmpq_mat(n,n,imag)),binding

def exact_inputs(a,b):
    if not 1<=len(b)<=17:
        raise ValueError("degree outside profile")
    pa,ha=pair_input(a)
    bb=[pair_input(x) for x in b]
    if len({x[0][0].nrows() for x in bb})!=1:
        raise ValueError("coefficient size mismatch")
    return pa,[x[0] for x in bb],ha,[x[1] for x in bb]

def identity(n):
    from flint import fmpq_mat
    return fmpq_mat(n,n,[int(i==j) for i in range(n) for j in range(n)]),fmpq_mat(n,n)

def zero(n):
    from flint import fmpq_mat
    return fmpq_mat(n,n),fmpq_mat(n,n)

def add(x,y):
    return x[0]+y[0],x[1]+y[1]

def mul(x,y):
    return x[0]*y[0]-x[1]*y[1],x[0]*y[1]+x[1]*y[0]

def kron(x,y):
    from flint import fmpq_mat
    n,m=x[0].nrows(),y[0].nrows()
    a,b=x;c,d=y
    re=[];im=[]
    for i in range(n):
        for k in range(m):
            for j in range(n):
                ar,ai=a[i,j],b[i,j]
                for l in range(m):
                    cr,ci=c[k,l],d[k,l]
                    re.append(ar*cr-ai*ci);im.append(ar*ci+ai*cr)
    return fmpq_mat(n*m,n*m,re),fmpq_mat(n*m,n*m,im)

def powers(a,b):
    n,m=a[0].nrows(),b[0][0].nrows()
    p=identity(n);res=zero(n*m)
    for i,c in enumerate(b):
        res=add(res,kron(p,c))
        if i+1<len(b):
            p=mul(p,a)
    return res

def horner(a,b):
    n,m=a[0].nrows(),b[0][0].nrows()
    base=kron(a,identity(m));unit=identity(n)
    res=kron(unit,b[-1])
    for c in reversed(b[:-1]):
        res=add(mul(base,res),kron(unit,c))
    return res

def as_fraction(x):
    return F(int(x.numerator),int(x.denominator))

def sqrt_up(x,bits=256):
    if x<0:raise ArithmeticError("negative radicand")
    scale=1<<bits
    num=x.numerator*scale*scale
    k=isqrt(num//x.denominator)
    return F(k+int(k*k*x.denominator<num),scale)

def norm_upper(t):
    r,i=t;n=r.nrows()
    sq=[[as_fraction(r[x,y]*r[x,y]+i[x,y]*i[x,y]) for y in range(n)] for x in range(n)]
    if n==1:return sqrt_up(sq[0][0])
    if n==2:
        a,b=sq[0][0]+sq[1][0],sq[0][1]+sq[1][1]
        re=sum((r[x,0]*r[x,1]+i[x,0]*i[x,1] for x in range(2)))
        im=sum((r[x,0]*i[x,1]-i[x,0]*r[x,1] for x in range(2)))
        return sqrt_up((a+b)/2+sqrt_up(((a-b)/2)**2+as_fraction(re*re+im*im)))
    absolutes=[[sqrt_up(v) for v in row] for row in sq]
    row=max(map(sum,absolutes));col=max(sum(absolutes[x][y] for x in range(n)) for y in range(n))
    frob=sum(sum(row) for row in sq)
    return sqrt_up(min(frob,row*col))

def pack(x):
    return [hex(x.numerator),hex(x.denominator)]

def unpack(x):
    if type(x) is not list or len(x)!=2 or any(type(v) is not str or len(v)>8196 for v in x):
        raise ValueError("invalid upper encoding")
    n,d=(int(v,16) for v in x)
    if d<=0:raise ValueError("nonpositive denominator")
    f=F(n,d)
    if f<0 or pack(f)!=x:raise ValueError("noncanonical upper")
    return f

def gram_psd(t,u):
    # Independently derived real block representation: [[R,-I],[I,R]].
    from flint import fmpq,fmpq_mat
    if u<0:return False
    r,i=t;n=r.nrows();m=2*n
    real=fmpq_mat(m,m,[r[x%n,y%n] if (x<n)==(y<n) else
                         (-i[x%n,y%n] if x<n else i[x%n,y%n])
                         for x in range(m) for y in range(m)])
    gram=real.transpose()*real;u2=fmpq(u.numerator,u.denominator)**2
    g=[[(u2 if x==y else 0)-gram[x,y] for y in range(m)] for x in range(m)]
    # Exact symmetric Schur complement. A zero pivot requires a zero row/column.
    for k in range(m):
        pivot=g[k][k]
        if pivot<0:return False
        if pivot==0:
            if any(g[k][j]!=0 for j in range(k+1,m)):return False
            continue
        for x in range(k+1,m):
            if g[x][k]==0:continue
            multiplier=g[x][k]/pivot
            for y in range(x,m):
                value=g[x][y]-multiplier*g[k][y]
                g[x][y]=value;g[y][x]=value
    return True

def independent_proof(a,b):
    pa,pb,ha,hb=exact_inputs(a,b)
    upper=norm_upper(powers(pa,pb))
    return dict(schema="dexted-dsp/research/flint-independent/v1",
                matrix_hex=ha,coefficients_hex=hb,status="certified",norm_upper=pack(upper))

def verify_independent(p,a,b):
    pa,pb,ha,hb=exact_inputs(a,b)
    try:
        if (type(p) is not dict or set(p)!={"schema","matrix_hex","coefficients_hex","status","norm_upper"}
                or p["schema"]!="dexted-dsp/research/flint-independent/v1"
                or p["status"]!="certified" or p["matrix_hex"]!=ha or p["coefficients_hex"]!=hb):
            return False
        return gram_psd(horner(pa,pb),unpack(p["norm_upper"]))
    except (ValueError,TypeError,ArithmeticError,KeyError,MemoryError):
        return False

def inputs(raw):
    # Common frozen expansion only, not a shared proof/verification path.
    from benchmark_matrix_quotient import inputs as expand
    return expand(json.loads(raw))

def lane(method):
    from benchmark_matrix_quotient import (bound_disk_matrix_polynomial,verify_disk_matrix_certificate,
        bound_quotient_matrix_polynomial,verify_quotient_matrix_certificate,direct_proof,verify_direct)
    return {"disk":(bound_disk_matrix_polynomial,verify_disk_matrix_certificate),
            "quotient":(bound_quotient_matrix_polynomial,verify_quotient_matrix_certificate),
            "flint-direct":(direct_proof,verify_direct),
            "flint-independent":(independent_proof,verify_independent)}[method]

def run_call(method,raw):
    produce,consume=lane(method)
    t0=time.perf_counter_ns()
    a,b=inputs(raw)
    t1=time.perf_counter_ns()
    proof=produce(a,b)
    t2=time.perf_counter_ns()
    payload=h.canonical(proof)
    parsed=json.loads(payload)
    t3=time.perf_counter_ns()
    a2,b2=inputs(raw)
    verified=consume(parsed,a2,b2)
    t4=time.perf_counter_ns()
    return dict(status=proof["status"],verified=bool(verified),
                norm_upper=proof.get("norm_upper"),reason=proof.get("reason"),
                payload_hex=payload.hex(),payload_sha256=h.sha(payload),proof_bytes=len(payload),
                prepare_ns=t1-t0,producer_ns=t2-t1,json_ns=t3-t2,independent_ns=t4-t3)

def preload(method):
    import flint
    if flint.__version__!="0.9.0":raise RuntimeError("FLINT binding drift")
    flint.ctx.threads=1
    lane(method)

def audit(raw,result):
    a,b=inputs(raw)
    pa,pb,ha,hb=exact_inputs(a,b)
    pp,hh=powers(pa,pb),horner(pa,pb)
    agree=pp==hh
    ok=None
    if result["status"]=="certified":
        ok=gram_psd(pp,unpack(result["norm_upper"]))
    exact_zero=all(x[i,j]==0 for x in pp for i in range(x.nrows()) for j in range(x.ncols()))
    payload=json.loads(bytes.fromhex(result["payload_hex"]))
    p,c=lane(result["method"])
    # All verifier paths must reject the wrong caller binding and negative bound.
    if result["status"]=="certified":
        mutated=dict(payload);mutated["norm_upper"]=["-0x1","0x1"]
        tamper_rejected=not c(mutated,a,b)
    else:
        tamper_rejected=None
    return dict(exact_horner_powers=agree,gram_psd=ok,exact_zero=exact_zero,
                tamper_rejected=tamper_rejected,expected_zero=json.loads(raw).get("expected_zero",False))

def worker(method,idx):
    resource.setrlimit(resource.RLIMIT_AS,(h.MEMORY,h.MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(h.CPU_SECONDS,h.CPU_SECONDS))
    signal.alarm(h.WALL_SECONDS)
    if os.sched_getaffinity(0)!={h.CPU}:raise RuntimeError("affinity drift")
    preload(method)
    raw=h.canonical(cases()[idx])
    h.emit(dict(event="begin",method=method,id=cases()[idx]["id"],input_sha256=h.sha(raw),
                affinity=[h.CPU],limits=[h.MEMORY,h.CPU_SECONDS,h.WALL_SECONDS]))
    for trial in range(-1,h.REPEAT):
        t0,c0=time.perf_counter_ns(),time.process_time_ns()
        try:
            result=run_call(method,raw)
        except Exception as e:
            result=dict(status="error",exception=type(e).__name__,message=str(e))
        elapsed,cpu=time.perf_counter_ns()-t0,time.process_time_ns()-c0
        h.emit(dict(event="trial",trial=trial,wall_ns=elapsed,cpu_ns=cpu,
                    rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**result))
        if trial==-1:
            try:
                h.emit(dict(event="audit",**audit(raw,{**result,"method":method})))
            except Exception as e:
                h.emit(dict(event="audit",error=type(e).__name__,message=str(e)))
    h.emit(dict(event="end"))

def source_identity():
    names=subprocess.check_output(["git","ls-files","-z","src",
                                  "dev/tools/benchmark/benchmark_matrix_quotient.py","benchmarks/competitive/runners/exact_compare.py",
                                  "benchmarks/competitive/runners/matrix_external_compare.py",
                                  "benchmarks/competitive/matrix-external-protocol-v1.md"],cwd=ROOT).decode().split("\0")
    return {f:h.file_sha(ROOT/f) for f in names if f}

def install_harness():
    h.DRIVER=Path(__file__).resolve()
    h.SCHEMA="dexted-dsp/public-matrix-competitive/v1"
    h.FIXTURE=FIXTURE;h.FIX_SHA=FIX_SHA;h.METHODS=METHODS
    h.cases=cases;h.worker=worker;h.source_identity=source_identity

if __name__=="__main__":
    install_harness()
    sys.exit(h.main() or 0)
