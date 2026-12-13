"""Independent exact consumer for scalar DF1 bounded-input certificates.

A witness supplies only an impulse prefix length and optional pole disks. The checker
reconstructs every bound from the raw taps, never trusting submitted peaks.
"""
from fractions import Fraction
from math import isqrt
import re

from dexted_dsp.certification import modal_bounds

SCHEMA = 'dexted-dsp/cmsis-df1-bounds/v1'
_PREFIX_LENGTHS = (16, 40, 96)
_RADIUS = re.compile(r'[0-9]{1,40}/[1-9][0-9]{0,40}', re.ASCII)
_MAX_CHECK_WORK = 70_000


class CmsisBoundsBudgetError(ArithmeticError):
    """The profile proof exceeded the exact checker work budget."""


def _tail_gain(y0, y1, f1, radius):
    # The homogeneous sequence has generating numerator y0 + (y1-f1*y0) z^-1.
    # The reciprocal denominator factors into two geometric series with l1
    # norms <= 1/(1-radius), including coincident and complex poles.
    return (abs(y0) + abs(y1 - f1 * y0)) / (1 - radius) ** 2


def _real_poles(f1, f2):
    """Return exact rational roots when available; no root is approximated."""
    discriminant = f1 * f1 + 4 * f2
    if discriminant < 0:
        return None
    numerator = isqrt(discriminant.numerator)
    denominator = isqrt(discriminant.denominator)
    if numerator * numerator != discriminant.numerator or denominator * denominator != discriminant.denominator:
        return None
    root = Fraction(numerator, denominator)
    return (f1 + root) / 2, (f1 - root) / 2


