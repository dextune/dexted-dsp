"""Independent consumer for characteristic-quotient certificates.

Checks q(A-cI)=0 directly by matrix Horner, reconstructs the remainder via
binomial expansion and modular powers of w, and checks the norm witnesses.
It does not import the producer's trace-identity or integer reduction code.
"""
from __future__ import annotations

from dataclasses import dataclass
import fractions as _fractions
from fractions import Fraction as F
import math as _math
from math import comb, gcd
from types import (BuiltinFunctionType as _BuiltinFunctionType,
                   FunctionType as _FunctionType, MemberDescriptorType as _MemberDescriptorType,
                   ModuleType as _ModuleType)
from . import _matrix_exact as _exact
from ._matrix_exact import (Q,ZERO,ONE,THEOREM,MAX_DEGREE,bounded,matrix_input,
                           coefficient_input,unpack,unpack_q,_CoefficientRatios,
                           _quotient_coefficient_input,_materialize_coefficient_ratios)
from .matrix_disk_verify import _disk_valid
from .matrix_tail_verify import _norm_valid

_SCHEMA='dexted-dsp/experimental/matrix-polynomial-quotient/v1'
_UNPREPARED=object()
_GLOBAL_MISSING=object()
_GLOBAL_MODULES=(_fractions,_math,_exact)


def _global_module_states():
    """Inspect only original plain module namespaces, without module hooks."""
    modules=(_fractions,_math,_exact)
    if any(module is not original or type(module) is not _ModuleType
           for module,original in zip(modules,_GLOBAL_MODULES)):
        return None
    fraction_state=_ModuleType.__getattribute__(_fractions,'__dict__')
    if fraction_state.get('math',_GLOBAL_MISSING) is not _math:
        return None
    return (fraction_state,_ModuleType.__getattribute__(_math,'__dict__'),
            _ModuleType.__getattribute__(_exact,'__dict__'))


_GLOBAL_INITIAL_MODULE_STATES=_global_module_states()
_GLOBAL_NATIVE_TYPES=(F,Q,(_GLOBAL_MISSING if _GLOBAL_INITIAL_MODULE_STATES is None else
                         _GLOBAL_INITIAL_MODULE_STATES[2].get('bounded',_GLOBAL_MISSING)))
_GLOBAL_META_TYPES=(type(F),type(Q),type(_CoefficientRatios))
_GLOBAL_META_MRO=type.__getattribute__(_GLOBAL_META_TYPES[0],'__mro__')
_GLOBAL_META_PROTOCOL=tuple(
    (name,next((type.__getattribute__(base,'__dict__')[name] for base in _GLOBAL_META_MRO
                if name in type.__getattribute__(base,'__dict__')),_GLOBAL_MISSING))
    for name in ('__call__','__getattribute__','__getattr__','__instancecheck__'))
_GLOBAL_PROTOCOLS=tuple(
    (cls,type.__getattribute__(cls,'__mro__'),tuple(
        (name,next((type.__getattribute__(base,'__dict__')[name]
                   for base in type.__getattribute__(cls,'__mro__')
                   if name in type.__getattribute__(base,'__dict__')),
                  _GLOBAL_MISSING)) for name in names))
    for cls,names in (
        (F,('__new__','__init__','__getattribute__','__setattr__','numerator','denominator',
            '_numerator','_denominator','_from_coprime_ints','__getattr__','__del__')),
        (Q,('__new__','__init__','__post_init__','__getattribute__','__setattr__',
            'real','imag','__getattr__','__del__')),
        (_CoefficientRatios,('__getattribute__','_count','_dimension','_parts',
                             '__getattr__','__del__'))))
_GLOBAL_RATIO_ACCESS=tuple(
    (name,type.__getattribute__(_CoefficientRatios,'__dict__').get(name,_GLOBAL_MISSING))
    for name in ('__getattribute__','__getattr__','_parts'))
