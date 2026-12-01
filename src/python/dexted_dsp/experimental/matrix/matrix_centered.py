"""Cancellation-aware exact centered symbol bounds (experimental)."""
from __future__ import annotations

from fractions import Fraction as F
from dexted_dsp.experimental.matrix._matrix_exact import (Q, THEOREM, MatrixBudgetError, bounded, matrix_input,
                           coefficient_input, pack, pack_q, unpack, sqrt_upper,
                           coefficient_norm_bound)
from dexted_dsp.experimental.matrix import certify_numerical_range

_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial-centered/v1'


def _scaled(matrix, center):
    return tuple(tuple(center*v for v in row) for row in matrix)


def _plus(a, b):
    return tuple(tuple(x+y for x,y in zip(r,s)) for r,s in zip(a,b))


def _translate(coefficients, center):
    """Exact coefficient-space Horner for P(center+w); no float cancellation."""
    translated = (coefficients[-1],)
    for coefficient in reversed(coefficients[:-1]):
        shifted = [_plus(_scaled(translated[0],center),coefficient)]
        for j in range(1,len(translated)):
            shifted.append(_plus(_scaled(translated[j],center),translated[j-1]))
        shifted.append(translated[-1])
        translated = tuple(shifted)
    return translated


def bound_centered_matrix_polynomial(matrix, coefficients, *, refinement_steps=12,
                                     theorem=THEOREM):
    """Upper-bound ||sum A^k tensor B_k|| using an exact translated symbol.

    Same fixed represented-binary64, 1..4 by 1..4 coefficient contract as the
    radial engine. Center the disk at the rational polygon bounding-box
    midpoint. No floating-point polynomial shifting or new theorem.
    """
    if theorem != THEOREM:
        raise ValueError('theorem is not approved by the experimental theorem policy')
    _, binding = matrix_input(matrix)
    coeffs, coefficient_binding = coefficient_input(coefficients)
    report = {'schema': _SCHEMA, 'matrix_hex': binding,
              'coefficients_hex': coefficient_binding,
              'evaluation': 'sum(A^k tensor B_k); base-space-first',
              'theorem': THEOREM, 'symbol_method': 'centered-triangle-norm-upper'}
    owned = [[complex(float.fromhex(x[0]),float.fromhex(x[1])) for x in row] for row in binding]
    nr = certify_numerical_range(owned, refinement_steps=refinement_steps)
    report['numerical_range'] = nr
    if nr['status'] != 'certified':
        return {**report, 'status': 'unknown', 'reason': 'numerical range was not certified'}
    try:
        vertices = [(unpack(v[0]),unpack(v[1])) for v in nr['vertices']]
        xs,ys=zip(*vertices)
        center = Q((min(xs)+max(xs))/2,(min(ys)+max(ys))/2)
        radius2 = max(bounded((x-center.real)**2+(y-center.imag)**2) for x,y in vertices)
        radius = sqrt_upper(radius2)
        translated = _translate(coeffs,center)
        bounds = [coefficient_norm_bound(b) for b in translated]
        symbol = F(0)
        for value in reversed(bounds):
            symbol=bounded(symbol*radius+value)
        constant=bounded(1+sqrt_upper(F(2)))
        return {**report,'status':'certified','center':pack_q(center),'radius_upper':pack(radius),
                'constant_upper':pack(constant),'coefficient_norm_uppers':[pack(x) for x in bounds],
                'entry_magnitude_uppers':[[[pack(sqrt_upper(x.norm_squared())) for x in row]
                    for row in b] for b in translated],
                'symbol_upper':pack(symbol),'norm_upper':pack(bounded(constant*symbol))}
    except (MatrixBudgetError,MemoryError):
        return {**report,'status':'unknown','reason':'translated symbol resource budget exhausted'}
