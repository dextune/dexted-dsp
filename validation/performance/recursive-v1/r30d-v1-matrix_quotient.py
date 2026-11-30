"""Exact characteristic-quotient matrix-polynomial certificates (experimental).

A polynomial of a fixed n-dimensional matrix can be reduced to degree < n
before applying a rigorous disk bound. All reduction is exact; no eigenvalue
rounding, approximate cancellation or unverified theorem constant is used.
"""
from __future__ import annotations

from dataclasses import dataclass
import fractions as _fractions
from fractions import Fraction as F
import math as _math
from math import lcm
from types import (BuiltinFunctionType as _BuiltinFunctionType,
                   FunctionType as _FunctionType, MemberDescriptorType as _MemberDescriptorType,
                   ModuleType as _ModuleType)
from . import matrix_disk as _disk_arithmetic
from . import _matrix_exact as _exact
from ._matrix_exact import (Q, ZERO, ONE, THEOREM, MAX_DEGREE, MatrixBudgetError, bounded,
                           matrix_input, coefficient_input, pack, pack_q, sqrt_upper,
                           _CoefficientRatios, _quotient_coefficient_input,
                           _materialize_coefficient_ratios)
from .matrix_disk import _disk, _int, _mul
from .matrix_tail import _norm_upper

_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial-quotient/v1'
_Z = (0, 0)
_I = (1, 0)
_CONSTANT_FRACTION = F
_CONSTANT_Q = Q
_CONSTANT_CONSTRUCTORS = (F.__new__,F.__init__,Q.__new__,Q.__init__,Q.__post_init__)
_CONSTANT_BOUNDED = _exact.bounded
_GLOBAL_MISSING = object()
_GLOBAL_MODULES = (_fractions,_math,_exact,_disk_arithmetic)


def _global_module_states():
    """Decline foreign modules before observing any optional dependency."""
    modules=(_fractions,_math,_exact,_disk_arithmetic)
    if any(module is not original or type(module) is not _ModuleType
           for module,original in zip(modules,_GLOBAL_MODULES)):
        return None
    fraction_state=_ModuleType.__getattribute__(_fractions,'__dict__')
    if fraction_state.get('math',_GLOBAL_MISSING) is not _math:
        return None
    return (fraction_state,_ModuleType.__getattribute__(_math,'__dict__'),
            _ModuleType.__getattribute__(_exact,'__dict__'),
            _ModuleType.__getattribute__(_disk_arithmetic,'__dict__'))


_GLOBAL_INITIAL_MODULE_STATES = _global_module_states()
_GLOBAL_META_TYPES = (type(F),type(Q),type(_CoefficientRatios))
_GLOBAL_META_MRO = type.__getattribute__(_GLOBAL_META_TYPES[0],'__mro__')
_GLOBAL_META_PROTOCOL = tuple(
    (name,next((type.__getattribute__(base,'__dict__')[name] for base in _GLOBAL_META_MRO
                if name in type.__getattribute__(base,'__dict__')),_GLOBAL_MISSING))
    for name in ('__call__','__getattribute__','__getattr__','__instancecheck__'))