_GLOBAL_ARITHMETIC=(() if _GLOBAL_INITIAL_MODULE_STATES is None else
                   (abs,max,_GLOBAL_INITIAL_MODULE_STATES[1].get('gcd',_GLOBAL_MISSING),
                    _GLOBAL_INITIAL_MODULE_STATES[2].get('abs',abs),
                    _GLOBAL_INITIAL_MODULE_STATES[2].get('max',max)))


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
    """Independent modular and center powers over one guarded integer scale.

    For c=C/S and q_j=Q_j/S, V_k/S**k represents w**k modulo q, while
    P_k/S**k represents c**k. Thus every term in binomial row k already has
    denominator S**k. This retains the modular/binomial derivation and does
    not use the producer's scaled (c+w) recurrence. Every original checked
    product, subtraction, scaled term and prefix is guarded before raw work.
    """
    n=len(q)-1
    if n<1:return None
    compiled=_integer_vector((center,)+tuple(q[:-1]))
    if compiled is None:return None
    denominator,values,_=compiled
    cr,ci=values[0];q_values=values[1:]
    center_bits=max(abs(cr).bit_length(),abs(ci).bit_length())
    q_bits=max(abs(part).bit_length() for value in q_values for part in value)
    denominator_bits=denominator.bit_length()
    v=((1,0),)+((0,0),)*(n-1);p=(1,0)
    wp=[v];cp=[p];w_bits=[1];p_bits=[1];powers=[1]
    for stage in range(1,degree+1):
        # Old complex products have two scalar products per component;
        # each modular update then subtracts from a shifted coefficient.
        # The old center recurrence has one checked complex multiplication.
        product_bits=w_bits[-1]+q_bits+1
        next_bits=max(w_bits[-1]+denominator_bits,product_bits)+1
        next_center_bits=p_bits[-1]+center_bits+1
        limit=_exact.MAX_BITS
        if (max(next_bits,next_center_bits)>limit or
                stage*denominator_bits>limit):return None
        powers.append(powers[-1]*denominator)
        lr,li=v[-1];out=[];largest=0
        for j,(qr,qi) in enumerate(q_values):
            sr,si=v[j-1] if j else (0,0)
            real=denominator*sr-(lr*qr-li*qi)
            imag=denominator*si-(lr*qi+li*qr)
            largest=max(largest,abs(real).bit_length(),abs(imag).bit_length())
            out.append((real,imag))
        v=tuple(out);wp.append(v);w_bits.append(largest)
        pr,pi=p
        p=(pr*cr-pi*ci,pr*ci+pi*cr)
        cp.append(p);p_bits.append(max(abs(p[0]).bit_length(),abs(p[1]).bit_length()))
    result=[]
    for k in range(degree+1):
        choices=tuple(comb(k,l) for l in range(k+1))
        # Each old prefix has at most 2*(k+1) scalar products over S**k.
        # Even if V_l is zero, this bound covers cp[k-l].scale(choose),
        # which the old path checks before skipping a zero product.
        product_bits=max(p_bits[k-l]+choose.bit_length()+w_bits[l]
                         for l,choose in enumerate(choices))
        growth=(2*(k+1)-1).bit_length()
        limit=_exact.MAX_BITS
        if product_bits+growth>limit or powers[k].bit_length()>limit:return None
        terms=[]
        for l,choose in enumerate(choices):
            real,imag=cp[k-l]
            terms.append((real*choose,imag*choose))
        row=[]
        for j in range(n):
            real=imag=0
            for l,(tr,ti) in enumerate(terms):
                wr,wi=wp[l][j]
                real+=tr*wr-ti*wi
                imag+=tr*wi+ti*wr
            row.append(Q(F(real,powers[k]),F(imag,powers[k])))
        result.append(tuple(row))
    return tuple(result)


def _binomial_weights(center,q,degree):
    if degree==0:
        n=len(q)-1
        # The old first term ONE.scale(1) requires one bit even when all
        # coefficients vanish. Retain that checked Q before the exact basis.
        one=Q(F(1))
        return ((one,)+(ZERO,)*(n-1),) if n>0 else ((),)
    # Zero center has no costly dense binomial transform to amortize scaling.
    if center==ZERO:return _binomial_weights_fraction(center,q,degree)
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
    return _integer_reduce_vectors(inputs,m,count,columns,limit)


def _integer_reduce_vectors(inputs,m,count,columns,limit):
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


