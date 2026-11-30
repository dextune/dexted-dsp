"""Experimental, deliberately slow CPython protocol attestation, NOT production.

No trust is conferred by a passing screen: the exact dependency closure,
pre-import trust and private ABC API must be reviewed before integration.
"""
import _abc
import _operator
import abc
import builtins
import fractions
import hashlib
import json
import math
import numbers
import operator
import re
import sys
import types

T = type
MT = types.ModuleType
FT = types.FunctionType
CT = types.CodeType
ABC = abc.ABCMeta
MISSING = object()
RAW_TYPE = type.__getattribute__
RAW_MODULE = types.ModuleType.__getattribute__
RAW_OBJECT = object.__getattribute__
MODULES = (builtins, fractions, math, numbers, operator, abc, _abc, _operator)

class Decline(Exception):
    pass

def require(ok, reason):
    if not ok:
        raise Decline(reason)

def namespace(m):
    require(T(m) is MT, 'foreign-module')
    d = RAW_MODULE(m, '__dict__')
    require(T(d) is dict and all(T(k) is str for k in d) and T(d.get('__name__')) is str, 'foreign-module-keys')
    return d

def class_name(c):
    require(T(c) is T or T(c) is ABC, 'foreign-class')
    m, q = RAW_TYPE(c, '__module__'), RAW_TYPE(c, '__qualname__')
    require(T(m) is str and T(q) is str, 'foreign-class-name')
    return [m, q]

def raw_slot(c, name):
    for base in RAW_TYPE(c, '__mro__'):
        d = RAW_TYPE(base, '__dict__')
        if name in d:
            return d[name]
    return MISSING

