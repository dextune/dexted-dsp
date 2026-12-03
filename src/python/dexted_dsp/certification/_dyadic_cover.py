"""Bounded exact Bernstein checks for v1 dyadic cascade covers.

The verifier supplies an independently reconstructed power-basis polynomial.
A common positive denominator and midpoint scales preserve the sign of every
control; no rounding, floating-point arithmetic, or producer code is used.
"""
from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from math import comb, lcm
from operator import add, mul
from typing import Sequence

_MAX_SHARED_LEAVES = 256
_MAX_INPUT_BITS = 8192
_MAX_DEGREE = 64
_MAX_DEPTH = 128


def _shared_cover_shape(coefficient_count: int, leaf_count: int, depth: int) -> bool:
    return (1 <= coefficient_count <= _MAX_DEGREE + 1
            and 1 <= leaf_count <= _MAX_SHARED_LEAVES
            and 0 <= depth <= _MAX_DEPTH)


def _use_shared_cover(p: Sequence[Fraction], leaf_count: int, depth: int) -> bool:
    # Dyadic denominators divide their maximum. At bounded degree and depth,
    # a midpoint level adds at most degree bits to the common scale.
    return _shared_cover_shape(len(p), leaf_count, depth) and all(
        abs(x.numerator).bit_length() <= _MAX_INPUT_BITS
        and x.denominator.bit_length() <= _MAX_INPUT_BITS
        and (x.denominator & (x.denominator - 1)) == 0
        for x in p
    )


@lru_cache(maxsize=8)
def _degree_transform(n: int):
    """Coefficient-independent integer transforms for a bounded degree."""
    power_rows = tuple(
        tuple((-1 if (j-k) & 1 else 1) * (comb(j, k) << k) for j in range(k, n+1))
        for k in range(n+1)
    )
    choose = [comb(n, k) for k in range(n+1)]
    scale = lcm(*choose)
    multipliers = [scale // c for c in choose]
    bernstein_rows = tuple(
        tuple(comb(i, k) * multipliers[k] for k in range(i+1))
        for i in range(n+1)
    )
    return power_rows, bernstein_rows


def _root_controls(p: Sequence[Fraction | int]) -> tuple[int, ...]:
    """Bernstein controls on [-1, 1], times one positive exact scale."""
    if type(p[0]) is int:
        coefficients = p
    else:
        denominator = max(x.denominator for x in p)
        coefficients = [x.numerator * (denominator // x.denominator) for x in p]

    # Substitute x = 2t - 1, then use b_i = sum_{k<=i} a_k C(i,k)/C(n,k).
    power_rows, bernstein_rows = _degree_transform(len(p)-1)
    power = [sum(map(mul, row, coefficients[k:])) for k, row in enumerate(power_rows)]
    return tuple(sum(map(mul, row, power)) for row in bernstein_rows)


def _halves(controls: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return ordered half-interval controls with both scales multiplied by 2**n."""
    n = len(controls) - 1
    row = controls
    left, right = [row[0] << n], [row[-1] << n]
    for shift in range(n - 1, -1, -1):
        row = tuple(map(add, row, row[1:]))
        left.append(row[0] << shift)
        right.append(row[-1] << shift)
    return tuple(left), tuple(reversed(right))


def _shared_cover_positive(p: Sequence[Fraction | int], cover: Sequence[Sequence[int]], depth: int) -> bool:
    """Check a v1 cover whose entries have already passed structural bounds."""
    ranges = sorted((i << (depth - d), (i + 1) << (depth - d)) for i, d in cover)
    end = 0
    for lo, hi in ranges:
        if lo != end:
            return False
        end = hi
    if end != 1 << depth:
        return False

    leaves = {(i, d) for i, d in cover}
    stack = [(0, 0, _root_controls(p))]
    while stack:
        i, level, controls = stack.pop()
        if (i, level) in leaves:
            if min(controls) <= 0:
                return False
            continue
        if level >= depth:
            return False
        left, right = _halves(controls)
        stack.append((2 * i + 1, level + 1, right))
        stack.append((2 * i, level + 1, left))
    return True
