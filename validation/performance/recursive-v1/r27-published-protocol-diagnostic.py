"""Retain observed mismatches in published R27; exit 1 means parity failed."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import types
from unittest.mock import patch

from dexted_dsp import Biquad


snapshot = Path(__file__).with_name('r27-published-verify_hybrid.py')
source_hash = hashlib.sha256(snapshot.read_bytes()).hexdigest()
assert source_hash == '3159c792a30ec4b2343518288cb0bf2ca79125c8484e09f30d2f361102f282ca'
checker = types.ModuleType('dexted_dsp._r27_published_diagnostic')
checker.__package__ = 'dexted_dsp'
checker.__file__ = str(snapshot)
sys.modules[checker.__name__] = checker
exec(compile(snapshot.read_text(), str(snapshot), 'exec'), checker.__dict__)
values = [Biquad.from_coefficients([.5, 0., 0., .25, .5]) for _ in range(4)]
events = []


def literal(rows):
    return [checker._jury_fraction(row) for row in rows]


def outcome(function):
    events.clear()
    try:
        result = function(values)
        signs = [[(x > 0)-(x < 0) for x in row] for row in result]
        del result
        observed = {'kind': 'value', 'signs': signs}
    except Exception as error:
        observed = {'kind': 'error', 'type': type(error).__name__, 'message': str(error)}
    return {'result': observed, 'events': list(events)}


def fail(*args, **kwargs):
    raise ValueError('observed Fraction operation')


records = []
hooks = [(F, '__setattr__', fail), (F, '_richcmp', fail),
         (sys.modules['fractions'].math, 'gcd', fail), (type(F), '__call__', fail)]
if '_from_coprime_ints' in F.__dict__:
    hooks.append((F, '_from_coprime_ints', classmethod(fail)))
for owner, name, replacement in hooks:
    with patch.object(owner, name, replacement):
        old, candidate = outcome(literal), outcome(checker._denominator_jury)
    records.append({'case': name, 'literal': old, 'candidate': candidate,
                    'equal': old == candidate})


def finalize(value):
    events.append('Fraction finalized')


with patch.object(F, '__del__', finalize, create=True):
    old, candidate = outcome(literal), outcome(checker._denominator_jury)
records.append({'case': 'Fraction.__del__', 'literal': old, 'candidate': candidate,
                'equal': old == candidate})

descriptor = Biquad.__dict__['a']


class ObservedA:
    def __get__(self, value, owner):
        if value is None:
            events.append('class lookup')
            raise ValueError('class descriptor hook')
        return descriptor.__get__(value, owner)


with patch.object(Biquad, 'a', ObservedA()):
    old, candidate = outcome(literal), outcome(checker._denominator_jury)
records.append({'case': 'Biquad.a descriptor', 'literal': old, 'candidate': candidate,
                'equal': old == candidate})

print(json.dumps({'source_snapshot': str(snapshot), 'source_sha256': source_hash,
                  'records': records}, indent=2, sort_keys=True))
raise SystemExit(0 if all(record['equal'] for record in records) else 1)
