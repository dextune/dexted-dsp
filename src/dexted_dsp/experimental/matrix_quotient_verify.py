"""Independent consumer for characteristic-quotient certificates.

Checks q(A-cI)=0 directly by matrix Horner, reconstructs the remainder via
binomial expansion and modular powers of w, and checks the norm witnesses.
It does not import the producer's trace-identity or integer reduction code.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import comb, gcd
from . import _matrix_exact as _exact
from ._matrix_exact import (Q,ZERO,ONE,THEOREM,MAX_DEGREE,bounded,matrix_input,
                           coefficient_input,unpack,unpack_q)
from .matrix_disk_verify import _disk_valid
from .matrix_tail_verify import _norm_valid

_SCHEMA='dexted-dsp/experimental/matrix-polynomial-quotient/v1'
_UNPREPARED=object()


def _times(a,b):
    return ZERO if a==ZERO or b==ZERO else a*b


def _sum(values):
    r=ZERO
    for x in values:
        if x!=ZERO:r=r+x
    return r


def _annihilates_fraction(a,center,q):
    n=len(a)
    if len(q)!=n+1 or q[-1]!=ONE:return False
    h=tuple(tuple(x-center if i==j else x for j,x in enumerate(row))
            for i,row in enumerate(a))
    v=tuple(tuple(ONE if i==j else ZERO for j in range(n)) for i in range(n))
    for coefficient in reversed(q[:-1]):
        v=tuple(tuple(_sum(_times(h[i][k],v[k][j]) for k in range(n))+
                      (coefficient if i==j else ZERO) for j in range(n)) for i in range(n))
    return all(x==ZERO for row in v for x in row)


def _integer_annihilates(h,q):
    """Guarded integer matrix Horner, independent of the producer's traces.

    If H_int=D*h and q_int=E*q, the stage-s numerator V represents the old
    Horner matrix as V/(E*D**s), starting with V=E*I. Representation/guard
    misses return None; a completed nonzero polynomial returns False.
    """
    n=len(h)
    compiled_h=_integer_vector(tuple(value for row in h for value in row))
    if compiled_h is None:return None
    compiled_q=_integer_vector(q)
    if compiled_q is None:return None
    denominator,h_values,h_bits=compiled_h
    coefficient_den,q_values,q_bits=compiled_q
    rows=tuple(h_values[i*n:(i+1)*n] for i in range(n))
    v=tuple(tuple((coefficient_den if i==j else 0,0) for j in range(n))
            for i in range(n))
    v_bits=coefficient_den.bit_length()
    denominator_bits=denominator.bit_length()
    coefficient_den_bits=coefficient_den.bit_length()
    growth=(2*n-1).bit_length()
    power=1
    for stage,(qr,qi) in enumerate(reversed(q_values[:-1]),1):
        # Each old complex product/prefix has at most 2*n scalar products.
        # The diagonal addition contributes q_int*D**stage. All denominators
        # divide E*D**stage; normalization can only reduce these bounds.
        # Check BEFORE multiplying powers, coefficients or matrix entries.
        product_bits=h_bits+v_bits+growth
        next_bits=max(product_bits,q_bits+stage*denominator_bits)+1
        limit=_exact.MAX_BITS
        if (next_bits>limit or
                coefficient_den_bits+stage*denominator_bits>limit):return None
        power*=denominator
        diagonal_real=qr*power;diagonal_imag=qi*power
        out=[];largest=0
        for i in range(n):
            row=[]
            for j in range(n):
                real=imag=0
                for k in range(n):
                    hr,hi=rows[i][k];vr,vi=v[k][j]
                    real+=hr*vr-hi*vi
                    imag+=hr*vi+hi*vr
                if i==j:
                    real+=diagonal_real;imag+=diagonal_imag
                largest=max(largest,abs(real).bit_length(),abs(imag).bit_length())
                row.append((real,imag))
            out.append(tuple(row))
        v=tuple(out);v_bits=largest
    return all(real==0 and imag==0 for row in v for real,imag in row)


def _annihilates(a,center,q):
    n=len(a)
    if len(q)!=n+1 or q[-1]!=ONE:return False
    if n==1:return _annihilates_fraction(a,center,q)
    # Preserve the original checked subtraction before integer compilation.
    h=tuple(tuple(x-center if i==j else x for j,x in enumerate(row))
            for i,row in enumerate(a))
    try:
        result=_integer_annihilates(h,q)
    except (ArithmeticError,MemoryError):
        result=None
    return _annihilates_fraction(a,center,q) if result is None else result


def _binomial_weights_fraction(center,q,degree):
    n=len(q)-1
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
    return tuple(weights)


def _integer_binomial_weights(center,q,degree):
    """Independent modular powers, followed by a guarded integer transform.

    The modular recurrence and center powers retain their original Q checks.
    Only the quadratic binomial transform changes representation; it does not
    use the producer's scaled (c+w) recurrence.
    """
    n=len(q)-1
    v=(ONE,)+(ZERO,)*(n-1);wp=[v];cp=[ONE]
    for _ in range(degree):
        lead=v[-1]
        v=tuple((v[j-1] if j else ZERO)-_times(lead,q[j]) for j in range(n))
        wp.append(v);cp.append(_times(cp[-1],center))
    centers=_integer_vector(cp)
    columns=_integer_columns(wp)
    if centers is None or columns is None:return None
    center_den,center_values,center_bits=centers
    limit=_exact.MAX_BITS
    # The old transform bounds each scaled center term, each complex product
    # and each partial sum as a Q. A component of any such partial sum has at
    # most 2*(degree+1) products; comb(k,l) is at most comb(degree,degree//2).
    # The bound also covers the individual terms/products, including terms
    # later multiplied by zero. Normalization only reduces these sizes.
    growth=(2*(degree+1)-1).bit_length()
    choose_bits=comb(degree,degree//2).bit_length()
    if center_bits+max(w[2] for w in columns)+choose_bits+growth>limit:return None
    if center_den.bit_length()+max(w[0].bit_length() for w in columns)>limit:
        return None
    scaled_columns=tuple((center_den*den,values) for den,values,_ in columns)
    result=[]
    for k in range(degree+1):
        terms=[]
        for l in range(k+1):
            real,imag=center_values[k-l];choose=comb(k,l)
            terms.append((real*choose,imag*choose))
        row=[]
        for denominator,values in scaled_columns:
            real=imag=0
            for (tr,ti),(wr,wi) in zip(terms,values):
                real+=tr*wr-ti*wi
                imag+=tr*wi+ti*wr
            row.append(Q(F(real,denominator),F(imag,denominator)))
        result.append(tuple(row))
    return tuple(result)


def _binomial_weights(center,q,degree):
    # These paths have no costly dense binomial transform to amortize scaling.
    if degree==0 or center==ZERO:return _binomial_weights_fraction(center,q,degree)
    try:
        result=_integer_binomial_weights(center,q,degree)
    except (ArithmeticError,MemoryError):
        result=None
    return _binomial_weights_fraction(center,q,degree) if result is None else result


def _fraction_reduce(coefficients,weights):
    """Original bounded-prefix reduction, also the exact fallback."""
    n=len(weights[0]);degree=len(coefficients)-1;m=len(coefficients[0])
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


def _integer_vector(values):
    """Scale a short complex rational vector, or decline this representation.

    The fractions were derived by the independent consumer. A common scale
    that cannot fit the existing budget is an optimization miss, not a failed
    mathematical check. In particular, non-dyadic annihilators are supported.
    """
    limit=_exact.MAX_BITS
    denominator=1
    for value in values:
        for part in (value.real,value.imag):
            other=part.denominator
            quotient=denominator//gcd(denominator,other)
            if quotient.bit_length()+other.bit_length()>limit+1:return None
            denominator=quotient*other
            if denominator.bit_length()>limit:return None
    entries=[];largest=0
    for value in values:
        pair=[]
        for part in (value.real,value.imag):
            multiplier=denominator//part.denominator
            if abs(part.numerator).bit_length()+multiplier.bit_length()>limit+1:
                return None
            integer=part.numerator*multiplier
            bits=abs(integer).bit_length()
            if bits>limit:return None
            largest=max(largest,bits);pair.append(integer)
        entries.append(tuple(pair))
    return denominator,tuple(entries),largest


def _integer_columns(weights):
    try:
        columns=tuple(_integer_vector(column) for column in zip(*weights))
        return None if any(column is None for column in columns) else columns
    except (ArithmeticError,MemoryError):
        return None


def _integer_reduce(coefficients,columns):
    if columns is None:return None
    m=len(coefficients[0]);count=len(coefficients);limit=_exact.MAX_BITS
    inputs=[]
    for i in range(m):
        for j in range(m):
            vector=_integer_vector(tuple(b[i][j] for b in coefficients))
            if vector is None:return None
            inputs.append(vector)
    # In the common denominator every old checked complex prefix is a sum
    # of at most 2*count integer products. Normalizing can only reduce its
    # numerator and denominator. These conservative bounds therefore prove
    # that bypassing intermediate Fraction objects cannot bypass an old
    # arithmetic-budget rejection. Otherwise use the original prefix checks.
    growth=(2*count-1).bit_length()
    if max(x[2] for x in inputs)+max(w[2] for w in columns)+growth>limit:
        return None
    if (max(x[0].bit_length() for x in inputs)+
            max(w[0].bit_length() for w in columns)>limit):
        return None
    out=[]
    for weight_den,weights,_ in columns:
        entries=[]
        for input_den,values,_ in inputs:
            real=imag=0
            for (xr,xi),(wr,wi) in zip(values,weights):
                real+=xr*wr-xi*wi
                imag+=xr*wi+xi*wr
            denominator=input_den*weight_den
            entries.append(Q(F(real,denominator),F(imag,denominator)))
        out.append(tuple(tuple(entries[i*m:(i+1)*m]) for i in range(m)))
    while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
    return tuple(out)


def _reduce(coefficients,center,q,prepared=None,integer_columns=_UNPREPARED):
    weights=_binomial_weights(center,q,len(coefficients)-1) if prepared is None else prepared
    # The independently derived degree-zero weights are (1,0,...,0), so
    # the remainder is exactly B0. Retain the original bounded Q/prefix
    # checks even if a trusted prepared context outlives a budget change.
    if len(coefficients)==1:
        for row in coefficients[0]:
            for value in row:
                bounded(value.real);bounded(value.imag)
        return (coefficients[0],)
    # Keep weight construction above this check: it can exhaust its budget
    # even for zero coefficients, and that original refusal must be retained.
    if not any(x.real or x.imag for b in coefficients for row in b for x in row):
        zero=Q();m=len(coefficients[0])
        return (tuple((zero,)*m for _ in range(m)),)
    columns=_integer_columns(weights) if integer_columns is _UNPREPARED else integer_columns
    try:
        reduced=_integer_reduce(coefficients,columns)
    except (ArithmeticError,MemoryError):
        reduced=None
    return _fraction_reduce(coefficients,weights) if reduced is None else reduced


_FIELDS={'schema','matrix_hex','coefficients_hex','evaluation','theorem','symbol_method',
         'status','center','radius_upper','annihilator','reduced_degree',
         'coefficient_norm_uppers','constant_upper','symbol_upper','norm_upper'}


def _header_valid(report,binding,bb):
    return (type(report) is dict and set(report)==_FIELDS and
            report['schema']==_SCHEMA and report['status']=='certified' and
            report['matrix_hex']==binding and report['coefficients_hex']==bb and
            report['evaluation']=='sum(A^k tensor B_k); base-space-first' and
            report['theorem']==THEOREM and
            report['symbol_method']=='characteristic-quotient-disk')


def _base_witness(report,a):
    center=unpack_q(report['center']);radius=unpack(report['radius_upper'])
    if not _disk_valid(a,center,radius):raise ValueError('invalid disk')
    wire_q=report['annihilator']
    if type(wire_q) is not list or len(wire_q)!=len(a)+1:
        raise ValueError('invalid annihilator')
    q=tuple(unpack_q(x) for x in wire_q)
    if not _annihilates(a,center,q):raise ValueError('invalid annihilation')
    return center,radius,q


def _check_norms(report,reduced,radius):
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


def verify_quotient_matrix_certificate(report,expected_matrix,expected_coefficients):
    try:
        a,binding=matrix_input(expected_matrix);b,bb=coefficient_input(expected_coefficients)
        if not _header_valid(report,binding,bb):return False
        center,radius,q=_base_witness(report,a)
        return _check_norms(report,_reduce(b,center,q),radius)
    except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
        return False


def _canonical_witness(center,radius,q):
    """Own the unique wire strings of an independently checked base witness.

    Regenerate these from the parsed values, not from the mutable report.
    Keep both parser budgets so a prepared context follows later cap changes.
    """
    values=(center.real,center.imag,radius)+tuple(
        part for value in q for part in (value.real,value.imag))
    encoded=tuple((hex(value.numerator),hex(value.denominator)) for value in values)
    bits=max(max(abs(value.numerator).bit_length(),value.denominator.bit_length())
             for value in values)
    chars=max(len(part) for pair in encoded for part in pair)
    return encoded[:2],encoded[2],tuple(zip(encoded[3::2],encoded[4::2])),bits,chars


def _wire_fraction_matches(value,expected):
    # Do not use nested container equality: it admits subclasses and calls
    # attacker-controlled __eq__ methods that the strict parser rejects.
    return (type(value) is list and len(value)==2 and
            type(value[0]) is str and type(value[1]) is str and
            value[0]==expected[0] and value[1]==expected[1])


def _wire_complex_matches(value,expected):
    return (type(value) is list and len(value)==2 and
            _wire_fraction_matches(value[0],expected[0]) and
            _wire_fraction_matches(value[1],expected[1]))


def _canonical_witness_matches(report,witness):
    center,radius,q,bits,chars=witness
    limit=_exact.MAX_BITS
    if bits>limit or chars>limit//4+4:return False
    if (not _wire_complex_matches(report['center'],center) or
            not _wire_fraction_matches(report['radius_upper'],radius)):return False
    wire_q=report['annihilator']
    return (type(wire_q) is list and len(wire_q)==len(q) and
            all(_wire_complex_matches(value,expected) for value,expected in zip(wire_q,q)))


@dataclass(frozen=True,slots=True)
class _PreparedQuotientVerifier:
    _binding: tuple
    _degree: int
    _center: Q
    _radius: F
    _q: tuple
    _weights: tuple
    _integer_columns: tuple | None
    _canonical_witness: tuple | None

    def verify(self,report,expected_coefficients):
        try:
            b,bb=coefficient_input(expected_coefficients)
            if len(b)!=self._degree+1:return False
            binding=[[list(cell) for cell in row] for row in self._binding]
            if not _header_valid(report,binding,bb):return False
            if self._canonical_witness is None:
                # Optional cache allocation can fail without changing validity.
                if (unpack_q(report['center'])!=self._center or
                        unpack(report['radius_upper'])!=self._radius):return False
                wire_q=report['annihilator']
                if type(wire_q) is not list or len(wire_q)!=len(self._q):return False
                if tuple(unpack_q(x) for x in wire_q)!=self._q:return False
            elif not _canonical_witness_matches(report,self._canonical_witness):return False
            reduced=_reduce(b,self._center,self._q,self._weights,self._integer_columns)
            return _check_norms(report,reduced,self._radius)
        except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
            return False


def prepare_quotient_verifier(expected_matrix,base_report,degree):
    """Independently validate the base witness against caller-owned matrix.

    Setup is not approval of base_report; verify each coefficient request.
    An invalid witness or exhausted setup raises; no unverified fallback.
    Context is trusted in-process, not serialized or accepted from a worker.
    """
    if type(degree) is not int or not 0<=degree<=MAX_DEGREE:
        raise ValueError('prepared degree outside the supported profile')
    a,binding=matrix_input(expected_matrix)
    if (type(base_report) is not dict or set(base_report)!=_FIELDS or
            base_report['matrix_hex']!=binding or base_report['schema']!=_SCHEMA or
            base_report['status']!='certified' or base_report['theorem']!=THEOREM or
            base_report['evaluation']!='sum(A^k tensor B_k); base-space-first' or
            base_report['symbol_method']!='characteristic-quotient-disk'):
        raise ValueError('invalid base witness header')
    center,radius,q=_base_witness(base_report,a)
    weights=_binomial_weights(center,q,degree)
    columns=_integer_columns(weights) if degree else None
    try:witness=_canonical_witness(center,radius,q)
    except MemoryError:witness=None
    return _PreparedQuotientVerifier(tuple(tuple(tuple(cell) for cell in row) for row in binding),
                                     degree,center,radius,q,weights,columns,witness)