def _integer_ratio_vector(parts,indices):
    """Consumer-owned common scale, independent of producer input scaling."""
    real_num,real_den,imag_num,imag_den=parts
    limit=_exact.MAX_BITS
    denominator=1
    for index in indices:
        for other in (real_den[index],imag_den[index]):
            quotient=denominator//gcd(denominator,other)
            if quotient.bit_length()+other.bit_length()>limit+1:return None
            denominator=quotient*other
            if denominator.bit_length()>limit:return None
    entries=[];largest=0
    for index in indices:
        pair=[]
        for numerator,other in ((real_num[index],real_den[index]),
                                (imag_num[index],imag_den[index])):
            multiplier=denominator//other
            if abs(numerator).bit_length()+multiplier.bit_length()>limit+1:return None
            integer=numerator*multiplier
            bits=abs(integer).bit_length()
            if bits>limit:return None
            largest=max(largest,bits);pair.append(integer)
        entries.append(tuple(pair))
    return denominator,tuple(entries),largest


_GLOBAL_RATIO_HELPERS=(gcd,_integer_ratio_vector,_integer_reduce_vectors)

def _global_initial_capability():
    """Require native initial dependencies, including hooks predating import."""
    try:
        states=_global_module_states()
        if states is None:return False
        fraction_state,math_state,exact_state=states
        if (_GLOBAL_META_PROTOCOL[0][1] is not type.__dict__['__call__'] or
                _GLOBAL_META_PROTOCOL[1][1] is not type.__dict__['__getattribute__'] or
                _GLOBAL_META_PROTOCOL[2][1] is not _GLOBAL_MISSING or
                type(Q) is not type or type(_CoefficientRatios) is not type):
            return False
        fraction,complex_value,receipt=(dict(protocol) for _,_,protocol in _GLOBAL_PROTOCOLS)
        for name in ('__new__','_from_coprime_ints'):
            function=fraction[name]
            if name=='_from_coprime_ints' and function is _GLOBAL_MISSING:
                continue
            if type(function) in (staticmethod,classmethod):
                function=function.__func__
            if (type(function) is not _FunctionType or function.__module__!='fractions' or
                    function.__globals__ is not fraction_state):
                return False
        for name in ('numerator','denominator'):
            descriptor=fraction[name]
            if (type(descriptor) is not property or type(descriptor.fget) is not _FunctionType or
                    descriptor.fget.__globals__ is not fraction_state or
                    descriptor.fset is not None or descriptor.fdel is not None):
                return False
        for name in ('_numerator','_denominator'):
            descriptor=fraction[name]
            if (type(descriptor) is not _MemberDescriptorType or
                    descriptor.__objclass__ is not F or descriptor.__name__!=name):
                return False
        for name in ('__init__','__getattribute__','__setattr__'):
            if fraction[name] is not object.__dict__[name]:
                return False
        if any(fraction[name] is not _GLOBAL_MISSING for name in ('__getattr__','__del__')):
            return False
        for name in ('__new__','__getattribute__'):
            if complex_value[name] is not object.__dict__[name]:
                return False
        for name in ('__init__','__post_init__','__setattr__'):
            function=complex_value[name]
            if type(function) is not _FunctionType or function.__globals__ is not exact_state:
                return False
        for name in ('real','imag'):
            descriptor=complex_value[name]
            if (type(descriptor) is not _MemberDescriptorType or
                    descriptor.__objclass__ is not Q or descriptor.__name__!=name):
                return False
        if any(complex_value[name] is not _GLOBAL_MISSING for name in ('__getattr__','__del__')):
            return False
        if receipt['__getattribute__'] is not object.__dict__['__getattribute__']:
            return False
        for name in ('_count','_dimension','_parts'):
            descriptor=receipt[name]
            if (type(descriptor) is not _MemberDescriptorType or
                    descriptor.__objclass__ is not _CoefficientRatios or descriptor.__name__!=name):
                return False
        if any(receipt[name] is not _GLOBAL_MISSING for name in ('__getattr__','__del__')):
            return False
        bounded_function=exact_state.get('bounded',_GLOBAL_MISSING)
        if (type(bounded_function) is not _FunctionType or
                bounded_function.__globals__ is not exact_state):
            return False
        return all(type(function) is _BuiltinFunctionType and
                   function.__module__==module and function.__name__==name
                   for function,module,name in (
                       (gcd,'math','gcd'),(abs,'builtins','abs'),(max,'builtins','max'),
                       (math_state.get('gcd',_GLOBAL_MISSING),'math','gcd'),
                       (exact_state.get('abs',abs),'builtins','abs'),
                       (exact_state.get('max',max),'builtins','max')))
    except (AttributeError,TypeError,MemoryError):
        return False


