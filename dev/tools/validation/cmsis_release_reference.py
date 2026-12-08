"""Independent outward-dyadic state-matrix oracle used by the 0.5.1 holdout."""
from fractions import Fraction
from functools import lru_cache
from math import isqrt

_UNIT = 1 << 80


def _scale_interval(interval, numerator, denominator):
    a, b = interval
    a, b = sorted((a * numerator, b * numerator))
    return a // denominator, -(-b // denominator)


def _sum_interval(a, b):
    return a[0] + b[0], a[1] + b[1]


def _magnitude(a):
    return max(abs(a[0]), abs(a[1]))


def _advance(f1, f2, den, y1, y2):
    return _sum_interval(_scale_interval(y1, f1, den), _scale_interval(y2, f2, den))


def _multiply(interval, factor):
    return _scale_interval(interval, factor.numerator, factor.denominator)


def _block_gain(f1, f2, denominator):
    # Similarity in v=(y[n-1]-center*y[n])/spacing conditions low-frequency
    # conjugate poles. The projection onto y[n] remains the first coordinate.
    a, b = Fraction(f1, denominator), Fraction(f2, denominator)
    center, spacing = Fraction(0), Fraction(1)
    discriminant = a*a + 4*b
    if discriminant < 0:
        center = -a / (2*b)
        squared = -discriminant / (4*b*b)
        floor = isqrt((squared.numerator << 48) // squared.denominator)
        if not floor:
            return None
        spacing = Fraction(floor, 1 << 24)
    first_left, first_right = a + b*center, b*spacing
    second_left = (1-center*first_left) / spacing
    second_right = -center * b
    first = ((_UNIT, _UNIT), (0, 0))
    second = ((0, 0), (_UNIT, _UNIT))
    weight = 0
    for n in range(1, 16385):
        weight += sum(_magnitude(term) for term in first)
        first, second = (
            tuple(_sum_interval(_multiply(x, first_left), _multiply(y, first_right))
                  for x, y in zip(first, second)),
            tuple(_sum_interval(_multiply(x, second_left), _multiply(y, second_right))
                  for x, y in zip(first, second)),
        )
        q = max(sum(_magnitude(term) for term in row) for row in (first, second))
        if q <= 3 * _UNIT // 4:
            return n, Fraction(weight, _UNIT - q), center, spacing
    return None


def _impulse_upper(forcing, f1, f2, denominator, count, block_gain, center, spacing):
    # The Q80 simulation introduces a bounded floor residual at each step.
    # Treating it as an input error avoids dependency inflation from repeatedly
    # applying interval arithmetic to highly correlated near-unit states.
    previous = earlier = total = 0
    for index in range(count):
        drive = forcing[index] if index < len(forcing) else 0
        current = (f1*previous + f2*earlier + drive*_UNIT) // denominator
        total += abs(current)
        previous, earlier = current, previous
    following = (f1*previous + f2*earlier) // denominator
    error_gain = block_gain * max(Fraction(1), abs(center / spacing))
    error = error_gain / _UNIT
    expected = Fraction(following, _UNIT)
    transformed = (Fraction(previous, _UNIT) - center*expected) / spacing
    tail = max(abs(expected) + error, abs(transformed) + (1 + abs(center))*error/spacing)
    return Fraction(total, _UNIT) + count*error + block_gain*tail


@lru_cache(maxsize=4096)
def _stage_gains(taps, denominator):
    b0, b1, b2, f1, f2 = taps
    # If both roots are nonnegative and rational, the inverse impulse is
    # nonnegative. Its l1 norm is its exact DC sum, including the double root.
    discriminant = f1 * f1 + 4 * f2 * denominator
    if f1 >= 0 and f2 <= 0 and discriminant >= 0 and isqrt(discriminant) ** 2 == discriminant:
        inverse = Fraction(denominator, denominator - f1 - f2)
        return inverse * Fraction(abs(b0) + abs(b1) + abs(b2), denominator), inverse

    block = _block_gain(f1, f2, denominator)
    if block is None:
        return None
    length, gain, center, spacing = block
    count = max(64, 2 * length)
    return (_impulse_upper((b0, b1, b2), f1, f2, denominator, count, gain, center, spacing),
            _impulse_upper((denominator,), f1, f2, denominator, count, gain, center, spacing))


def _first_fault(taps, shift, fractional_bits, inputs):
    states = [(0, 0, 0, 0) for _ in taps]
    half_width = 1 << fractional_bits
    for x in inputs:
        for index, (b0, b1, b2, f1, f2) in enumerate(taps):
            x1, x2, y1, y2 = states[index]
            products = (b0 * x, b1 * x1, b2 * x2, f1 * y1, f2 * y2)
            if any(not -(1 << 63) <= sum(products[:k]) < (1 << 63) for k in range(1, 6)):
                return 'integer_mac_witness'
            y = sum(products) // (1 << (fractional_bits - shift))
            if not -half_width <= y < half_width:
                return 'integer_register_witness'
            states[index] = x, x1, y, y1
            x = y
    return None


def _transfer_enclosure(taps, denominator, max_gain):
    def polynomial(x, y, z):
        return (x*x + y*y + z*z - 2*x*z, 2*(x*y + y*z), 4*x*z)

    def extremes(poly, lo, hi):
        c, b, a = poly
        values = [(a*x+b)*x+c for x in (lo, hi)]
        if a:
            vertex = Fraction(-b, 2*a)
            if lo < vertex < hi:
                values.append((a*vertex+b)*vertex+c)
        return min(values), max(values)

    sections = [(polynomial(b0,b1,b2), polynomial(denominator,-f1,-f2))
                for b0,b1,b2,f1,f2 in taps]
    intervals = [(Fraction(-1), Fraction(1))]
    gain_sq = Fraction(max_gain) ** 2
    for _ in range(1024):
        if not intervals:
            return True
        lo, hi = intervals.pop()
        numerator = determinant = Fraction(1)
        for n, d in sections:
            numerator *= extremes(n, lo, hi)[1]
            determinant *= extremes(d, lo, hi)[0]
        if numerator < gain_sq * determinant:
            continue
        mid = (lo+hi)/2
        if hi-lo <= Fraction(1, 1 << 20):
            return False
        intervals.extend(((lo, mid), (mid, hi)))
    return False


def _matched_witness(taps, shift, fractional_bits, low, high):
    # Floating-point impulse signs only select a stream. Exact integer replay
    # must independently demonstrate a violating operation before labeling it.
    divisor = 1 << (fractional_bits - shift)
    amplitude = max(abs(low), abs(high))
    if not amplitude:
        return None
    impulse = [1.0] + [0.0] * 4095
    for raw in taps:
        b0, b1, b2, f1, f2 = (value / divisor for value in raw)
        x1 = x2 = y1 = y2 = 0.0
        output = []
        norm = 0.0
        for x in impulse:
            y = b0*x + b1*x1 + b2*x2 + f1*y1 + f2*y2
            output.append(y)
            norm += abs(y)
            x1, x2, y1, y2 = (x, x1, y, y1)
        if norm * amplitude > 1.01 * (1 << fractional_bits):
            stream = [high if x >= 0 else low for x in reversed(output)]
            fault = _first_fault(taps, shift, fractional_bits, stream)
            if fault:
                return fault
        impulse = output
    return None


def reference_label(rows, shift, policy):
    """Use exact endpoint witnesses, integer replay, or a sufficient stage enclosure."""
    frac_bits = policy.profile.fractional_bits
    full_scale = 1 << frac_bits
    denominator = 1 << (frac_bits - shift)
    taps = tuple(tuple(row) if frac_bits == 31 else (row[0], *row[2:]) for row in rows)
    dc = nyquist = Fraction(1)
    for b0, b1, b2, f1, f2 in taps:
        if abs(f2) >= denominator or denominator - f2 <= abs(f1):
            return 'unsafe', 'exact_denominator'
        dc *= Fraction(b0 + b1 + b2, denominator - f1 - f2)
        nyquist *= Fraction(b0 - b1 + b2, denominator + f1 - f2)
    if max(abs(dc), abs(nyquist)) >= Fraction(policy.max_gain):
        return 'unsafe', 'exact_frequency_endpoint'

    low, high = policy.input_limits
    for inputs in ((high,) * 24 + (low,), (low,) * 24 + (high,), (high, low) * 16):
        witness = _first_fault(taps, shift, frac_bits, inputs)
        if witness:
            return 'unsafe', witness

    amplitude = Fraction(max(abs(low), abs(high)), full_scale)
    transfer = Fraction(1)
    for row in taps:
        gains = _stage_gains(row, denominator)
        if gains is None:
            witness = _matched_witness(taps, shift, frac_bits, low, high)
            return ('unsafe', witness) if witness else ('unresolved', 'oracle_contraction_budget')
        stage_gain, error_gain = gains
        transfer *= stage_gain
        output = stage_gain * amplitude + error_gain / full_scale
        if output * full_scale >= full_scale:
            witness = _matched_witness(taps, shift, frac_bits, low, high)
            return ('unsafe', witness) if witness else ('unresolved', 'oracle_register_enclosure')
        b0, b1, b2, f1, f2 = row
        accumulator = ((abs(b0) + abs(b1) + abs(b2)) * amplitude +
                       (abs(f1) + abs(f2)) * output) * full_scale
        if accumulator >= policy.accumulator_limit:
            witness = _matched_witness(taps, shift, frac_bits, low, high)
            return ('unsafe', witness) if witness else ('unresolved', 'oracle_accumulator_enclosure')
        amplitude = output
    if transfer >= Fraction(policy.max_gain) and not _transfer_enclosure(taps, denominator, policy.max_gain):
        return 'unresolved', 'oracle_transfer_enclosure'
    return 'safe', 'outward_dyadic_inductive_enclosure'