_GLOBAL_PROTOCOLS = tuple(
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
_GLOBAL_ARITHMETIC = (() if _GLOBAL_INITIAL_MODULE_STATES is None else
                     (abs,max,_GLOBAL_INITIAL_MODULE_STATES[1].get('gcd',_GLOBAL_MISSING),
                      _GLOBAL_INITIAL_MODULE_STATES[3].get('abs',abs),
                      _GLOBAL_INITIAL_MODULE_STATES[2].get('abs',abs),
                      _GLOBAL_INITIAL_MODULE_STATES[2].get('max',max)))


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


_GLOBAL_SCALE_HELPERS = (_int, _mul, _scale, lcm)

def _global_initial_capability():
    """Require native initial dependencies, including hooks predating import."""
    try:
        states=_global_module_states()
        if states is None:return False
        fraction_state,math_state,exact_state,disk_state=states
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
        for function in (_int,_mul):
            if type(function) is not _FunctionType or function.__globals__ is not disk_state:
                return False
        return all(type(function) is _BuiltinFunctionType and
                   function.__module__==module and function.__name__==name
                   for function,module,name in (
                       (lcm,'math','lcm'),(abs,'builtins','abs'),(max,'builtins','max'),
                       (math_state.get('gcd',_GLOBAL_MISSING),'math','gcd'),
                       (disk_state.get('abs',abs),'builtins','abs'),
                       (exact_state.get('abs',abs),'builtins','abs'),
                       (exact_state.get('max',max),'builtins','max')))
    except (AttributeError,TypeError,MemoryError):
        return False


_GLOBAL_NATIVE_CAPABILITY=_global_initial_capability()




def _global_dyadic_protocol():
    """Inspect raw metadata without invoking speculative class descriptors."""
    if not _GLOBAL_NATIVE_CAPABILITY:return False
    states=_global_module_states()
    if states is None:return False
    fraction_state,math_state,exact_state,disk_state=states
    if (F is not _CONSTANT_FRACTION or F is not fraction_state.get('Fraction',_GLOBAL_MISSING) or
            Q is not _CONSTANT_Q or _CoefficientRatios is not _GLOBAL_PROTOCOLS[2][0] or
            exact_state.get('bounded',_GLOBAL_MISSING) is not _CONSTANT_BOUNDED):return False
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
                disk_state.get('abs',abs),exact_state.get('abs',abs),exact_state.get('max',max))
    return all(current is original for current,original in zip(arithmetic,_GLOBAL_ARITHMETIC))


def _global_dyadic_inputs(parts,count,dimension,powers,columns,n):
    """Compile a request-wide dyadic scale, preserving all old refusal sites.

    Admit coefficient dimension >=2 and degree >=2: the setup is shared by
    at least twelve complex entries. Scalar/degree-one requests retain the
    checked per-column route. All private receipt and column fields are
    validated as bounded native containers and integers before speculation.

    Let D be the largest positive dyadic denominator, N the largest input
    numerator bit length, P the largest used positive scale-power bit length,
    W the largest checked weight-column bound, and G=ceil(log2(2*count)).
    Integral inputs have at most N+bits(D)-1 bits. The sufficient condition
    N+bits(D)-1+2*P+W+G <= disk limit covers old input products, every complex
    contraction prefix, its final power scaling and all denominator prefixes.
    Every old column denominator divides D, so the same bounds cover the old
    smaller representation as well. Normalized output Fractions are identical.

    D*powers[k] is computed once per degree, then shifted for each denominator;
    every scalar input needs one multiplication rather than two. Only pure
    original constructors/helpers admit this whole-request speculation: old
    output callbacks could otherwise change the cap between input columns.
    """
    states=_global_module_states()
    if states is None:return None
    _,_,exact_state,disk_state=states
    limit=disk_state.get('MAX_BITS',_GLOBAL_MISSING)
    if (type(count) is not int or not 3<=count<=17 or type(dimension) is not int or
            not 2<=dimension<=4 or type(n) is not int or not 1<=n<=4 or
            type(limit) is not int or limit<1 or
            type(exact_state.get('MAX_BITS',_GLOBAL_MISSING)) is not int):
        return None
    if (_int is not _GLOBAL_SCALE_HELPERS[0] or
            disk_state.get('_int',_GLOBAL_MISSING) is not _GLOBAL_SCALE_HELPERS[0] or
            _mul is not _GLOBAL_SCALE_HELPERS[1] or
            disk_state.get('_mul',_GLOBAL_MISSING) is not _GLOBAL_SCALE_HELPERS[1] or
            _scale is not _GLOBAL_SCALE_HELPERS[2] or lcm is not _GLOBAL_SCALE_HELPERS[3]):
        return None
    if not _global_dyadic_protocol():return None
    if (type(parts) is not tuple or len(parts)!=4 or
            type(powers) is not tuple or len(powers)<max(count,n) or
            type(columns) is not tuple or len(columns)!=n):return None
    area=dimension*dimension;size=count*area
    if any(type(column) is not tuple or len(column)!=size for column in parts):return None
    power_bits=0
    for power in powers[:max(count,n)]:
        if type(power) is not int or power<=0:return None
        power_bits=max(power_bits,power.bit_length())
    weight_bits=0
    for column in columns:
        if type(column) is not tuple or len(column)!=2:return None
        entries,bits=column
        if (type(entries) is not tuple or len(entries)!=count or
                type(bits) is not int or bits<0):return None
        for pair in entries:
            if (type(pair) is not tuple or len(pair)!=2 or
                    type(pair[0]) is not int or type(pair[1]) is not int or
                    max(pair[0].bit_length(),pair[1].bit_length())>bits):return None
        weight_bits=max(weight_bits,bits)
    denominator=1;numerator_bits=0
    for rn,rd,imn,imd in zip(*parts):
        if (type(rn) is not int or type(rd) is not int or
                type(imn) is not int or type(imd) is not int):return None
        if rd<=0 or imd<=0 or rd&(rd-1) or imd&(imd-1):return None
        denominator=max(denominator,rd,imd)
        numerator_bits=max(numerator_bits,rn.bit_length(),imn.bit_length())
    growth=(2*count-1).bit_length()
    if numerator_bits+denominator.bit_length()-1+2*power_bits+weight_bits+growth>limit:
        return None
    final_den=denominator*powers[count-1]
    if not numerator_bits:
        # Weight/power setup already ran; the guard proves the old otherwise
        # unused denominator/power checks, even for an all-zero polynomial.
        return final_den,(),True
    real_num,real_den,imag_num,imag_den=parts
    scaled=[]
    for k in range(count):
        scale=denominator*powers[count-1-k]
        for index in range(k*area,(k+1)*area):
            scaled.append((real_num[index]*(scale>>(real_den[index].bit_length()-1)),
                           imag_num[index]*(scale>>(imag_den[index].bit_length()-1))))
    return final_den,tuple(scaled),False


