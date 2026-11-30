"""Experimental exact certificates for an unbounded fixed-matrix decay tail.

For all integers k >= start, a checked PASS proves ||A**k||_2 < limit.
This is an ideal represented-coefficient zero-input model, not a device or
wall-clock stability test. Neither insufficient bounds nor UNKNOWN imply
instability. The independent consumer is in matrix_tail_verify.
"""
from __future__ import annotations

import fractions as _norm_fractions
from fractions import Fraction as F
from math import gcd
from ..model import positive_gamma
from . import _matrix_exact as _exact
from ._matrix_exact import (Q, ZERO, ONE, THEOREM, bounded, matrix_input,
                           pack, unpack, sqrt_upper)
from .matrix import certify_numerical_range

_SCHEMA = 'dexted-dsp/experimental/decay-tail/v1'
_MAX_START = (1 << 63) - 1
_MAX_BLOCK = 32
_NORM_BITS = 128
_METHODS = ('numerical-range', 'block-contraction')

# A larger norm can amortize admission across its complete immutable matrix.
# The scalar Q primitive and the one-/two-dimensional norm paths stay intact.
_NORM_INPUT_Q = Q
_NORM_INPUT_F = F
_NORM_MISSING = object()
_NORM_Q_MRO = type.__getattribute__(Q, '__mro__')
_NORM_F_MRO = type.__getattribute__(F, '__mro__')
_NORM_F_META = type(F)
_NORM_META_MRO = type.__getattribute__(_NORM_F_META, '__mro__')
_NORM_Q_PROTOCOL = tuple(
    (name, next((type.__getattribute__(base, '__dict__')[name] for base in _NORM_Q_MRO
                if name in type.__getattribute__(base, '__dict__')),
                _NORM_MISSING))
    for name in ('norm_squared', '__getattribute__', '__getattr__', 'real', 'imag'))
_NORM_F_PROTOCOL = tuple(
    (name, next((type.__getattribute__(base, '__dict__')[name] for base in _NORM_F_MRO
                if name in type.__getattribute__(base, '__dict__')),
                _NORM_MISSING))
    for name in ('__new__', '__init__', '__getattribute__', '__setattr__',
                 'numerator', 'denominator', '_numerator', '_denominator',
                 '__mul__', '__add__', '_from_coprime_ints', '__getattr__', '__del__'))
_NORM_META_PROTOCOL = tuple(
    (name, next((type.__getattribute__(base, '__dict__')[name] for base in _NORM_META_MRO
                if name in type.__getattribute__(base, '__dict__')), _NORM_MISSING))
    for name in ('__call__', '__getattribute__', '__getattr__',
                 '__instancecheck__', '__subclasscheck__'))
_NORM_INITIAL_META_PLAIN = (
    _NORM_META_PROTOCOL[0][1] is type.__dict__['__call__']
    and _NORM_META_PROTOCOL[1][1] is type.__dict__['__getattribute__']
    and _NORM_META_PROTOCOL[2][1] is _NORM_MISSING)
_NORM_INPUT_BOUNDED = _exact.bounded
_NORM_ARITHMETIC = (bounded, gcd, _norm_fractions.math, _norm_fractions.math.gcd,
                    _exact.__dict__.get('abs', abs), _exact.__dict__.get('max', max))


def _norm_protocol_unchanged(owner, protocol):
    # Never resolve a caller descriptor on the class during optional admission.
    # The literal arithmetic must retain its first opportunity to invoke it.
    for name, original in protocol:
        current = next((type.__getattribute__(base, '__dict__')[name]
                        for base in type.__getattribute__(owner, '__mro__')
                        if name in type.__getattribute__(base, '__dict__')),
                       _NORM_MISSING)
        if current is not original:
            return False
    return True


