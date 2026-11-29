"""Optional explicit ctypes loaders; native return codes are fail-closed."""
import ctypes
from pathlib import Path

from .model import Biquad, positive_gamma
from .cascade import validate_sections


class NativeBiquad:
    """Caller-provided library with explicit float32/float64 coefficient semantics."""
    def __init__(self, library_path, *, precision='float32'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("an existing absolute library path is required")
        self._library = ctypes.CDLL(str(path))
        self._call = getattr(self._library, 'dexted_dsp_biquad_f32' if precision == 'float32'
                             else 'dexted_dsp_biquad_f64')
        self._call.argtypes = [ctypes.POINTER(ctype), ctypes.c_double]
        self._call.restype = ctypes.c_int

    def certify(self, biquad: Biquad, max_gain=1.0) -> bool:
        if not isinstance(biquad, Biquad):
            raise TypeError('native API expects a Biquad')
        gamma = positive_gamma(max_gain)
        precision = getattr(self, 'precision', 'float32')
        rounded = Biquad.from_coefficients(biquad.coefficients, precision=precision)
        if rounded.hex_coefficients() != biquad.hex_coefficients():
            raise ValueError('native API requires explicitly deployed ' + precision + ' coefficients')
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        array = (ctype*5)(*rounded.coefficients)
        code = self._call(array, gamma)
        if code == 1:
            return True
        if code == 0:
            return False
        raise RuntimeError(f"native biquad returned error or unsupported code {code}")


class NativeCascade:
    """Optional C ABI, preserving 1/0/-1/-2/-3 integer status semantics."""
    def __init__(self, library_path, *, precision='float32'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._call = getattr(self._library, 'dexted_dsp_cascade_f32' if precision == 'float32'
                             else 'dexted_dsp_cascade_f64')
        self._call.argtypes = [ctypes.POINTER(ctype), ctypes.c_size_t,
                              ctypes.c_double, ctypes.c_uint, ctypes.c_size_t]
        self._call.restype = ctypes.c_int

    def check(self, sections, max_gain=1.0, *, max_depth=48, max_nodes=20000) -> str:
        rows = validate_sections(sections)
        if type(max_depth) is not int or not 0 <= max_depth <= 128:
            raise ValueError('max_depth must be in [0,128]')
        if type(max_nodes) is not int or not 1 <= max_nodes <= 100000:
            raise ValueError('max_nodes must be in [1,100000]')
        precision = getattr(self, 'precision', 'float32')
        packed = []
        for section in rows:
            rounded = Biquad.from_coefficients(section.coefficients, precision=precision)
            if rounded.hex_coefficients() != section.hex_coefficients():
                raise ValueError('every section must have deployed ' + precision + ' coefficients')
            packed.extend(rounded.coefficients)
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        array = (ctype*len(packed))(*packed)
        code = self._call(array, len(rows), positive_gamma(max_gain), max_depth, max_nodes)
        if code == 1:
            return 'certified'
        if code == 0:
            return 'condition_failed'
        if code == -3:
            return 'unknown'
        if code == -1:
            raise ValueError('native cascade rejected invalid input')
        raise RuntimeError(f'native cascade returned error or unsupported code {code}')
