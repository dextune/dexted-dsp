"""Reproduce review failures from the exact initial R32 source snapshot.

This deliberately loads the archived, rejected initial candidate, not the
corrected production module. Run with PYTHONPATH=src and the durable launcher;
its JSON output contains raw observations even if a required reproduction fails.
"""
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import platform
import sys
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE/'r32-initial-verify_hybrid.py'
EXPECTED_SHA256 = '1a26810425d8a13cc65250b33c8e48ea277ddf9646f22b5acaa6d0c15109903c'
actual_hash = sha256(SNAPSHOT.read_bytes()).hexdigest()
if actual_hash != EXPECTED_SHA256:
    raise SystemExit(f'initial snapshot identity mismatch: {actual_hash}')
name = 'dexted_dsp._r32_initial_review_snapshot'
spec = importlib.util.spec_from_file_location(name, SNAPSHOT)
checker = importlib.util.module_from_spec(spec)
sys.modules[name] = checker
spec.loader.exec_module(checker)


def observe(function, polynomial, *, bits=262144, budget=None):
    if budget is None:
        budget = checker._Budget(bits, 1000)
    try:
        result = function(polynomial, budget)
    except Exception as exc:
        return {'kind': 'error', 'exception': type(exc).__name__,
                'message': str(exc), 'remaining': budget.remaining}
    return {'kind': 'value', 'ratios': [[value.numerator, value.denominator]
                                      for value in result],
            'remaining': budget.remaining}


observations = {}
forged = object.__new__(F)
object.__setattr__(forged, '_numerator', 2)
object.__setattr__(forged, '_denominator', 4)
p = [forged, F(0), F(0), F(0)]
observations['noncanonical_fraction'] = {
    'literal': observe(checker._bernstein_fraction, p),
    'initial': observe(checker._bernstein, p)}

broken = F(0)
object.__delattr__(broken, '_denominator')
p = [F(1 << 200), F(0), broken, F(0)]
observations['deleted_slot_after_earlier_limit'] = {
    'literal': observe(checker._bernstein_fraction, p, bits=32),
    'initial': observe(checker._bernstein, p, bits=32)}

p = [F(1), F(2), F(3), F(4)]
descriptor = F.__dict__.get('_from_coprime_ints')
if descriptor is None:
    observations['coprime_constructor_hook'] = {'unavailable': True}
else:
    values = {}
    for label, function in (('literal', checker._bernstein_fraction),
                            ('initial', checker._bernstein)):
        calls = []
        def reject(cls, numerator, denominator):
            calls.append([numerator, denominator])
            raise ValueError('coprime constructor hook')
        with patch.object(F, '_from_coprime_ints', classmethod(reject)):
            values[label] = observe(function, p)
        values[label]['calls'] = calls
    observations['coprime_constructor_hook'] = values

values = {}
for label, function in (('literal', checker._bernstein_fraction),
                        ('initial', checker._bernstein)):
    calls = []
    def finalize(value):
        calls.append([value.numerator, value.denominator])
    with patch.object(F, '__del__', finalize, create=True):
        # observe serializes ratios and releases the output while the hook
        # is active, so both temporary and output destruction are recorded.
        values[label] = observe(function, p)
    values[label]['finalizer_calls'] = calls
    values[label]['finalizer_count'] = len(calls)
observations['fraction_finalizer_hook'] = values

descriptor = F.__dict__['numerator']
values = {}
for label, function in (('literal', checker._bernstein_fraction),
                        ('initial', checker._bernstein)):
    calls = []
    budget = checker._Budget(262144, 1000)
    class ObservedDescriptor:
        def __get__(self, instance, cls=None):
            calls.append(['class' if instance is None else 'instance', budget.remaining])
            return descriptor.__get__(instance, cls)
    with patch.object(F, 'numerator', ObservedDescriptor()):
        values[label] = observe(function, p, budget=budget)
    values[label]['accesses'] = calls
observations['class_descriptor_hook'] = values

checks = {
    'noncanonical_ratio_representation_changed':
        observations['noncanonical_fraction']['literal'] == {
            'kind': 'value', 'ratios': [[2, 4]]*4, 'remaining': 960}
        and observations['noncanonical_fraction']['initial'] == {
            'kind': 'value', 'ratios': [[1, 2]]*4, 'remaining': 960},
    'missing_slot_preempted_original_refusal':
        observations['deleted_slot_after_earlier_limit']['literal'] == {
            'kind': 'error', 'exception': '_Limit',
            'message': 'checker integer bit budget exhausted', 'remaining': 999}
        and observations['deleted_slot_after_earlier_limit']['initial'].get('exception') == 'AttributeError'
        and observations['deleted_slot_after_earlier_limit']['initial']['remaining'] == 1000,
    'coprime_constructor_hook_bypassed':
        observations['coprime_constructor_hook'].get('literal', {}).get('exception') == 'ValueError'
        and observations['coprime_constructor_hook'].get('literal', {}).get('remaining') == 999
        and observations['coprime_constructor_hook'].get('initial', {}).get('kind') == 'value'
        and observations['coprime_constructor_hook'].get('initial', {}).get('remaining') == 960,
    'finalizer_hook_lifetimes_changed':
        observations['fraction_finalizer_hook']['literal']['finalizer_count'] == 68
        and observations['fraction_finalizer_hook']['initial']['finalizer_count'] == 4,
    'class_descriptor_callback_added_before_original_debit':
        observations['class_descriptor_hook']['literal']['accesses'][0] == ['instance', 999]
        and observations['class_descriptor_hook']['initial']['accesses'][0] == ['class', 1000],
}
report = {
    'schema': 'r32-initial-review-diagnostics-v1',
    'status': 'reproduced_expected_failures' if all(checks.values()) else 'reproduction_mismatch',
    'base_commit': '69eabe91d9addfdf5b24f861bea049cb95928aca',
    'source_snapshot': SNAPSHOT.name,
    'source_sha256': actual_hash,
    'python': sys.version,
    'platform': platform.platform(),
    'checks': checks,
    'observations': observations,
}
output = HERE/'r32-initial-review-diagnostics.json'
output.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
print(json.dumps({'status': report['status'], 'source_sha256': actual_hash,
                  'checks': checks, 'output': str(output)}, sort_keys=True))
if not all(checks.values()):
    raise SystemExit(1)
