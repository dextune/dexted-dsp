"""Independent exact checker for v2 SOS claims.

No producer polynomial, prepared product, Bernstein split or Sturm helper is
imported. The checker expands the caller's rational coefficients, uses a
shared rational subdivision tree, and uses Euclidean rational remainders.
This is implementation diversity inside the project, not an external audit.
"""
from __future__ import annotations

import __future__ as _future_features
import abc as _jury_abc
from dataclasses import dataclass
import fractions as _fractions
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb, gcd, isfinite
# pathlib is already an unconditional package dependency. Freeze ABC state
# after its ordinary PathLike registration, before optional Jury admission.
from pathlib import Path as _jury_path_runtime
from sys import float_info
from types import BuiltinFunctionType as _BuiltinFunctionType, FunctionType as _FunctionType
from types import MemberDescriptorType as _MemberDescriptorType, ModuleType as _ModuleType
from weakref import ReferenceType as _ReferenceType

try:
    import _abc as _jury_abc_native
except ImportError:
    _jury_abc_native = None

from .model import Biquad, positive_gamma
from .request import bounded_take

# For the finite binary64, fixed-degree direct quadratic only. The largest
# conservative integer intermediate bound is 25,387 bits; see the proof note.
# Smaller caller limits keep the ordinary per-operation checked path.
_DIRECT_QUADRATIC_BITS = 32_768
_DIRECT_QUADRATIC_WORK = 64
_BINARY64_FLOATS = (float_info.radix, float_info.mant_dig,
                    float_info.max_exp, float_info.min_exp) == (2, 53, 1024, -1021)

# The Jury fast path is only for the ordinary immutable input and Fraction
# protocols. Keep constructor/accessor/arithmetic instrumentation on the
# literal original path, including its evaluation order.
_JURY_BIQUAD = Biquad
_JURY_FRACTION = F
_JURY_ABS = abs
_JURY_ISFINITE = isfinite
_JURY_MISSING = object()
_JURY_NUMBERS = _fractions.numbers
_JURY_NUMERIC_CLASSES = tuple((name, getattr(_JURY_NUMBERS, name)) for name in
                              ('Number', 'Complex', 'Real', 'Rational', 'Integral'))
_JURY_RATIONAL, _JURY_INTEGRAL = _JURY_NUMERIC_CLASSES[3][1], _JURY_NUMERIC_CLASSES[4][1]
_JURY_ABC_META = _jury_abc.ABCMeta
_JURY_ABC_GET_TOKEN = _jury_abc.get_cache_token
_JURY_ABC_PRIMITIVES = tuple(_jury_abc.__dict__.get(name) for name in
                           ('_abc_instancecheck', '_abc_subclasscheck'))
_JURY_FRACTION_GLOBALS = tuple((name, _fractions.__dict__.get(name, _JURY_MISSING))
    for name in ('Fraction', 'math', 'numbers', 'operator', 'Decimal',
                 'abs', 'isinstance', 'int', 'float', 'type', 'super'))
_JURY_ARITHMETIC = (_fractions.math.gcd, _fractions.operator.lt,
                    _fractions.operator.gt, _fractions.operator.le)
_JURY_OWN_FRACTION_NAMES = (
    '__new__', '__init__', '__getattribute__', '__setattr__', '__getattr__', '__del__',
    'numerator', 'denominator', '_numerator', '_denominator', '_from_coprime_ints',
    '__abs__', '__radd__', '__add__', '__rsub__', '_richcmp', '__gt__', '__lt__', '__le__',
    '__subclasshook__')
_JURY_INHERITED_NAMES = ('__init__', '__getattribute__', '__setattr__',
                        '__getattr__', '__del__', '__subclasshook__')
_JURY_RAW_PROTOCOL = tuple(
    (owner, type.__getattribute__(owner, '__mro__'),
     tuple((name, type.__getattribute__(owner, '__dict__').get(name, _JURY_MISSING))
           for name in names))
    for owner, names in ((Biquad, ('a', '__getattribute__', '__getattr__')),
                         (F, _JURY_OWN_FRACTION_NAMES),
                         *((base, _JURY_INHERITED_NAMES)
                           for base in type.__getattribute__(F, '__mro__')[1:-1]),
                         (_JURY_INTEGRAL, _JURY_INHERITED_NAMES),
                         (_JURY_ABC_META, ('__instancecheck__', '__subclasscheck__',
                                          '__getattribute__', '__getattr__', '__call__'))))


def _jury_reference_instancecheck(cls, instance):
    """Override for isinstance(instance, cls)."""
    return _abc_instancecheck(cls, instance)


def _jury_reference_subclasscheck(cls, subclass):
    """Override for issubclass(subclass, cls)."""
    return _abc_subclasscheck(cls, subclass)


def _jury_builtin(function, module, name):
    return (type(function) is _BuiltinFunctionType and function.__module__ == module
            and function.__name__ == name)


def _jury_default_abc_wrappers():
    """Recognize forwarding bytecode without running caller ABC hooks."""
    if type(_jury_abc_native) is not _ModuleType:
        return False
    fields = ('co_code', 'co_consts', 'co_names', 'co_varnames', 'co_argcount',
              'co_posonlyargcount', 'co_kwonlyargcount', 'co_nlocals',
              'co_stacksize', 'co_freevars', 'co_cellvars')
    for name, reference, primitive_name in (
            ('__instancecheck__', _jury_reference_instancecheck, '_abc_instancecheck'),
            ('__subclasscheck__', _jury_reference_subclasscheck, '_abc_subclasscheck')):
        function = type.__getattribute__(_JURY_ABC_META, '__dict__').get(name)
        primitive = _jury_abc_native.__dict__.get(primitive_name)
        if (type(function) is not _FunctionType
                or not _jury_builtin(primitive, '_abc', primitive_name)
                or function.__globals__ is not _jury_abc.__dict__
                or function.__globals__.get(primitive_name) is not primitive
                or function.__defaults__ is not None or function.__kwdefaults__ is not None
                or function.__closure__ is not None):
            return False
        code, expected = function.__code__, reference.__code__
        if (any(type(item) not in (str, type(None)) for item in code.co_consts)
                or any(getattr(code, field) != getattr(expected, field) for field in fields)
                or getattr(code, 'co_exceptiontable', b'') != getattr(expected, 'co_exceptiontable', b'')
                or (code.co_flags & ~_future_features.annotations.compiler_flag)
                != (expected.co_flags & ~_future_features.annotations.compiler_flag)):
            return False
    return True


