"""Exact characteristic-quotient matrix-polynomial certificates (experimental).

A polynomial of a fixed n-dimensional matrix can be reduced to degree < n
before applying a rigorous disk bound. All reduction is exact; no eigenvalue
rounding, approximate cancellation or unverified theorem constant is used.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import lcm
from dexted_dsp.experimental.matrix import matrix_disk as _disk_arithmetic
from dexted_dsp.experimental.matrix import _matrix_exact as _exact
from dexted_dsp.experimental.matrix._matrix_exact import (Q, ZERO, ONE, THEOREM, MAX_DEGREE, MatrixBudgetError, bounded,
                           matrix_input, coefficient_input, pack, pack_q, sqrt_upper,
                           _CoefficientRatios, _quotient_coefficient_input,
                           _materialize_coefficient_ratios)
from dexted_dsp.experimental.matrix.matrix_disk import _disk, _int, _mul
from dexted_dsp.experimental.matrix.matrix_tail import _norm_upper

_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial-quotient/v1'
_Z = (0, 0)
_I = (1, 0)
_CONSTANT_FRACTION = F
_CONSTANT_Q = Q
_CONSTANT_CONSTRUCTORS = (F.__new__,F.__init__,Q.__new__,Q.__init__,Q.__post_init__)
_CONSTANT_BOUNDED = _exact.bounded


def _add(a,b):
    return _int(a[0]+b[0]),_int(a[1]+b[1])


def _sub(a,b):
    return _int(a[0]-b[0]),_int(a[1]-b[1])


def _product(a,b):
    if a==_Z or b==_Z:return _Z
    return (_int(_mul(a[0],b[0])-_mul(a[1],b[1])),
            _int(_mul(a[0],b[1])+_mul(a[1],b[0])))


def _scale(a,b):
    return _mul(a[0],b),_mul(a[1],b)


def _integral(x,scale):
    return (_mul(x.real.numerator,scale//x.real.denominator),
            _mul(x.imag.numerator,scale//x.imag.denominator))


def _powers(base,count):
    out=[1]
    for _ in range(count):out.append(_mul(out[-1],base))
    return out


def _matmul(a,b):
    n=len(a);out=[]
    for i in range(n):
        row=[]
        for j in range(n):
            x=_Z
            for k in range(n):x=_add(x,_product(a[i][k],b[k][j]))
            row.append(x)
        out.append(tuple(row))
    return tuple(out)


def _characteristic(a,center):
    """Newton trace identities over a scaled Gaussian integer matrix."""
    n=len(a)
    scale=lcm(center.real.denominator,center.imag.denominator)
    for row in a:
        for x in row:scale=_int(lcm(scale,x.real.denominator,x.imag.denominator))
    c=_integral(center,scale)
    h=tuple(tuple(_sub(_integral(x,scale),c) if i==j else _integral(x,scale)
                  for j,x in enumerate(row)) for i,row in enumerate(a))
    traces=[_Z]
    power=h
    for k in range(1,n+1):
        trace=_Z
        for i in range(n):trace=_add(trace,power[i][i])
        traces.append(trace)
        if k<n:power=_matmul(power,h)
    descending=[_I]
    for k in range(1,n+1):
        t=_Z
        for j in range(k):t=_add(t,_product(descending[j],traces[k-j]))
        if t[0]%k or t[1]%k:
            raise ArithmeticError('nonintegral Gaussian characteristic coefficient')
        descending.append((_int(-t[0]//k),_int(-t[1]//k)))
    return scale,c,tuple(reversed(descending))


def _quotient_weights(scale,c,q,degree):
    """Immutable scaled weights for (c+w)^k modulo the annihilator."""
    n=len(q)-1
    powers=tuple(_powers(scale,max(degree,n)))
    v=(_I,)+(_Z,)*(n-1)
    weights=[v]
    for _ in range(degree):
        lead=v[-1]
        v=tuple(_sub(_add(_product(c,v[j]),v[j-1] if j else _Z),
                     _product(lead,q[j])) for j in range(n))
        weights.append(v)
    weights=tuple(weights)
    try:
        columns=_quotient_columns(weights) if degree else None
    except MemoryError:
        # Optional contraction metadata must not replace the checked reducer.
        columns=None
    return powers,weights,columns


def _quotient_columns(weights):
    """Own immutable columns and component bounds; never cache a budget limit."""
    return tuple((column,max(abs(x).bit_length() for entry in column for x in entry))
                 for column in zip(*weights))


def _constant_identity_supported(coefficients,powers,weights,columns,n,m):
    """Admit only owned native values and the checked constant basis plan."""
    if (n<1 or columns is not None or type(coefficients) is not tuple or
            type(powers) is not tuple or len(powers)<n+1 or
            type(weights) is not tuple or len(weights)!=1):return False
    if (F is not _CONSTANT_FRACTION or Q is not _CONSTANT_Q or
            _exact.bounded is not _CONSTANT_BOUNDED or
            F.__new__ is not _CONSTANT_CONSTRUCTORS[0] or
            F.__init__ is not _CONSTANT_CONSTRUCTORS[1] or
            Q.__new__ is not _CONSTANT_CONSTRUCTORS[2] or
            Q.__init__ is not _CONSTANT_CONSTRUCTORS[3] or
            Q.__post_init__ is not _CONSTANT_CONSTRUCTORS[4]):return False
    if any(type(value) is not int for value in powers) or powers[0]!=1:return False
    basis=weights[0]
    if type(basis) is not tuple or len(basis)!=n:return False
    for index,pair in enumerate(basis):
        if (type(pair) is not tuple or len(pair)!=2 or
                type(pair[0]) is not int or type(pair[1]) is not int or
                pair!=(_I if index==0 else _Z)):return False
    matrix=coefficients[0]
    if type(matrix) is not tuple or len(matrix)!=m:return False
    for row in matrix:
        if type(row) is not tuple or len(row)!=m:return False
        for value in row:
            if (type(value) is not Q or type(value.real) is not F or
                    type(value.imag) is not F):return False
    return True


def _quotient_coefficients(coefficients,center,scale,c,q,prepared=None):
    """Compute integer quotient weights, then scale once per output entry.

    H=scale*(A-center*I), C=scale*center. The kth weight vector is
    (H+C)^k modulo the monic characteristic polynomial of H.
    """
    if type(coefficients) is _CoefficientRatios:
        try:
            return _quotient_coefficients_ratios(coefficients,scale,c,q,prepared)
        except MemoryError:
            coefficients=_materialize_coefficient_ratios(coefficients)
    n=len(q)-1;d=len(coefficients)-1;m=len(coefficients[0])
    powers,weights,columns=(_quotient_weights(scale,c,q,d) if prepared is None else prepared)
    if d==0:
        try:identity=_constant_identity_supported(coefficients,powers,weights,columns,n,m)
        except MemoryError:identity=False
        if identity:
            # Keep setup above: unused scale powers can still exhaust the old
            # budget. Each accepted positive denominator proves cap>=1, and the
            # checked integral components prove all omitted products by0/1 and
            # sums with0 safe. Nonzero output Q checks retain their dynamic order;
            # old zero outputs never constructed Q and must still skip them.
            for row in coefficients[0]:
                for value in row:
                    den=_int(lcm(1,value.real.denominator,value.imag.denominator))
                    entry=_integral(value,den)
                    if entry!=_Z:
                        _exact.bounded(value.real);_exact.bounded(value.imag)
            return (coefficients[0],)
    growth=(2*(d+1)-1).bit_length()
    out=[[[ZERO for _ in range(m)] for _ in range(m)] for _ in range(n)]
    for i in range(m):
        for j in range(m):
            seq=[b[i][j] for b in coefficients]
            den=1
            for x in seq:den=_int(lcm(den,x.real.denominator,x.imag.denominator))
            inputs=[_scale(_integral(x,den),powers[d-k]) for k,x in enumerate(seq)]
            final_den=_mul(den,powers[d])
            if columns is not None:
                input_bits=max(abs(x).bit_length() for entry in inputs for x in entry)
                room=_disk_arithmetic.MAX_BITS-input_bits-growth
            for r in range(n):
                if columns is not None and columns[r][1]<=room:
                    # Every old scalar product has bit-length sum <= MAX_BITS.
                    # Each complex component/prefix contains at most 2*(d+1)
                    # such products, so this bound also proves every old _int
                    # succeeds, including prefixes later canceled to zero.
                    re=im=0
                    for (ar,ai),(br,bi) in zip(inputs,columns[r][0]):
                        re+=ar*br-ai*bi
                        im+=ar*bi+ai*br
                    v=(re,im)
                else:
                    v=_Z
                    for k,entry in enumerate(inputs):
                        v=_add(v,_product(entry,weights[k][r]))
                # H=scale*w, so the coefficient of w^r gains scale^r.
                if v!=_Z:
                    re,im=_scale(v,powers[r])
                    out[r][i][j]=Q(F(re,final_den),F(im,final_den))
    while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
    return tuple(tuple(tuple(row) for row in b) for b in out)


def _quotient_coefficients_ratios(coefficients,scale,c,q,prepared):
    """Producer-owned scaling of already validated binary64 input ratios.

    Keep every original denominator _int and scalar _mul check. This input
    representation does not supply or certify the consumer's independent
    weights, scales, or prefix bounds.
    """
    n=len(q)-1;d=coefficients._count-1;m=coefficients._dimension
    real_num,real_den,imag_num,imag_den=coefficients._parts
    powers,weights,columns=(_quotient_weights(scale,c,q,d) if prepared is None else prepared)
    growth=(2*(d+1)-1).bit_length()
    out=[[[ZERO for _ in range(m)] for _ in range(m)] for _ in range(n)]
    for i in range(m):
        for j in range(m):
            indices=range(i*m+j,coefficients._count*m*m,m*m)
            den=1
            for index in indices:den=_int(lcm(den,real_den[index],imag_den[index]))
            inputs=[_scale((_mul(real_num[index],den//real_den[index]),
                            _mul(imag_num[index],den//imag_den[index])),powers[d-k])
                    for k,index in enumerate(indices)]
            final_den=_mul(den,powers[d])
            if columns is not None:
                input_bits=max(abs(x).bit_length() for entry in inputs for x in entry)
                room=_disk_arithmetic.MAX_BITS-input_bits-growth
            for r in range(n):
                if columns is not None and columns[r][1]<=room:
                    re=im=0
                    for (ar,ai),(br,bi) in zip(inputs,columns[r][0]):
                        re+=ar*br-ai*bi
                        im+=ar*bi+ai*br
                    v=(re,im)
                else:
                    v=_Z
                    for k,entry in enumerate(inputs):
                        v=_add(v,_product(entry,weights[k][r]))
                if v!=_Z:
                    re,im=_scale(v,powers[r])
                    out[r][i][j]=Q(F(re,final_den),F(im,final_den))
    while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
    return tuple(tuple(tuple(row) for row in b) for b in out)


def _report(binding,bb):
    return {'schema':_SCHEMA,'matrix_hex':binding,'coefficients_hex':bb,
            'evaluation':'sum(A^k tensor B_k); base-space-first',
            'theorem':THEOREM,'symbol_method':'characteristic-quotient-disk'}


def _prepared_witness(center,radius,scale,q):
    """Cache only checked, owned immutable wire fields for this fixed base."""
    limits=(_disk_arithmetic.MAX_BITS,_exact.MAX_BITS)
    scales=_powers(scale,len(q)-1)
    annihilator=[Q(F(x[0],scales[len(q)-1-j]),F(x[1],scales[len(q)-1-j]))
                 for j,x in enumerate(q)]
    center_wire=tuple(tuple(part) for part in pack_q(center))
    radius_wire=tuple(pack(radius))
    annihilator_wire=tuple(tuple(tuple(part) for part in pack_q(x)) for x in annihilator)
    if limits!=(_disk_arithmetic.MAX_BITS,_exact.MAX_BITS):return None
    return limits,center_wire,radius_wire,annihilator_wire


def _certify(report,b,center,radius,scale,c,q,weights=None,witness=None):
    if witness is not None and witness[0]!=(_disk_arithmetic.MAX_BITS,_exact.MAX_BITS):
        witness=None
    if witness is None:
        scales=_powers(scale,len(q)-1)
        annihilator=[Q(F(x[0],scales[len(q)-1-j]),F(x[1],scales[len(q)-1-j]))
                     for j,x in enumerate(q)]
    reduced=_quotient_coefficients(b,center,scale,c,q,weights)
    bounds=[_norm_upper(x) for x in reduced]
    symbol=F(0)
    for x in reversed(bounds):symbol=bounded(symbol*radius+x)
    factor=F(1) if len(reduced)==1 else bounded(1+sqrt_upper(F(2)))
    if witness is None:
        center_wire=pack_q(center)
        radius_wire=pack(radius)
        annihilator_wire=[pack_q(x) for x in annihilator]
    else:
        # Reports own every mutable list, including the nested rational pairs.
        center_wire=[list(part) for part in witness[1]]
        radius_wire=list(witness[2])
        annihilator_wire=[[list(part) for part in x] for x in witness[3]]
    return {**report,'status':'certified','center':center_wire,
            'radius_upper':radius_wire,'annihilator':annihilator_wire,
            'reduced_degree':len(reduced)-1,'coefficient_norm_uppers':[pack(x) for x in bounds],
            'constant_upper':pack(factor),'symbol_upper':pack(symbol),
            'norm_upper':pack(bounded(factor*symbol))}


def bound_quotient_matrix_polynomial(matrix,coefficients,*,theorem=THEOREM):
    """Rigorous tensor norm upper using exact Cayley-Hamilton reduction.

    Scope: represented finite binary64 complex A and coefficient matrices of
    dimensions 1..4; degree <=16. The original tensor polynomial and strict
    input identity are preserved. Constant reduced symbols use their direct
    coefficient norm rather than the Crouzeix factor. Exhaustion is UNKNOWN.
    """
    if theorem!=THEOREM:
        raise ValueError('theorem is not approved by the experimental theorem policy')
    a,binding=matrix_input(matrix);b,bb=_quotient_coefficient_input(coefficients)
    report=_report(binding,bb)
    try:
        center,radius=_disk(a)
        scale,c,q=_characteristic(a,center)
        return _certify(report,b,center,radius,scale,c,q)
    except (ArithmeticError,MemoryError):
        return {**report,'status':'unknown','reason':'exact quotient or norm resource budget exhausted'}


@dataclass(frozen=True,slots=True)
class _PreparedQuotient:
    # Trusted in-process context. Not a serializable proof or public constructor.
    _binding: tuple
    _degree: int
    _center: Q
    _radius: F
    _scale: int
    _c: tuple
    _q: tuple
    _weights: tuple
    _witness: tuple | None = None

    def bound(self,coefficients):
        b,bb=_quotient_coefficient_input(coefficients)
        if len(b)!=self._degree+1:
            raise ValueError('polynomial degree does not match prepared context')
        binding=[[list(cell) for cell in row] for row in self._binding]
        report=_report(binding,bb)
        try:
            return _certify(report,b,self._center,self._radius,self._scale,
                            self._c,self._q,self._weights,self._witness)
        except (ArithmeticError,MemoryError):
            return {**report,'status':'unknown','reason':'exact quotient or norm resource budget exhausted'}


def prepare_quotient_matrix(matrix,degree):
    """Prepare an owned immutable base/degree snapshot; no global cache.

    Exact setup can raise ArithmeticError/MemoryError on exhaustion. No proof
    is issued by setup. Bound reports retain the existing v1 wire format.
    """
    if type(degree) is not int or not 0<=degree<=MAX_DEGREE:
        raise ValueError('prepared degree outside the supported profile')
    a,binding=matrix_input(matrix)
    center,radius=_disk(a)
    scale,c,q=_characteristic(a,center)
    weights=_quotient_weights(scale,c,q,degree)
    try:
        witness=_prepared_witness(center,radius,scale,q)
    except (ArithmeticError,MemoryError):
        # Preparation formerly deferred these checks; preserve that behavior
        # if the optional witness cannot be computed within the same limits.
        witness=None
    return _PreparedQuotient(tuple(tuple(tuple(cell) for cell in row) for row in binding),
                             degree,center,radius,scale,c,q,weights,witness)
