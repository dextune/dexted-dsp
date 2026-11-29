"""Isolated diagnostic of inherited __new__ patch restoration; no raw path."""
import json
import sys
from fractions import Fraction as F
from unittest.mock import patch

from dexted_dsp.experimental import _matrix_exact as exact

Q = exact.Q
original_new = Q.__new__


def identity_snapshot():
    return {
        'q_new_id': id(Q.__new__),
        'q_new_repr': repr(Q.__new__),
        'q_has_own_new': '__new__' in Q.__dict__,
        'q_init_id': id(Q.__init__),
        'fraction_new_id': id(F.__new__),
        'fraction_init_id': id(F.__init__),
    }


print('python:', sys.version)
print('exact_source:', exact.__file__)
before = identity_snapshot()
print('before:', json.dumps(before, sort_keys=True))
print('baseline_q:', repr(Q(F(0))))


def reject_new(cls, *args, **kwargs):
    raise ValueError('isolated Q allocation hook')


with patch.object(Q, '__new__', staticmethod(reject_new)):
    try:
        Q(F(0))
    except ValueError as exc:
        print('during_patch:', type(exc).__name__, str(exc))
    else:
        raise AssertionError('instrumented Q allocation did not run')

after = identity_snapshot()
print('after:', json.dumps(after, sort_keys=True))
assert Q.__new__ is original_new
assert after == before
fraction = F(0)
print('fraction_after_restore:', repr(fraction))
try:
    Q(fraction)
except TypeError as exc:
    print('q_after_restore:', type(exc).__name__, str(exc))
    assert 'object.__new__() takes exactly one argument' in str(exc)
else:
    raise AssertionError('expected inherited Q.__new__ restoration contamination')
print('result: reproduced inherited Q.__new__ slot contamination with identical visible bindings')
