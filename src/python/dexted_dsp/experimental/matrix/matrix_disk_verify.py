"""Independent trace-centered disk and binomial symbol certificate consumer."""
from __future__ import annotations

from fractions import Fraction as F
from math import comb
from dexted_dsp.experimental.matrix._matrix_exact import (Q,ZERO,ONE,THEOREM,bounded,matrix_input,
                            coefficient_input,unpack,unpack_q,sqrt_upper)

_SCHEMA='dexted-dsp/experimental/matrix-polynomial-disk/v1'


def _disk_valid(exact,center,radius):
    n=len(exact)
    if center.real*n!=sum((exact[i][i].real for i in range(n)),F(0)):
        return False
    if center.imag*n!=sum((exact[i][i].imag for i in range(n)),F(0)):
        return False
    if radius<0:return False
    if n==1:return True
    # Reconstruct trace(B^2) and Frobenius squared in explicit real arithmetic.
    b=tuple(tuple(x-center if i==j else x for j,x in enumerate(row))
            for i,row in enumerate(exact))
    frob=F(0);tr_re=F(0);tr_im=F(0)
    for i in range(n):
        for j in range(n):
            x,y=b[i][j],b[j][i]
            frob=bounded(frob+x.real*x.real+x.imag*x.imag)
            tr_re=bounded(tr_re+x.real*y.real-x.imag*y.imag)
            tr_im=bounded(tr_im+x.real*y.imag+x.imag*y.real)
    # Avoid relying on the producer's rounded square-root result:
    # radius^2 * 2n/(n-1) - frob >= |trace(B^2)|.
    margin=bounded(radius*radius*F(2*n,n-1)-frob)
    return margin>=0 and bounded(margin*margin)>=bounded(tr_re*tr_re+tr_im*tr_im)


def _translated(coefficients,center):
    """Independent binomial formula; weights shared across entries."""
    degree=len(coefficients)-1;n=len(coefficients[0])
    powers=[ONE]
    for _ in range(degree):powers.append(powers[-1]*center)
    out=[]
    for j in range(degree+1):
        weights=[powers[k-j].scale(F(comb(k,j))) for k in range(j,degree+1)]
        rowset=[]
        for i in range(n):
            row=[]
            for l in range(n):
                real=F(0);imag=F(0)
                for k,w in enumerate(weights,j):
                    v=coefficients[k][i][l]
                    real=bounded(real+v.real*w.real-v.imag*w.imag)
                    imag=bounded(imag+v.real*w.imag+v.imag*w.real)
                row.append(Q(real,imag))
            rowset.append(tuple(row))
        out.append(tuple(rowset))
    return tuple(out)


def _norm_valid(b,u):
    if u<0:return False
    n=len(b);u2=bounded(u*u)
    squares=[[x.norm_squared() for x in row] for row in b]
    if u2>=bounded(sum((x for row in squares for x in row),F(0))):
        return True
    rows=[F(0)]*n;cols=[F(0)]*n
    for i in range(n):
        for j in range(n):
            v=sqrt_upper(squares[i][j],128)
            rows[i]+=v;cols[j]+=v
    return u2>=bounded(max(rows)*max(cols))


def verify_disk_matrix_certificate(report,expected_matrix,expected_coefficients):
    """Independently verify a disk-only exact tensor norm upper certificate."""
    try:
        exact,binding=matrix_input(expected_matrix)
        coeffs,bb=coefficient_input(expected_coefficients)
        fields={'schema','matrix_hex','coefficients_hex','evaluation','theorem','symbol_method',
                'status','center','radius_upper','constant_upper','coefficient_norm_uppers',
                'symbol_upper','norm_upper'}
        if type(report) is not dict or set(report)!=fields:
            return False
        if (report['schema']!=_SCHEMA or report['status']!='certified' or
                report['matrix_hex']!=binding or report['coefficients_hex']!=bb or
                report['evaluation']!='sum(A^k tensor B_k); base-space-first' or
                report['theorem']!=THEOREM or report['symbol_method']!='trace-centered-disk'):
            return False
        center=unpack_q(report['center']);radius=unpack(report['radius_upper'])
        if not _disk_valid(exact,center,radius):return False
        constant=unpack(report['constant_upper'])
        if constant<1 or bounded((constant-1)**2)<2:return False
        wire=report['coefficient_norm_uppers']
        if type(wire) is not list or len(wire)!=len(coeffs):return False
        translated=_translated(coeffs,center)
        required,power=F(0),F(1)
        for b,x in zip(translated,wire):
            u=unpack(x)
            if not _norm_valid(b,u):return False
            required=bounded(required+u*power)
            power=bounded(power*radius)
        symbol,upper=unpack(report['symbol_upper']),unpack(report['norm_upper'])
        return symbol>=required and upper>=bounded(constant*symbol)
    except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
        return False
