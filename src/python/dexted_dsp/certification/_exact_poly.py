"""Bounded integer polynomial primitives for the opt-in hybrid producer.

Coefficient lists are in increasing power order. All content reductions are
by a strictly positive integer; leading coefficients are never made positive
unless explicitly making a *local divisor* for polynomial remainder.
"""
from __future__ import annotations

from math import gcd

from dexted_dsp.filters.cascade import ResourceLimitError

MAX_INTEGER_BITS = 262_144
MAX_STURM_STEPS = 1_000_000


def bit_limit(value: int) -> int:
    if type(value) is not int or not 1 <= value <= MAX_INTEGER_BITS:
        raise ValueError('max_integer_bits must be an integer in [1,262144]')
    return value


class WorkBudget:
    """Scalar work/bit limits, not a wall-clock or resident-memory guarantee."""
    __slots__ = ('max_bits', 'max_steps', 'steps', 'products', 'peak_bits')

    def __init__(self, max_bits=MAX_INTEGER_BITS, max_steps=MAX_STURM_STEPS):
        self.max_bits = bit_limit(max_bits)
        if type(max_steps) is not int or not 0 <= max_steps <= MAX_STURM_STEPS:
            raise ValueError('max_sturm_steps must be an integer in [0,1000000]')
        self.max_steps = max_steps
        self.steps = self.products = self.peak_bits = 0

    def charge(self, count=1):
        if self.steps + count > self.max_steps:
            raise ResourceLimitError('exact arithmetic step budget exhausted')
        self.steps += count

    def check(self, value):
        bits = abs(value).bit_length()
        if bits > self.max_bits:
            raise ResourceLimitError('integer bit budget exhausted')
        self.peak_bits = max(self.peak_bits, bits)
        return value

    def product(self, a, b):
        self.charge()
        self.products += 1
        if not a or not b:
            return 0
        self.check(a)
        self.check(b)
        if abs(a) != 1 and abs(b) != 1 and abs(a).bit_length() + abs(b).bit_length() > self.max_bits:
            raise ResourceLimitError('multiplication estimate exceeds integer bit budget')
        return self.check(a*b)

    def add(self, a, b):
        self.charge()
        self.check(a)
        self.check(b)
        # This temporary can exceed the cap by at most one bit.
        return self.check(a+b)


def trim(p):
    end = len(p)
    while end > 1 and not p[end-1]:
        end -= 1
    return tuple(p[:end])


