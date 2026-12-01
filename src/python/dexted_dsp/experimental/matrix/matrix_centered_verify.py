"""Independent centered-symbol certificate consumer.

Reconstructs the translated coefficient matrices via the binomial identity,
not the producer's Horner translation. The existing independent range
consumer and exact arithmetic primitives are shared, not the search.
"""
from __future__ import annotations

from fractions import Fraction as F
from math import comb
from dexted_dsp.experimental.matrix._matrix_exact import (Q, ZERO, ONE, THEOREM, bounded, matrix_input,
                           coefficient_input, unpack, unpack_q)
from dexted_dsp.experimental.matrix.matrix_verify import verify_numerical_range

_SCHEMA = 'dexted-dsp/experimental/matrix-polynomial-centered/v1'


def _translated_coefficients(coefficients, center):
    degree=len(coefficients)-1
    n=len(coefficients[0])
    powers=[ONE]
    for _ in range(degree):
        powers.append(powers[-1]*center)
    result=[]
    for j in range(degree+1):
        result.append(tuple(tuple(sum(
            ((coefficients[k][i][l]*powers[k-j]).scale(F(comb(k,j)))
             for k in range(j,degree+1)),ZERO)
            for l in range(n)) for i in range(n)))
    return tuple(result)


def _norm_witness(matrix, wire_bound, magnitudes):
    n=len(matrix)
    if (type(magnitudes) is not list or len(magnitudes)!=n or
            any(type(row) is not list or len(row)!=n for row in magnitudes)):
        return None
    absolute=[[unpack(v) for v in row] for row in magnitudes]
    for i in range(n):
        for j in range(n):
            v=absolute[i][j]
            if v<0 or bounded(v*v)<matrix[i][j].norm_squared():
                return None
    frobenius2=bounded(sum((v.norm_squared() for row in matrix for v in row),F(0)))
    induced2=bounded(max(sum(row,F(0)) for row in absolute)*
                     max(sum((absolute[i][j] for i in range(n)),F(0)) for j in range(n)))
    bound=unpack(wire_bound)
    if bound<0 or bounded(bound*bound)<min(frobenius2,induced2):
        return None
    return bound


def verify_centered_matrix_certificate(report, expected_matrix, expected_coefficients):
    """True only for a checked upper bound on the caller's exact tensor polynomial."""
    try:
        _,binding=matrix_input(expected_matrix)
        coefficients,coefficient_binding=coefficient_input(expected_coefficients)
        fields={'schema','matrix_hex','coefficients_hex','evaluation','theorem','symbol_method',
                'numerical_range','status','center','radius_upper','constant_upper',
                'coefficient_norm_uppers','entry_magnitude_uppers','symbol_upper','norm_upper'}
        if type(report) is not dict or set(report)!=fields:
            return False
        if (report['schema']!=_SCHEMA or report['status']!='certified' or
                report['matrix_hex']!=binding or report['coefficients_hex']!=coefficient_binding or
                report['evaluation']!='sum(A^k tensor B_k); base-space-first' or
                report['theorem']!=THEOREM or report['symbol_method']!='centered-triangle-norm-upper'):
            return False
        owned=[[complex(float.fromhex(x[0]),float.fromhex(x[1])) for x in row] for row in binding]
        nr=report['numerical_range']
        if not verify_numerical_range(nr,owned):
            return False
        center=unpack_q(report['center'])
        radius=unpack(report['radius_upper'])
        if radius<0:
            return False
        radius2=bounded(radius*radius)
        for vertex in nr['vertices']:
            x,y=unpack(vertex[0]),unpack(vertex[1])
            if bounded((x-center.real)**2+(y-center.imag)**2)>radius2:
                return False
        constant=unpack(report['constant_upper'])
        if constant<1 or bounded((constant-1)**2)<2:
            return False
        translated=_translated_coefficients(coefficients,center)
        wire_bounds,wire_abs=report['coefficient_norm_uppers'],report['entry_magnitude_uppers']
        if (type(wire_bounds) is not list or len(wire_bounds)!=len(translated) or
                type(wire_abs) is not list or len(wire_abs)!=len(translated)):
            return False
        required,power=F(0),F(1)
        for matrix,wire_bound,magnitudes in zip(translated,wire_bounds,wire_abs):
            bound=_norm_witness(matrix,wire_bound,magnitudes)
            if bound is None:
                return False
            required=bounded(required+bound*power)
            power=bounded(power*radius)
        symbol,upper=unpack(report['symbol_upper']),unpack(report['norm_upper'])
        return symbol>=required and upper>=bounded(constant*symbol)
    except (ArithmeticError,ValueError,TypeError,KeyError,OverflowError,MemoryError):
        return False
