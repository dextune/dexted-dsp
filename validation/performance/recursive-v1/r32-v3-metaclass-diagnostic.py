"""Verify corrected R32 v3 Fraction metaclass callback parity, without source edits."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from dexted_dsp import verify_hybrid as checker

SOURCE = Path(checker.__file__).resolve()
EXPECTED = '64dba37f6cdc951a4df4725265d325a9420475beef5fc99347e5b9940ba76a59'
assert sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
p = [F(1), F(2), F(3), F(4)]


def observe(function):
    budget = checker._Budget(262144, 1000)
    try:
        output = function(p, budget)
        return {'kind': 'value', 'ratios': [[value._numerator, value._denominator]
                                          for value in output],
                'remaining': budget.remaining}
    except Exception as exc:
        return {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc),
                'remaining': budget.remaining}


meta = type(F)
records = []
for kind in ('__call__', '__getattribute__'):
    original = type.__getattribute__(meta, kind)
    observations = []
    for function in (checker._bernstein_fraction, checker._bernstein):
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
            result = observe(function)
        observations.append({'result': result, 'events': events})
    records.append({'kind': kind, 'literal': observations[0], 'candidate': observations[1],
                    'equal': observations[0] == observations[1]})
print(json.dumps({'source': str(SOURCE), 'source_sha256': EXPECTED, 'records': records},
                 indent=2, sort_keys=True))
raise SystemExit(0 if all(record['equal'] for record in records) else 1)
