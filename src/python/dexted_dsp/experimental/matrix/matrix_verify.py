"""Independent certificate consumer for the experimental matrix profile.

The checker does not call the producer, its PSD decision, support search,
polygon builder, or polynomial bound generator. It checks exact factorization
identities and inequalities. Only bounded arithmetic/input primitives are
shared. This is software separation, not an external mathematical audit.
"""
from __future__ import annotations

from fractions import Fraction as F
from dexted_dsp.experimental.matrix._matrix_exact import (Q, ZERO, ONE, DIRECTIONS, THEOREM, bounded,
                           matrix_input, coefficient_input, unpack, unpack_q)

_RANGE_SCHEMA = 'dexted-dsp/experimental/numerical-range/v1'
_MATRIX_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial/v1'


def _range_check(report, expected_matrix):
    exact, binding = matrix_input(expected_matrix)
    fields = {'schema', 'matrix_hex', 'dimension', 'refinement_steps',
              'coefficient_model', 'status', 'supports', 'vertices', 'radius_upper'}
    if type(report) is not dict or set(report) != fields:
        return False
    n = len(exact)
    if (report['schema'] != _RANGE_SCHEMA or report['status'] != 'certified'
            or report['matrix_hex'] != binding or type(report['dimension']) is not int
            or report['dimension'] != n or type(report['refinement_steps']) is not int
            or not 0 <= report['refinement_steps'] <= 32
            or report['coefficient_model'] != 'represented-binary64-complex'):
        return False
    supports = report['supports']
    if type(supports) is not list or len(supports) != len(DIRECTIONS):
        return False
    planes = []
    for support, direction in zip(supports, DIRECTIONS):
        if type(support) is not dict or set(support) != {'normal', 'upper', 'lower_factor', 'diagonal'}:
            return False
        normal = support['normal']
        if (type(normal) is not list or len(normal) != 2
                or any(type(x) is not int for x in normal) or tuple(normal) != direction):
            return False
        upper = unpack(support['upper'])
        wire_l, wire_d = support['lower_factor'], support['diagonal']
        if (type(wire_l) is not list or len(wire_l) != n
                or any(type(row) is not list or len(row) != n for row in wire_l)
                or type(wire_d) is not list or len(wire_d) != n):
            return False
        lower = [[unpack_q(x) for x in row] for row in wire_l]
        diagonal = [unpack(x) for x in wire_d]
        if any(x < 0 for x in diagonal):
            return False
        if any(lower[i][i] != ONE for i in range(n)):
            return False
        if any(lower[i][j] != ZERO for i in range(n) for j in range(i + 1, n)):
            return False
        nx, ny = direction
        for i in range(n):
            for j in range(n):
                # Real/imaginary formula independently reconstructs (u* A + u A*)/2.
                a, b = exact[i][j], exact[j][i]
                hermitian = Q((nx*(a.real+b.real) + ny*(a.imag+b.imag))/2,
                              (nx*(a.imag-b.imag) + ny*(b.real-a.real))/2)
                target = Q(upper if i == j else F(0)) - hermitian
                reconstructed = ZERO
                for k in range(n):
                    reconstructed = reconstructed + (lower[i][k]*lower[j][k].conj()).scale(diagonal[k])
                if target != reconstructed:
                    return False
        planes.append((nx, ny, upper))
    # The four cardinal normals guarantee boundedness. Intersect every pair;
    # retaining all feasible intersections also handles line/point enclosures.
    points = set()
    for i in range(len(planes)):
        a, b, c = planes[i]
        for j in range(i):
            d, e, f = planes[j]
            det = a*e - d*b
            if det == 0:
                continue
            point = (bounded((c*e-f*b)/det), bounded((f*a-c*d)/det))
            if all(nx*point[0]+ny*point[1] <= h for nx, ny, h in planes):
                points.add(point)
    wire_vertices = report['vertices']
    if type(wire_vertices) is not list or not 1 <= len(wire_vertices) <= 120:
        return False
    supplied = []
    for vertex in wire_vertices:
        if type(vertex) is not list or len(vertex) != 2:
            return False
        supplied.append((unpack(vertex[0]), unpack(vertex[1])))
    if not points or supplied != sorted(points):
        return False
    radius = unpack(report['radius_upper'])
    radius_squared = bounded(radius*radius)
    return radius >= 0 and all(radius_squared >= bounded(x*x+y*y) for x, y in points)


def verify_numerical_range(report, expected_matrix):
    """True only for a checked outer enclosure of the caller's exact matrix."""
    try:
        return bool(_range_check(report, expected_matrix))
    except (ArithmeticError, ValueError, TypeError, KeyError, OverflowError, MemoryError):
        return False


