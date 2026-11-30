"""Reproduce R30b's remaining Fraction metaclass instrumentation differences.

Only runtime hooks are changed. Exact pre-repair source hashes are asserted;
the diagnostic exits 1 if any literal/candidate observations differ.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental import matrix_quotient_verify as consumer

ROOT = Path(__file__).resolve().parents[3]
sources = []
for module, expected in ((producer, '73e084a2b2040d5203566ddcb7510593cf46f0abdd00ccfdb934cfccba685a31'),
                         (consumer, '18e85323a90b92fe6044b7f8c0c2f810db89d0b35363bd21c2562fd948fd59ec')):
    path = Path(module.__file__).resolve()
    assert sha256(path.read_bytes()).hexdigest() == expected
    sources.append({'path': str(path), 'sha256': expected})
sys.path.insert(0, str(ROOT/'tests'))
from test_matrix_quotient_global_dyadic import inputs, setup, BASE, COEFFICIENTS
_, raw = inputs(COEFFICIENTS)
_, scale, c, q, prepared, _, _, columns = setup(BASE, 3)


def observe(function, args):
    try:
        output = function(*args)
        return {'kind': 'value', 'values': [
            [[[v.real._numerator, v.real._denominator, v.imag._numerator, v.imag._denominator]
              for v in row] for row in matrix] for matrix in output]}
    except Exception as exc:
        return {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc)}


meta = type(F)
records = []
for kind in ('__call__', '__getattribute__'):
    original = type.__getattribute__(meta, kind)
    for lane, module, helper, function, args in (
            ('producer', producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
             (raw, scale, c, q, prepared)),
            ('consumer', consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
             (raw, columns))):
        observations = []
        for optimized in (False, True):
            events = []
            if kind == '__call__':
                def instrument(cls, *values, **kwargs):
                    if cls is F:
                        events.append(list(values))
                    return original(cls, *values, **kwargs)
            else:
                def instrument(cls, name):
                    if cls is F and name in ('__mro__', '__dict__'):
                        events.append(name)
                        raise ValueError('metaclass metadata hook')
                    return original(cls, name)
            with patch.object(meta, kind, instrument):
                if optimized:
                    result = observe(function, args)
                else:
                    with patch.object(module, helper, return_value=None):
                        result = observe(function, args)
            observations.append({'result': result, 'events': events})
        records.append({'kind': kind, 'lane': lane, 'literal': observations[0],
                        'candidate': observations[1], 'equal': observations[0] == observations[1]})
print(json.dumps({'sources': sources, 'records': records}, indent=2, sort_keys=True))
raise SystemExit(0 if all(record['equal'] for record in records) else 1)
