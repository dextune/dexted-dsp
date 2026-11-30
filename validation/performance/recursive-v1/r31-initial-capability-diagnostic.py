"""Rebuild R31-v3 and record pre-import named Fraction/primitive hook gaps."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
metadata = json.loads((HERE/'r31-v3-before-initial-capability.json').read_text())
SCRIPT = "\nimport importlib, json, math, sys\nfrom fractions import Fraction as F\nfrom functools import wraps\nkind = sys.argv[1]\nevents = []\nreload_tail = kind in ('q-square', 'bounded', 'abs', 'max', 'q-real', 'q-imag')\nif reload_tail:\n    from dexted_dsp.experimental import _matrix_exact as exact\n    from dexted_dsp.experimental import matrix_tail as tail\nif kind in ('new', 'mul', 'add', 'init', 'getattribute', 'setattr'):\n    name = {'new': '__new__', 'mul': '__mul__', 'add': '__add__', 'init': '__init__',\n            'getattribute': '__getattribute__', 'setattr': '__setattr__'}[kind]\n    original = getattr(F, name)\n    @wraps(original)\n    def instrument(*args, **kwargs):\n        events.append(kind)\n        return original(args[0]) if kind == 'init' else original(*args, **kwargs)\n    setattr(F, name, staticmethod(instrument) if kind == 'new' else instrument)\nelif kind == 'coprime':\n    if '_from_coprime_ints' not in F.__dict__:\n        print(json.dumps({'skipped': 'stdlib Fraction has no coprime constructor'}))\n        raise SystemExit(0)\n    original = F._from_coprime_ints\n    @wraps(original)\n    def instrument(cls, numerator, denominator):\n        events.append(kind)\n        return original(numerator, denominator)\n    F._from_coprime_ints = classmethod(instrument)\nelif kind in ('numerator', 'denominator'):\n    original = F.__dict__[kind]\n    @wraps(original.fget)\n    def instrument(value):\n        events.append(kind)\n        return original.fget(value)\n    setattr(F, kind, property(instrument))\nelif kind in ('_numerator', '_denominator', 'q-real', 'q-imag'):\n    owner, name = (exact.Q, kind[2:]) if kind.startswith('q-') else (F, kind)\n    original = owner.__dict__[name]\n    class Slot:\n        def __get__(self, value, owner=None):\n            if value is None:\n                return self\n            events.append(kind+'-get')\n            return original.__get__(value, owner)\n        def __set__(self, value, part):\n            events.append(kind+'-set')\n            return original.__set__(value, part)\n    setattr(owner, name, Slot())\nelif kind == 'getattr':\n    def instrument(value, name):\n        events.append(kind)\n        raise AttributeError(name)\n    F.__getattr__ = instrument\nelif kind == 'del':\n    def instrument(value):\n        events.append(kind)\n    F.__del__ = instrument\nelif kind == 'gcd':\n    original = math.gcd\n    @wraps(original)\n    def instrument(*values):\n        events.append(kind)\n        return original(*values)\n    math.gcd = instrument\nelif kind == 'q-square':\n    original = exact.Q.norm_squared\n    @wraps(original)\n    def instrument(value):\n        events.append(kind)\n        return original(value)\n    exact.Q.norm_squared = instrument\nelif kind == 'bounded':\n    original = exact.bounded\n    @wraps(original)\n    def instrument(value):\n        events.append(kind)\n        return original(value)\n    exact.bounded = instrument\nelif kind in ('abs', 'max'):\n    original = {'abs': abs, 'max': max}[kind]\n    @wraps(original)\n    def instrument(*values):\n        events.append(kind)\n        return original(*values)\n    setattr(exact, kind, instrument)\nelse:\n    raise AssertionError('unknown scenario')\nif reload_tail:\n    importlib.reload(tail)\nelse:\n    from dexted_dsp.experimental import _matrix_exact as exact\n    from dexted_dsp.experimental import matrix_tail as tail\nfrom test_matrix_norm_bulk_squares import literal_large_norm, outcome\nmatrix = tuple(tuple(exact.Q(F(i+j+1, 16), F(i-j, 32))\n                     for j in range(3)) for i in range(3))\nevents.clear()\nadmitted = tail._native_norm_parts(matrix) is not None\nadmission_events = events[:]\nevents.clear()\nexpected = outcome(literal_large_norm, matrix)\nexpected_events = events[:]\nevents.clear()\nactual = outcome(tail._norm_upper, matrix)\nactual_events = events[:]\nprint(json.dumps({'scenario': kind, 'native_admitted': admitted,\n                  'admission_events': admission_events,\n                  'same_outcome': actual == expected,\n                  'literal_events': expected_events, 'candidate_events': actual_events,\n                  'same_events': actual_events == expected_events}), flush=True)\nassert actual == expected, 'initial hook changed the arithmetic outcome'\nassert actual_events == expected_events, 'initial hook call sequence was bypassed'\nassert not admitted, 'foreign initial named dependency was admitted'\nassert admission_events == [], 'optional admission called an initial named hook'\n"

archive = subprocess.check_output(['git', 'archive', metadata['baseline'], 'src'], cwd=ROOT)
with tempfile.TemporaryDirectory(prefix='dexted-r31-initial-capability-') as temporary:
    source = Path(temporary)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            relative = Path(member.name)
            if not member.isfile():
                continue
            if relative.is_absolute() or '..' in relative.parts or relative.parts[0] != 'src':
                raise ValueError('unexpected archived source path')
            destination = source/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(tar.extractfile(member).read())
    for path, snapshot in metadata['snapshots'].items():
        destination = source/path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((HERE/snapshot).read_bytes())
        assert hashlib.sha256(destination.read_bytes()).hexdigest() == metadata['sha256'][path], path
    print(json.dumps({'baseline': metadata['baseline'], 'source_hashes_checked': True,
                      'scenario_source': 'R31 regression setup; literal oracle from preserved pre-repair test file'}), flush=True)
    statuses = []
    for scenario in ('new', 'mul', 'coprime', 'gcd'):
        result = subprocess.run([sys.executable, '-c', SCRIPT, scenario],
                                cwd=source/'tests', env={**os.environ, 'PYTHONPATH': str(source/'src')})
        statuses.append(result.returncode)
    assert statuses == [0, 0, 0, 0], f'initial hook diagnostics failed: {statuses}'