def verify_matrix_certificate(report, expected_matrix, expected_coefficients):
    """Verify the bound, its theorem policy, tensor convention and input binding."""
    try:
        exact, binding = matrix_input(expected_matrix)
        coefficients, coefficient_binding = coefficient_input(expected_coefficients)
        fields = {'schema', 'matrix_hex', 'coefficients_hex', 'evaluation', 'theorem',
                  'symbol_method', 'numerical_range', 'status', 'constant_upper',
                  'coefficient_norm_uppers', 'entry_magnitude_uppers', 'symbol_upper', 'norm_upper'}
        if type(report) is not dict or set(report) != fields:
            return False
        if (report['schema'] != _MATRIX_SCHEMA or report['status'] != 'certified'
                or report['matrix_hex'] != binding or report['coefficients_hex'] != coefficient_binding
                or report['evaluation'] != 'sum(A^k tensor B_k); base-space-first'
                or report['symbol_method'] != 'radial-triangle-norm-upper'
                or report['theorem'] != THEOREM):
            return False
        # A generator input must be consumed exactly once: use the owned binding.
        owned = [[complex(float.fromhex(x[0]), float.fromhex(x[1])) for x in row] for row in binding]
        if not _range_check(report['numerical_range'], owned):
            return False
        constant = unpack(report['constant_upper'])
        if constant < 1 or bounded((constant-1)**2) < 2:
            return False
        radius = unpack(report['numerical_range']['radius_upper'])
        wire_bounds, wire_abs = report['coefficient_norm_uppers'], report['entry_magnitude_uppers']
        if (type(wire_bounds) is not list or len(wire_bounds) != len(coefficients)
                or type(wire_abs) is not list or len(wire_abs) != len(coefficients)):
            return False
        bounds = []
        for matrix, wire_bound, magnitudes in zip(coefficients, wire_bounds, wire_abs):
            n = len(matrix)
            if (type(magnitudes) is not list or len(magnitudes) != n
                    or any(type(row) is not list or len(row) != n for row in magnitudes)):
                return False
            absolute = [[unpack(x) for x in row] for row in magnitudes]
            for i in range(n):
                for j in range(n):
                    if absolute[i][j] < 0 or bounded(absolute[i][j]**2) < matrix[i][j].norm_squared():
                        return False
            frobenius2 = bounded(sum((value.norm_squared() for row in matrix for value in row), F(0)))
            induced2 = bounded(max(sum(row, F(0)) for row in absolute) *
                max(sum((absolute[i][j] for i in range(n)), F(0)) for j in range(n)))
            bound = unpack(wire_bound)
            if bound < 0 or bounded(bound*bound) < min(frobenius2, induced2):
                return False
            bounds.append(bound)
        required, power = F(0), F(1)
        for bound in bounds:
            required = bounded(required + bound*power)
            power = bounded(power*radius)
        symbol, upper = unpack(report['symbol_upper']), unpack(report['norm_upper'])
        return symbol >= required and upper >= bounded(constant*symbol)
    except (ArithmeticError, ValueError, TypeError, KeyError, OverflowError, MemoryError):
        return False


def verify_transient(report, expected_matrix, expected_horizon):
    """Verify fixed-matrix zero-input power bounds at the requested horizon."""
    try:
        fields = {'schema', 'theorem', 'numerical_range', 'horizon', 'status',
                  'constant_upper', 'power_norm_uppers', 'sufficient_decay'}
        if type(report) is not dict or set(report) != fields:
            return False
        if (type(expected_horizon) is not int or not 0 <= expected_horizon <= 256
                or type(report['horizon']) is not int or report['horizon'] != expected_horizon
                or report['schema'] != 'dexted-dsp/experimental/transient/v1'
                or report['status'] != 'certified' or report['theorem'] != THEOREM
                or not _range_check(report['numerical_range'], expected_matrix)):
            return False
        constant = unpack(report['constant_upper'])
        radius = unpack(report['numerical_range']['radius_upper'])
        if constant < 1 or bounded((constant-1)**2) < 2:
            return False
        if type(report['sufficient_decay']) is not bool or report['sufficient_decay'] != (radius < 1):
            return False
        values = report['power_norm_uppers']
        if type(values) is not list or len(values) != expected_horizon + 1 or unpack(values[0]) != 1:
            return False
        power = F(1)
        for value in values[1:]:
            power = bounded(power*radius)
            if unpack(value) < bounded(constant*power):
                return False
        return True
    except (ArithmeticError, ValueError, TypeError, KeyError, OverflowError, MemoryError):
        return False
