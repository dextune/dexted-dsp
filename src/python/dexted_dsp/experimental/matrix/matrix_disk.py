"""Experimental direct centered numerical-radius disks and symbol bounds.

A trace-centered disk needs no numerical-range polygon or LDL search.
Exact Gaussian-integer Horner translates the represented polynomial. The
separate consumer uses a binomial expansion and reconstructs the disk proof.
"""
from __future__ import annotations

from fractions import Fraction as F
from math import lcm
from dexted_dsp.experimental.matrix._matrix_exact import (Q, ZERO, THEOREM, MAX_BITS, MatrixBudgetError,
                           bounded, matrix_input, coefficient_input, pack,
                           pack_q, sqrt_upper)

_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial-disk/v1'
_BITS = 128


def _disk(exact):
    n = len(exact)
    center = sum((exact[i][i] for i in range(n)), ZERO).scale(F(1,n))
    if n == 1:
        return center, F(0)
    b = tuple(tuple(x-center if i==j else x for j,x in enumerate(row))
              for i,row in enumerate(exact))
    frob = bounded(sum((x.norm_squared() for row in b for x in row),F(0)))
    trace2 = sum((b[i][j]*b[j][i] for i in range(n) for j in range(n)),ZERO)
    radicand = bounded(F(n-1,2*n)*(frob+sqrt_upper(trace2.norm_squared(),_BITS)))
    return center,sqrt_upper(radicand,_BITS)


def _int(value):
    if abs(value).bit_length()>MAX_BITS:
        raise MatrixBudgetError('translated integer bit budget exhausted')
    return value


def _mul(a,b):
    if a and b and abs(a).bit_length()+abs(b).bit_length()>MAX_BITS+1:
        raise MatrixBudgetError('translated integer product budget exhausted')
    return _int(a*b)


def _translate_integer(coefficients,center):
    """Entrywise Gaussian integer Horner with explicit positive common scale."""
    d=lcm(center.real.denominator,center.imag.denominator)
    cr=_int(center.real.numerator*(d//center.real.denominator))
    ci=_int(center.imag.numerator*(d//center.imag.denominator))
    n=len(coefficients[0]);degree=len(coefficients)-1
    # Powers of center denominator are independent of coefficient entries.
    scales=[1]
    for _ in range(degree):scales.append(_mul(scales[-1],d))
    out=[[[ZERO for _ in range(n)] for _ in range(n)] for _ in coefficients]
    for i in range(n):
        for j in range(n):
            seq=[b[i][j] for b in coefficients]
            den=1
            for x in seq:den=_int(lcm(den,x.real.denominator,x.imag.denominator))
            ints=[(_mul(x.real.numerator,den//x.real.denominator),
                   _mul(x.imag.numerator,den//x.imag.denominator)) for x in seq]
            values=[ints[-1]]
            for t in range(1,degree+1):
                result=[]
                for k in range(len(values)+1):
                    vr,vi=values[k] if k<len(values) else (0,0)
                    r=_int(_mul(cr,vr)-_mul(ci,vi))
                    z=_int(_mul(cr,vi)+_mul(ci,vr))
                    if k:
                        pr,pi=values[k-1]
                        r=_int(r+_mul(d,pr));z=_int(z+_mul(d,pi))
                    else:
                        pr,pi=ints[degree-t]
                        r=_int(r+_mul(scales[t],pr));z=_int(z+_mul(scales[t],pi))
                    result.append((r,z))
                values=result
            scale=_mul(den,scales[degree])
            for k,(r,z) in enumerate(values):
                out[k][i][j]=Q(F(r,scale),F(z,scale))
    return tuple(tuple(tuple(row) for row in b) for b in out)


def _norm_upper(b):
    squared=[[x.norm_squared() for x in row] for row in b]
    frob=bounded(sum((v for row in squared for v in row),F(0)))
    if len(b)==1:return sqrt_upper(frob,_BITS)
    absolute=[[sqrt_upper(v,_BITS) for v in row] for row in squared]
    row_max=max(sum(row,F(0)) for row in absolute)
    col_max=max(sum((row[j] for row in absolute),F(0)) for j in range(len(b)))
    return sqrt_upper(min(frob,bounded(row_max*col_max)),_BITS)


def bound_disk_matrix_polynomial(matrix, coefficients, *, theorem=THEOREM):
    """Certify the same tensor norm upper using a direct trace-centered disk.

    Fixed represented binary64 complex matrices of dimension 1..4, polynomial
    degree <=16. The disk-only proof does not certify a numerical-range polygon.
    No runtime/device safety or optimal norm claim is made.
    """
    if theorem!=THEOREM:
        raise ValueError('theorem is not approved by the experimental theorem policy')
    exact,binding=matrix_input(matrix)
    coeffs,bb=coefficient_input(coefficients)
    report={'schema':_SCHEMA,'matrix_hex':binding,'coefficients_hex':bb,
            'evaluation':'sum(A^k tensor B_k); base-space-first','theorem':THEOREM,
            'symbol_method':'trace-centered-disk'}
    try:
        center,radius=_disk(exact)
        shifted=_translate_integer(coeffs,center)
        bounds=[_norm_upper(b) for b in shifted]
        symbol=F(0)
        for v in reversed(bounds):symbol=bounded(symbol*radius+v)
        constant=bounded(1+sqrt_upper(F(2)))
        return {**report,'status':'certified','center':pack_q(center),
                'radius_upper':pack(radius),'constant_upper':pack(constant),
                'coefficient_norm_uppers':[pack(x) for x in bounds],
                'symbol_upper':pack(symbol),'norm_upper':pack(bounded(constant*symbol))}
    except (ArithmeticError,MemoryError):
        return {**report,'status':'unknown','reason':'disk or exact symbol resource budget exhausted'}