def primitive(p, budget):
    p = trim(p)
    content = 0
    for value in p:
        budget.check(value)
        budget.charge()
        content = gcd(content, abs(value))
    if content > 1:
        return tuple(value//content for value in p)
    return p


def joint_primitive(numerator, denominator, budget):
    n, d = trim(numerator), trim(denominator)
    content = 0
    for value in n+d:
        budget.check(value)
        budget.charge()
        content = gcd(content, abs(value))
    if content > 1:
        return (tuple(value//content for value in n),
                tuple(value//content for value in d), True)
    return n, d, False


def multiply(a, b, budget):
    result = [0]*(len(a)+len(b)-1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                if y:
                    result[i+j] = budget.add(result[i+j], budget.product(x, y))
    return trim(result)


def evaluate(p, x, budget):
    value = 0
    for coefficient in reversed(p):
        value = budget.add(budget.product(value, x), coefficient)
    return value


def evaluate_rational_sign(p, num: int, den: int, budget: WorkBudget) -> int:
    """Return exact sign(-1, 0, +1) of `p(num / den)` for `den > 0` using integer arithmetic."""
    if den <= 0:
        raise ValueError('rational denominator must be positive')
    p = trim(p)
    if len(p) == 1:
        return sign(budget.check(p[0]))
    if den == 1:
        return sign(evaluate(p, num, budget))
    common = gcd(abs(num), den)
    if common > 1:
        num //= common
        den //= common
    if den == 1:
        return sign(evaluate(p, num, budget))
    acc = budget.check(p[-1])
    w_pow = 1
    for idx in range(len(p) - 2, -1, -1):
        w_pow = budget.product(w_pow, den)
        term = budget.product(p[idx], w_pow)
        acc = budget.add(budget.product(acc, num), term)
    return sign(acc)


def sign(value):
    return (value > 0) - (value < 0)


def variations(signs):
    nonzero = [s for s in signs if s]
    return sum(a != b for a, b in zip(nonzero, nonzero[1:]))


def negative_remainder(a, b, budget):
    """A positive multiple of -rem_QQ(a,b), using primitive pseudo-division.

    Locally reversing a divisor's sign does not change the remainder. Its
    positive leading coefficient makes every pseudo-division multiplier
    positive, including when an intermediate dividend has negative leading
    coefficient. Positive content removal therefore preserves Sturm signs.
    """
    divisor = tuple(-v for v in b) if b[-1] < 0 else b
    leading = divisor[-1]
    remainder = tuple(a)
    while remainder != (0,) and len(remainder) >= len(divisor):
        shift = len(remainder)-len(divisor)
        common = gcd(leading, abs(remainder[-1]))
        alpha, beta = leading//common, remainder[-1]//common
        next_remainder = [budget.product(alpha, v) for v in remainder]
        for j, value in enumerate(divisor):
            next_remainder[j+shift] = budget.add(
                next_remainder[j+shift], -budget.product(beta, value))
        remainder = primitive(next_remainder, budget)
    return tuple(-value for value in remainder)


def sturm_summary(p, *, max_steps=100_000, max_integer_bits=MAX_INTEGER_BITS,
                  _budget=None):
    """Count distinct roots in (-1,1), requiring nonzero endpoint values.

    The zero polynomial is excluded. Repeated roots are retained by the
    Sturm chain ending in its nonconstant GCD. Resource exhaustion raises
    ResourceLimitError; callers must not interpret it as a root count.
    """
    budget = WorkBudget(max_integer_bits, max_steps) if _budget is None else _budget
    p = primitive(p, budget)
    if p == (0,) or evaluate(p, -1, budget) == 0 or evaluate(p, 1, budget) == 0:
        raise ValueError('Sturm summary requires a nonzero polynomial and nonroot endpoints')
    minus = [sign(evaluate(p, -1, budget))]
    plus = [sign(evaluate(p, 1, budget))]
    if len(p) > 1:
        derivative = primitive([budget.product(i, p[i]) for i in range(1, len(p))], budget)
        a, b = p, derivative
        while b != (0,):
            minus.append(sign(evaluate(b, -1, budget)))
            plus.append(sign(evaluate(b, 1, budget)))
            a, b = b, negative_remainder(a, b, budget)
    vm, vp = variations(minus), variations(plus)
    roots = vm-vp
    if not 0 <= roots <= len(p)-1:
        raise ArithmeticError('invalid Sturm variation difference')
    return {'variations_minus': vm, 'variations_plus': vp,
            'roots_open_interval': roots, 'sign_at_zero': sign(p[0])}, budget


def sturm_interval_summary(
    p,
    lo_num: int,
    lo_den: int,
    hi_num: int,
    hi_den: int,
    *,
    max_steps: int = 100_000,
    max_integer_bits: int = MAX_INTEGER_BITS,
    _budget: WorkBudget | None = None,
):
    """Count distinct real roots of `p` in `(lo_num/lo_den, hi_num/hi_den)` with `lo < hi`."""
    if lo_den <= 0 or hi_den <= 0:
        raise ValueError('endpoint denominators must be positive')
    if lo_num * hi_den >= hi_num * lo_den:
        raise ValueError('Sturm interval requires lo < hi')
    budget = WorkBudget(max_integer_bits, max_steps) if _budget is None else _budget
    p = primitive(p, budget)
    s_lo = evaluate_rational_sign(p, lo_num, lo_den, budget)
    s_hi = evaluate_rational_sign(p, hi_num, hi_den, budget)
    if p == (0,) or s_lo == 0 or s_hi == 0:
        raise ValueError('Sturm interval summary requires a nonzero polynomial and nonroot endpoints')
    signs_lo = [s_lo]
    signs_hi = [s_hi]
    if len(p) > 1:
        derivative = primitive([budget.product(i, p[i]) for i in range(1, len(p))], budget)
        a, b = p, derivative
        while b != (0,):
            signs_lo.append(evaluate_rational_sign(b, lo_num, lo_den, budget))
            signs_hi.append(evaluate_rational_sign(b, hi_num, hi_den, budget))
            a, b = b, negative_remainder(a, b, budget)
    v_lo = variations(signs_lo)
    v_hi = variations(signs_hi)
    roots = v_lo - v_hi
    if not 0 <= roots <= len(p) - 1:
        raise ArithmeticError('invalid Sturm interval variation difference')
    return {
        'variations_lo': v_lo,
        'variations_hi': v_hi,
        'roots_open_interval': roots,
        'sign_lo': s_lo,
        'sign_hi': s_hi,
    }, budget