def _power_upper(base, exponent, bits):
    """Outward dyadic binary exponentiation, with O(log exponent) work."""
    scale = 1 << bits
    mask = scale - 1
    if not 0 <= base < 1:
        raise ArithmeticError('base not strictly contractive')
    u = (base.numerator*scale + base.denominator - 1)//base.denominator
    if u >= scale:
        raise ArithmeticError('rounded base not strictly contractive')
    acc = scale
    for bit in bin(exponent)[2:]:
        acc = (acc*acc + mask) >> bits
        if bit == '1':
            acc = (acc*u + mask) >> bits
    return F(acc, scale)


def _identity(n):
    return tuple(tuple(ONE if i == j else ZERO for j in range(n)) for i in range(n))


def _multiply(left, right):
    n = len(left)
    result = []
    for i in range(n):
        row = []
        for j in range(n):
            value = ZERO
            for k in range(n):
                value = value + left[i][k]*right[k][j]
            row.append(value)
        result.append(tuple(row))
    return tuple(result)


def _integer_gram_2x2(matrix):
    """Compile one bounded Gaussian integer Gram expression, or decline.

    With component magnitudes below 2**B and common denominator D, the
    guards 4*B+8 <= MAX_BITS and 4*D.bit_length()+2 <= MAX_BITS prove every
    checked pre-root intermediate of the original Fraction expression fits.
    A declined common scale or guard retains that original expression.
    """
    limit = _exact.MAX_BITS
    denominator_bits, component_bits = (limit-2)//4, (limit-8)//4
    if denominator_bits < 1 or component_bits < 0:
        return None
    a, b = matrix[0]
    c, d = matrix[1]
    parts = (a.real, a.imag, b.real, b.imag, c.real, c.imag, d.real, d.imag)
    scale = 1
    for part in parts:
        denominator = part.denominator
        if denominator.bit_length() > denominator_bits:
            return None
        factor = denominator//gcd(scale, denominator)
        if scale.bit_length()+factor.bit_length() > denominator_bits+1:
            return None
        scale *= factor
        if scale.bit_length() > denominator_bits:
            return None
    values = []
    for part in parts:
        numerator, factor = part.numerator, scale//part.denominator
        if numerator and numerator.bit_length()+factor.bit_length() > component_bits+1:
            return None
        value = numerator*factor
        if value.bit_length() > component_bits:
            return None
        values.append(value)
    # Both compilation products are prebounded to at most one bit beyond
    # their guard allowance, still below the global arithmetic cap.
    ar, ai, br, bi, cr, ci, dr, di = values
    x = ar*ar+ai*ai+cr*cr+ci*ci
    y = br*br+bi*bi+dr*dr+di*di
    wr = ar*br+ai*bi+cr*dr+ci*di
    wi = ar*bi-ai*br+cr*di-ci*dr
    scale2 = scale*scale
    delta = x-y
    return (F(x+y, 2*scale2),
            F(delta*delta+4*(wr*wr+wi*wi), 4*scale2*scale2))


def _native_norm_parts(matrix):
    """Snapshot larger native matrices without invoking caller protocols.

    A single unsupported cell or instrumented arithmetic dependency sends
    the entire matrix through the literal checked path. In particular, an
    earlier custom square/accessor must retain its opportunity to change
    the arithmetic or cap used for every later cell.
    """
    if (type(matrix) is not tuple or len(matrix) not in (3, 4)
            or Q is not _NORM_INPUT_Q or F is not _NORM_INPUT_F
            or F is not _norm_fractions.Fraction
            or not _NORM_INITIAL_META_PLAIN or type(F) is not _NORM_F_META
            or type(_exact.MAX_BITS) is not int
            or type.__getattribute__(Q, '__mro__') is not _NORM_Q_MRO
            or type.__getattribute__(F, '__mro__') is not _NORM_F_MRO
            or type.__getattribute__(_NORM_F_META, '__mro__') is not _NORM_META_MRO
            or not _norm_protocol_unchanged(_NORM_F_META, _NORM_META_PROTOCOL)
            or not _norm_protocol_unchanged(Q, _NORM_Q_PROTOCOL)
            or not _norm_protocol_unchanged(F, _NORM_F_PROTOCOL)
            or _exact.bounded is not _NORM_INPUT_BOUNDED
            or any(current is not original for current, original in zip(
                (bounded, gcd, _norm_fractions.math, _norm_fractions.math.gcd,
                 _exact.__dict__.get('abs', abs), _exact.__dict__.get('max', max)),
                _NORM_ARITHMETIC))):
        return None
    dimension = len(matrix)
    parts = []
    for row in matrix:
        if type(row) is not tuple or len(row) != dimension:
            return None
        for value in row:
            if type(value) is not Q:
                return None
            real, imag = value.real, value.imag
            if type(real) is not F or type(imag) is not F:
                return None
            rn, rd, imn, imd = real.numerator, real.denominator, imag.numerator, imag.denominator
            if (type(rn) is not int or type(rd) is not int
                    or type(imn) is not int or type(imd) is not int
                    or rd <= 0 or imd <= 0):
                return None
            parts.append((rn, rd, imn, imd))
    return tuple(parts)