def _sqrt_interval(value):
    """Outward dyadic square-root bounds, calculated with integers only."""
    scale = 1 << 48
    floor = isqrt((value.numerator * scale * scale) // value.denominator)
    return Fraction(floor, scale), Fraction(floor + 1, scale)


def _homogeneous_tail(y0, y1, f1, f2, radius):
    bound = _tail_gain(y0, y1, f1, radius)
    poles = _real_poles(f1, f2)
    if poles is None:
        discriminant = f1 * f1 + 4 * f2
        if discriminant >= 0:
            lower, upper = _sqrt_interval(discriminant)
            root_radius = min(radius, (abs(f1) + upper) / 2)
            approximate_p = (f1 + lower) / 2
            uncertainty = (upper - lower) * abs(y0) / 2
            candidate = (abs(y0) / (1 - root_radius)
                         + (abs(y1 - approximate_p * y0) + uncertainty) / (1 - root_radius) ** 2)
            return min(bound, candidate)
        # For conjugate poles p=a+ib, y_n is the real part of a modal
        # representation. |cos(n theta)| and |sin(n theta)| are at most 1.
        imag_lower, _ = _sqrt_interval(-discriminant)
        if not imag_lower:
            return bound
        _, mod_upper = _sqrt_interval(-f2)
        root_radius = min(radius, mod_upper)
        envelope = abs(y0) + abs(2 * y1 - f1 * y0) / imag_lower
        return min(bound, envelope / (1 - root_radius))
    p, q = poles
    # y_n = y0*p^n + (y1-p*y0) sum_{j=0}^{n-1} p^j*q^(n-1-j).
    # This remains valid for equal poles, without dividing by p-q.
    candidate = abs(y0) / (1 - abs(p)) + abs(y1 - p * y0) / ((1 - abs(p)) * (1 - abs(q)))
    alternative = abs(y0) / (1 - abs(q)) + abs(y1 - q * y0) / ((1 - abs(p)) * (1 - abs(q)))
    return min(bound, candidate, alternative)


def _impulse(taps, count, start, error):
    """Accumulate an exact dyadic prefix without per-MAC rational reduction."""
    scale_bits = max(c.denominator.bit_length() - 1 for row in taps for c in row)
    scale = 1 << scale_bits
    coefficients = [tuple(c.numerator * (scale // c.denominator) for c in row) for row in taps]
    states = [(0, 0, 0, 0)] * len(taps)
    peaks = [[0] * 6 for _ in taps]
    for n in range(count):
        signal = int(n == 0 and not error)
        for k in range(start, len(taps)):
            b0, b1, b2, f1, f2 = coefficients[k]
            x1, x2, y1, y2 = states[k]
            # y[n] in this section is scaled by 2**((n + k - start + 1) * scale_bits).
            # Prior x samples lag by an extra stage. Bring each product to the
            # current exponent before accumulating the exact absolute prefix.
            products = (b0 * signal, b1 * x1 << scale_bits, b2 * x2 << (2 * scale_bits),
                        f1 * y1, f2 * y2 << scale_bits)
            accumulator = 0
            for i, product in enumerate(products):
                accumulator += product
                peaks[k][i] = (peaks[k][i] << scale_bits) + abs(accumulator)
            output = accumulator + (scale if error and n == 0 and k == start else 0)
            peaks[k][5] = (peaks[k][5] << scale_bits) + abs(output)
            states[k] = (signal, x1, output, y1)
            signal = output

    sums, history = [], []
    for k, (total, saved) in enumerate(zip(peaks, states)):
        if k < start:
            sums.append(total)
            history.append(saved)
            continue
        exponent = (count + k - start) * scale_bits
        unit = 1 << exponent
        x1, x2, y1, y2 = saved
        sums.append([Fraction(value, unit) for value in total])
        history.append((Fraction(x1 * scale, unit), Fraction(x2 * scale * scale, unit),
                        Fraction(y1, unit), Fraction(y2 * scale, unit)))
    return sums, history


def _local_tail(taps, state, radius):
    _, b1, b2, f1, f2 = taps
    x1, x2, y1, y2 = state
    y0 = b1 * x1 + b2 * x2 + f1 * y1 + f2 * y2
    y_next = b2 * x1 + f1 * y0 + f2 * y1
    return _homogeneous_tail(y0, y_next, f1, f2, radius)


def _path_norms(taps, radii, gains, count, start, error):
    peaks, states = _impulse(taps, count, start, error)
    x_tail = 0
    for k in range(start, len(taps)):
        x1, x2, y1, y2 = states[k]
        y_tail = _local_tail(taps[k], states[k], radii[k]) + gains[k] * x_tail
        delayed_tails = (x_tail, x_tail + abs(x1), x_tail + abs(x1) + abs(x2),
                         y_tail + abs(y1), y_tail + abs(y1) + abs(y2))
        partial_tail = 0
        for i, (coefficient, tail) in enumerate(zip(taps[k], delayed_tails)):
            partial_tail += abs(coefficient) * tail
            peaks[k][i] += partial_tail
        peaks[k][5] += y_tail
        x_tail = y_tail
    return peaks


def _separable_bounds(taps, radii, gains, count, magnitude, denominator):
    """Propagate independent stage l1 bounds, including every floor error."""
    total = []
    rounding = Fraction(0)
    for coeffs, radius, gain in zip(taps, radii, gains):
        signal = _path_norms([coeffs], [radius], [gain], count, 0, False)[0]
        error = _path_norms([coeffs], [radius], [gain], count, 0, True)[0]
        bounds = [(magnitude * a + b) * (denominator if i < 5 else 1)
                  for i, (a, b) in enumerate(zip(signal, error))]
        # Round propagated magnitudes upward to whole register LSBs so the
        # rational representation cannot grow with every cascade stage.
        rounding = -(-(rounding * signal[5] + error[5]) // 1)
        magnitude = -(-bounds[5] // 1)
        total.append(tuple(int(x) for x in bounds) + (rounding,))
    return tuple(total)


def _bounds_status(bounds, policy):
    if any(max(stage[:5]) >= policy.accumulator_limit for stage in bounds):
        return 'accumulator_bound_exceeded'
    if any(stage[5] >= policy.profile.full_scale for stage in bounds):
        return 'register_bound_exceeded'
    return 'certified'


def check_cmsis_bounds(witness, rows, shift, policy):
    """Return recomputed stage bounds (in raw units) or reject the witness."""
    if type(witness) is dict and witness.get('schema') == modal_bounds.SCHEMA:
        if set(witness) != {'schema', 'prefix_samples'}:
            raise ValueError('invalid modal proof fields')
        bounds = modal_bounds.modal_bounds(rows, shift, policy, witness['prefix_samples'])
        return _bounds_status(bounds, policy), bounds
    if (type(witness) is not dict or set(witness) != {'schema', 'prefix_samples', 'pole_radii'}
            or witness['schema'] != SCHEMA):
        raise ValueError('invalid scalar DF1 bound witness')
    count, raw_radii = witness['prefix_samples'], witness['pole_radii']
    if (type(count) is not int or count not in _PREFIX_LENGTHS or type(raw_radii) is not list
            or len(raw_radii) != len(rows) or not 1 <= len(rows) <= 64):
        raise ValueError('invalid scalar DF1 proof dimensions')
    profile = policy.profile
    profile.check_shift(shift)
    denominator = 1 << (profile.fractional_bits - shift)
    taps = [tuple(Fraction(t, denominator) for t in profile.taps(row)) for row in rows]
    radii = []
    gains = []
    for coeffs, raw in zip(taps, raw_radii):
        if type(raw) is not str or not _RADIUS.fullmatch(raw):
            raise ValueError('invalid pole disk encoding')
        r = Fraction(raw)
        f1, f2 = coeffs[3:]
        if not 0 < r < 1 or r * r <= abs(f2) or r * r - f2 <= abs(f1) * r:
            raise ValueError('unproved or unstable pole disk')
        radii.append(r)
        prefix, states = _impulse([coeffs], count, 0, False)
        gains.append(prefix[0][5] + _local_tail(coeffs, states[0], r))

    magnitude = max(map(abs, policy.input_limits))
    # A compositional bound is often enough and costs O(stages), while the
    # path-sensitive fallback retains inter-stage impulse cancellation.
    quick = _separable_bounds(taps, radii, gains, count, magnitude, denominator)
    if _bounds_status(quick, policy) == 'certified':
        return 'certified', quick
    if count * len(rows) ** 2 > _MAX_CHECK_WORK:
        raise CmsisBoundsBudgetError('scalar DF1 checker work limit exceeded')
    total = [[Fraction(0) for _ in range(7)] for _ in rows]
    # Each exact unbounded floor contributes less than one output-register LSB.
    for k, is_error, amplitude in [(0, False, magnitude), *((i, True, 1) for i in range(len(rows)))]:
        if not amplitude:
            continue
        norms = _path_norms(taps, radii, gains, count, k, is_error)
        for stage in range(k, len(rows)):
            for j, norm in enumerate(norms[stage]):
                # The partial is normalized by 2^(F+s), whereas output is
                # normalized by 2^F. The source amplitude is in input LSBs.
                total[stage][j] += norm * amplitude * (denominator if j < 5 else 1)
            if is_error:
                total[stage][6] += norms[stage][5]

    # Convert magnitude bounds to inclusive integer bounds. The output value
    # here is the unbounded post-shift value: fitting the register also rules
    # out pre-SSAT int32 narrowing for Q15 and q31_t narrowing for Q31.
    integer_bounds = tuple(tuple(int(value) for value in stage[:6]) + (-(-stage[6] // 1),) for stage in total)
    return _bounds_status(integer_bounds, policy), integer_bounds
