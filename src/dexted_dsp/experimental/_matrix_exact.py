"""Bounded exact complex arithmetic shared by experimental matrix consumers.

These are arithmetic and input primitives, not a numerical-range proof solver.
The producer's LDL construction is deliberately absent from this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite, isqrt
from ..request import bounded_take

MAX_BITS = 32768
MAX_DIMENSION = 4
MAX_DEGREE = 16
DIRECTIONS = ((1, 0), (2, 1), (1, 1), (1, 2), (0, 1), (-1, 2),
              (-1, 1), (-2, 1), (-1, 0), (-2, -1), (-1, -1),
              (-1, -2), (0, -1), (1, -2), (1, -1), (2, -1))
THEOREM = 'crouzeix-palencia/arxiv:1702.00668v1/theorem-6-complete'


class MatrixBudgetError(ArithmeticError):
    """The bounded exact profile cannot finish the requested operation."""


def bounded(value: F) -> F:
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise MatrixBudgetError('exact matrix arithmetic bit budget exhausted')
    return value


@dataclass(frozen=True, slots=True)
class Q:
    real: F = F(0)
    imag: F = F(0)

    def __post_init__(self):
        bounded(self.real)
        bounded(self.imag)

    def __add__(self, other):
        return Q(self.real + other.real, self.imag + other.imag)

    def __sub__(self, other):
        return Q(self.real - other.real, self.imag - other.imag)

    def __mul__(self, other):
        return Q(self.real*other.real - self.imag*other.imag,
                 self.real*other.imag + self.imag*other.real)

    def conj(self):
        return Q(self.real, -self.imag)

    def scale(self, value: F):
        return Q(self.real*value, self.imag*value)

    def norm_squared(self):
        return bounded(self.real*self.real + self.imag*self.imag)


ZERO = Q()
ONE = Q(F(1))


def matrix_input(matrix):
    """Own a 1..4 square represented-binary64 matrix and bind signed zeros.

    Integers are accepted only when conversion to binary64 is exact. General
    numeric subclasses and arbitrary rational objects are not an input model.
    """
    rows = bounded_take(matrix, MAX_DIMENSION, 'matrix rows')
    if not 1 <= len(rows) <= MAX_DIMENSION:
        raise ValueError('matrix dimension must be 1..4')
    result, binding = [], []
    for row in rows:
        cells = bounded_take(row, MAX_DIMENSION, 'matrix columns')
        if len(cells) != len(rows):
            raise ValueError('matrix must be square')
        exact_row, hex_row = [], []
        for cell in cells:
            if type(cell) not in (int, float, complex):
                raise ValueError('matrix entries must be built-in real or complex numbers')
            if type(cell) is int:
                if cell.bit_length() > 1024:
                    raise ValueError('integer matrix entry exceeds binary64 range')
                real, imag = float(cell), 0.0
                if not isfinite(real) or F(real) != cell:
                    raise ValueError('integer matrix entry is not exactly represented in binary64')
            elif type(cell) is float:
                real, imag = cell, 0.0
            else:
                real, imag = cell.real, cell.imag
            if not isfinite(real) or not isfinite(imag):
                raise ValueError('matrix entries must be finite')
            exact_row.append(Q(F(real), F(imag)))
            hex_row.append([real.hex(), imag.hex()])
        result.append(tuple(exact_row))
        binding.append(hex_row)
    return tuple(result), binding


def coefficient_input(coefficients):
    values = bounded_take(coefficients, MAX_DEGREE + 1, 'matrix polynomial coefficients')
    if not values:
        raise ValueError('at least one coefficient matrix is required')
    parsed = [matrix_input(value) for value in values]
    if len({len(value[0]) for value in parsed}) != 1:
        raise ValueError('coefficient matrices must have a common dimension')
    return tuple(value[0] for value in parsed), [value[1] for value in parsed]


def pack(value: F):
    bounded(value)
    return [hex(value.numerator), hex(value.denominator)]


def unpack(value) -> F:
    if (type(value) is not list or len(value) != 2
            or any(type(x) is not str or len(x) > MAX_BITS//4 + 4 for x in value)):
        raise ValueError('invalid rational encoding')
    numerator, denominator = (int(x, 16) for x in value)
    if denominator <= 0:
        raise ValueError('nonpositive rational denominator')
    result = bounded(F(numerator, denominator))
    if pack(result) != value:
        raise ValueError('noncanonical rational encoding')
    return result


def pack_q(value: Q):
    return [pack(value.real), pack(value.imag)]


def unpack_q(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError('invalid complex rational encoding')
    return Q(unpack(value[0]), unpack(value[1]))


def sqrt_upper(value: F, bits: int = 48) -> F:
    if value < 0:
        raise ValueError('negative squared norm')
    scale = 1 << bits
    scaled_numerator = value.numerator * scale * scale
    candidate = isqrt(scaled_numerator // value.denominator)
    if candidate*candidate*value.denominator < scaled_numerator:
        candidate += 1
    return bounded(F(candidate, scale))


def coefficient_norm_bound(matrix):
    # Both Frobenius and sqrt(induced-1 * induced-infinity) bound the 2-norm.
    absolute = [[sqrt_upper(x.norm_squared()) for x in row] for row in matrix]
    row_sum = max(sum(row, F(0)) for row in absolute)
    col_sum = max(sum((row[j] for row in absolute), F(0)) for j in range(len(matrix)))
    frobenius_squared = sum((x.norm_squared() for row in matrix for x in row), F(0))
    return min(sqrt_upper(bounded(row_sum*col_sum)), sqrt_upper(bounded(frobenius_squared)))