def _jury_default_subclasses():
    # A public class declaration does not increment the ABC registration
    # token. In particular, Rational(float) may visit every real subclass.
    children = type.__subclasses__(_JURY_RATIONAL)
    return (len(children) == 2
            and all(child is _JURY_INTEGRAL or child is F for child in children)
            and not type.__subclasses__(_JURY_INTEGRAL)
            and not type.__subclasses__(F))


def _jury_initial_capability():
    """A conservative stdlib-only capability; ambiguity keeps Fraction work.

    Registry inspection is optional and never invokes a registered hook.
    The two reference bodies above are inspected as code and never called.
    Public registrations, subclass creation, descriptors, constructors and
    arithmetic instrumentation subsequently invalidate this capability.
    """
    try:
        meta_mro = type.__getattribute__(_JURY_ABC_META, '__mro__')
        meta_namespace = type.__getattribute__(_JURY_ABC_META, '__dict__')
        getattribute = next(type.__getattribute__(base, '__dict__')['__getattribute__']
                            for base in meta_mro
                            if '__getattribute__' in type.__getattribute__(base, '__dict__'))
        if (not _jury_builtin(_JURY_ABC_GET_TOKEN, '_abc', 'get_cache_token')
                or not _jury_builtin(_JURY_ABS, 'builtins', 'abs')
                or not _jury_builtin(_JURY_ISFINITE, 'math', 'isfinite')
                or not _jury_default_abc_wrappers()
                or getattribute is not type.__dict__['__getattribute__']
                or '__getattr__' in meta_namespace
                or not _jury_default_subclasses()):
            return None
        call = next(type.__getattribute__(base, '__dict__')['__call__'] for base in meta_mro
                    if '__call__' in type.__getattribute__(base, '__dict__'))
        if call is not type.__dict__['__call__']:
            return None
        token = _JURY_ABC_GET_TOKEN()
        inspector = _jury_abc_native.__dict__.get('_get_dump')
        if not _jury_builtin(inspector, '_abc', '_get_dump'):
            return None
        number, complex_class, real, rational, integral = (cls for _, cls in _JURY_NUMERIC_CLASSES)
        chain = (rational, real, complex_class, number, object)
        for cls, expected in ((F, (F,)+chain), (integral, (integral,)+chain),
                              (rational, chain), (real, chain[1:]),
                              (complex_class, chain[2:]), (number, chain[3:])):
            actual = type.__getattribute__(cls, '__mro__')
            if len(actual) != len(expected) or any(a is not b for a, b in zip(actual, expected)):
                return None
        for cls, registered in ((F, ()), (_JURY_RATIONAL, ()), (_JURY_INTEGRAL, (int,))):
            if type(cls) is not _JURY_ABC_META:
                return None
            state = inspector(cls)
            if type(state) is not tuple or len(state) != 4 or type(state[0]) is not set:
                return None
            registry = state[0]
            if len(registry) != len(registered):
                return None
            if any(type(ref) is not _ReferenceType
                   or not any(ref() is native for native in registered) for ref in registry):
                return None
        # Native Fraction callbacks may also have been installed before
        # import. Require the ordinary Python method provenance and slots.
        for owner in (F, integral, *chain[:-1]):
            if any(name in type.__getattribute__(owner, '__dict__')
                   for name in ('__del__', '__getattr__', '__subclasshook__')):
                return None
        for name in ('__new__', '__abs__', '__radd__', '__add__', '__rsub__',
                     '_richcmp', '__gt__', '__lt__', '__le__', '_from_coprime_ints'):
            function = type.__getattribute__(F, '__dict__').get(name)
            if function is None and name == '_from_coprime_ints':
                continue
            if type(function) in (staticmethod, classmethod):
                function = function.__func__
            if (type(function) is not _FunctionType or function.__module__ != 'fractions'
                    or function.__globals__ is not _fractions.__dict__):
                return None
        for name in ('numerator', 'denominator'):
            descriptor = type.__getattribute__(F, '__dict__').get(name)
            if (type(descriptor) is not property or type(descriptor.fget) is not _FunctionType
                    or descriptor.fget.__globals__ is not _fractions.__dict__):
                return None
        for name in ('_numerator', '_denominator'):
            descriptor = type.__getattribute__(F, '__dict__').get(name)
            if type(descriptor) is not _MemberDescriptorType or descriptor.__objclass__ is not F:
                return None
        for name in ('__init__', '__getattribute__', '__setattr__'):
            descriptor = next(type.__getattribute__(base, '__dict__')[name]
                              for base in type.__getattribute__(F, '__mro__')
                              if name in type.__getattribute__(base, '__dict__'))
            if descriptor is not object.__dict__[name]:
                return None
        if (not _jury_builtin(_JURY_ARITHMETIC[0], 'math', 'gcd')
                or any(not _jury_builtin(function, '_operator', name)
                       for function, name in zip(_JURY_ARITHMETIC[1:], ('lt', 'gt', 'le')))
                or _JURY_ABC_GET_TOKEN() != token):
            return None
        return token
    except (AttributeError, TypeError, MemoryError, StopIteration):
        return None


