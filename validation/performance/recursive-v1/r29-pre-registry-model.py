"""Explicit, bounded coefficient semantics: certify the values deployed."""
from __future__ import annotations
from dataclasses import dataclass
import math
from numbers import Complex, Real
import struct
from typing import Iterable
from .request import bounded_take


def finite_float(value: object) -> float:
    if isinstance(value, Complex) and not isinstance(value, Real):
        raise ValueError("complex coefficients are not supported")
    if isinstance(value, (bool, str, bytes)):
        raise ValueError("coefficients and thresholds must be real numbers, not bool/string")
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("a finite real number is required") from exc
    if not math.isfinite(v):
        raise ValueError("NaN and infinity are not supported")
    return v


def positive_gamma(value: object) -> float:
    gamma = finite_float(value)
    if gamma <= 0:
        raise ValueError("max_gain must be strictly positive")
    return gamma


@dataclass(frozen=True, slots=True)
class Biquad:
    """H(z)=(b0+b1*z^-1+b2*z^-2)/(1+a1*z^-1+a2*z^-2).

    Finite binary64 values are interpreted exactly. No implicit coefficient
    normalization or float32 rounding is performed by this constructor.
    Use from_coefficients(..., precision='float32') for deployed binary32.
    """
    b: tuple[float, float, float]
    a: tuple[float, float, float]

    def __post_init__(self) -> None:
        try:
            b = tuple(finite_float(x) for x in bounded_take(self.b, 3, 'numerator'))
            a = tuple(finite_float(x) for x in bounded_take(self.a, 3, 'denominator'))
        except TypeError as exc:
            raise ValueError("b and a must be sequences") from exc
        if len(b) != 3 or len(a) != 3:
            raise ValueError("b and a must each have three values")
        if a[0] != 1.0:
            raise ValueError("a0 must equal 1; normalize and round in your deployment pipeline first")
        object.__setattr__(self, 'b', b)
        object.__setattr__(self, 'a', a)

    @classmethod
    def from_coefficients(cls, values: Iterable[float], *, precision: str = 'float64') -> Biquad:
        """Read [b0,b1,b2,a1,a2]. float32 conversion is explicit and checked."""
        if precision not in ('float32', 'float64'):
            raise ValueError("precision must be float32 or float64")
        v = tuple(finite_float(x) for x in bounded_take(values, 5, 'coefficients'))
        if len(v) != 5:
            raise ValueError("five coefficients are required")
        if precision == 'float32':
            try:
                v = tuple(struct.unpack('!f', struct.pack('!f', x))[0] for x in v)
            except (OverflowError, struct.error) as exc:
                raise ValueError("coefficient exceeds float32 range") from exc
            if not all(math.isfinite(x) for x in v):
                raise ValueError("rounded float32 coefficients must remain finite")
        return cls(v[:3], (1.0, v[3], v[4]))

    @property
    def coefficients(self) -> tuple[float, ...]:
        return self.b + self.a[1:]

    def hex_coefficients(self) -> list[str]:
        return [x.hex() for x in self.coefficients]


# Input admission only; producer and consumer use separate binary32
# representability algorithms. Both already share the public Biquad coercion
# contract. These snapshots retain its named instrumentation paths.
_FLOAT32_BIQUAD = Biquad
_FLOAT32_MISSING = object()
_FLOAT32_CLASS_PROTOCOL = tuple((name, Biquad.__dict__.get(name, _FLOAT32_MISSING)) for name in (
    '__new__', '__init__', '__post_init__', '__getattribute__', '__getattr__', '__del__',
    'from_coefficients', 'coefficients', 'hex_coefficients', 'b', 'a'))
_FLOAT32_FINITE_FLOAT = finite_float
_FLOAT32_BOUNDED_TAKE = bounded_take
_FLOAT32_STRUCT = struct
_FLOAT32_STRUCT_PROTOCOL = (struct.pack, struct.unpack, struct.error)
_FLOAT32_MATH = math
_FLOAT32_ISFINITE = math.isfinite
_FLOAT32_ABS = abs
_FLOAT32_NUMBER_PROTOCOL = (Complex, Real, type(Complex).__instancecheck__,
                           type(Complex).__subclasscheck__, Complex.__mro__, Real.__mro__)
