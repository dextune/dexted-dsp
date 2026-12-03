"""Slower independently expressed Fraction arithmetic for cross-checking.

    This is a second implementation in the same repository, not an external
    independent audit or a proof-assistant formalization.
"""
from fractions import Fraction as F
from math import comb
from dexted_dsp.filters.model import Biquad, positive_gamma


def square(x, y, z):
    return [(x-z)**2+y*y, 2*y*(x+z), 4*x*z]


def multiply(a, b):
    out = [F(0)] * (len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i+j] += x*y
    return out


def polynomial(sections, max_gain):
    gamma = F(positive_gamma(max_gain))
    num, den = [F(1)], [F(1)]
    stable = True
    for section in sections:
        b0, b1, b2, a1, a2 = map(F, section.coefficients)
        stable = stable and abs(a2) < 1 and 1+a1+a2 > 0 and 1-a1+a2 > 0
        num = multiply(num, square(b0, b1, b2))
        den = multiply(den, square(F(1), a1, a2))
    gap = [gamma*gamma*d-n for n, d in zip(num, den)]
    while len(gap) > 1 and gap[-1] == 0:
        gap.pop()
    return gap, stable


def _polynomial_by_quadratic(p, q):
    """Independent verifier-only accumulation of one quadratic factor."""
    q0, q1, q2 = q
    out = [0] * (len(p) + 2)
    for i, value in enumerate(p):
        out[i] += value * q0
        out[i+1] += value * q1
        out[i+2] += value * q2
    return out


def _integer_magnitude(first, middle, last):
    # Expand cos(2w) = 2*cos(w)**2 - 1 directly in the magnitude product.
    edge_product = first * last
    return (first*first + middle*middle + last*last - 2*edge_product,
            2*(first*middle + middle*last),
            4*edge_product)


def _bounded_dyadic_gap(sections, gamma, max_bits):
    """Reconstruct the Fraction gap times one positive binary scale.

    Return None when the scaled representation leaves the fast work window.
    This reconstruction uses no polynomial or witness supplied by the producer.
    """
    gain_n, gain_d = gamma.as_integer_ratio()
    scale_exponent = 2 * (gain_d.bit_length() - 1)
    num, den = [1], [1]
    for row in sections:
        ratios = [value.as_integer_ratio() for value in row.coefficients]
        scale = max(d for _, d in ratios)
        scale_exponent += 2 * (scale.bit_length() - 1)
        if scale_exponent >= max_bits:
            return None
        b0, b1, b2, a1, a2 = (n * (scale // d) for n, d in ratios)
        if not (abs(a2) < scale and scale+a2 > abs(a1)):
            return [], False
        num = _polynomial_by_quadratic(num, _integer_magnitude(b0, b1, b2))
        den = _polynomial_by_quadratic(den, _integer_magnitude(scale, a1, a2))
        if any(abs(value).bit_length() > max_bits for values in (num, den) for value in values):
            return None
    gain_n_squared, gain_d_squared = gain_n * gain_n, gain_d * gain_d
    gap = [gain_n_squared*d - gain_d_squared*n for n, d in zip(num, den, strict=True)]
    if any(abs(value).bit_length() > max_bits for value in gap):
        return None
    while len(gap) > 1 and gap[-1] == 0:
        gap.pop()
    return gap, True


def reference_decision(section: Biquad, max_gain=1.0) -> bool:
    p, stable = polynomial([section], max_gain)
    p += [F(0)]*(3-len(p))
    c, b, a = p
    points = [F(-1), F(1)]
    if a > 0:
        vertex = -b/(2*a)
        if -1 < vertex < 1:
            points.append(vertex)
    return bool(stable and min(a*x*x+b*x+c for x in points) > 0)


def bernstein(p):
    n = len(p)-1
    a = [sum((p[j]*comb(j,k)*2**k*(-1)**(j-k)
              for j in range(k,n+1)), F(0)) for k in range(n+1)]
    return [sum((a[k]*F(comb(i,k),comb(n,k))
                 for k in range(i+1)), F(0)) for i in range(n+1)]
