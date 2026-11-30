"""Verify repaired Fraction metaclass parity when the hook predates import.

R30b imports normally after installation. R32 loads its exact source as a
separate package module under the same hook. Every source identity is asserted;
exit 1 records literal/candidate callback differences.
"""
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
WORKSPACE = ROOT.parent
meta = type(F)
native_call = type.__getattribute__(meta, '__call__')
initial_local = type.__getattribute__(meta, '__dict__').get('__call__')
events = []


def observed_call(cls, *args, **kwargs):
    if cls is F:
        events.append(list(args))
    return native_call(cls, *args, **kwargs)


meta.__call__ = observed_call
try:
    from dexted_dsp.experimental import matrix_quotient as producer
    from dexted_dsp.experimental import matrix_quotient_verify as consumer
    sys.path.insert(0, str(ROOT/'tests'))
    from test_matrix_quotient_global_dyadic import inputs, setup, BASE, COEFFICIENTS
    _, raw = inputs(COEFFICIENTS)
    _, scale, c, q, prepared, _, _, columns = setup(BASE, 3)
    r32_path = WORKSPACE/'dexted-dsp-r32/src/dexted_dsp/verify_hybrid.py'
    name = 'dexted_dsp._r32_preimport_metaclass_snapshot'
    spec = importlib.util.spec_from_file_location(name, r32_path)
    checker = importlib.util.module_from_spec(spec)
    sys.modules[name] = checker
    spec.loader.exec_module(checker)
    sources = []
    for module, expected in (
            (producer, 'bea0a8c22088fac9710c301556a7084ed9bd9fa24741b249fff00a7ebc027d4c'),
            (consumer, '4ab15ecca1471d71f41cc5205ade4b43a525ac98888d476c0a6f1afa278d7d01'),
            (checker, 'f18c777781a886518e1a95f7c8724b29af4ba0e73872a1d5a986c8f711d44156')):
        source = Path(module.__file__).resolve()
        assert sha256(source.read_bytes()).hexdigest() == expected
        sources.append({'path': str(source), 'sha256': expected})
    records = []
    for label, module, helper, function, args in (
            ('r30b-producer', producer, '_global_dyadic_inputs', producer._quotient_coefficients_ratios,
             (raw, scale, c, q, prepared)),
            ('r30b-consumer', consumer, '_global_dyadic_vectors', consumer._integer_reduce_ratios,
             (raw, columns))):
        observations = []
        original_helper = module.__dict__[helper]
        for optimized in (False, True):
            module.__dict__[helper] = original_helper if optimized else lambda *values: None
            events.clear()
            try:
                output = function(*args)
                result = {'kind': 'value', 'values': [
                    [[[value.real._numerator, value.real._denominator,
                       value.imag._numerator, value.imag._denominator]
                      for value in row] for row in matrix] for matrix in output]}
            except Exception as exc:
                result = {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc)}
            observations.append({'result': result, 'constructor_events': events[:]})
        module.__dict__[helper] = original_helper
        records.append({'lane': label, 'literal': observations[0], 'candidate': observations[1],
                        'equal': observations[0] == observations[1]})
    p = [F(1), F(-2), F(3), F(4)]
    observations = []
    for function in (checker._bernstein_fraction, checker._bernstein):
        budget = checker._Budget(262144, 1000)
        events.clear()
        try:
            output = function(p, budget)
            result = {'kind': 'value', 'ratios': [[value._numerator, value._denominator]
                                                for value in output], 'remaining': budget.remaining}
        except Exception as exc:
            result = {'kind': 'error', 'type': type(exc).__name__, 'message': str(exc),
                      'remaining': budget.remaining}
        observations.append({'result': result, 'constructor_events': events[:]})
    records.append({'lane': 'r32', 'literal': observations[0], 'candidate': observations[1],
                    'equal': observations[0] == observations[1]})
finally:
    if initial_local is None:
        del meta.__call__
    else:
        meta.__call__ = initial_local
print(json.dumps({'sources': sources, 'records': records}, indent=2, sort_keys=True))
raise SystemExit(0 if all(record['equal'] for record in records) else 1)