def _native_norm_squares(parts, dimension):
    """Build each exact square with one Fraction, in the original check order.

    For positive component denominators r and s, use their LCM D and form
    (rn*(D/r))**2 + (imn*(D/s))**2 over D**2. The original Q.norm_squared
    checks only the final normalized rational; no intermediate budget test
    is omitted. Keep each cell check before its Frobenius accumulation, and
    leave the final sum, all roots and the induced product to the caller.
    This producer helper is never used by the independent norm consumer.
    """
    squares, frobenius2 = [], F(0)
    position = 0
    for _ in range(dimension):
        squared_row = []
        for _ in range(dimension):
            rn, rd, imn, imd = parts[position]
            position += 1
            if rd == imd:
                numerator, denominator = rn*rn+imn*imn, rd*rd
            else:
                common = gcd(rd, imd)
                real_factor, imag_factor = imd//common, rd//common
                scaled_real, scaled_imag = rn*real_factor, imn*imag_factor
                scale = rd*real_factor
                numerator, denominator = scaled_real*scaled_real+scaled_imag*scaled_imag, scale*scale
            squared = _exact.bounded(F(numerator, denominator))
            frobenius2 += squared
            squared_row.append(squared)
        squares.append(squared_row)
    return squares, frobenius2


def _norm_upper(matrix):
    """Rigorous direct norm upper; exact 2x2 Gram formula, else norm inequalities."""
    n = len(matrix)
    if n == 1:
        return sqrt_upper(matrix[0][0].norm_squared(), _NORM_BITS)
    if n == 2:
        try:
            gram = _integer_gram_2x2(matrix)
        except MemoryError:
            gram = None
        if gram is not None:
            trace, radicand = gram
            radicand = bounded(radicand)
            eigen_upper = bounded(trace+sqrt_upper(radicand, _NORM_BITS))
            return sqrt_upper(eigen_upper, _NORM_BITS)
        x = bounded(sum((row[0].norm_squared() for row in matrix), F(0)))
        y = bounded(sum((row[1].norm_squared() for row in matrix), F(0)))
        w = matrix[0][0].conj()*matrix[0][1] + matrix[1][0].conj()*matrix[1][1]
        radicand = bounded(((x-y)/2)**2 + w.norm_squared())
        eigen_upper = bounded((x+y)/2 + sqrt_upper(radicand, _NORM_BITS))
        return sqrt_upper(eigen_upper, _NORM_BITS)
    try:
        parts = _native_norm_parts(matrix)
    except (AttributeError, MemoryError):
        parts = None
    if parts is None:
        squares = []
        frobenius2 = F(0)
        for row in matrix:
            squared_row = []
            for value in row:
                squared = value.norm_squared()
                frobenius2 += squared
                squared_row.append(squared)
            squares.append(squared_row)
    else:
        # Admission allocation is optional. Once arithmetic starts, its
        # failures remain mandatory; never repeat it through the fallback.
        squares, frobenius2 = _native_norm_squares(parts, n)
    # Keep the original checked first pass and final sum check before taking
    # any roots. These owned immutable Q values need no second square pass.
    frobenius2 = bounded(frobenius2)
    absolute = [[sqrt_upper(squared, _NORM_BITS) for squared in row] for row in squares]
    row_max = max(sum(row, F(0)) for row in absolute)
    col_max = max(sum((row[j] for row in absolute), F(0)) for j in range(n))
    return sqrt_upper(min(frobenius2, bounded(row_max*col_max)), _NORM_BITS)