_GLOBAL_NATIVE_CAPABILITY=_global_initial_capability()




def _global_dyadic_protocol():
    """Consumer-owned raw descriptor admission with no class hook calls."""
    if not _GLOBAL_NATIVE_CAPABILITY:return False
    states=_global_module_states()
    if states is None:return False
    fraction_state,math_state,exact_state=states
    if (F is not _GLOBAL_NATIVE_TYPES[0] or F is not fraction_state.get('Fraction',_GLOBAL_MISSING) or
            Q is not _GLOBAL_NATIVE_TYPES[1] or
            exact_state.get('bounded',_GLOBAL_MISSING) is not _GLOBAL_NATIVE_TYPES[2] or
            _CoefficientRatios is not _GLOBAL_PROTOCOLS[2][0]):return False
    if (any(type(cls) is not meta for (cls,_,_),meta in zip(_GLOBAL_PROTOCOLS,_GLOBAL_META_TYPES)) or
            type.__getattribute__(_GLOBAL_META_TYPES[0],'__mro__') is not _GLOBAL_META_MRO):
        return False
    for name,original in _GLOBAL_META_PROTOCOL:
        current=next((type.__getattribute__(base,'__dict__')[name] for base in _GLOBAL_META_MRO
                      if name in type.__getattribute__(base,'__dict__')),_GLOBAL_MISSING)
        if current is not original:return False
    for cls,mro,protocol in _GLOBAL_PROTOCOLS:
        if type.__getattribute__(cls,'__mro__') is not mro:return False
        for name,original in protocol:
            current=next((type.__getattribute__(base,'__dict__')[name] for base in mro
                          if name in type.__getattribute__(base,'__dict__')),_GLOBAL_MISSING)
            if current is not original:return False
    arithmetic=(abs,max,math_state.get('gcd',_GLOBAL_MISSING),
                exact_state.get('abs',abs),exact_state.get('max',max))
    return all(current is original for current,original in zip(arithmetic,_GLOBAL_ARITHMETIC))


def _global_ratio_access_supported():
    # This check precedes the one extra _parts read used by whole-request
    # compilation. Changed descriptors must reach the old loop directly.
    cls,mro,_=_GLOBAL_PROTOCOLS[2]
    return (_GLOBAL_NATIVE_CAPABILITY and _global_module_states() is not None and
            _CoefficientRatios is cls and
            type(cls) is _GLOBAL_META_TYPES[2] and
            type.__getattribute__(cls,'__mro__') is mro and
            all(type.__getattribute__(cls,'__dict__').get(name,_GLOBAL_MISSING) is original
                for name,original in _GLOBAL_RATIO_ACCESS))


