"""Rebuild the preserved R29 draft and expose its initial subclass order gap."""
from abc import ABCMeta
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
metadata = json.loads((HERE/'r29-pre-topology-review.json').read_text())
patch_path = HERE/'r29-pre-topology-review.patch'
archive = subprocess.check_output(['git', 'archive', metadata['baseline'], 'src'], cwd=ROOT)
with tempfile.TemporaryDirectory(prefix='dexted-r29-pre-topology-') as temporary:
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
    from numbers import Complex, Real, Number
    class Registered(Complex):
        @classmethod
        def __subclasshook__(cls, candidate):
            if candidate is float:
                raise ValueError('preexisting earlier Complex float hook')
            return NotImplemented

    Real.__bases__ = (Number,)
    Real.__bases__ = (Complex,)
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
    print(json.dumps({'scenario': 'public Real base changes before import place a caller subclass before Real',
                      'baseline': metadata['baseline'],
                      'patch_sha256': hashlib.sha256(patch_path.read_bytes()).hexdigest(),
                      'source_hashes_checked': True, 'native_admitted': admitted,
                      'literal': expected, 'candidate': actual, 'equal': actual == expected}),
          flush=True)
    assert actual == expected, 'candidate bypassed an earlier actual numeric subclass hook'
