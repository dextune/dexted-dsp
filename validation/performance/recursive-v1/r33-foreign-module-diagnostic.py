"""Read-only R32/R31 foreign fractions.math guard diagnostic; no timings.

Usage: python -B r32_guard_diagnostic.py --source /path/to/repository
The source checkout is imported, never edited. Each patch is process-local.
"""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
parser = argparse.ArgumentParser()
parser.add_argument('--source', required=True, type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.source.resolve() / 'src'))

import fractions
from fractions import Fraction as F
from unittest.mock import patch
from dexted_dsp import verify_hybrid as checker
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_tail as tail

ORIGINAL_MATH = fractions.math


def literal_norm(matrix):
    """The actual accepted pre-R31 n>=3 expression, independently copied."""
    n = len(matrix)
    squares, frobenius2 = [], F(0)
    for row in matrix:
        squared_row = []
        for value in row:
            squared = value.norm_squared()
            frobenius2 += squared
            squared_row.append(squared)
        squares.append(squared_row)
    frobenius2 = tail.bounded(frobenius2)
    absolute = [[tail.sqrt_upper(squared, tail._NORM_BITS) for squared in row]
                for row in squares]
    row_max = max(sum(row, F(0)) for row in absolute)
    col_max = max(sum((row[j] for row in absolute), F(0)) for j in range(n))
    return tail.sqrt_upper(min(frobenius2, tail.bounded(row_max*col_max)), tail._NORM_BITS)


def observe(family, function, values, mode):
    budget = checker._Budget(262144, 1000) if family == 'R32' else None
    events = []

    class MathProxy:
        @property
        def gcd(self):
            events.append(['gcd', budget.remaining if budget is not None else exact.MAX_BITS])
            if mode == 'raise':
                raise ValueError('foreign fractions.math.gcd lookup')
            return ORIGINAL_MATH.gcd

    # No other arithmetic or constructor hook is changed: existing protocol
    # checks remain native until the arithmetic-dependency tuple is evaluated.
    with patch.object(fractions, 'math', MathProxy()):
        try:
            value = function(values, budget) if budget is not None else function(values)
            result = ('value', value)
        except Exception as exc:
            result = ('error', type(exc).__name__, str(exc))
    if result[0] == 'value':
        value = result[1]
        result = ['value', [[v.numerator, v.denominator] for v in value]
                  if type(value) is list else [value.numerator, value.denominator]]
    return {'outcome': result,
            'remaining': budget.remaining if budget is not None else None,
            'events': events}


polynomial = [F(1), F(2), F(3), F(4)]
matrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32)) for j in range(3))
               for i in range(3))
rows = []
for family, literal, candidate, values in (
        ('R32', checker._bernstein_fraction, checker._bernstein, polynomial),
        ('R31', literal_norm, tail._norm_upper, matrix)):
    for mode in ('forward', 'raise'):
        before = observe(family, literal, values, mode)
        after = observe(family, candidate, values, mode)
        rows.append({'family': family, 'mode': mode,
                     'same_outcome': before['outcome'] == after['outcome'],
                     'same_remaining': before['remaining'] == after['remaining'],
                     'same_events': before['events'] == after['events'],
                     'literal': before, 'candidate': after})

print(json.dumps({'source': str(args.source.resolve()),
                  'r32_native_capability': checker._BERNSTEIN_NATIVE_CAPABILITY,
                  'r31_present': hasattr(tail, '_native_norm_parts'),
                  'r31_native_capability': getattr(tail, '_NORM_INITIAL_DEPENDENCIES_NATIVE', None),
                  'rows': rows}, indent=2))
if any(not (row['same_outcome'] and row['same_remaining'] and row['same_events'])
       for row in rows):
    raise SystemExit(1)

