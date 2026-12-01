#!/usr/bin/env python3
"""F03e: disk and characteristic quotient versus public FLINT exact tensor evaluation.

Direct producer uses full-tensor FLINT Horner. Direct consumer independently
sums FLINT base powers times coefficient matrices. Additional exact real
Gram PSD checks outside timing audit all three methods. No runtime FLINT
dependency is added to the library.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

import flint
from flint import fmpq,fmpq_mat
from dexted_dsp.experimental import (bound_matrix_polynomial,verify_matrix_certificate,
    bound_centered_matrix_polynomial,verify_centered_matrix_certificate,
    bound_disk_matrix_polynomial,verify_disk_matrix_certificate,
    bound_quotient_matrix_polynomial,verify_quotient_matrix_certificate)
from dexted_dsp.experimental._matrix_exact import (Q,ZERO,ONE,pack,unpack,bounded,
    sqrt_upper,matrix_input,coefficient_input)
from dexted_dsp.experimental.matrix_tail_verify import _norm_valid

ROOT=Path(__file__).resolve().parents[3]
FIXTURE=ROOT/'benchmarks/mathematics/matrix_polynomial_centered_cases_v1.json'
METHODS=('disk','quotient','flint-direct')
BITS=256


def matrix_from_wire(matrix):
    return [[complex(*v) for v in row] for row in matrix]


def inputs(case):
    a=matrix_from_wire(case['a'])
    p=case['polynomial']
    if p['kind']=='explicit':
        return a,[matrix_from_wire(b) for b in p['coefficients']]
    center=Q(-F(p['center'][0]),-F(p['center'][1]))
    b,_=matrix_input(matrix_from_wire(p['b']))
    degree=p['degree']
    powers=[ONE]
    for _ in range(degree):powers.append(powers[-1]*center)
    out=[]
    for j in range(degree+1):
        mat=[]
        for row in b:
            vals=[]
            for x in row:
                value=(x*powers[degree-j]).scale(F(comb(degree,j)))
                represented=complex(float(value.real),float(value.imag))
                if (F(represented.real),F(represented.imag))!=(value.real,value.imag):
                    raise ValueError('fixture shift coefficient not exactly binary64')
                vals.append(represented)
            mat.append(vals)
        out.append(mat)
    return a,out


def fq(x):
    return fmpq(x.numerator,x.denominator)


def pair(matrix):
    n=len(matrix)
    return (fmpq_mat(n,n,[fq(v.real) for row in matrix for v in row]),
            fmpq_mat(n,n,[fq(v.imag) for row in matrix for v in row]))


def identity(n):
    return (fmpq_mat(n,n,[int(i==j) for i in range(n) for j in range(n)]),fmpq_mat(n,n))


def mul(a,b):
    ar,ai=a;br,bi=b
    return ar*br-ai*bi,ar*bi+ai*br


def add(a,b):
    return a[0]+b[0],a[1]+b[1]


def kron(a,b):
    ar,ai=a;br,bi=b
    n,m=ar.nrows(),br.nrows()
    real,imag=[],[]
    for i in range(n*m):
        for j in range(n*m):
            xr,xi=ar[i//m,j//m],ai[i//m,j//m]
            yr,yi=br[i%m,j%m],bi[i%m,j%m]
            real.append(xr*yr-xi*yi);imag.append(xr*yi+xi*yr)
    return fmpq_mat(n*m,n*m,real),fmpq_mat(n*m,n*m,imag)


def direct_horner(a,coefficients):
    n,m=len(a),len(coefficients[0])
    operator=kron(pair(a),identity(m))
    diagonal=[kron(identity(n),pair(b)) for b in coefficients]
    result=diagonal[-1]
    for b in reversed(diagonal[:-1]):
        result=add(mul(operator,result),b)
    return result


def direct_powers(a,coefficients):
    n,m=len(a),len(coefficients[0])
    base=pair(a)
    p=identity(n)
    result=(fmpq_mat(n*m,n*m),fmpq_mat(n*m,n*m))
    for b in coefficients:
        result=add(result,kron(p,pair(b)))
        p=mul(p,base)
    return result


def fractions(matrix):
    real,imag=matrix
    return tuple(tuple(Q(F(str(real[i,j])),F(str(imag[i,j]))) for j in range(real.ncols()))
                 for i in range(real.nrows()))


def direct_upper(t):
    n=len(t)
    if n==1:return sqrt_upper(t[0][0].norm_squared(),BITS)
    if n==2:
        a=bounded(sum((r[0].norm_squared() for r in t),F(0)))
        b=bounded(sum((r[1].norm_squared() for r in t),F(0)))
        w=t[0][0].conj()*t[0][1]+t[1][0].conj()*t[1][1]
        return sqrt_upper(bounded((a+b)/2+sqrt_upper(bounded(((a-b)/2)**2+w.norm_squared()),BITS)),BITS)
    frob=bounded(sum((x.norm_squared() for r in t for x in r),F(0)))
    absolute=[[sqrt_upper(x.norm_squared(),BITS) for x in r] for r in t]
    row=max(sum(r,F(0)) for r in absolute)
    column=max(sum((r[j] for r in absolute),F(0)) for j in range(n))
    return sqrt_upper(min(frob,bounded(row*column)),BITS)


def check_direct_norm(t,u):
    if len(t)<=2:return _norm_valid(t,u)
    if u<0:return False
    u2=bounded(u*u)
    n=len(t)
    rows=[F(0)]*n;columns=[F(0)]*n;frob=F(0)
    for i,r in enumerate(t):
        for j,v in enumerate(r):
            sq=v.norm_squared()
            frob+=sq
            x=sqrt_upper(sq,BITS)
            rows[i]+=x;columns[j]+=x
    return u2>=min(bounded(frob),bounded(max(rows)*max(columns)))


def direct_proof(a,b):
    exact,binding=matrix_input(a)
    coefficients,bb=coefficient_input(b)
    p={'schema':'dexted-dsp/research/flint-direct-polynomial/v1',
       'matrix_hex':binding,'coefficients_hex':bb,
       'evaluation':'sum(A^k tensor B_k); base-space-first'}
    try:
        upper=direct_upper(fractions(direct_horner(exact,coefficients)))
        return {**p,'status':'certified','norm_upper':pack(upper)}
    except (ArithmeticError,MemoryError):
        return {**p,'status':'unknown','reason':'direct resource limit'}


def verify_direct(p,a,b):
    try:
        exact,binding=matrix_input(a)
        coefficients,bb=coefficient_input(b)
        if (type(p) is not dict or set(p)!={'schema','matrix_hex','coefficients_hex',
                'evaluation','status','norm_upper'} or
                p['schema']!='dexted-dsp/research/flint-direct-polynomial/v1' or
                p['matrix_hex']!=binding or p['coefficients_hex']!=bb or
                p['evaluation']!='sum(A^k tensor B_k); base-space-first' or
                p['status']!='certified'):
            return False
        return check_direct_norm(fractions(direct_powers(exact,coefficients)),unpack(p['norm_upper']))
    except (ArithmeticError,ValueError,TypeError,KeyError,MemoryError):
        return False


def exact_gram_psd(t,u):
    """Independent exact real representation Gram PSD, outside timed lanes."""
    r,i=t;n=r.nrows();m=2*n
    real=fmpq_mat(m,m,[r[x%n,y%n] if (x<n)==(y<n) else
        (-i[x%n,y%n] if x<n else i[x%n,y%n]) for x in range(m) for y in range(m)])
    gram=real.transpose()*real
    u2=fq(u*u)
    g=[[(u2 if x==y else fmpq(0))-gram[x,y] for y in range(m)] for x in range(m)]
    for k in range(m):
        pivot=g[k][k]
        if pivot<0:return False
        if pivot==0:
            if any(g[k][j]!=0 for j in range(k+1,m)):return False
            continue
        for x in range(k+1,m):
            for y in range(x,m):
                v=g[x][y]-g[x][k]*g[k][y]/pivot
                g[x][y]=v;g[y][x]=v
    return True


def canonical(p):
    return json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def summary(samples):
    s=sorted(samples)
    def q(p):
        i=(len(s)-1)*p;k=int(i)
        return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
    return {'p50_ms':statistics.median(s)/1e6,'p95_ms':q(.95),'p99_ms':q(.99)}


def run():
    raw=FIXTURE.read_bytes();f=json.loads(raw)
    if (f['refinements'],f['trials'],f['warmups'],f['flint_version'])!=(12,30,5,flint.__version__):
        raise ValueError('frozen protocol or FLINT version mismatch')
    lanes={'disk':(bound_disk_matrix_polynomial,verify_disk_matrix_certificate),
           'quotient':(bound_quotient_matrix_polynomial,verify_quotient_matrix_certificate),
           'flint-direct':(direct_proof,verify_direct)}
    results=[]
    for case in f['cases']:
        a,b=inputs(case)
        samples={m:[] for m in METHODS}
        first,wires,proofs={},{},{}
        for i in range(36):
            order=METHODS[i%len(METHODS):]+METHODS[:i%len(METHODS)]
            if i%2:order=order[::-1]
            for method in order:
                producer,consumer=lanes[method]
                t=perf_counter_ns()
                p=producer(a,b)
                wire=canonical(p)
                valid=consumer(json.loads(wire),a,b)
                elapsed=perf_counter_ns()-t
                if p['status'] not in ('certified','unknown') or valid!=(p['status']=='certified'):
                    raise ValueError('producer/consumer mismatch '+case['id']+'/'+method)
                if method not in wires:wires[method]=wire;proofs[method]=p
                if wire!=wires[method]:raise ValueError('nondeterministic certificate')
                if i==0:first[method]=elapsed
                elif i>5:samples[method].append(elapsed)
        exact,_=matrix_input(a);coeffs,_=coefficient_input(b)
        t=direct_powers(exact,coeffs)
        horner=direct_horner(exact,coeffs)
        if t[0]!=horner[0] or t[1]!=horner[1]:
            raise ValueError('direct exact tensor evaluation mismatch')
        outputs={}
        for method in METHODS:
            p=proofs[method]
            approved=p['status']=='certified'
            gram_check=exact_gram_psd(t,unpack(p['norm_upper'])) if approved else None
            if approved and not gram_check:
                raise ValueError('independent Gram check failed '+case['id']+'/'+method)
            outputs[method]={'status':p['status'],'norm_upper':p.get('norm_upper'),
                             'proof_bytes':len(wires[method]),'proof_sha256':sha256(wires[method]).hexdigest(),
                             'gram_psd_check':gram_check,'reason':p.get('reason'),'reduced_degree':p.get('reduced_degree')}
        results.append({'id':case['id'],'base_dimension':len(a),'coefficient_dimension':len(b[0]),
                        'degree':len(b)-1,'matrix_hex':matrix_input(a)[1],
                        'coefficients_hex':coefficient_input(b)[1],
                        'outputs':outputs,'first_ns':first,'samples_ns':samples,
                        'summary':{m:summary(samples[m]) for m in METHODS}})
    return {'schema':'dexted-dsp/quotient-polynomial-pilot/v1',
            'source_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'fixture_sha256':sha256(raw).hexdigest(),'driver_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'source_hashes':{name:sha256((ROOT/'src/python/dexted_dsp/experimental/matrix'/name).read_bytes()).hexdigest()
                for name in ('matrix_quotient.py','matrix_quotient_verify.py','matrix_disk.py','matrix_disk_verify.py','matrix_tail.py','matrix_tail_verify.py','_matrix_exact.py')},
            'flint_binding':flint.__version__,'flint_library':getattr(flint,'__FLINT_VERSION__','unreported'),
            'host':platform.platform(),'python':sys.version,'processor':platform.processor(),
            'cases':len(results),'trials':30,'warmups':5,'timed_observations':len(results)*len(METHODS)*30,
            'results':results,
            'scope':'Same ideal tensor norm upper contract, full producer+canonical JSON+independent consumer. Exact FLINT evaluation and Gram PSD audit, not numerical SVD; shared CI host; no external reproduction or optimal norm guarantee.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result=run()
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print('F03E_EVIDENCE_JSON='+json.dumps(result,separators=(',',':')))
