"""Rebuild the reviewed R29 draft and expose speculative descriptor access."""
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
metadata = json.loads((HERE/'r29-final-review.json').read_text())
patch_path = HERE/'r29-final-review.patch'
archive = subprocess.check_output(['git', 'archive', metadata['baseline'], 'src'], cwd=ROOT)
with tempfile.TemporaryDirectory(prefix='dexted-r29-metaclass-descriptor-') as temporary:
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
    from dexted_dsp import Biquad, model, prepared
    from abc import ABCMeta
    original = ABCMeta.__dict__['__instancecheck__']
    class InstrumentedDescriptor:
        def __get__(self, instance, owner=None):
            if instance is None:
                raise ValueError('class metaclass descriptor')
            return original.__get__(instance, owner)
    ABCMeta.__instancecheck__ = InstrumentedDescriptor()
    row = object.__new__(Biquad)
    object.__setattr__(row, 'b', (.5, 0., 0.))
    object.__setattr__(row, 'a', (1., 0., 0.))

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
    print(json.dumps({'scenario': 'metaclass method descriptor rejects class-level access but accepts literal instance checks',
                      'baseline': metadata['baseline'],
                      'patch_sha256': hashlib.sha256(patch_path.read_bytes()).hexdigest(),
                      'source_hashes_checked': True,
                      'literal': expected, 'candidate': actual, 'equal': actual == expected}),
          flush=True)
    assert actual == expected, 'candidate speculatively invoked a metaclass method descriptor'
