"""Exact small-matrix numerical-range and matrix-polynomial research engine.

Bounds concern fixed, represented binary64 matrices and Euclidean norms. They
make no runtime DSP, transient-input, functional-safety, or speed guarantees.
Only the established complete Crouzeix--Palencia theorem is enabled. The newer
constant-two manuscript remains gated on independent mathematical review.
"""
from __future__ import annotations

from fractions import Fraction as F
from dexted_dsp.experimental.matrix._matrix_exact import (Q, ZERO, ONE, DIRECTIONS, THEOREM, MatrixBudgetError,
                           bounded, matrix_input, coefficient_input, pack,
                           pack_q, sqrt_upper, coefficient_norm_bound)

RANGE_SCHEMA = 'dexted-dsp/experimental/numerical-range/v1'
MATRIX_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial/v1'


def _support_matrix(matrix, nx, ny):
    direction = Q(F(nx), F(ny))
    n = len(matrix)
    return tuple(tuple((direction.conj()*matrix[i][j] +
                        direction*matrix[j][i].conj()).scale(F(1, 2))
                       for j in range(n)) for i in range(n))


def _ldl_psd(matrix):
    """Exact no-pivot PSD factorization, with the zero-pivot row condition."""
    n = len(matrix)
    lower = [[ZERO for _ in range(n)] for _ in range(n)]
    diagonal = []
    for j in range(n):
        pivot = matrix[j][j]
        for k in range(j):
            pivot = pivot - (lower[j][k]*lower[j][k].conj()).scale(diagonal[k])
        if pivot.imag or pivot.real < 0:
            return None
        diagonal.append(pivot.real)
        lower[j][j] = ONE
        for i in range(j + 1, n):
            residual = matrix[i][j]
            for k in range(j):
                residual = residual - (lower[i][k]*lower[j][k].conj()).scale(diagonal[k])
            if pivot.real == 0:
                if residual != ZERO:
                    return None
            else:
                lower[i][j] = residual.scale(1 / pivot.real)
    return lower, diagonal


def _shift(matrix, upper):
    return tuple(tuple(Q(upper if i == j else F(0)) - matrix[i][j]
                       for j in range(len(matrix))) for i in range(len(matrix)))


def _support_certificate(matrix, direction, refinements):
    h = _support_matrix(matrix, *direction)
    lower = max(h[i][i].real for i in range(len(h)))
    upper = max(h[i][i].real + sum((abs(h[i][j].real) + abs(h[i][j].imag)
                    for j in range(len(h)) if j != i), F(0)) for i in range(len(h)))
    if len(h) <= 2:
        # For Hermitian 2x2 B, PSD iff both diagonal entries and det(B)
        # are nonnegative. This also handles singular/zero-pivot cases.
        # H is Hermitian by construction; no approximate eigenvalue is used.
        if len(h) == 2 and lower < upper:
            off2 = h[0][1].norm_squared()
            for _ in range(refinements):
                if lower == upper:
                    break
                middle = bounded((lower + upper) / 2)
                d0 = bounded(middle - h[0][0].real)
                d1 = bounded(middle - h[1][1].real)
                if d0 >= 0 and d1 >= 0 and bounded(d0*d1) >= off2:
                    upper = middle
                else:
                    lower = middle
        # Same final upper and deterministic LDL* wire witness as before.
        factor = _ldl_psd(_shift(h, upper))
    else:
        factor = _ldl_psd(_shift(h, upper))
        if factor is None:
            raise ArithmeticError('Gershgorin upper bound failed exact PSD check')
        for _ in range(refinements):
            middle = (lower + upper) / 2
            trial = _ldl_psd(_shift(h, middle))
            if trial is None:
                lower = middle
            else:
                upper, factor = middle, trial
    if factor is None:
        raise ArithmeticError('support bound failed exact PSD factorization')
    l, d = factor
    return {'normal': list(direction), 'upper': pack(upper),
            'lower_factor': [[pack_q(x) for x in row] for row in l],
            'diagonal': [pack(x) for x in d]}


def _vertices(supports):
    from dexted_dsp.experimental.matrix._matrix_exact import unpack
    planes = [(item['normal'][0], item['normal'][1], unpack(item['upper'])) for item in supports]
    vertices = set()
    for i, (a, b, c) in enumerate(planes):
        for d, e, f in planes[i + 1:]:
            determinant = a*e - b*d
            if not determinant:
                continue
            x, y = bounded((c*e - b*f)/determinant), bounded((a*f - c*d)/determinant)
            if all(p*x + q*y <= r for p, q, r in planes):
                vertices.add((x, y))
    if not vertices:
        raise ArithmeticError('empty numerical-range outer enclosure')
    return sorted(vertices)


