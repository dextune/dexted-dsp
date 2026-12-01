"""Exact strict-gain decision, using integer Jury and quadratic tests."""
from __future__ import annotations
from dataclasses import dataclass
from dexted_dsp.filters.model import Biquad, positive_gamma

SCHEMA = 'dexted-dsp/biquad/v1'


def integer_coefficients(values: tuple[float, ...]) -> tuple[tuple[int, ...], int]:
    ratios = tuple(v.as_integer_ratio() for v in values)
    scale = max(d for _, d in ratios)  # binary denominators: lcm = maximum
    return tuple(n * (scale // d) for n, d in ratios), scale


def squared_coefficients(x: int, y: int, z: int) -> tuple[int, int, int]:
    # Constant, linear, quadratic coefficients of |x+y*e^-iw+z*e^-2iw|^2.
    return (x-z)**2 + y*y, 2*y*(x+z), 4*x*z


def _decimal_witness(value: int) -> str:
    """Canonical decimal without mutating CPython's global digit limit.

    A finite binary64 biquad has a common denominator at most 2**1074;
    scaled coefficient magnitude < 2**2098, quadratic coefficients below
    2**4200, gain-gap coefficients below 2**6350, and the vertex expression
    below 2**12704. The wider fixed cap also bounds manually built witnesses.
    """
    if type(value) is not int or abs(value).bit_length() > 16_384:
        raise ValueError('biquad integer witness exceeds fixed binary64 bound')
    try:
        return str(value)
    except ValueError:
        # Even a caller's minimum allowed digit setting must not turn a
        # mathematically valid fixed-binary-format result into invalid input.
        n = abs(value)
        parts = []
        while n:
            n, remainder = divmod(n, 1_000_000_000)
            parts.append(remainder)
        if not parts:
            return '0'
        return ('-' if value < 0 else '') + str(parts[-1]) + ''.join(
            f'{part:09d}' for part in reversed(parts[:-1]))


@dataclass(frozen=True)
class BiquadCertificate:
    status: str
    denominator_stable: bool
    max_gain_limit: float
    coefficients_hex: tuple[str, ...]
    jury: tuple[int, int, int]
    polynomial: tuple[int, int, int]
    endpoints: tuple[int, int]
    interior_required: bool
    vertex_gap: int | None

    @property
    def certified(self) -> bool:
        return self.status == 'certified'

    def as_dict(self) -> dict:
        return {
            'schema': SCHEMA, 'method': 'integer-jury-quadratic',
            'status': self.status, 'certified': self.certified,
            'denominator_stable': self.denominator_stable,
            'coefficients_hex': list(self.coefficients_hex),
            'max_gain_hex': self.max_gain_limit.hex(),
            'strict': True,
            'witness': {
                'jury': list(map(_decimal_witness, self.jury)),
                'polynomial_c0_c1_c2': list(map(_decimal_witness, self.polynomial)),
                'endpoints_minus_plus': list(map(_decimal_witness, self.endpoints)),
                'interior_required': self.interior_required,
                'vertex_gap': None if self.vertex_gap is None else _decimal_witness(self.vertex_gap),
            },
            'scope': 'fixed real LTI biquad; exact supplied coefficients; no runtime-roundoff guarantee',
        }


def certify(biquad: Biquad, max_gain: float = 1.0) -> BiquadCertificate:
    """Decide strict Schur stability AND sup_w |H(e^iw)| < max_gain.

    Failure of a gain limit does NOT establish closed-loop instability.
    An equality is rejected: this is a strict inequality. max_gain is a
    threshold, not an estimate of the actual maximum frequency response.
    """
    if not isinstance(biquad, Biquad):
        raise TypeError("certify expects a Biquad")
    gamma = positive_gamma(max_gain)
    (b0, b1, b2, a1, a2), s = integer_coefficients(biquad.coefficients)
    jury = (s-abs(a2), s+a1+a2, s-a1+a2)
    stable = all(v > 0 for v in jury)
    num = squared_coefficients(b0, b1, b2)
    den = squared_coefficients(s, a1, a2)
    gn, gd = gamma.as_integer_ratio()
    c, b, a = (gn*gn*d - gd*gd*n for n, d in zip(num, den))
    endpoints = (a-b+c, a+b+c)
    interior = a > 0 and -2*a < b < 2*a
    vertex_gap = 4*a*c-b*b if interior else None
    gain = min(endpoints) > 0 and (not interior or vertex_gap > 0)
    status = ('denominator_not_schur' if not stable else
              'certified' if gain else 'gain_limit_not_met')
    return BiquadCertificate(status, stable, gamma, tuple(biquad.hex_coefficients()),
                             jury, (c, b, a), endpoints, interior, vertex_gap)
