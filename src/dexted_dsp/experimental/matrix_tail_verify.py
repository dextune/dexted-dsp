"""Independent exact consumer of infinite-tail certificates.

No producer search, matrix multiplication, norm-upper or power helper is
imported. The consumer checks the range witness or independently reconstructs
the direct block powers and verifies their norm bounds.
"""
from __future__ import annotations

from fractions import Fraction as F
from ..model import positive_gamma
from ._matrix_exact import (Q, ZERO, ONE, THEOREM, bounded, matrix_input,
                           unpack, sqrt_upper)
from .matrix_verify import verify_numerical_range

_SCHEMA = 'dexted-dsp/experimental/decay-tail/v1'


def _checked_power(base, exponent, bits):
    """Independent rational round-up reconstruction of the dyadic recurrence."""
    scale = 1 << bits
    def up(value):
        scaled = value*scale
        return F(-(-scaled.numerator//scaled.denominator), scale)
    if not 0 <= base < 1:
        raise ValueError('noncontractive base')
    rounded = up(base)
    if rounded >= 1:
        raise ValueError('noncontractive rounded base')
    power = F(1)
    # Left-to-right binary recurrence; exact Fraction rather than bit shifts.
    for shift in range(exponent.bit_length()-1, -1, -1):
        power = up(power*power)
        if (exponent >> shift) & 1:
            power = up(power*rounded)
    return power


def _product_columns(matrix, previous):
    """Independent column accumulation of A * P, where P is a power of A."""
    n = len(matrix)
    columns = []
    for j in range(n):
        column = []
        for i in range(n):
            value = Q()
            for k in range(n):
                value = value + matrix[i][k]*previous[k][j]
            column.append(value)
        columns.append(column)
    return tuple(tuple(columns[j][i] for j in range(n)) for i in range(n))


def _norm_valid(matrix, upper):
    """Verify the norm inequality, not the producer's choice of upper."""
    if upper < 0:
        return False
    n = len(matrix)
    u2 = bounded(upper*upper)
    if n == 1:
        return u2 >= matrix[0][0].norm_squared()
    if n == 2:
        # u^2 I-P*P is Hermitian. Check all principal minors directly.
        d0 = bounded(u2-matrix[0][0].norm_squared()-matrix[1][0].norm_squared())
        d1 = bounded(u2-matrix[0][1].norm_squared()-matrix[1][1].norm_squared())
        cross = matrix[0][0].conj()*matrix[0][1]+matrix[1][0].conj()*matrix[1][1]
        return d0 >= 0 and d1 >= 0 and bounded(d0*d1) >= cross.norm_squared()
    squares = [[value.norm_squared() for value in row] for row in matrix]
    if u2 >= bounded(sum((v for row in squares for v in row), F(0))):
        return True
    # Independent induced 1/infinity check with fixed outward entry magnitudes.
    rows = [F(0)]*n
    columns = [F(0)]*n
    for i in range(n):
        for j in range(n):
            magnitude = sqrt_upper(squares[i][j], 128)
            rows[i] += magnitude
            columns[j] += magnitude
    return u2 >= bounded(max(rows)*max(columns))


def verify_decay_tail(report, expected_matrix, expected_start, max_norm):
    """True only for the caller-bound strict infinite-tail assertion."""
    try:
        if type(expected_start) is not int or not 0 <= expected_start <= (1 << 63)-1:
            return False
        gamma = positive_gamma(max_norm)
        exact, binding = matrix_input(expected_matrix)
        fields = {'schema', 'method', 'matrix_hex', 'start', 'limit_hex', 'power_bits',
                  'status', 'bound_upper', 'witness'}
        if type(report) is not dict or set(report) != fields:
            return False
        bits = report['power_bits']
        if (report['schema'] != _SCHEMA or report['status'] != 'certified'
                or type(report['start']) is not int or report['start'] != expected_start
                or report['limit_hex'] != gamma.hex() or report['matrix_hex'] != binding
                or type(bits) is not int or not 32 <= bits <= 2048):
            return False
        witness, upper = report['witness'], unpack(report['bound_upper'])
        if type(witness) is not dict or not 0 <= upper < F(gamma):
            return False
        if report['method'] == 'numerical-range':
            if set(witness) != {'theorem', 'range', 'constant_upper'} or witness['theorem'] != THEOREM:
                return False
            owned = [[complex(float.fromhex(v[0]), float.fromhex(v[1])) for v in row]
                     for row in binding]
            nr = witness['range']
            if not verify_numerical_range(nr, owned):
                return False
            constant = unpack(witness['constant_upper'])
            if constant < 1 or bounded((constant-1)**2) < 2:
                return False
            radius = unpack(nr['radius_upper'])
            return upper == bounded(constant*_checked_power(radius, expected_start, bits))
        if report['method'] != 'block-contraction' or set(witness) != {
                'block_length', 'prefix_upper', 'block_upper'}:
            return False
        m = witness['block_length']
        if type(m) is not int or not 1 <= m <= 32:
            return False
        prefix, beta = unpack(witness['prefix_upper']), unpack(witness['block_upper'])
        if prefix < 1 or not 0 <= beta < 1:
            return False
        n = len(exact)
        power = tuple(tuple(ONE if i == j else ZERO for j in range(n)) for i in range(n))
        for s in range(1, m+1):
            power = _product_columns(exact, power)
            if not _norm_valid(power, beta if s == m else prefix):
                return False
        return upper == bounded(prefix*_checked_power(beta, expected_start//m, bits))
    except (ArithmeticError, ValueError, TypeError, KeyError, OverflowError, MemoryError):
        return False
