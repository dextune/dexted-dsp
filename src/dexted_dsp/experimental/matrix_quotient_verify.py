"""Independent consumer for characteristic-quotient certificates.

Checks q(A-cI)=0 directly by matrix Horner, reconstructs the remainder via
binomial expansion and modular powers of w, and checks the norm witnesses.
It does not import the producer's trace-identity or integer reduction code.
"""
from __future__ import annotations

from fractions import Fraction as F
from math import comb
from ._matrix_exact import (Q,ZERO,ONE,THEOREM,bounded,matrix_input,
                           coefficient_input,unpack,unpack_q)
from .matrix_disk_verify import _disk_valid
from .matrix_tail_verify import _norm_valid

_SCHEMA='dexted-dsp/experimental/matrix-polynomial-quotient/v1'


def _times(a,b):
    return ZERO if a==ZERO or b==ZERO else a*b


def _sum(values):
    r=ZERO
    for x in values:
        if x!=ZERO:r=r+x
    return r


def _annihilates(a,center,q):
    n=len(a)
    if len(q)!=n+1 or q[-1]!=ONE:return False
    h=tuple(tuple(x-center if i==j else x for j,x in enumerate(row))
            for i,row in enumerate(a))
    v=tuple(tuple(ONE if i==j else ZERO for j in range(n)) for i in range(n))
    for coefficient in reversed(q[:-1]):
        v=tuple(tuple(_sum(_times(h[i][k],v[k][j]) for k in range(n))+
                      (coefficient if i==j else ZERO) for j in range(n)) for i in range(n))
    return all(x==ZERO for row in v for x in row)


def _reduce(coefficients,center,q):
    n=len(q)-1;degree=len(coefficients)-1;m=len(coefficients[0])
    # w^k modulo q, independent of the producer's scaled (c+w)^k recurrence.
    v=(ONE,)+(ZERO,)*(n-1);wp=[v]
    cp=[ONE]
    for _ in range(degree):
        lead=v[-1]
        v=tuple((v[j-1] if j else ZERO)-_times(lead,q[j]) for j in range(n))
        wp.append(v);cp.append(_times(cp[-1],center))
    weights=[]
    for k in range(degree+1):
        terms=[cp[k-l].scale(F(comb(k,l))) for l in range(k+1)]
        weights.append(tuple(_sum(_times(terms[l],wp[l][j]) for l in range(k+1))
                             for j in range(n)))
    out=[]
    for j in range(n):
        matrix=[]
        for i in range(m):
            row=[]
            for l in range(m):
                re=F(0);im=F(0)
                for k in range(degree+1):
                    x=coefficients[k][i][l];w=weights[k][j]
                    if x==ZERO or w==ZERO:continue
                    re=bounded(re+x.real*w.real-x.imag*w.imag)
                    im=bounded(im+x.real*w.imag+x.imag*w.real)
                row.append(Q(re,im))
            matrix.append(tuple(row))
        out.append(tuple(matrix))
    while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
    return tuple(out)


def verify_quotient_matrix_certificate(report,expected_matrix,expected_coefficients):
    try:
        a,binding=matrix_input(expected_matrix);b,bb=coefficient_input(expected_coefficients)
        fields={'schema','matrix_hex','coefficients_hex','evaluation','theorem','symbol_method',
                'status','center','radius_upper','annihilator','reduced_degree',
                'coefficient_norm_uppers','constant_upper','symbol_upper','norm_upper'}
        if type(report) is not dict or set(report)!=fields:return False
        if (report['schema']!=_SCHEMA or report['status']!='certified' or
                report['matrix_hex']!=binding or report['coefficients_hex']!=bb or
                report['evaluation']!='sum(A^k tensor B_k); base-space-first' or
                report['theorem']!=THEOREM or report['symbol_method']!='characteristic-quotient-disk'):
            return False
        center=unpack_q(report['center']);radius=unpack(report['radius_upper'])
        if not _disk_valid(a,center,radius):return False
        wire_q=report['annihilator']
        if type(wire_q) is not list or len(wire_q)!=len(a)+1:return False
        q=tuple(unpack_q(x) for x in wire_q)
        if not _annihilates(a,center,q):return False
        reduced=_reduce(b,center,q)
        degree=report['reduced_degree']
        if type(degree) is not int or degree!=len(reduced)-1:return False
        constant=unpack(report['constant_upper'])
        if degree==0:
            if constant!=1:return False
        elif constant<1 or bounded((constant-1)**2)<2:return False
        wire=report['coefficient_norm_uppers']
        if type(wire) is not list or len(wire)!=len(reduced):return False
        required=F(0);power=F(1)
        for matrix,x in zip(reduced,wire):
            u=unpack(x)
            if not _norm_valid(matrix,u):return False
            required=bounded(required+u*power)
            power=bounded(power*radius)
        symbol,upper=unpack(report['symbol_upper']),unpack(report['norm_upper'])
        return symbol>=required and upper>=bounded(constant*symbol)
    except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
        return False