def _quotient_coefficients_ratios(coefficients,scale,c,q,prepared):
    """Producer-owned scaling of already validated binary64 input ratios.

    A sufficiently bounded request may share a single positive dyadic scale.
    Guard misses keep every original denominator _int and scalar _mul check.
    This representation supplies no consumer weights, scales or prefix bounds.
    """
    n=len(q)-1;d=coefficients._count-1;m=coefficients._dimension
    real_num,real_den,imag_num,imag_den=coefficients._parts
    powers,weights,columns=(_quotient_weights(scale,c,q,d) if prepared is None else prepared)
    growth=(2*(d+1)-1).bit_length()
    out=[[[ZERO for _ in range(m)] for _ in range(m)] for _ in range(n)]
    compiled=None
    if type(m) is int and m==4 and type(d) is int and d>=8:
        try:
            compiled=_global_dyadic_inputs((real_num,real_den,imag_num,imag_den),d+1,m,
                                           powers,columns,n)
        except MemoryError:
            compiled=None
    if compiled is not None and compiled[2]:
        # Preserve even instrumented equality at the original final trim.
        # All skipped arithmetic preceded that point and is proved to fit.
        while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
        return tuple(tuple(tuple(row) for row in b) for b in out)
    for i in range(m):
        for j in range(m):
            indices=range(i*m+j,coefficients._count*m*m,m*m)
            if compiled is None:
                den=1
                for index in indices:den=_int(lcm(den,real_den[index],imag_den[index]))
                inputs=[_scale((_mul(real_num[index],den//real_den[index]),
                                _mul(imag_num[index],den//imag_den[index])),powers[d-k])
                        for k,index in enumerate(indices)]
                final_den=_mul(den,powers[d])
            else:
                final_den=compiled[0]
                inputs=compiled[1][i*m+j::m*m]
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