def certify_numerical_range(matrix, *, refinement_steps=12):
    """Certify 16 rational half-planes containing W(A), for 1..4 dimensions.

    Proofs contain exact LDL* factorizations of h I - H_direction. Polygon
    vertices are exact intersections, including point/line degeneracies.
    The number of directions is fixed in this initial experimental profile.
    """
    if type(refinement_steps) is not int or not 0 <= refinement_steps <= 32:
        raise ValueError('refinement_steps must be 0..32')
    exact, binding = matrix_input(matrix)
    report = {'schema': RANGE_SCHEMA, 'matrix_hex': binding,
              'dimension': len(exact), 'refinement_steps': refinement_steps,
              'coefficient_model': 'represented-binary64-complex'}
    try:
        supports = [_support_certificate(exact, direction, refinement_steps) for direction in DIRECTIONS]
        vertices = _vertices(supports)
        radius_squared = max(x*x + y*y for x, y in vertices)
        report.update(status='certified', supports=supports,
                      vertices=[[pack(x), pack(y)] for x, y in vertices],
                      radius_upper=pack(sqrt_upper(bounded(radius_squared))))
    except (MatrixBudgetError, MemoryError):
        report.update(status='unknown', reason='exact arithmetic resource budget exhausted')
    return report


def bound_matrix_polynomial(matrix, coefficients, *, refinement_steps=12,
                            theorem=THEOREM):
    """Bound sum A**k tensor B_k; coefficient matrices retain their order.

    The initial symbol bound is sum ||B_k||_upper r**k on an outer disk
    containing the certified polygon. It is conservative, especially when
    coefficients cancel. This is a bound generator, not an exact norm solver.
    """
    if theorem != THEOREM:
        raise ValueError('theorem is not approved by the experimental theorem policy')
    exact, binding = matrix_input(matrix)
    coeffs, coefficient_binding = coefficient_input(coefficients)
    report = {'schema': MATRIX_SCHEMA, 'matrix_hex': binding,
              'coefficients_hex': coefficient_binding,
              'evaluation': 'sum(A^k tensor B_k); base-space-first',
              'theorem': THEOREM, 'symbol_method': 'radial-triangle-norm-upper'}
    # Preserve original signed-zero binding in the numerical-range request.
    owned = [[complex(float.fromhex(x[0]), float.fromhex(x[1])) for x in row] for row in binding]
    nr = certify_numerical_range(owned, refinement_steps=refinement_steps)
    report['numerical_range'] = nr
    if nr['status'] != 'certified':
        report.update(status='unknown', reason='numerical range was not certified')
        return report
    from dexted_dsp.experimental.matrix._matrix_exact import unpack
    try:
        radius = unpack(nr['radius_upper'])
        coefficient_bounds = [coefficient_norm_bound(coefficient) for coefficient in coeffs]
        symbol = F(0)
        for coefficient_bound in reversed(coefficient_bounds):
            symbol = bounded(symbol*radius + coefficient_bound)
        constant = bounded(1 + sqrt_upper(F(2)))
        report.update(status='certified', constant_upper=pack(constant),
                      coefficient_norm_uppers=[pack(x) for x in coefficient_bounds],
                      entry_magnitude_uppers=[[[pack(sqrt_upper(x.norm_squared()))
                          for x in row] for row in coefficient] for coefficient in coeffs],
                      symbol_upper=pack(symbol), norm_upper=pack(bounded(constant*symbol)))
    except (MatrixBudgetError, MemoryError):
        report.update(status='unknown', reason='symbol arithmetic resource budget exhausted')
    return report


def bound_transient(matrix, horizon, *, refinement_steps=12):
    """Conservative zero-input bounds for fixed A**k, k=0..horizon.

    This does not bound forced responses or time-varying state matrices.
    """
    if type(horizon) is not int or not 0 <= horizon <= 256:
        raise ValueError('horizon must be 0..256')
    nr = certify_numerical_range(matrix, refinement_steps=refinement_steps)
    result = {'schema': 'dexted-dsp/experimental/transient/v1',
              'theorem': THEOREM, 'numerical_range': nr, 'horizon': horizon}
    if nr['status'] != 'certified':
        return {**result, 'status': 'unknown'}
    from dexted_dsp.experimental.matrix._matrix_exact import unpack
    try:
        r = unpack(nr['radius_upper'])
        k = 1 + sqrt_upper(F(2))
        powers, power = [pack(F(1))], F(1)
        for _ in range(horizon):
            power = bounded(power*r)
            powers.append(pack(bounded(k*power)))
        return {**result, 'status': 'certified', 'constant_upper': pack(k),
                'power_norm_uppers': powers, 'sufficient_decay': r < 1}
    except (MatrixBudgetError, MemoryError):
        return {**result, 'status': 'unknown', 'reason': 'power arithmetic budget exhausted'}
