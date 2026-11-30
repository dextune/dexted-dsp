"""Reproduce a transitive bounded() callback against the exact R31 v2 source.

The test intentionally exits 1 when original and candidate event prefixes differ.
It modifies runtime hooks only, restoring them after each isolated observation.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_tail as tail

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(tail.__file__).resolve()
EXPECTED = '19e3e2c275a435c0f4c91a877e6abea6ce589672369899453ea1404421215040'
assert sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
sys.path.insert(0, str(ROOT/'tests'))
from test_matrix_norm_bulk_squares import literal_large_norm

matrix = tuple((exact.Q(F(1)),)*3 for _ in range(3))
original_mul = F.__mul__
records = []
for label, function in (('literal', literal_large_norm), ('candidate', tail._norm_upper)):
    events = []
    def late_multiply(left, right):
        events.append(['late-multiply'])
        raise ValueError('operator installed by bounded abs')
    def instrumented_abs(value):
        events.append(['bounded-abs', value])
        F.__mul__ = late_multiply
        return abs(value)
    with patch.object(F, '__mul__', original_mul):
        with patch.object(exact, 'abs', instrumented_abs, create=True):
            try:
                value = function(matrix)
                outcome = {'kind': 'value', 'ratio': [value.numerator, value.denominator]}
            except Exception as exc:
                outcome = {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc)}
    records.append({'lane': label, 'outcome': outcome, 'events': events})
equal = records[0]['outcome'] == records[1]['outcome'] and records[0]['events'] == records[1]['events']
report = {'source': str(SOURCE), 'source_sha256': EXPECTED, 'records': records, 'equal': equal}
print(json.dumps(report, indent=2, sort_keys=True))
raise SystemExit(0 if equal else 1)
