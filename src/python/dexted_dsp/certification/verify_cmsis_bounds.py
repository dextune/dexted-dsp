"""Independent exact consumer for scalar DF1 bounded-input certificates.

A witness supplies only pole disks and an impulse prefix length. The checker
reconstructs every bound from the raw taps, never trusting submitted peaks.
"""
from fractions import Fraction
import re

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


def _impulse(taps, count, start, error):
    """Return exact prefix sums and histories for one independent impulse."""
    states = [[0, 0, 0, 0] for _ in taps]
    peaks = [[Fraction(0) for _ in range(6)] for _ in taps]
    for n in range(count):
        signal = int(n == 0 and not error)
        for k in range(start, len(taps)):
            x1, x2, y1, y2 = states[k]
            accumulator = 0
            values = (signal, x1, x2, y1, y2)
            for i, (coefficient, value) in enumerate(zip(taps[k], values)):
                accumulator += coefficient * value
                peaks[k][i] += abs(accumulator)
            output = accumulator + int(error and n == 0 and k == start)
            peaks[k][5] += abs(output)
            states[k] = [signal, x1, output, y1]
            signal = output
    return peaks, states


def _local_tail(taps, state, radius):
    _, b1, b2, f1, f2 = taps
    x1, x2, y1, y2 = state
    y0 = b1 * x1 + b2 * x2 + f1 * y1 + f2 * y2
    y_next = b2 * x1 + f1 * y0 + f2 * y1
    return _tail_gain(y0, y_next, f1, radius)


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


def check_cmsis_bounds(witness, rows, shift, policy):
    """Return recomputed stage bounds (in raw units) or reject the witness."""
    if (type(witness) is not dict or set(witness) != {'schema', 'prefix_samples', 'pole_radii'}
            or witness['schema'] != SCHEMA):
        raise ValueError('invalid scalar DF1 bound witness')
    count, raw_radii = witness['prefix_samples'], witness['pole_radii']
    if (type(count) is not int or count not in _PREFIX_LENGTHS or type(raw_radii) is not list
            or len(raw_radii) != len(rows) or not 1 <= len(rows) <= 64):
        raise ValueError('invalid scalar DF1 proof dimensions')
    if count * len(rows) ** 2 > _MAX_CHECK_WORK:
        raise CmsisBoundsBudgetError('scalar DF1 checker work limit exceeded')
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

    full_scale = profile.full_scale
    magnitude = max(map(abs, policy.input_limits))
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
    if any(max(stage[:5]) >= policy.accumulator_limit for stage in integer_bounds):
        return 'accumulator_bound_exceeded', integer_bounds
    if any(stage[5] >= full_scale for stage in integer_bounds):
        return 'register_bound_exceeded', integer_bounds
    return 'certified', integer_bounds
