"""R36 standalone producer-only feasibility. Not installed or runtime-admitted."""
from fractions import Fraction as F
from math import lcm,gcd
from collections import Counter
from dexted_dsp.experimental import matrix_quotient as mq, matrix_tail as mt
from dexted_dsp.experimental import _matrix_exact as _exact
from dexted_dsp.experimental.matrix_quotient import (
    _CoefficientRatios, _quotient_weights, _scale, _product, _add,
    _disk_arithmetic, _Z, _int, _mul, _powers, Q, bounded, pack, pack_q, sqrt_upper,
)
RAW_ZERO=(0,0,1)
LITERAL_CERTIFY=mq._certify
COUNTS=Counter()

def check_components(re,im,den):
    # A reduction never increases the absolute numerator or positive denominator.
    # For larger raw operands use the old rational check, not a raw-cap rejection.
    cap=_exact.MAX_BITS
    for num in (re,im):
        if max(abs(num).bit_length(),den.bit_length())>cap:
            _exact.bounded(F(num,den))

def materialize(matrix):
    return tuple(tuple(Q(F(r,d),F(i,d)) for r,i,d in row) for row in matrix)

def raw_norm(matrix):
    n=len(matrix); cap=_exact.MAX_BITS
    def literal():
        COUNTS['norm_decline']+=1
        return mt._norm_upper(materialize(matrix))
    if n==2:
        db,cb=(cap-2)//4,(cap-8)//4
        if db<1 or cb<0:return literal()
        scale=1
        for row in matrix:
            for r,i,d in row:
                if d.bit_length()>db:return literal()
                factor=d//gcd(scale,d)
                if scale.bit_length()+factor.bit_length()>db+1:return literal()
                scale*=factor
                if scale.bit_length()>db:return literal()
        vals=[]
        for row in matrix:
            for r,i,d in row:
                factor=scale//d
                for num in (r,i):
                    if num and num.bit_length()+factor.bit_length()>cb+1:return literal()
                    value=num*factor
                    if value.bit_length()>cb:return literal()
                    vals.append(value)
        ar,ai,br,bi,cr,ci,dr,di=vals
        x=ar*ar+ai*ai+cr*cr+ci*ci
        y=br*br+bi*bi+dr*dr+di*di
        wr=ar*br+ai*bi+cr*dr+ci*di
        wi=ar*bi-ai*br+cr*di-ci*dr
        s2=scale*scale; delta=x-y
        trace=F(x+y,2*s2)
        radicand=bounded(F(delta*delta+4*(wr*wr+wi*wi),4*s2*s2))
        COUNTS['gram_raw']+=1
        return sqrt_upper(bounded(trace+sqrt_upper(radicand,mt._NORM_BITS)),mt._NORM_BITS)
    # Prevent raw allocation growth outside the conservative integer bound.
    # Literal norm remains responsible for tight-cap errors.
    if any(2*max(abs(r).bit_length(),abs(i).bit_length(),d.bit_length())+1>cap
           for row in matrix for r,i,d in row):
        return literal()
    def square(v):
        r,i,d=v
        return bounded(F(r*r+i*i,d*d))
    COUNTS['square_raw']+=1
    if n==1:return sqrt_upper(square(matrix[0][0]),mt._NORM_BITS)
    squares=[]; frobenius2=F(0)
    for row in matrix:
        squared_row=[]
        for value in row:
            squared=square(value)
            frobenius2+=squared
            squared_row.append(squared)
        squares.append(squared_row)
    frobenius2=bounded(frobenius2)
    absolute=[[sqrt_upper(s,mt._NORM_BITS) for s in row] for row in squares]
    row_max=max(sum(row,F(0)) for row in absolute)
    col_max=max(sum((row[j] for row in absolute),F(0)) for j in range(n))
    return sqrt_upper(min(frobenius2,bounded(row_max*col_max)),mt._NORM_BITS)

def raw_reduce(coefficients,scale,c,q,prepared):
    """Producer-owned scaling of already validated binary64 input ratios.

    Keep every original denominator _int and scalar _mul check. This input
    representation does not supply or certify the consumer's independent
    weights, scales, or prefix bounds.
    """
    n=len(q)-1;d=coefficients._count-1;m=coefficients._dimension
    real_num,real_den,imag_num,imag_den=coefficients._parts
    powers,weights,columns=(_quotient_weights(scale,c,q,d) if prepared is None else prepared)
    growth=(2*(d+1)-1).bit_length()
    out=[[[RAW_ZERO for _ in range(m)] for _ in range(m)] for _ in range(n)]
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
                    check_components(re,im,final_den)
                    out[r][i][j]=(re,im,final_den)
    while len(out)>1 and all(x==RAW_ZERO for row in out[-1] for x in row):out.pop()
    return tuple(tuple(tuple(row) for row in b) for b in out)


def candidate_certify(report,b,center,radius,scale,c,q,weights=None,witness=None):
    if type(b) is not _CoefficientRatios:
        COUNTS['literal_input'] += 1
        return LITERAL_CERTIFY(report,b,center,radius,scale,c,q,weights,witness)
    if witness is not None and witness[0]!=(_disk_arithmetic.MAX_BITS,_exact.MAX_BITS):
        witness=None
    if witness is None:
        scales=_powers(scale,len(q)-1)
        annihilator=[Q(F(x[0],scales[len(q)-1-j]),F(x[1],scales[len(q)-1-j]))
                     for j,x in enumerate(q)]
    COUNTS['raw_input'] += 1
    reduced=raw_reduce(b,scale,c,q,weights)
    bounds=[raw_norm(x) for x in reduced]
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