_FLOAT32_NUMBER_HOOKS = tuple(
    (base, base.__dict__.get('__subclasshook__', _FLOAT32_MISSING))
    for base in dict.fromkeys(Complex.__mro__+Real.__mro__))
_FLOAT32_MAX = float.fromhex('0x1.fffffep+127')


def _float32_native_coefficients(rows):
    """Own native coefficients only when public reconstruction is unobserved.

    A single unsupported/hooked row declines the entire request, preserving
    the old per-row constructor/accessor order. This helper does not decide
    whether the coefficients are binary32 values. Magnitudes above the
    largest finite binary32 use the literal constructor so overflow-versus-
    rounding refusal, including its position among the five values, stays
    unchanged. The input and policy validators retain their existing order.
    """
    if (type(rows) not in (tuple, list) or Biquad is not _FLOAT32_BIQUAD
            or not all(Biquad.__dict__.get(name, _FLOAT32_MISSING) is original
                       for name, original in _FLOAT32_CLASS_PROTOCOL)
            or finite_float is not _FLOAT32_FINITE_FLOAT
            or bounded_take is not _FLOAT32_BOUNDED_TAKE
            or struct is not _FLOAT32_STRUCT
            or struct.pack is not _FLOAT32_STRUCT_PROTOCOL[0]
            or struct.unpack is not _FLOAT32_STRUCT_PROTOCOL[1]
            or struct.error is not _FLOAT32_STRUCT_PROTOCOL[2]
            or math is not _FLOAT32_MATH or math.isfinite is not _FLOAT32_ISFINITE
            or abs is not _FLOAT32_ABS
            or Complex is not _FLOAT32_NUMBER_PROTOCOL[0]
            or Real is not _FLOAT32_NUMBER_PROTOCOL[1]
            or type(Complex).__instancecheck__ is not _FLOAT32_NUMBER_PROTOCOL[2]
            or type(Complex).__subclasscheck__ is not _FLOAT32_NUMBER_PROTOCOL[3]
            or Complex.__mro__ is not _FLOAT32_NUMBER_PROTOCOL[4]
            or Real.__mro__ is not _FLOAT32_NUMBER_PROTOCOL[5]
            or not all(base.__dict__.get('__subclasshook__', _FLOAT32_MISSING) is original
                       for base, original in _FLOAT32_NUMBER_HOOKS)):
        return None
    try:
        result = []
        for row in rows:
            if type(row) is not Biquad:
                return None
            numerator, denominator = row.b, row.a
            if (type(numerator) is not tuple or len(numerator) != 3
                    or type(denominator) is not tuple or len(denominator) != 3):
                return None
            values = numerator+denominator[1:]
            if any(type(value) is not float or not math.isfinite(value)
                   or abs(value) > _FLOAT32_MAX for value in values):
                return None
            result.append(values)
        return result
    except (AttributeError, MemoryError):
        # The optional native snapshot has no visible effects or budget debit.
        return None


def from_sos(sos: Iterable[Iterable[float]], *, precision: str = 'float64') -> tuple[Biquad, ...]:
    """Read SciPy-layout rows [b0,b1,b2,a0,a1,a2], without importing SciPy.

    a0 must already be one. Re-normalizing coefficients here could certify
    values different from those deployed by the caller.
    """
    result = []
    for row in bounded_take(sos, 32, 'SOS sections'):
        values = tuple(finite_float(x) for x in bounded_take(row, 6, 'SOS row'))
        if len(values) != 6 or values[3] != 1.0:
            raise ValueError("each SOS row must contain six finite values with a0=1")
        result.append(Biquad.from_coefficients(values[:3] + values[4:], precision=precision))
    if not result:
        raise ValueError("at least one SOS row is required")
    return tuple(result)
