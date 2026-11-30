"""Check corrected R30b class-descriptor behavior against its literal fallback.

This diagnostic intentionally exits nonzero when the two observed outcomes
differ. The corrected R30b source is read and hash-checked, never rewritten.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental import matrix_quotient_verify as consumer


EXPECTED = {
    producer: '73e084a2b2040d5203566ddcb7510593cf46f0abdd00ccfdb934cfccba685a31',
    consumer: '18e85323a90b92fe6044b7f8c0c2f810db89d0b35363bd21c2562fd948fd59ec',
}
sources = []
for module, expected in EXPECTED.items():
    path = Path(module.__file__).resolve()
    observed = hashlib.sha256(path.read_bytes()).hexdigest()
    assert observed == expected, (str(path), observed, expected)
    sources.append({'path': str(path), 'sha256': observed})

coefficients = [
    [[.5, -.25j], [0., .125]], [[-.25, .5j], [1/1024, 0.]],
    [[.75, .125], [.25j, -.5]], [[.125, -.25j], [0., 0.]],
]
base = [[.5, .125, 0.], [0., .75, .25], [0., 0., .125]]
raw, _ = exact._quotient_coefficient_input(coefficients)
assert type(raw) is exact._CoefficientRatios
a, _ = exact.matrix_input(base)
center, _ = disk._disk(a)
scale, c, q = producer._characteristic(a, center)
prepared = producer._quotient_weights(scale, c, q, len(coefficients)-1)
rational_q = tuple(exact.Q(F(re, scale**(len(q)-1-k)),
                          F(im, scale**(len(q)-1-k)))
                   for k, (re, im) in enumerate(q))
weights = consumer._binomial_weights_fraction(center, rational_q, len(coefficients)-1)
columns = consumer._integer_columns(weights)

original_numerator = F.__dict__['numerator']
events = []


class ObservedNumerator:
    def __get__(self, instance, owner):
        if instance is None:
            events.append('class numerator lookup')
            raise ValueError('class descriptor hook')
        events.append('instance numerator lookup')
        return original_numerator.__get__(instance, owner)


def outcome(function):
    events.clear()
    try:
        values = function()
        snapshot = tuple(tuple(tuple((v.real._numerator, v.real._denominator,
                                      v.imag._numerator, v.imag._denominator)
                                     for v in row) for row in matrix)
                         for matrix in values)
        result = {'kind': 'value',
                  'sha256': hashlib.sha256(repr(snapshot).encode()).hexdigest()}
    except Exception as error:
        result = {'kind': 'error', 'type': type(error).__name__, 'message': str(error)}
    return {'result': result, 'class_lookups': events.count('class numerator lookup'),
            'instance_lookups': events.count('instance numerator lookup')}


records = []
for name, module, helper, function in (
    ('producer', producer, '_global_dyadic_inputs',
     lambda: producer._quotient_coefficients_ratios(raw, scale, c, q, prepared)),
    ('consumer', consumer, '_global_dyadic_vectors',
     lambda: consumer._integer_reduce_ratios(raw, columns)),
):
    with patch.object(F, 'numerator', ObservedNumerator()):
        with patch.object(module, helper, return_value=None):
            literal = outcome(function)
        candidate = outcome(function)
    records.append({'lane': name, 'literal_fallback': literal, 'candidate': candidate,
                    'equal': literal == candidate})

print(json.dumps({'sources': sources, 'records': records}, indent=2, sort_keys=True))
raise SystemExit(0 if all(record['equal'] for record in records) else 1)