def _global_dyadic_vectors(parts,count,m,columns):
    """Independently share a dyadic scale across one coefficient request.

    This is a consumer-owned representation; neither producer scaled values
    nor its bit proofs are reused. D is the maximum dyadic denominator and
    each old per-entry denominator divides it. The input bound N+bits(D)-1
    proves every old gcd/scaling estimate. The original contraction's guards
    then validate all rational prefixes and output construction; if its
    larger global scale declines, retry the original per-column compiler.
    Scalar and degree-one work retains that original route.
    """
    states=_global_module_states()
    if states is None:return None
    limit=states[2].get('MAX_BITS',_GLOBAL_MISSING)
    if (type(count) is not int or not 3<=count<=17 or type(m) is not int or
            not 2<=m<=4 or type(limit) is not int or limit<1 or
            type(parts) is not tuple or len(parts)!=4 or
            type(columns) is not tuple or not 1<=len(columns)<=4):return None
    if (gcd is not _GLOBAL_RATIO_HELPERS[0] or
            _integer_ratio_vector is not _GLOBAL_RATIO_HELPERS[1] or
            _integer_reduce_vectors is not _GLOBAL_RATIO_HELPERS[2]):return None
    if not _global_dyadic_protocol():return None
    area=m*m;size=count*area
    if any(type(column) is not tuple or len(column)!=size for column in parts):return None
    weight_bits=weight_den_bits=0
    for column in columns:
        if type(column) is not tuple or len(column)!=3:return None
        weight_den,entries,bits=column
        if (type(weight_den) is not int or weight_den<=0 or type(bits) is not int or bits<0
                or type(entries) is not tuple or len(entries)!=count):return None
        for pair in entries:
            if (type(pair) is not tuple or len(pair)!=2 or
                    type(pair[0]) is not int or type(pair[1]) is not int or
                    max(pair[0].bit_length(),pair[1].bit_length())>bits):return None
        weight_bits=max(weight_bits,bits)
        weight_den_bits=max(weight_den_bits,weight_den.bit_length())
    denominator=1;numerator_bits=0
    for rn,rd,imn,imd in zip(*parts):
        if (type(rn) is not int or type(rd) is not int or
                type(imn) is not int or type(imd) is not int):return None
        if rd<=0 or imd<=0 or rd&(rd-1) or imd&(imd-1):return None
        denominator=max(denominator,rd,imd)
        numerator_bits=max(numerator_bits,rn.bit_length(),imn.bit_length())
    denominator_bits=denominator.bit_length()
    input_bits=numerator_bits+denominator_bits-1
    growth=(2*count-1).bit_length()
    if (input_bits+weight_bits+growth>limit or
            denominator_bits+weight_den_bits>limit):return None
    real_num,real_den,imag_num,imag_den=parts
    values=tuple((rn<<(denominator_bits-rd.bit_length()),
                  imn<<(denominator_bits-imd.bit_length()))
                 for rn,rd,imn,imd in zip(real_num,real_den,imag_num,imag_den))
    # One proved bound suffices for the original contraction, which takes
    # only the maximum over columns. It need not scan the same flat data again.
    return [(denominator,values[entry::area],input_bits) for entry in range(area)]


def _integer_reduce_ratios(coefficients,columns):
    if columns is None:return None
    m=coefficients._dimension;count=coefficients._count;limit=_exact.MAX_BITS
    if (type(m) is int and m==4 and type(count) is int and count>=9 and
            _global_ratio_access_supported()):
        try:
            compiled=_global_dyadic_vectors(coefficients._parts,count,m,columns)
        except MemoryError:
            compiled=None
        if compiled is not None:
            reduced=_integer_reduce_vectors(compiled,m,count,columns,limit)
            if reduced is not None:return reduced
    area=m*m;inputs=[]
    for entry in range(area):
        vector=_integer_ratio_vector(coefficients._parts,range(entry,count*area,area))
        if vector is None:return None
        inputs.append(vector)
    return _integer_reduce_vectors(inputs,m,count,columns,limit)


def _reduce_ratios(coefficients,center,q,prepared,integer_columns):
    weights=_binomial_weights(center,q,len(coefficients)-1) if prepared is None else prepared
    if len(coefficients)==1:
        return _reduce(_materialize_coefficient_ratios(coefficients),center,q,weights,integer_columns)
    real_num,_,imag_num,_=coefficients._parts
    # Preserve independently checked weights before the zero shortcut.
    if not any(real_num) and not any(imag_num):
        zero=Q();m=coefficients._dimension
        return (tuple((zero,)*m for _ in range(m)),)
    columns=_integer_columns(weights) if integer_columns is _UNPREPARED else integer_columns
    try:
        reduced=_integer_reduce_ratios(coefficients,columns)
    except (ArithmeticError,MemoryError):
        reduced=None
    if reduced is not None:return reduced
    return _fraction_reduce(_materialize_coefficient_ratios(coefficients),weights)


def _reduce(coefficients,center,q,prepared=None,integer_columns=_UNPREPARED):
    if type(coefficients) is _CoefficientRatios:
        return _reduce_ratios(coefficients,center,q,prepared,integer_columns)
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
        a,binding=matrix_input(expected_matrix);b,bb=_quotient_coefficient_input(expected_coefficients)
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
            b,bb=_quotient_coefficient_input(expected_coefficients)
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