_JURY_ABC_TOKEN = _jury_initial_capability()


def _jury_native_protocol():
    if (_JURY_ABC_TOKEN is None or not _BINARY64_FLOATS
            or Biquad is not _JURY_BIQUAD or F is not _JURY_FRACTION
            or type(F) is not _JURY_ABC_META
            or abs is not _JURY_ABS or isfinite is not _JURY_ISFINITE
            or _jury_abc.ABCMeta is not _JURY_ABC_META
            or _jury_abc.get_cache_token is not _JURY_ABC_GET_TOKEN
            or _JURY_ABC_GET_TOKEN() != _JURY_ABC_TOKEN
            or any(_jury_abc.__dict__.get(name) is not original for name, original in
                   zip(('_abc_instancecheck', '_abc_subclasscheck'), _JURY_ABC_PRIMITIVES))
            or any(_fractions.__dict__.get(name, _JURY_MISSING) is not original
                   for name, original in _JURY_FRACTION_GLOBALS)
            or any(_JURY_NUMBERS.__dict__.get(name) is not original
                   for name, original in _JURY_NUMERIC_CLASSES)):
        return False
    for owner, original_mro, protocol in _JURY_RAW_PROTOCOL:
        if type.__getattribute__(owner, '__mro__') is not original_mro:
            return False
        namespace = type.__getattribute__(owner, '__dict__')
        if any(namespace.get(name, _JURY_MISSING) is not original for name, original in protocol):
            return False
    if any(current is not original for current, original in zip(
            (_fractions.math.gcd, _fractions.operator.lt, _fractions.operator.gt,
             _fractions.operator.le), _JURY_ARITHMETIC)):
        return False
    return _jury_default_subclasses()


class _Limit(ArithmeticError):
    pass


class _Budget:
    def __init__(self, bits, steps):
        if type(bits) is not int or not 1 <= bits <= 262_144:
            raise ValueError('invalid checker bit budget')
        if type(steps) is not int or not 0 <= steps <= 1_000_000:
            raise ValueError('invalid checker work budget')
        self.bits, self.remaining = bits, steps

    def check(self, value):
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.bits:
            raise _Limit('checker integer bit budget exhausted')
        return value

    def charge(self, count=1):
        if self.remaining < count:
            raise _Limit('checker arithmetic work budget exhausted')
        self.remaining -= count

    def multiply(self, a, b):
        self.charge()
        self.check(a)
        self.check(b)
        if (abs(a.numerator).bit_length()+abs(b.numerator).bit_length() > self.bits+1
                or a.denominator.bit_length()+b.denominator.bit_length() > self.bits+1):
            raise _Limit('checker product estimate exceeds bit budget')
        return self.check(a*b)

    def add(self, a, b):
        self.charge()
        self.check(a)
        self.check(b)
        if a.denominator.bit_length()+b.denominator.bit_length() > self.bits+1:
            raise _Limit('checker sum estimate exceeds bit budget')
        return self.check(a+b)

    def divide(self, a, b):
        if not b:
            raise ZeroDivisionError('zero polynomial divisor')
        return self.multiply(a, F(b.denominator, b.numerator))


def _trim(p):
    while len(p) > 1 and not p[-1]:
        p.pop()
    return p


def _multiply(a, b, budget):
    out = [F(0)]*(len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i+j] = budget.add(out[i+j], budget.multiply(x, y))
    return _trim(out)


def _square(x, y, z, budget):
    delta = budget.add(x, -z)
    return [budget.add(budget.multiply(delta, delta), budget.multiply(y, y)),
            budget.multiply(F(2), budget.multiply(y, budget.add(x, z))),
            budget.multiply(F(4), budget.multiply(x, z))]


def _polynomial_fraction(rows, gamma, budget):
    num, den, jury = [F(1)], [F(1)], []
    for section in rows:
        b0, b1, b2, a1, a2 = [budget.check(F(value)) for value in section.coefficients]
        jury.append((1-abs(a2), 1+a1+a2, 1-a1+a2))
        num = _multiply(num, _square(b0, b1, b2, budget), budget)
        den = _multiply(den, _square(F(1), a1, a2, budget), budget)
    g2 = budget.multiply(F(gamma), F(gamma))
    n = max(len(num), len(den))
    gap = [budget.add(budget.multiply(g2, den[i] if i < len(den) else F(0)),
                      -(num[i] if i < len(num) else F(0))) for i in range(n)]
    return _trim(gap), jury


