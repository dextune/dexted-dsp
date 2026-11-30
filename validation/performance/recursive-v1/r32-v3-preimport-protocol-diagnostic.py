"""Preserve four cold Fraction-protocol mismatches in the immutable R32 v3.

Each case runs in a fresh interpreter. Hooks are installed before the
package and preserved checker source load. Exit 1 means an observed mismatch,
not a launcher failure. This diagnostic never rewrites the preserved source.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


EXPECTED = '64dba37f6cdc951a4df4725265d325a9420475beef5fc99347e5b9940ba76a59'
SNAPSHOT = Path(__file__).with_name('r32-v3-preimport-verify_hybrid.py')


def child(repository, kind):
    import fractions
    from fractions import Fraction as F
    import importlib.util
    import math

    assert sha256(SNAPSHOT.read_bytes()).hexdigest() == EXPECTED
    polynomial = [F(1), F(2), F(3), F(4)]
    events = []
    if kind == '__new__':
        original = F.__new__

        def instrument(cls, *args, **kwargs):
            events.append(1)
            return original(cls, *args, **kwargs)

        F.__new__ = staticmethod(instrument)
    elif kind == '__mul__':
        original = F.__mul__

        def instrument(value, other):
            events.append(1)
            return original(value, other)

        F.__mul__ = instrument
    elif kind == '_from_coprime_ints':
        # This exact diagnostic targets the runtime used for the v3 review.
        # No silent skip may turn missing runtime support into parity evidence.
        original = F._from_coprime_ints.__func__

        def instrument(cls, *args, **kwargs):
            events.append(1)
            return original(cls, *args, **kwargs)

        F._from_coprime_ints = classmethod(instrument)
    elif kind == 'math.gcd':
        original = math.gcd

        def instrument(*args):
            events.append(1)
            return original(*args)

        math.gcd = instrument
    else:
        raise AssertionError(kind)

    sys.path.insert(0, str(Path(repository) / 'src'))
    import dexted_dsp  # noqa: F401; resolve relative source dependencies

    name = 'dexted_dsp._r32_v3_preimport_review'
    spec = importlib.util.spec_from_file_location(name, SNAPSHOT)
    checker = importlib.util.module_from_spec(spec)
    sys.modules[name] = checker
    spec.loader.exec_module(checker)
    assert sha256(SNAPSHOT.read_bytes()).hexdigest() == EXPECTED
    admitted = checker._bernstein_native_protocol(checker._Budget(262144, 1000))

    def observe(function):
        events.clear()
        budget = checker._Budget(262144, 1000)
        try:
            output = function(polynomial, budget)
            result = {'kind': 'value', 'ratios': [[value._numerator, value._denominator]
                                                for value in output]}
        except Exception as exc:
            result = {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc)}
        return {'result': result, 'remaining': budget.remaining,
                'hook_calls': len(events)}

    literal = observe(checker._bernstein_fraction)
    candidate = observe(checker._bernstein)
    record = {'kind': kind, 'source_sha256': EXPECTED, 'native_admitted': admitted,
              'literal': literal, 'candidate': candidate, 'equal': literal == candidate}
    print(json.dumps(record, sort_keys=True))
    return 0 if record['equal'] else 1


def main():
    if len(sys.argv) == 4 and sys.argv[1] == '--child':
        return child(sys.argv[2], sys.argv[3])
    if len(sys.argv) != 2:
        raise SystemExit('usage: diagnostic.py REPOSITORY')
    assert sha256(SNAPSHOT.read_bytes()).hexdigest() == EXPECTED
    records = []
    for kind in ('__new__', '__mul__', '_from_coprime_ints', 'math.gcd'):
        process = subprocess.run([sys.executable, __file__, '--child', sys.argv[1], kind],
                                 capture_output=True, text=True)
        record = {'kind': kind, 'actual_child_exit_status': process.returncode,
                  'stdout': process.stdout, 'stderr': process.stderr}
        try:
            record['observed'] = json.loads(process.stdout)
        except (ValueError, TypeError):
            record['observed'] = None
        records.append(record)
    print(json.dumps({'source_snapshot': str(SNAPSHOT), 'source_sha256': EXPECTED,
                      'python': sys.version, 'records': records}, indent=2, sort_keys=True))
    return 0 if all(record['actual_child_exit_status'] == 0 for record in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
