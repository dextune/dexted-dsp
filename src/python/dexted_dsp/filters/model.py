"""Explicit, bounded coefficient semantics: certify the values deployed."""
from __future__ import annotations
from dataclasses import dataclass
import math
from numbers import Complex, Real
import struct
from typing import Iterable
from dexted_dsp.io.request import bounded_take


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


def from_sos(
    sos: Iterable[Iterable[float]],
    *,
    precision: str = 'float64',
    normalize_a0: bool = False,
) -> tuple[Biquad, ...]:
    """Read SciPy-layout rows [b0,b1,b2,a0,a1,a2], without importing SciPy.

    By default `a0` must already equal 1.0 so deployed coefficients are certified
    as-is. Pass `normalize_a0=True` to divide each row by a nonzero `a0` first.
    """
    result = []
    for row in bounded_take(sos, 64, 'SOS sections'):
        values = tuple(finite_float(x) for x in bounded_take(row, 6, 'SOS row'))
        if len(values) != 6:
            raise ValueError("each SOS row must contain six finite values")
        a0 = values[3]
        if a0 != 1.0:
            if not normalize_a0 or a0 == 0.0:
                raise ValueError("each SOS row must contain six finite values with a0=1")
            coeffs = [values[0] / a0, values[1] / a0, values[2] / a0, values[4] / a0, values[5] / a0]
        else:
            coeffs = list(values[:3] + values[4:])
        result.append(Biquad.from_coefficients(coeffs, precision=precision))
    if not result:
        raise ValueError("at least one SOS row is required")
    return tuple(result)


def coerce_sos(
    sections: object,
    *,
    precision: str | None = None,
    normalize_a0: bool = False,
) -> tuple[Biquad, ...]:
    """Accept Biquad, sequence of Biquads, 6-col SciPy/NumPy SOS, or 5-col rows."""
    if isinstance(sections, Biquad):
        rows = (sections,)
    elif isinstance(sections, (str, bytes, dict)):
        raise ValueError('sections must be a sequence of Biquads or numeric SOS rows')
    else:
        taken = bounded_take(sections, 64, 'SOS sections')
        if not taken:
            raise ValueError('one to 64 sections are required')
        if all(isinstance(item, Biquad) for item in taken):
            rows = tuple(taken)
        elif any(isinstance(item, Biquad) for item in taken):
            raise ValueError('cannot mix Biquad instances and raw numeric rows')
        else:
            target_prec = 'float64' if precision is None else precision
            converted: list[Biquad] = []
            for row in taken:
                if isinstance(row, (str, bytes, dict)):
                    raise ValueError('each section must be a Biquad or a 5/6-element numeric row')
                try:
                    vals = tuple(finite_float(x) for x in bounded_take(row, 6, 'SOS row'))
                except TypeError as exc:
                    raise ValueError('each section must be a Biquad or a 5/6-element numeric row') from exc
                if len(vals) == 6:
                    a0 = vals[3]
                    if a0 != 1.0:
                        if not normalize_a0 or a0 == 0.0:
                            raise ValueError('SOS row requires a0=1 (or pass normalize_a0=True)')
                        coeffs = [vals[0] / a0, vals[1] / a0, vals[2] / a0, vals[4] / a0, vals[5] / a0]
                    else:
                        coeffs = [vals[0], vals[1], vals[2], vals[4], vals[5]]
                elif len(vals) == 5:
                    coeffs = list(vals)
                else:
                    raise ValueError('each numeric row must have 5 ([b0,b1,b2,a1,a2]) or 6 ([b0,b1,b2,a0,a1,a2]) values')
                converted.append(Biquad.from_coefficients(coeffs, precision=target_prec))
            return tuple(converted)

    if precision is not None:
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        if precision == 'float32':
            rows = tuple(Biquad.from_coefficients(s.coefficients, precision='float32') for s in rows)
    return rows
