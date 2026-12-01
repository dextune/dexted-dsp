#!/usr/bin/env python3
"""Research-only Crouzeix polygon/Bernstein screen, not a production proof API."""
from fractions import Fraction as F
from math import comb
from hashlib import sha256
import json, os, platform, resource, subprocess, sys
import matrix_external_compare as m
import matched_target as mt
from dexted_dsp.experimental.matrix._matrix_exact import Q, ZERO, ONE, pack, unpack, unpack_q, matrix_input, coefficient_input
from dexted_dsp.experimental import matrix_quotient as p, matrix_quotient_verify as v
from dexted_dsp.experimental.matrix import certify_numerical_range
from dexted_dsp.experimental.matrix.matrix_verify import verify_numerical_range
from dexted_dsp.experimental.matrix.matrix_tail import _norm_upper
from dexted_dsp.experimental.matrix.matrix_tail_verify import _norm_valid

def powers(x,d):
    a=[ONE]
    for _ in range(d): a.append(a[-1]*x)
    return a

def edge_set(nr):
    pts=[tuple(map(unpack,x)) for x in nr["vertices"]]
    if len(pts)==1:return [(pts[0],pts[0])]
    edges=set()
    for s in nr["supports"]:
        a,b=s["normal"];h=unpack(s["upper"])
        on=[z for z in pts if a*z[0]+b*z[1]==h]
        if len(on)>1:edges.add((min(on),max(on)))
    # Independent convex hull coverage, exact orientation.
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def half(seq):
        h=[]
        for z in seq:
            while len(h)>1 and cross(h[-2],h[-1],z)<=0:h.pop()
            h.append(z)
        return h
    hull=half(sorted(pts))[:-1]+half(sorted(pts,reverse=True))[:-1]
    expected={tuple(sorted((a,b))) for a,b in zip(hull,hull[1:]+hull[:1])}
    if edges!=expected:raise ArithmeticError("boundary coverage mismatch")
    return sorted(edges)

def bernstein(reduced,a,b):
    d=len(reduced)-1;n=len(reduced[0]);ap=powers(a,d);hp=powers(b-a,d)
    weights=[[sum(((ap[k-j]*hp[j]).scale(F(comb(k,j)*comb(i,j),comb(d,j))) for j in range(min(i,k)+1)),ZERO)
              for k in range(d+1)] for i in range(d+1)]
    return tuple(tuple(tuple(sum((reduced[k][r][s]*w[k] for k in range(d+1)),ZERO)
                                  for s in range(n)) for r in range(n)) for w in weights)

def check(reduced,bs,a,b):
    # Independent polynomial identity: degree d, d+1 distinct exact rational nodes.
    d=len(reduced)-1;n=len(reduced[0])
    for j in range(d+1):
        t=F(j,max(1,d));z=a+(b-a).scale(t)
        weights=[comb(d,i)*t**i*(1-t)**(d-i) for i in range(d+1)]
        for r in range(n):
            for s in range(n):
                val=ZERO
                for c in reversed(reduced):val=val*z+c[r][s]
                if val!=sum((bs[i][r][s].scale(weights[i]) for i in range(d+1)),ZERO):
                    raise ArithmeticError("Bernstein identity mismatch")

def screen(case,old):
    a,b=m.inputs(m.h.canonical(case))
    exact,_=matrix_input(a);coeffs,_=coefficient_input(b)
    proof=p.bound_quotient_matrix_polynomial(a,b)
    assert v.verify_quotient_matrix_certificate(proof,a,b)
    center=unpack_q(proof["center"]);q=tuple(map(unpack_q,proof["annihilator"]))
    scale,c,qi=p._characteristic(exact,center)
    red=p._quotient_coefficients(coeffs,center,scale,c,qi)
    independent=v._reduce(coeffs,center,q)
    assert red==independent
    nr=certify_numerical_range(a,refinement_steps=12)
    assert verify_numerical_range(nr,a)
    edges=edge_set(nr)
    target=m.unpack(old["methods"]["flint-direct"]["norm_upper"])
    pa,pb,_,_=m.exact_inputs(a,b)
    tensor=m.horner(pa,pb)
    assert m.gram_psd(tensor,target)
    old_u=unpack(proof["norm_upper"]);factor=unpack(proof["constant_upper"])
    assert m.gram_psd(tensor,old_u)
    cp=F(1) if len(red)==1 else F(2)
    row=dict(id=case["id"],target=pack(target),old_upper=pack(old_u),
             old_conditional_2=pack(cp*unpack(proof["symbol_upper"])),
             quotient_proof=proof,numerical_range=nr,levels=[])
    for count in (1,4):
        upper=F(0);records=[]
        for aa,bb in edges:
            x=Q(*aa)-center;y=Q(*bb)-center
            for i in range(count):
                start=x+(y-x).scale(F(i,count));end=x+(y-x).scale(F(i+1,count))
                bs=bernstein(red,start,end);check(independent,bs,start,end)
                bounds=[_norm_upper(z) for z in bs]
                assert all(_norm_valid(z,u) for z,u in zip(bs,bounds))
                upper=max(upper,*bounds)
                records.append(dict(start=[pack(start.real),pack(start.imag)],end=[pack(end.real),pack(end.imag)],bounds=list(map(pack,bounds))))
        bound=factor*upper
        assert m.gram_psd(tensor,bound)
        row["levels"].append(dict(parts_per_edge=count,symbol=pack(upper),upper=pack(bound),
            conditional_2=pack(cp*upper),segments=records,independent_gram=True))
    return row

if __name__=="__main__":
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(120,120))
    assert os.sched_getaffinity(0)=={0}
    print(json.dumps(dict(event="environment",platform=platform.platform(),python=sys.version,flint=__import__("flint").__version__,
        source=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),identity=mt.identity(),
        driver_sha256=sha256(open(__file__,"rb").read()).hexdigest())),flush=True)
    old=json.loads(mt.PREVIOUS.read_bytes())["expanded"]["cases"]
    for case,entry in zip(m.cases(),old,strict=True):
        assert case["id"]==entry["id"]
        print(json.dumps(dict(event="case",**screen(case,entry))),flush=True)
    print(json.dumps(dict(event="complete",cases=14)),flush=True)

