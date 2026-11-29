"""Reproduce initial native-helper instrumentation gaps in a preserved draft."""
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
metadata = json.loads((HERE/'r29-pre-native-bindings-review.json').read_text())
patch_path = HERE/'r29-pre-native-bindings-review.patch'
archive = subprocess.check_output(['git', 'archive', metadata['baseline'], 'src'], cwd=ROOT)
script = r'''
import abc, math, struct, sys, json
scenario = sys.argv[1]
calls = []
if scenario == 'token':
    original = abc.get_cache_token
    def instrumented():
        calls.append('token')
        return original()
    abc.get_cache_token = instrumented
elif scenario == 'isfinite':
    original = math.isfinite
    def instrumented(value):
        calls.append(value.hex())
        return original(value)
    math.isfinite = instrumented
else:
    original = struct.pack
    def instrumented(*args):
        calls.append(args[1].hex())
        return original(*args)
    struct.pack = instrumented
import dexted_dsp
from dexted_dsp import Biquad, model, prepared, verify_hybrid as checker
row = object.__new__(Biquad)
object.__setattr__(row, 'b', (.5, 0., 0.))
object.__setattr__(row, 'a', (1., 0., 0.))
admitted = model._float32_native_coefficients([row]) is not None
def literal():
    rounded = Biquad.from_coefficients(row.coefficients, precision='float32')
    if rounded.hex_coefficients() != row.hex_coefficients():
        raise ValueError('prepare_cascade requires already deployed float32 values')
    return False if scenario == 'pack' else None
def outcome(function):
    try: return ('value', function())
    except Exception as exc: return ('error', type(exc).__name__, str(exc))
calls.clear()
expected = outcome(literal)
expected_calls = calls[:]
calls.clear()
if scenario == 'pack':
    actual = outcome(lambda: checker._verify({}, [row], 1., 'float32', 262144, 100000, 100000))
else:
    actual = outcome(lambda: prepared._validate_precision([row], 'float32'))
actual_calls = calls[:]
equal = expected == actual and expected_calls == actual_calls
print(json.dumps({'scenario': scenario, 'native_admitted': admitted,
                  'literal': expected, 'candidate': actual,
                  'literal_calls': expected_calls, 'candidate_calls': actual_calls,
                  'equal': equal}), flush=True)
assert equal, 'initial imported-helper instrumentation was not preserved'
'''
with tempfile.TemporaryDirectory(prefix='dexted-r29-pre-native-bindings-') as temporary:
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
    subprocess.run(['git', 'apply', str(patch_path)], cwd=source,
                   check=True, capture_output=True, text=True)
    for path, expected in metadata['sha256'].items():
        assert hashlib.sha256((source/path).read_bytes()).hexdigest() == expected, path
    print(json.dumps({'baseline': metadata['baseline'], 'source_hashes_checked': True,
                      'patch_sha256': hashlib.sha256(patch_path.read_bytes()).hexdigest()}), flush=True)
    statuses = []
    for scenario in ('token', 'isfinite', 'pack'):
        result = subprocess.run([sys.executable, '-c', script, scenario],
                                env={**os.environ, 'PYTHONPATH': str(source/'src')})
        statuses.append(result.returncode)
    assert statuses == [0, 0, 0], f'child diagnostics failed: {statuses}'