def _finish(report, upper, witness, gamma):
    if upper < gamma:
        return {**report, 'status': 'certified', 'bound_upper': pack(upper), 'witness': witness}
    return {**report, 'status': 'unknown', 'reason': 'sufficient bound not below strict limit',
            'candidate_upper': pack(upper)}


def certify_decay_tail(matrix, start, max_norm, *, method='numerical-range',
                       refinement_steps=12, power_bits=128, max_block=32):
    """Certify an infinite tail for 1..4 dimensional represented binary64 A.

    Numerical range: K*r**start, with verified r<1 and K>=1+sqrt(2).
    Direct comparator: first successful exact block contraction m<=max_block,
    prefix M=max_{0<=s<m}||A**s|| upper, beta>=||A**m||, beta<1.
    Every k>=start has bound M*beta**floor(start/m). Both methods use
    outward dyadic powers. No matrix is simulated for 'start' time steps.
    """
    if type(start) is not int or not 0 <= start <= _MAX_START:
        raise ValueError('start must be an integer in [0,2**63-1]')
    if type(power_bits) is not int or not 32 <= power_bits <= 2048:
        raise ValueError('power_bits must be 32..2048')
    if type(max_block) is not int or not 1 <= max_block <= _MAX_BLOCK:
        raise ValueError('max_block must be 1..32')
    if type(refinement_steps) is not int or not 0 <= refinement_steps <= 32:
        raise ValueError('refinement_steps must be 0..32')
    if type(method) is not str or method not in _METHODS:
        raise ValueError('unsupported decay-tail method')
    gamma = positive_gamma(max_norm)
    exact, binding = matrix_input(matrix)
    report = {'schema': _SCHEMA, 'method': method, 'matrix_hex': binding,
              'start': start, 'limit_hex': gamma.hex(), 'power_bits': power_bits}
    try:
        if method == 'numerical-range':
            owned = [[complex(float.fromhex(v[0]), float.fromhex(v[1])) for v in row]
                     for row in binding]
            nr = certify_numerical_range(owned, refinement_steps=refinement_steps)
            if nr['status'] != 'certified':
                return {**report, 'status': 'unknown', 'reason': 'numerical range unavailable'}
            radius = unpack(nr['radius_upper'])
            if radius >= 1:
                return {**report, 'status': 'unknown', 'reason': 'numerical range not strictly contractive'}
            constant = bounded(1+sqrt_upper(F(2)))
            upper = bounded(constant*_power_upper(radius, start, power_bits))
            return _finish(report, upper, {'theorem': THEOREM, 'range': nr,
                           'constant_upper': pack(constant)}, F(gamma))
        prefix, power, best = F(1), _identity(len(exact)), None
        for m in range(1, max_block+1):
            power = _multiply(power, exact)
            beta = _norm_upper(power)
            if beta < 1:
                # At extremely low dyadic precision a beta<1 may round to 1.
                # Try the remaining blocks; never treat such a base as decay.
                scale = 1 << power_bits
                if beta.numerator*scale <= (scale-1)*beta.denominator:
                    upper = bounded(prefix*_power_upper(beta, start//m, power_bits))
                    if upper < F(gamma):
                        return _finish(report, upper,
                                       {'block_length': m, 'prefix_upper': pack(prefix),
                                        'block_upper': pack(beta)}, F(gamma))
                    best = upper if best is None else min(best, upper)
            prefix = max(prefix, beta)
        result = {**report, 'status': 'unknown', 'reason': 'no sufficient block contraction within budget'}
        if best is not None:
            result['candidate_upper'] = pack(best)
        return result
    except (ArithmeticError, MemoryError):
        return {**report, 'status': 'unknown', 'reason': 'exact arithmetic resource or contraction bound exhausted'}
