"""Outward integer enclosures for scalar DF1 cascades with simple poles.

The checked input is the represented integer cascade. No floating-point roots
or producer-supplied magnitudes participate in an approval. See the derivation
in docs/research/proofs/cmsis-modal.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isqrt

SCHEMA = 'dexted-dsp/cmsis-modal-bounds/v1'
PREFIXES = (256, 3072, 4096)
_UNIT = 1 << 96
_MAX_WORK = 64 * 4096


def _ceil(n, d):
    """Round a nonnegative rational up to a whole unit."""
    return (n + d - 1) // d


def _product(a, b):
    return (a * b + _UNIT - 1) >> 96


def _power(r, n):
    value = _UNIT
    while n:
        if n & 1:
            value = _product(value, r)
        r = _product(r, r)
        n >>= 1
    return value


def _roots(f, g, d):
    """Yield (real, imag, radius upper, gap lower, multiplicity) in Q96."""
    if abs(g) >= d or d - g <= abs(f):
        raise ValueError('non-Schur denominator')
    disc = f*f + 4*d*g
    half = _UNIT // (2*d)
    mid = f * half
    delta = isqrt(abs(disc) * half**2)
    if not delta:
        raise ValueError('modal bounds require distinct roots')
    if disc < 0:
        # One representative covers the conjugate pair. Only its imaginary
        # coordinate has uncertainty, strictly less than one Q96 unit.
        radius = isqrt((-g * _UNIT**2) // d) + 1
        yield mid, delta, radius, 2*delta, 2
    else:
        for real in (mid + delta, mid - delta):
            yield real, 0, abs(real) + 1, 2*delta, 1


def _poly(row, pole, x, y, d, upper):
    """Bound |B(p)| * d**2 * U, using d*p**2 = f*p + g at this pole."""
    a, b, c = row
    f, g = pole
    left, right = a*f + b*d, a*g + c*d
    re, im = left*x + right*_UNIT, left*y
    norm = isqrt(re*re + im*im)
    # The root's uncertain coordinate contributes at most |left|. The
    # integer square root loses less than one unit.
    return norm + 1 + abs(left) if upper else max(0, norm - abs(left))


@dataclass(slots=True)
class _Mode:
    pole: tuple[int, int]
    x: int
    y: int
    decay: int
    external: int
    noise: int


def _residues(taps, d, count):
    """Bound each prefix's external tail and total l1 gain from floor errors.

    At each earlier pole, residues are multiplied by the new transfer.
    At a new pole, evaluate the previous signal and all error transfers
    there and multiply by the new residue. The stage's own error enters
    after the shift, with transfer z^2 / (z^2 - f*z/d - g/d).
    """
    modes = []
    direct_error = 0
    result = []
    identity = (d, 0, 0)
    for k, (a, b, c, f, g) in enumerate(taps):
        for mode in modes:
            pole, x, y = mode.pole, mode.x, mode.y
            den = _poly((d, -f, -g), pole, x, y, d, False)
            if not den:
                raise ValueError('unseparated modal poles')
            num = _poly((a, b, c), pole, x, y, d, True)
            mode.external = _ceil(mode.external*num, den)
            mode.noise = _ceil(mode.noise*num, den)
        pole = (f, g)
        for x, y, radius, gap, copies in _roots(f, g, d):
            if radius >= _UNIT:
                raise ValueError('unresolved modal radius')
            signal, errors = _UNIT, 0
            inverse = _poly(identity, pole, x, y, d, True)
            for u, v, w, h, j in taps[:k]:
                den = _poly((d, -h, -j), pole, x, y, d, False)
                if not den:
                    raise ValueError('unseparated modal poles')
                num = _poly((u, v, w), pole, x, y, d, True)
                signal = _ceil(signal*num, den)
                errors = _ceil(errors*num + inverse*_UNIT, den)
            num = _poly((a, b, c), pole, x, y, d, True)
            # The residue denominator is |p - conjugate_or_other_root|.
            # The geometric sum starts at n=1. Combine the two divisions.
            divisor = d*d*gap*(_UNIT-radius)
            external = _ceil(signal*num*copies*_UNIT, divisor)
            noise = _ceil((errors*num + inverse*_UNIT)*copies*_UNIT, divisor)
            modes.append(_Mode(pole, x, y, _power(radius, count-1), external, noise))
        direct_error = _UNIT + _ceil(direct_error*abs(a), d)
        result.append((sum(_product(m.external, m.decay) for m in modes),
                       direct_error + sum(m.noise for m in modes)))
    return result


def _prefix_norms(taps, bits, count):
    """Q96 impulse simulation. Each discarded remainder costs <1 Q96 unit."""
    data = [_UNIT] + [0] * (count-1)
    sums = []
    for a, b, c, f, g in taps:
        x1 = x2 = y1 = y2 = total = 0
        for i, x in enumerate(data):
            y = (a*x + b*x1 + c*x2 + f*y1 + g*y2) >> bits
            data[i] = y
            total += abs(y)
            x2, x1, y2, y1 = x1, x, y1, y
        sums.append(total)
    return sums


def modal_bounds(rows, shift, policy, count):
    """Reconstruct all raw partial sums, output magnitudes, and error bounds."""
    if (type(count) is not int or count not in PREFIXES or not 1 <= len(rows) <= 64
            or len(rows)*count > _MAX_WORK):
        raise ValueError('invalid modal work dimensions')
    profile = policy.profile
    if profile.fmt != 'q31':
        raise ValueError('modal witnesses require the scalar Q31 profile')
    profile.check_shift(shift)
    bits = profile.fractional_bits - shift
    d = 1 << bits
    taps = [profile.taps(r) for r in rows]
    tails = _residues(taps, d, count)
    sums = _prefix_norms(taps, bits, count)
    cap = previous = max(map(abs, policy.input_limits))
    bounds = []
    for row, prefix, (tail, noise) in zip(taps, sums, tails, strict=True):
        a, b, c, f, g = map(abs, row)
        # The same error paths bound both the prefix simulator's Q96
        # residues and the actual kernel's register-LSB truncations.
        gain = prefix + _ceil(count*noise, _UNIT) + tail
        peak = (cap*gain + noise) // _UNIT
        mac5 = (peak+1)*d - 1
        mac4 = mac5 + g*peak
        mac3 = min((a+b+c)*previous, mac4 + f*peak)
        bounds.append((a*previous, (a+b)*previous, mac3, mac4, mac5,
                       peak, _ceil(noise, _UNIT)))
        previous = peak
    return tuple(bounds)
