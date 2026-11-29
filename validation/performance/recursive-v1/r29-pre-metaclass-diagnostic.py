"""Rebuild the saved R29 draft and probe pre-import public ABCMeta hooks."""
import abc
import hashlib
import io
import json
from numbers import Complex
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
metadata = json.loads((HERE/'r29-pre-metaclass-review.json').read_text())
patch_path = HERE/'r29-pre-metaclass-review.patch'
archive = subprocess.check_output(['git', 'archive', metadata['baseline'], 'src'], cwd=ROOT)
with tempfile.TemporaryDirectory(prefix='dexted-r29-pre-metaclass-') as temporary:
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
    sys.path.insert(0, str(source/'src'))
    original = abc.ABCMeta.__instancecheck__

    def instrumented(cls, value):
        if cls is Complex and type(value) is float:
            raise ValueError('preexisting ABCMeta float hook')
        return original(cls, value)

    abc.ABCMeta.__instancecheck__ = instrumented
    from dexted_dsp import Biquad, model, prepared
    row = object.__new__(Biquad)
    object.__setattr__(row, 'b', (.5, 0., 0.))
    object.__setattr__(row, 'a', (1., 0., 0.))
    admitted = model._float32_native_coefficients([row]) is not None

    def literal():
        rounded = Biquad.from_coefficients(row.coefficients, precision='float32')
        if rounded.hex_coefficients() != row.hex_coefficients():
            raise ValueError('prepare_cascade requires already deployed float32 values')

    def outcome(function):
        try:
            return 'value', function()
        except Exception as exc:
            return 'error', type(exc).__name__, str(exc)

    expected = outcome(literal)
    actual = outcome(lambda: prepared._validate_precision([row], 'float32'))
    print(json.dumps({'scenario': 'public ABCMeta.__instancecheck__ replacement before package import',
                      'baseline': metadata['baseline'],
                      'patch_sha256': hashlib.sha256(patch_path.read_bytes()).hexdigest(),
                      'source_hashes_checked': True, 'native_admitted': admitted,
                      'literal': expected, 'candidate': actual, 'equal': actual == expected}),
          flush=True)
    assert actual == expected, 'candidate bypassed a preexisting ABCMeta hook'