def signature(checker, literal):
    """Full structural fingerprints for selected operation dependencies.
    Never inspect attributes of unrecognized objects. This is intentionally
    not an efficient runtime guard and does not prove closure completeness.
    """
    meta_state = RAW_TYPE(ABC, '__dict__')
    require(T(meta_state.get('__module__')) is str and not any(n in meta_state for n in ('__dict__','__mro__','__qualname__')), 'foreign-meta-metadata')
    mods = MODULES + (checker,)
    spaces = {id(namespace(m)): namespace(m)['__name__'] for m in mods}
    std = namespace(builtins)
    fns = namespace(fractions)
    ns = namespace(numbers)
    op = namespace(operator)
    mth = namespace(math)
    ab = namespace(abc)
    ac = namespace(_abc)
    cs = namespace(checker)
    F = cs.get('F', MISSING)
    B = cs.get('_Budget', MISSING)
    require(F is fns.get('Fraction') and T(F) is ABC and T(B) is T, 'foreign-class')
    require(ab.get('ABCMeta') is ABC, 'foreign-abc-meta')
    require(fns.get('math') is math and fns.get('numbers') is numbers
            and fns.get('operator') is operator, 'foreign-fraction-module')
    for m in mods:
        d = namespace(m)
        require(sys.modules.get(d['__name__']) is m, 'foreign-module-binding')

    def code(c):
        require(T(c) is CT, 'foreign-code')
        return [c.co_code.hex(), c.co_argcount, c.co_posonlyargcount,
                c.co_kwonlyargcount, c.co_nlocals, c.co_stacksize, c.co_flags,
                list(c.co_names), list(c.co_varnames), list(c.co_freevars),
                list(c.co_cellvars), c.co_filename, c.co_firstlineno,
                c.co_exceptiontable.hex(), [value(x, set()) for x in c.co_consts]]

    def value(v, active):
        t = T(v)
        if v is MISSING: return ['missing']
        if v is None or v is NotImplemented or v is Ellipsis:
            return ['singleton', 'None' if v is None else 'NotImplemented' if v is NotImplemented else 'Ellipsis']
        if any(t is x for x in (str, int, bool)): return [t.__name__, v]
        if t is float: return ['float', v.hex()]
        if t is complex: return ['complex', v.real.hex(), v.imag.hex()]
        if t is bytes: return ['bytes', v.hex()]
        if t is tuple or t is list:
            # Only immutable tuples are expected in callable defaults/code.
            require(t is tuple, 'mutable-sequence')
            return ['tuple', [value(x, active) for x in v]]
        if t is frozenset:
            return ['frozenset', sorted([value(x, active) for x in v], key=lambda x: json.dumps(x, sort_keys=True))]
        if t is dict:
            require(all(T(k) is str for k in v), 'foreign-dict-keys')
            return ['dict', {k:value(x, active) for k,x in v.items()}]
        if t is CT: return ['code', code(v)]
        if t is T or t is ABC: return ['class', class_name(v)]
        if t is MT:
            require(any(v is m for m in mods), 'unknown-module')
            return ['module', namespace(v)['__name__']]
        if t is re.Pattern:
            return ['pattern', v.pattern, v.flags]
        if t is FT:
            if id(v) in active: return ['recursive-function', v.__qualname__]
            require(T(v.__globals__) is dict and id(v.__globals__) in spaces, 'foreign-function-globals')
            require(v.__builtins__ is std, 'foreign-function-builtins')
            require(all(T(k) is str for k in v.__globals__), 'foreign-function-global-keys')
            next_active = active | {id(v)}
            # co_names also contains attribute names; conservatively attest
            # any current global/builtin binding, even if not a LOAD_GLOBAL.
            deps = {}
            for name in v.__code__.co_names:
                if name in v.__globals__:
                    deps[name] = ['global', value(v.__globals__[name], next_active)]
                elif name in std:
                    deps[name] = ['builtin', value(std[name], next_active)]
            cells = [value(cell.cell_contents, next_active) for cell in (v.__closure__ or ())]
            return ['function', spaces[id(v.__globals__)], v.__qualname__,
                    code(v.__code__), value(v.__defaults__, next_active),
                    value(v.__kwdefaults__, next_active), cells, deps]
        if t is staticmethod or t is classmethod:
            return [t.__name__, value(v.__func__, active)]
        if t is property:
            return ['property', value(v.fget, active), value(v.fset, active), value(v.fdel, active)]
        if t is types.BuiltinFunctionType or t is types.BuiltinMethodType:
            owner = v.__self__
            return ['builtin-callable', v.__module__, v.__name__,
                    None if owner is None else value(owner, active)]
        if any(t is x for x in (types.WrapperDescriptorType, types.MethodDescriptorType,
                 types.ClassMethodDescriptorType, types.GetSetDescriptorType,
                 types.MemberDescriptorType)):
            return [t.__name__, class_name(v.__objclass__), v.__name__]
        raise Decline('unrecognized-value-type')

    def slots(c, names):
        return {'mro':[class_name(x) for x in RAW_TYPE(c, '__mro__')],
                'slots':{n:value(raw_slot(c,n),set()) for n in names}}

    fslots = ('__new__','__init__','__getattribute__','__setattr__','__getattr__',
              '__del__','__class__','__eq__','__ne__','__lt__','__gt__',
              '__bool__','__abs__','__neg__','__add__','__mul__','_add','_mul',
              '_richcmp','_from_coprime_ints','numerator','denominator',
              '_numerator','_denominator')
    mslots = ('__call__','__getattribute__','__getattr__','__instancecheck__','__subclasscheck__')
    bslots = ('__new__','__init__','__getattribute__','__setattr__','__getattr__','__del__',
              '__dict__','__class__','bits','remaining','check','charge','multiply','add','divide')
    entries = {
        'fraction':slots(F,fslots), 'meta':slots(ABC,mslots),
        'budget':slots(B,bslots),
        'rational':slots(ns['Rational'],('__subclasshook__','__getattribute__')),
        'integral':slots(ns['Integral'],('__subclasshook__','__getattribute__')),
        'literal':value(literal,set()),
        'math':{n:value(mth[n],set()) for n in ('gcd','isnan','isinf')},
        'operator':{n:value(op[n],set()) for n in ('lt','gt','add','mul')},
        'abc':{n:value(ab[n],set()) for n in ('get_cache_token',)},
        '_abc':{n:value(ac[n],set()) for n in ('_get_dump','get_cache_token','_abc_instancecheck','_abc_subclasscheck')},
    }
    return {name:hashlib.sha256(json.dumps(entry,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            for name,entry in entries.items()}

def cache_state():
    """Observe only, never warm numeric ABC caches."""
    R = namespace(numbers)['Rational']
    F = namespace(fractions)['Fraction']
    reg,pos,neg,version = _abc._get_dump(R)
    return {'version':version,'token':abc.get_cache_token(),
            'int_positive':any(w() is int for w in pos),
            'fraction_positive':any(w() is F for w in pos),
            'registry_size':len(reg),'positive_size':len(pos),'negative_size':len(neg)}

def dispatch(checker, literal, kernel, reference, p, budget):
    reason = None
    mismatches = []
    try:
        require(sys.implementation.name=='cpython' and tuple(sys.version_info[:3])==(3,12,3),'unsupported-runtime')
        require(sys.gettrace() is None and sys.getprofile() is None,'tracing')
        current = signature(checker,literal)
        mismatches = [k for k,v in reference.items() if current.get(k)!=v]
        require(not mismatches,'protocol-mismatch')
        cache = cache_state()
        require(cache['version']==cache['token'] and cache['int_positive']
                and cache['fraction_positive'],'cold-or-invalid-abc-cache')
        require(T(p) is list and 1<=len(p)<=65 and T(budget) is checker._Budget,'shape')
        state = RAW_OBJECT(budget,'__dict__')
        require(T(state) is dict and len(state)==2 and all(T(k) is str for k in state)
                and set(state)=={'bits','remaining'},'budget-state')
        cap,remaining=state['bits'],state['remaining']
        require(T(cap) is int and T(remaining) is int and 1<=cap<=262144
                and 0<=remaining<=1000000,'budget-range')
        require(all(T(v) is checker.F for v in p),'foreign-coefficient')
        ratios=[(v.numerator,v.denominator) for v in p]
        result=kernel(ratios,cap,remaining)
        require(result['admitted'],'integer-kernel-decline')
    except Decline as exc:
        reason=str(exc)
    except (AttributeError,KeyError,TypeError,ValueError,MemoryError,RecursionError) as exc:
        reason='attestation-error:'+T(exc).__name__
    if reason is not None:
        return False,reason,mismatches,None
    return True,'admitted',[],result