def _polynomial_integer(rows, gamma):
    """Construct independently scaled dyadic products without touching a budget.

    A factor coefficient has magnitude below 2**4199. After j sections every
    integer convolution prefix is below 2**(1+4201*j), and its denominator
    divides 2**(2148*j). Each output sums at most three factor terms. The
    final gap has positive common denominator q*q*product(D_i*D_i).
    """
    if any(type(row) is not Biquad for row in rows):
        return None
    coefficients = [row.coefficients for row in rows]
    if any(len(values) != 5 or any(type(value) is not float or not isfinite(value)
                                  for value in values) for values in coefficients):
        return None

    def square(x, y, z):
        return [(x-z)**2+y*y, 2*y*(x+z), 4*x*z]

    def multiply(a, b):
        out = [0]*(len(a)+len(b)-1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                out[i+j] += x*y
        return _trim(out)

    num, den, jury = [1], [1], []
    denominator, work = 1, 0
    for values in coefficients:
        ratios = [value.as_integer_ratio() for value in values]
        scale = max(divisor for _, divisor in ratios)
        b0, b1, b2, a1, a2 = [numerator*(scale//divisor)
                               for numerator, divisor in ratios]
        jury.append((F(scale-abs(a2), scale), F(scale+a1+a2, scale),
                     F(scale-a1+a2, scale)))
        # Both factors retain all three entries, including trailing zeros.
        # Their original squares charge nine operations each, and each
        # convolution charges a multiply and add for every original pair.
        work += 18+6*(len(num)+len(den))
        num = multiply(num, square(b0, b1, b2))
        den = multiply(den, square(scale, a1, a2))
        denominator *= scale*scale
    p, q = gamma.as_integer_ratio()
    p2, q2 = p*p, q*q
    length = max(len(num), len(den))
    gap = [p2*(den[i] if i < len(den) else 0)-q2*(num[i] if i < len(num) else 0)
           for i in range(length)]
    work += 1+2*length
    denominator *= q2
    return [F(value, denominator) for value in _trim(gap)], jury, work


def _polynomial(rows, gamma, budget):
    if (type(rows) not in (list, tuple) or type(budget) is not _Budget
            or not 2 <= len(rows) <= 32 or not _BINARY64_FLOATS
            or type(gamma) is not float or not isfinite(gamma)
            or type(budget.bits) is not int or type(budget.remaining) is not int):
        return _polynomial_fraction(rows, gamma, budget)
    count = len(rows)
    # This proves every original coefficient/result check and denominator
    # estimate, including a cancelling final sum. The full work upper bound
    # is admitted before any optional expansion; trims determine the exact
    # debit afterward. Guard misses preserve the original partial failures.
    if (budget.bits < 4296*count+2149
            or budget.remaining < 12*count*count+22*count+3):
        return _polynomial_fraction(rows, gamma, budget)
    try:
        result = _polynomial_integer(rows, gamma)
    except MemoryError:
        result = None
    if result is None:
        return _polynomial_fraction(rows, gamma, budget)
    gap, jury, work = result
    budget.charge(work)
    return gap, jury


def _evaluate(p, x, budget):
    value = F(0)
    for coefficient in reversed(p):
        value = budget.add(budget.multiply(value, x), coefficient)
    return value


def _quadratic_extreme(p, budget, *, upper):
    """Exact max or min on [-1,1], without irrelevant vertex evaluation."""
    c, b, a = p
    center = budget.add(a, c)
    endpoints = (budget.add(center, -b), budget.add(center, b))
    extreme = max(endpoints) if upper else min(endpoints)
    # A concave quadratic can only improve its maximum at an interior vertex;
    # a convex quadratic can only improve its minimum there. Endpoints handle
    # affine/constant cases and vertices exactly on the boundary.
    if (a < 0 if upper else a > 0):
        twice_a = budget.multiply(F(2), a)
        if abs(b) < abs(twice_a):
            # q(-b/(2a)) = c - b*b/(4a). Every operation is budget checked.
            vertex = budget.add(c, -budget.divide(budget.multiply(b, b),
                                                 budget.multiply(F(2), twice_a)))
            extreme = max(extreme, vertex) if upper else min(extreme, vertex)
    return extreme


def _factorized_upper_uncached(rows, budget):
    upper = F(1)
    for row in rows:
        b0, b1, b2, a1, a2 = [budget.check(F(value)) for value in row.coefficients]
        n_hi = _quadratic_extreme(_square(b0, b1, b2, budget), budget, upper=True)
        d_lo = _quadratic_extreme(_square(F(1), a1, a2, budget), budget, upper=False)
        if d_lo <= 0:
            return None
        upper = budget.multiply(upper, budget.divide(n_hi, d_lo))
    return upper


def _factorized_upper(rows, budget):
    """Reuse independently derived ratios only inside this fixed-budget call."""
    if (type(rows) not in (list, tuple) or len(rows) < 2
            or any(type(row) is not Biquad for row in rows)):
        return _factorized_upper_uncached(rows, budget)
    try:
        repeated = len(set(rows)) < len(rows)
    except MemoryError:
        return _factorized_upper_uncached(rows, budget)
    if not repeated:
        # A distinct-only request cannot reuse work. Keep its entire checked
        # arithmetic on the original path, without retaining ratio receipts.
        return _factorized_upper_uncached(rows, budget)
    try:
        cache = {}
    except MemoryError:
        return _factorized_upper_uncached(rows, budget)
    upper = F(1)
    for row in rows:
        receipt = None
        if cache is not None:
            try:
                receipt = cache.get(row)
            except MemoryError:
                cache = None
        if receipt is None:
            remaining = budget.remaining
            b0, b1, b2, a1, a2 = [budget.check(F(value)) for value in row.coefficients]
            n_hi = _quadratic_extreme(_square(b0, b1, b2, budget), budget, upper=True)
            d_lo = _quadratic_extreme(_square(F(1), a1, a2, budget), budget, upper=False)
            if d_lo <= 0:
                return None
            ratio = budget.divide(n_hi, d_lo)
            if cache is not None:
                try:
                    cache[row] = ratio, remaining-budget.remaining
                except MemoryError:
                    cache = None
        else:
            ratio, steps = receipt
            # Identical immutable coefficients passed every bit check under
            # this same cap. Replay all their work, excluding the running
            # product below. All original charges are one operation each.
            if budget.remaining < steps:
                budget.charge(budget.remaining)
            budget.charge(steps)
        upper = budget.multiply(upper, ratio)
    return upper


def _factorized_bound(rows, gamma, budget):
    upper = _factorized_upper(rows, budget)
    return upper is not None and upper < budget.multiply(F(gamma), F(gamma))


def _sign(x):
    return (x > 0)-(x < 0)


def _same(value, expected):
    """Do not accept JSON true where the schema requires integer 1."""
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return value.keys() == expected.keys() and all(_same(value[key], item) for key, item in expected.items())
    if type(expected) is list:
        return len(value) == len(expected) and all(_same(a, b) for a, b in zip(value, expected))
    return value == expected


def _direct_quadratic_fraction(section, gamma, budget):
    """Independently reconstruct a bounded single-section rational witness.

    The guard covers mixed huge/subnormal inputs and gamma. There are at most
    35 scalar rational arithmetic operations; reserving 64 also covers the
    fixed construction overhead. No producer polynomial or witness is used.
    Returning None selects the general checked path rather than weakening a
    caller's smaller bit/work allowance.
    """
    values = section.coefficients
    if (not _BINARY64_FLOATS or budget.bits < _DIRECT_QUADRATIC_BITS
            or budget.remaining < _DIRECT_QUADRATIC_WORK
            or len(values) != 5 or type(gamma) is not float or not isfinite(gamma)
            or any(type(value) is not float or not isfinite(value) for value in values)):
        return None
    budget.charge(_DIRECT_QUADRATIC_WORK)
    b0, b1, b2, a1, a2 = map(F, values)
    # This separate rational expression deliberately does not use the
    # integer producer's squared-polynomial or content-reduction helpers.
    def square(x, y, z):
        return ((x-z)**2+y*y, 2*y*(x+z), 4*x*z)
    numerator, denominator = square(b0, b1, b2), square(F(1), a1, a2)
    g2 = F(gamma)**2
    c, b, a = [g2*d-n for n, d in zip(numerator, denominator)]
    degree = 2 if a else 1 if b else 0
    minus, plus = a-b+c, a+b+c
    interior = a > 0 and -2*a < b < 2*a
    vg = _sign(4*a*c-b*b) if interior else None
    proof = {'kind': 'quadratic', 'endpoint_signs': [_sign(minus), _sign(plus)],
             'interior_required': interior, 'vertex_gap_sign': vg}
    passed = minus > 0 and plus > 0 and (not interior or vg > 0)
    return degree, proof, 'certified' if passed else 'condition_failed'


def _direct_quadratic(section, gamma, budget):
    """Reconstruct the same witness with a consumer-owned integer scale.

    Built-in binary64 coefficients share a power-of-two denominator D. With
    gamma=p/q, the gap has positive common denominator q*q*D*D. Its integer
    coefficients are below 2**6348 and its vertex expression below 2**12699,
    including mixed largest/subnormal inputs. The existing 32768/64 admission
    therefore also bounds this independent, unreduced integer calculation.
    """
    if type(section) is not Biquad or type(gamma) is not float:
        return _direct_quadratic_fraction(section, gamma, budget)
    values = section.coefficients
    if (not _BINARY64_FLOATS or budget.bits < _DIRECT_QUADRATIC_BITS
            or budget.remaining < _DIRECT_QUADRATIC_WORK
            or len(values) != 5 or not isfinite(gamma)
            or any(type(value) is not float or not isfinite(value) for value in values)):
        return _direct_quadratic_fraction(section, gamma, budget)
    # Reserve at the original point. There is no speculative compilation or
    # retry after this debit; arithmetic allocation failures remain charged.
    budget.charge(_DIRECT_QUADRATIC_WORK)
    ratios = [value.as_integer_ratio() for value in values]
    scale = max(denominator for _, denominator in ratios)
    b0, b1, b2, a1, a2 = [numerator*(scale//denominator)
                           for numerator, denominator in ratios]
    def square(x, y, z):
        return ((x-z)**2+y*y, 2*y*(x+z), 4*x*z)
    numerator, denominator = square(b0, b1, b2), square(scale, a1, a2)
    p, q = gamma.as_integer_ratio()
    p2, q2 = p*p, q*q
    c, b, a = [p2*d-q2*n for n, d in zip(numerator, denominator)]
    degree = 2 if a else 1 if b else 0
    minus, plus = a-b+c, a+b+c
    interior = a > 0 and -2*a < b < 2*a
    vg = _sign(4*a*c-b*b) if interior else None
    proof = {'kind': 'quadratic', 'endpoint_signs': [_sign(minus), _sign(plus)],
             'interior_required': interior, 'vertex_gap_sign': vg}
    passed = minus > 0 and plus > 0 and (not interior or vg > 0)
    return degree, proof, 'certified' if passed else 'condition_failed'


def _bernstein(p, budget):
    n = len(p)-1
    power = []
    for k in range(n+1):
        value = F(0)
        for j in range(k, n+1):
            value = budget.add(value, budget.multiply(p[j], F(comb(j, k)*2**k*(-1)**(j-k))))
        power.append(value)
    result = []
    for i in range(n+1):
        value = F(0)
        for k in range(i+1):
            value = budget.add(value, budget.multiply(power[k], F(comb(i, k), comb(n, k))))
        result.append(value)
    return result


def _split_fraction(coefficients, budget):
    level = coefficients[:]
    left, right = [level[0]], [level[-1]]
    while len(level) > 1:
        level = [budget.multiply(budget.add(a, b), F(1, 2)) for a, b in zip(level, level[1:])]
        left.append(level[0])
        right.append(level[-1])
    return left, right[::-1]


def _split_integer(coefficients, bits):
    """Independent midpoint triangle over one bounded common denominator.

    At level k, its numerator has at most B+k bits and its denominator
    divides D*2**k. The bounds below prove that every original operand,
    result, sum-denominator estimate and multiplication by 1/2 would fit.
    This helper never changes the caller's work budget.
    """
    degree = len(coefficients)-1
    denominator_bits = min((bits+1)//2-degree+1, bits-degree)
    numerator_bits = bits-degree
    if bits < 2 or denominator_bits < 1 or numerator_bits < 0:
        return None
    denominator = 1
    for value in coefficients:
        if type(value) is not F:
            return None
        divisor = value.denominator
        if divisor.bit_length() > denominator_bits:
            return None
        factor = divisor//gcd(denominator, divisor)
        if denominator.bit_length()+factor.bit_length() > denominator_bits+1:
            return None
        denominator *= factor
        if denominator.bit_length() > denominator_bits:
            return None
    level = []
    for value in coefficients:
        numerator, factor = value.numerator, denominator//value.denominator
        if numerator and abs(numerator).bit_length()+factor.bit_length() > numerator_bits+1:
            return None
        scaled = numerator*factor
        if abs(scaled).bit_length() > numerator_bits:
            return None
        level.append(scaled)
    left, right = [coefficients[0]], [coefficients[-1]]
    while len(level) > 1:
        level = [a+b for a, b in zip(level, level[1:])]
        denominator <<= 1
        edge = F(level[0], denominator)
        left.append(edge)
        right.append(edge if len(level) == 1 else F(level[-1], denominator))
    return left, right[::-1]


def _split(coefficients, budget):
    if type(coefficients) not in (list, tuple) or len(coefficients) < 3:
        return _split_fraction(coefficients, budget)
    degree = len(coefficients)-1
    work = degree*(degree+1)
    if budget.remaining < work:
        return _split_fraction(coefficients, budget)
    try:
        result = _split_integer(coefficients, budget.bits)
    except MemoryError:
        result = None
    if result is None:
        return _split_fraction(coefficients, budget)
    # All original bit checks are proved safe. Debit the same two unit
    # operations per midpoint only after both output lists are complete.
    budget.charge(work)
    return result


def _verify_cover(proof, p, resources, budget, max_nodes):
    if type(proof) is not dict or set(proof) != {'kind', 'cover'}:
        return False
    cover = proof['cover']
    if type(cover) is not list or not 1 <= len(cover) <= min(50_000, (max_nodes+1)//2):
        return False
    for item in cover:
        if type(item) is not list or len(item) != 2:
            return False
        index, depth = item
        if (type(index) is not int or type(depth) is not int or not 0 <= depth <= 128
                or index < 0 or index.bit_length() > depth or index >= 1 << depth):
            return False
    stack = [(_bernstein(p, budget), 0, 0)]
    position, visited, max_depth = 0, 0, 0
    while stack:
        if visited >= max_nodes or position >= len(cover):
            return False
        coefficients, index, depth = stack.pop()
        visited += 1
        max_depth = max(max_depth, depth)
        target, target_depth = cover[position]
        if target == index and target_depth == depth:
            if min(coefficients) <= 0:
                return False
            position += 1
            continue
        if target_depth <= depth or target >> (target_depth-depth) != index:
            return False
        left, right = _split(coefficients, budget)
        stack.append((right, 2*index+1, depth+1))
        stack.append((left, 2*index, depth+1))
    return (position == len(cover) and resources['bernstein_nodes'] == visited
            and resources['bernstein_max_depth'] == max_depth)


def _normalized(p, budget):
    p = _trim(p)
    if p == [F(0)]:
        return p
    scale = abs(p[-1])
    return [budget.divide(v, scale) for v in p]


def _remainder(a, b, budget):
    r = list(a)
    while r != [F(0)] and len(r) >= len(b):
        shift = len(r)-len(b)
        factor = budget.divide(r[-1], b[-1])
        for j, value in enumerate(b):
            r[j+shift] = budget.add(r[j+shift], -budget.multiply(factor, value))
        _trim(r)
    return _normalized([-v for v in r], budget)


def _sturm(p, budget):
    if p == [F(0)] or not _evaluate(p, F(-1), budget) or not _evaluate(p, F(1), budget):
        return None
    a = _normalized(list(p), budget)
    b = _normalized([budget.multiply(F(i), a[i]) for i in range(1, len(a))], budget) if len(a) > 1 else [F(0)]
    minus, plus = [], []
    while True:
        minus.append(_sign(_evaluate(a, F(-1), budget)))
        plus.append(_sign(_evaluate(a, F(1), budget)))
        if b == [F(0)]:
            break
        a, b = b, _remainder(a, b, budget)
    def changes(values):
        values = [value for value in values if value != 0]
        return sum(values[i] != values[i-1] for i in range(1, len(values)))
    vm, vp = changes(minus), changes(plus)
    return {'kind': 'sturm', 'variations_minus': vm, 'variations_plus': vp,
            'roots_open_interval': vm-vp, 'sign_at_zero': _sign(p[0])}


def _claim_metadata_matches(report, sections_hex, digest, gamma, precision):
    fields = {'schema', 'method', 'status', 'certified', 'strict', 'denominator_stable',
              'precision', 'max_gain_hex', 'sections_hex', 'input_digest', 'degree',
              'proof', 'resources', 'reason', 'scope'}
    if type(report) is not dict or set(report) != fields:
        return False
    if (report['schema'] != 'dexted-dsp/cascade/v2' or report['method'] != 'prepared-integer-hybrid'
            or report['strict'] is not True or report['precision'] != precision
            or report['sections_hex'] != sections_hex
            or report['max_gain_hex'] != gamma.hex() or report['input_digest'] != digest
            or report['scope'] != 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'
            or report['status'] not in ('certified', 'condition_failed', 'denominator_not_schur')
            or report['certified'] is not (report['status'] == 'certified')
            or type(report['reason']) is not str or len(report['reason']) > 256):
        return False
    resources = report['resources']
    limits = {'bernstein_nodes': 100_000, 'bernstein_max_depth': 128,
              'sturm_steps': 1_000_000, 'peak_integer_bits': 262_144}
    if (type(resources) is not dict or set(resources) != set(limits)
            or any(type(resources[key]) is not int or not 0 <= resources[key] <= cap for key, cap in limits.items())):
        return False
    return type(report['proof']) is dict


def _jury_fraction(row):
    """Original independent Jury arithmetic, with unchanged accessor order."""
    a1, a2 = F(row.a[1]), F(row.a[2])
    return (1-abs(a2), 1+a1+a2, 1-a1+a2)


def _jury_integer(denominator):
    """Three sign-equivalent Jury quantities under a positive dyadic scale.

    Only the two denominator coefficients are read. No producer helper,
    polynomial, witness or cached preparation is used. Each binary64 ratio
    has a power-of-two denominator, so their maximum is a common multiple.
    """
    n1, d1 = denominator[1].as_integer_ratio()
    n2, d2 = denominator[2].as_integer_ratio()
    scale = d1 if d1 >= d2 else d2
    a1, a2 = n1*(scale//d1), n2*(scale//d2)
    return (scale-abs(a2), scale+a1+a2, scale-a1+a2)


def _jury_integer_rows(rows):
    """Compile every original denominator, or request the literal scope.

    Jury reconstruction has never charged the polynomial/checker budgets.
    Its private results are used only for strict signs and the first failed
    condition, so multiplying all three by one positive scale preserves the
    consumer's decision and rejection witness. All rows are retained, even
    when an earlier row is unstable. Four rows are required to amortize the
    complete native-protocol check; this dispatch is fixed before timing.
    """
    if type(rows) not in (list, tuple) or len(rows) < 4:
        return None
    try:
        native = _jury_native_protocol()
    except (AttributeError, MemoryError):
        native = False
    if native:
        # Inspect only side-effect-free built-in slots and values. A single
        # unsupported row sends the whole request through the literal path:
        # its accessors may change a protocol used by a subsequent row.
        try:
            denominators = []
            for row in rows:
                if type(row) is not Biquad:
                    native = False
                    break
                denominator = row.a
                if (type(denominator) is not tuple or len(denominator) != 3
                        or type(denominator[1]) is not float
                        or type(denominator[2]) is not float
                        or not isfinite(denominator[1]) or not isfinite(denominator[2])):
                    native = False
                    break
                denominators.append(denominator)
            if native:
                # Restoring a public subclass hook need not erase its ABC
                # caches. With native wrappers, registries and topology now
                # proved, these builtin checks run no caller hook and retain
                # the original Fraction(float)/reverse-int classification.
                instancecheck = _JURY_ABC_PRIMITIVES[0]
                if (instancecheck(_JURY_RATIONAL, 0.0)
                        or not instancecheck(_JURY_RATIONAL, 0)):
                    return None
                return [_jury_integer(denominator) for denominator in denominators]
        except (AttributeError, MemoryError):
            # Optional compilation has no budget debit or caller effects.
            # Preserve the original allocation/accessor/error sequence.
            pass
    return None


def _denominator_jury(rows):
    """Private standalone helper; the public checker owns its literal scope."""
    result = _jury_integer_rows(rows)
    return [_jury_fraction(row) for row in rows] if result is None else result


def _verify(report, expected_sections, max_gain, precision, max_integer_bits,
            max_sturm_steps, max_nodes):
    rows = bounded_take(expected_sections, 32, 'SOS sections')
    if not 1 <= len(rows) <= 32 or any(not isinstance(row, Biquad) for row in rows):
        return False
    if precision not in ('float32', 'float64'):
        return False
    if precision == 'float32' and any(
            Biquad.from_coefficients(row.coefficients, precision='float32').hex_coefficients() != row.hex_coefficients()
            for row in rows):
        return False
    if type(max_nodes) is not int or not 1 <= max_nodes <= 100_000:
        return False
    # Construction and cover checking have a checker-owned work budget.
    budget = _Budget(max_integer_bits, 1_000_000)
    sturm_budget = _Budget(max_integer_bits, max_sturm_steps)
    gamma = positive_gamma(max_gain)
    sections_hex = [row.hex_coefficients() for row in rows]
    original = {'precision': precision, 'sections_hex': sections_hex,
                'model': 'fixed-real-lti-sos'}
    digest = sha256(json.dumps(original, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if not _claim_metadata_matches(report, sections_hex, digest, gamma, precision):
        return False
    proof = report['proof']
    resources = report['resources']
    # Original denominators are checked even when their factors cancel.
    jury = _jury_integer_rows(rows)
    if jury is None:
        # Keep this loop in the original scope. Fraction finalizers or
        # constructor-installed weakref callbacks can observe the lifetime
        # of a1/a2 across rows and until this verification returns.
        jury = []
        for row in rows:
            a1, a2 = F(row.a[1]), F(row.a[2])
            jury.append((1-abs(a2), 1+a1+a2, 1-a1+a2))
    stable = all(value > 0 for row in jury for value in row)
    if report['denominator_stable'] is not stable:
        return False
    if not stable:
        i, j = next((i, j) for i, row in enumerate(jury) for j, value in enumerate(row) if value <= 0)
        return (report['status'] == 'denominator_not_schur' and report['degree'] is None
                and _same(proof, {'kind': 'jury', 'section_index': i, 'condition_index': j,
                                 'sign': _sign(jury[i][j])}))
    if proof.get('kind') == 'factorized':
        return (report['status'] == 'certified' and report['degree'] is None
                and _same(proof, {'kind': 'factorized'})
                and _factorized_bound(rows, gamma, budget))
    if len(rows) == 1 and proof.get('kind') == 'quadratic':
        direct = _direct_quadratic(rows[0], gamma, budget)
        if direct is not None:
            degree, witness, status = direct
            return (type(report['degree']) is int and report['degree'] == degree
                    and report['status'] == status and _same(proof, witness))
    p, _ = _polynomial(rows, gamma, budget)
    if type(report['degree']) is not int or report['degree'] != len(p)-1:
        return False
    kind = proof.get('kind')
    if kind == 'quadratic':
        if len(p) > 3:
            return False
        c, b, a = p+[F(0)]*(3-len(p))
        minus, plus = a-b+c, a+b+c
        interior = a > 0 and -2*a < b < 2*a
        vg = _sign(budget.add(budget.multiply(F(4), budget.multiply(a, c)),
                              -budget.multiply(b, b))) if interior else None
        expected = {'kind': 'quadratic', 'endpoint_signs': [_sign(minus), _sign(plus)],
                    'interior_required': interior, 'vertex_gap_sign': vg}
        passed = minus > 0 and plus > 0 and (not interior or vg > 0)
        return _same(proof, expected) and report['status'] == ('certified' if passed else 'condition_failed')
    if kind == 'dyadic_point':
        if set(proof) != {'kind', 'point_t'} or type(proof['point_t']) is not list or len(proof['point_t']) != 2:
            return False
        index, depth = proof['point_t']
        if (type(index) is not int or type(depth) is not int or not 0 <= depth <= 128
                or index < 0 or index.bit_length() > depth+1 or index > 1 << depth):
            return False
        value = _evaluate(p, F(2*index, 1 << depth)-1, budget)
        return report['status'] == 'condition_failed' and value <= 0
    if kind == 'bernstein':
        return report['status'] == 'certified' and _verify_cover(proof, p, resources, budget, max_nodes)
    if kind == 'sturm':
        expected = _sturm(p, sturm_budget)
        if expected is None or not _same(proof, expected):
            return False
        passed = expected['roots_open_interval'] == 0 and expected['sign_at_zero'] > 0
        return report['status'] == ('certified' if passed else 'condition_failed')
    return False


def verify_hybrid_cascade(report, expected_sections, max_gain=1.0, *, precision='float64',
                           max_integer_bits=262_144, max_sturm_steps=100_000, max_nodes=100_000):
    """True only for a checked PASS; unknown/errors/rejections never approve."""
    try:
        return (type(report) is dict and report.get('status') == 'certified'
                and _verify(report, expected_sections, max_gain, precision,
                            max_integer_bits, max_sturm_steps, max_nodes))
    except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
        return False


def verify_hybrid_rejection(report, expected_sections, max_gain=1.0, *, precision='float64',
                             max_integer_bits=262_144, max_sturm_steps=100_000, max_nodes=100_000):
    """Validate a strict-gain/stability rejection; this does not approve DSP."""
    try:
        return (type(report) is dict and report.get('status') in ('condition_failed', 'denominator_not_schur')
                and _verify(report, expected_sections, max_gain, precision,
                            max_integer_bits, max_sturm_steps, max_nodes))
    except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
        return False

@dataclass(frozen=True, slots=True, init=False)
class PreparedFactorVerifier:
    """Caller-owned reusable independent checker for v2 factorized PASS only.

    Construction validates a bounded immutable coefficient snapshot, original
    Jury stability and the exact rational factor upper bound. No producer
    proof or prepared producer state is trusted. Arithmetic exhaustion raises
    ArithmeticError at preparation; a failed verify never approves. This is
    an in-process value, not an untrusted serialized cache or sandbox.
    """

    precision: str
    max_integer_bits: int
    _sections_hex: tuple[tuple[str, ...], ...]
    _input_digest: str
    _upper: F
    _remaining_steps: int

    def __init__(self, expected_sections, *, precision='float64', max_integer_bits=262_144):
        if type(precision) is not str or precision not in ('float32', 'float64'):
            raise ValueError('unsupported precision')
        original = bounded_take(expected_sections, 32, 'SOS sections')
        if not original or any(type(row) is not Biquad for row in original):
            raise ValueError('one to 32 Biquad values required')
        # Reconstruct base values before computing identity or arithmetic.
        rows = tuple(Biquad.from_coefficients(row.coefficients) for row in original)
        sections_hex = [row.hex_coefficients() for row in rows]
        if precision == 'float32' and any(
                Biquad.from_coefficients(row.coefficients, precision='float32').hex_coefficients()
                != hex_row for row, hex_row in zip(rows, sections_hex)):
            raise ValueError('float32 coefficient representation mismatch')
        for row in rows:
            a1, a2 = F(row.a[1]), F(row.a[2])
            if min(1-abs(a2), 1+a1+a2, 1-a1+a2) <= 0:
                raise ValueError('original denominator not Schur stable')
        budget = _Budget(max_integer_bits, 1_000_000)
        upper = _factorized_upper(rows, budget)
        if upper is None:
            raise ArithmeticError('no positive denominator lower bound')
        identity = {'precision': precision, 'sections_hex': sections_hex,
                    'model': 'fixed-real-lti-sos'}
        digest = sha256(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        object.__setattr__(self, 'precision', precision)
        object.__setattr__(self, 'max_integer_bits', max_integer_bits)
        object.__setattr__(self, '_sections_hex', tuple(tuple(row) for row in sections_hex))
        object.__setattr__(self, '_input_digest', digest)
        object.__setattr__(self, '_upper', upper)
        object.__setattr__(self, '_remaining_steps', budget.remaining)

    def verify(self, report, max_gain=1.0):
        """Verify one factorized certificate against this snapshot and caller gamma."""
        try:
            if type(report) is not dict or report.get('status') != 'certified':
                return False
            gamma = positive_gamma(max_gain)
            if not _claim_metadata_matches(report, [list(row) for row in self._sections_hex],
                                           self._input_digest, gamma, self.precision):
                return False
            if (report['denominator_stable'] is not True or report['degree'] is not None
                    or not _same(report['proof'], {'kind': 'factorized'})):
                return False
            # Debit the exact work already performed at preparation from each
            # hypothetical unprepared call's budget. No caller cap is relaxed.
            budget = _Budget(self.max_integer_bits, self._remaining_steps)
            return self._upper < budget.multiply(F(gamma), F(gamma))
        except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
            return False


def prepare_factor_verifier(expected_sections, *, precision='float64', max_integer_bits=262_144):
    """Prepare an independent reusable checker, not a certificate producer."""
    return PreparedFactorVerifier(expected_sections, precision=precision,
                                  max_integer_bits=max_integer_bits)
