"""Bounded exact Bernstein checks for v1 dyadic cascade covers.

The verifier supplies an independently reconstructed power-basis polynomial.
A common positive denominator and midpoint scales preserve the sign of every
control; no rounding, floating-point arithmetic, or producer code is used.
"""
from __future__ import annotations

from fractions import Fraction
from math import comb, lcm
from typing import Sequence

_MAX_SHARED_LEAVES = 256
_MAX_INPUT_BITS = 8192
_MAX_DEGREE = 64
_MAX_DEPTH = 128


def _use_shared_cover(p: Sequence[Fraction], leaf_count: int, depth: int) -> bool:
    # Dyadic denominators divide their maximum. At bounded degree and depth,
    # a midpoint level adds at most degree bits to the common scale; DFS holds
    # only a bounded number of sibling vectors. Wider work uses the old path.
    return (
        1 <= len(p) <= _MAX_DEGREE + 1
        and 1 <= leaf_count <= _MAX_SHARED_LEAVES
        and 0 <= depth <= _MAX_DEPTH
        and all(
            abs(x.numerator).bit_length() <= _MAX_INPUT_BITS
            and x.denominator.bit_length() <= _MAX_INPUT_BITS
            and (x.denominator & (x.denominator - 1)) == 0
            for x in p
        )
    )


def _root_controls(p: Sequence[Fraction]) -> tuple[int, ...]:
    """Bernstein controls on [-1, 1], times one positive exact scale."""
    n = len(p) - 1
    denominator = max(x.denominator for x in p)
    coefficients = [x.numerator * (denominator // x.denominator) for x in p]

    # Substitute x = 2t - 1 and convert from powers of t to degree-n
    # Bernstein controls using b_i = sum_{k<=i} a_k C(i,k)/C(n,k).
    power = [
        sum(
            (-1 if (j - k) & 1 else 1) * coefficients[j] * comb(j, k)
            for j in range(k, n + 1)
        ) << k
        for k in range(n + 1)
    ]
    choose = [comb(n, k) for k in range(n + 1)]
    scale = lcm(*choose)
    weighted = [a * (scale // divisor) for a, divisor in zip(power, choose)]
    return tuple(
        sum(comb(i, k) * weighted[k] for k in range(i + 1))
        for i in range(n + 1)
    )


def _halves(controls: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return ordered half-interval controls with both scales multiplied by 2**n."""
    n = len(controls) - 1
    row = controls
    left, right = [row[0] << n], [row[-1] << n]
    for shift in range(n - 1, -1, -1):
        row = tuple(a + b for a, b in zip(row, row[1:]))
        left.append(row[0] << shift)
        right.append(row[-1] << shift)
    return tuple(left), tuple(reversed(right))


def _shared_cover_positive(p: Sequence[Fraction], cover: Sequence[Sequence[int]], depth: int) -> bool:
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
