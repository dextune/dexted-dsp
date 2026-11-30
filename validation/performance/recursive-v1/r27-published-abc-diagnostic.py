"""Public ABC counterexamples for published R27, with untouched source bytes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


SNAPSHOT = Path(__file__).with_name('r27-published-verify_hybrid.py')
EXPECTED = '3159c792a30ec4b2343518288cb0bf2ca79125c8484e09f30d2f361102f282ca'
assert hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest() == EXPECTED


def child(case, timing):
    import abc
    import numbers
    from fractions import Fraction
    import types
    retained = []

    def change():
        if case == 'registration':
            class Registered(metaclass=abc.ABCMeta):
                @classmethod
                def __subclasshook__(cls, candidate):
                    if candidate is float:
                        raise ValueError('numeric float hook')
                    return NotImplemented
            retained.append(Registered)
            numbers.Rational.register(Registered)
        elif case in ('Rational subclass', 'Integral subclass', 'Fraction subclass'):
            base = {'Rational subclass': numbers.Rational,
                    'Integral subclass': numbers.Integral,
                    'Fraction subclass': Fraction}[case]
            class Observed(base):
                @classmethod
                def __subclasshook__(cls, candidate):
                    if candidate is float:
                        raise ValueError('numeric float hook')
                    return NotImplemented
            retained.append(Observed)
        elif case == 'metaclass instancecheck':
            original = abc.ABCMeta.__instancecheck__
            def replacement(cls, value):
                if cls is numbers.Rational and type(value) is float:
                    raise ValueError('numeric float hook')
                return original(cls, value)
            abc.ABCMeta.__instancecheck__ = replacement
        elif case == 'restored cached classification':
            def replacement(cls, candidate):
                return True if candidate is float else NotImplemented
            numbers.Rational.__subclasshook__ = classmethod(replacement)
            assert isinstance(0., numbers.Rational)
            del numbers.Rational.__subclasshook__
        else:
            raise AssertionError(case)

    if timing == 'before import':
        change()
    import dexted_dsp
    from dexted_dsp import Biquad
    checker = types.ModuleType('dexted_dsp._r27_published_abc_diagnostic')
    checker.__package__ = 'dexted_dsp'
    checker.__file__ = str(SNAPSHOT)
    sys.modules[checker.__name__] = checker
    exec(compile(SNAPSHOT.read_text(), str(SNAPSHOT), 'exec'), checker.__dict__)
    values = []
    for _ in range(4):
        row = object.__new__(Biquad)
        object.__setattr__(row, 'b', (.5, 0., 0.))
        object.__setattr__(row, 'a', (1., .25, .5))
        values.append(row)
    if timing == 'after import':
        change()

    def observe(function):
        try:
            result = function(values)
            return {'kind': 'value',
                    'signs': [[(x > 0)-(x < 0) for x in row] for row in result]}
        except Exception as error:
            return {'kind': 'error', 'type': type(error).__name__, 'message': str(error)}
    literal = observe(lambda rows: [checker._jury_fraction(row) for row in rows])
    candidate = observe(checker._denominator_jury)
    result = {'case': case, 'timing': timing, 'source_sha256': EXPECTED,
              'literal': literal, 'candidate': candidate, 'equal': literal == candidate}
    print(json.dumps(result, sort_keys=True))
    return 0 if result['equal'] else 1


if len(sys.argv) > 1:
    raise SystemExit(child(sys.argv[1], sys.argv[2]))

records = []
for case in ('registration', 'Rational subclass', 'Integral subclass', 'Fraction subclass',
             'metaclass instancecheck', 'restored cached classification'):
    for timing in ('before import', 'after import'):
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), case, timing],
                                capture_output=True, text=True, timeout=15)
        record = {'case': case, 'timing': timing, 'actual_child_exit': result.returncode,
                  'stdout': result.stdout, 'stderr': result.stderr}
        records.append(record)
print(json.dumps({'source_snapshot': str(SNAPSHOT), 'source_sha256': EXPECTED,
                  'records': records}, indent=2, sort_keys=True))
raise SystemExit(0 if all(record['actual_child_exit'] == 0 for record in records) else 1)
