"""Bounded exact complex arithmetic shared by experimental matrix consumers.

These are arithmetic and input primitives, not a numerical-range proof solver.
The producer's LDL construction is deliberately absent from this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite, isqrt
from sys import float_info
from dexted_dsp.io.request import bounded_take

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


_RATIO_FRACTION = F
_RATIO_Q = Q
_RATIO_FRACTION_NEW = F.__new__
_RATIO_FRACTION_INIT = F.__init__
_RATIO_Q_NEW = Q.__new__
_RATIO_Q_INIT = Q.__init__
_RATIO_Q_POST_INIT = Q.__post_init__
_RATIO_BOUNDED = bounded
_RATIO_ISFINITE = isfinite
_RATIO_BINARY64 = (float_info.radix, float_info.mant_dig, float_info.max_exp,
                  float_info.min_exp) == (2, 53, 1024, -1021)


@dataclass(frozen=True, slots=True)
class _CoefficientRatios:
    """Owned validated input, constructed internally and never a public input.

    Parts are four immutable, coefficient-major flat tuples: real numerator,
    real denominator, imaginary numerator, imaginary denominator. The saved
    classes describe the input objects already validated at parsing time.
    """
    _count: int
    _dimension: int
    _parts: tuple
    _fraction_type: type
    _q_type: type
    _fraction_new: object

    def __len__(self):
        return self._count


def _owned_ratio_input(coefficients):
    """Admit only bounded built-in containers without calling user methods."""
    count = len(coefficients)
    if not 2 <= count <= MAX_DEGREE+1:
        return None
    values = tuple(coefficients[:count])
    if len(values) != count or len(coefficients) != count:
        return None
    matrices, flat = [], []
    dimension = None
    for matrix in values:
        if type(matrix) is not list and type(matrix) is not tuple:
            return None
        n = len(matrix)
        if not 1 <= n <= MAX_DIMENSION:
            return None
        if dimension is not None and dimension != n:
            # The original parser checks this only after parsing every
            # matrix. Decline instead of changing its error ordering.
            return None
        dimension = n
        rows = tuple(matrix[:n])
        if len(rows) != n or len(matrix) != n:
            return None
        owned_rows = []
        for row in rows:
            if type(row) is not list and type(row) is not tuple:
                return None
            if len(row) != n:
                return None
            cells = tuple(row[:n])
            if len(cells) != n or len(row) != n:
                return None
            for cell in cells:
                kind = type(cell)
                if kind is not int and kind is not float and kind is not complex:
                    return None
            owned_rows.append(cells)
            flat.extend(cells)
        matrices.append(tuple(owned_rows))
    return tuple(matrices), tuple(flat), dimension


def _ratio_workspaces(count, dimension):
    """Optional bounded storage, allocated before any numeric validation."""
    size = count*dimension*dimension
    parts = ([0]*size, [1]*size, [0]*size, [1]*size)
    binding = [[[[None, None] for _ in range(dimension)]
                for _ in range(dimension)] for _ in range(count)]
    wire_cells = tuple(cell for matrix in binding for row in matrix for cell in row)
    return parts, binding, wire_cells


def _freeze_coefficient_ratios(parts, count, dimension, fraction_type, q_type, fraction_new):
    return _CoefficientRatios(count, dimension, tuple(tuple(column) for column in parts),
                              fraction_type, q_type, fraction_new)


def _materialize_ratio_parts(parts, count, dimension, fraction_type, q_type, fraction_new):
    """Restore already-validated input objects, without new input-cap checks.

    A proof-header hook may have lowered the cap after parsing. The original
    Q objects would survive that change, including values later multiplied
    by zero. Only subsequent arithmetic should apply the current cap.
    """
    real_num, real_den, imag_num, imag_den = parts
    matrices = []
    index = 0
    for _ in range(count):
        rows = []
        for _ in range(dimension):
            row = []
            for _ in range(dimension):
                # Invoke the saved constructor implementation directly:
                # later __new__/__init__ patches must not re-interpret input
                # values that the original parser had already constructed.
                real = fraction_new(fraction_type, real_num[index], real_den[index])
                imag = fraction_new(fraction_type, imag_num[index], imag_den[index])
                value = object.__new__(q_type)
                object.__setattr__(value, 'real', real)
                object.__setattr__(value, 'imag', imag)
                row.append(value)
                index += 1
            rows.append(tuple(row))
        matrices.append(tuple(rows))
    return tuple(matrices)


def _materialize_coefficient_ratios(value):
    return _materialize_ratio_parts(value._parts, value._count, value._dimension,
                                    value._fraction_type, value._q_type, value._fraction_new)


def _ratio_input_profile():
    # Instrumented constructors/validators keep the original parser. The
    # admitted cells themselves are exact built-ins and cannot call user
    # conversion methods. The generic parser is unchanged.
    return (_RATIO_BINARY64 and F is _RATIO_FRACTION and Q is _RATIO_Q
            and F.__new__ is _RATIO_FRACTION_NEW and F.__init__ is _RATIO_FRACTION_INIT
            and Q.__new__ is _RATIO_Q_NEW and Q.__init__ is _RATIO_Q_INIT
            and Q.__post_init__ is _RATIO_Q_POST_INIT and bounded is _RATIO_BOUNDED
            and isfinite is _RATIO_ISFINITE
            and type(MAX_BITS) is int and MAX_BITS >= 1075
            and type(MAX_DIMENSION) is int and MAX_DIMENSION == 4
            and type(MAX_DEGREE) is int and MAX_DEGREE == 16)


def _quotient_coefficient_input(coefficients):
    """Use owned raw ratios only before positive-degree integer contraction."""
    if type(coefficients) is not list and type(coefficients) is not tuple:
        return coefficient_input(coefficients)
    if len(coefficients) <= 1 or not _ratio_input_profile():
        return coefficient_input(coefficients)
    try:
        admitted = _owned_ratio_input(coefficients)
    except MemoryError:
        return coefficient_input(coefficients)
    if admitted is None:
        return coefficient_input(coefficients)
    owned, cells, dimension = admitted
    count = len(owned)
    try:
        parts, binding, wire_cells = _ratio_workspaces(count, dimension)
    except MemoryError:
        return coefficient_input(owned)
    if not _ratio_input_profile():
        return coefficient_input(owned)
    fraction_type, q_type, fraction_new = F, Q, F.__new__
    real_num, real_den, imag_num, imag_den = parts
    index = 0
    while index < len(cells):
        cell = cells[index]
        kind = type(cell)
        if kind is int:
            if cell.bit_length() > 1024:
                raise ValueError('integer matrix entry exceeds binary64 range')
            real, imag = float(cell), 0.0
            if not isfinite(real):
                raise ValueError('integer matrix entry is not exactly represented in binary64')
            rn, rd = real.as_integer_ratio()
            if rd != 1 or rn != cell:
                raise ValueError('integer matrix entry is not exactly represented in binary64')
        elif kind is float:
            real, imag = cell, 0.0
        else:
            real, imag = cell.real, cell.imag
        if not isfinite(real) or not isfinite(imag):
            raise ValueError('matrix entries must be finite')
        if kind is not int:
            rn, rd = real.as_integer_ratio()
        imn, imd = imag.as_integer_ratio()
        # Finite binary64 normalized ratios have numerator bits <=1024 and
        # denominator bits <=1075. If the cap changed during parsing, retain
        # the original real-then-imaginary checks on this unvalidated cell.
        if not (type(MAX_BITS) is int and MAX_BITS >= 1075):
            if max(abs(rn).bit_length(), rd.bit_length()) > MAX_BITS:
                raise MatrixBudgetError('exact matrix arithmetic bit budget exhausted')
            if max(abs(imn).bit_length(), imd.bit_length()) > MAX_BITS:
                raise MatrixBudgetError('exact matrix arithmetic bit budget exhausted')
        real_num[index], real_den[index] = rn, rd
        imag_num[index], imag_den[index] = imn, imd
        wire_cells[index][0] = real.hex()
        wire_cells[index][1] = imag.hex()
        index += 1
    try:
        parsed = _freeze_coefficient_ratios(parts, count, dimension, fraction_type, q_type, fraction_new)
    except MemoryError:
        parsed = _materialize_ratio_parts(parts, count, dimension, fraction_type, q_type, fraction_new)
    return parsed, binding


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
