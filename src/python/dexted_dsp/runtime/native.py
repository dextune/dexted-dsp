"""Optional explicit ctypes loaders; native return codes are fail-closed."""
import ctypes
from pathlib import Path

from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.io._wire import canonical_json_bytes

_CASCADE_SCOPE = 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'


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


    def certify(self, sections, max_gain=1.0, *, max_depth=48, max_nodes=20000) -> dict:
        """Export a bounded legacy v1 proof using the native integer producer.

        Inputs are copied once into an owning represented-coefficient snapshot.
        A capacity retry reuses those exact bytes. No cached native proof or
        unverified PASS receipt is reused. Recheck the returned proof separately.
        """
        rows = validate_sections(sections)
        gamma = positive_gamma(max_gain)
        if type(max_depth) is not int or not 0 <= max_depth <= 128:
            raise ValueError('max_depth must be in [0,128]')
        if type(max_nodes) is not int or not 1 <= max_nodes <= 100000:
            raise ValueError('max_nodes must be in [1,100000]')
        precision = getattr(self, 'precision', 'float32')
        frozen = []
        for section in rows:
            represented = Biquad.from_coefficients(section.coefficients, precision=precision)
            if represented.hex_coefficients() != section.hex_coefficients():
                raise ValueError('every section must have deployed ' + precision + ' coefficients')
            frozen.append(represented)
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        packed = [v for section in frozen for v in section.coefficients]
        native_rows = (ctype*len(packed))(*packed)
        try:
            call = getattr(self._library, 'dexted_dsp_cascade_proof_f32' if precision == 'float32'
                           else 'dexted_dsp_cascade_proof_f64')
        except AttributeError as exc:
            raise RuntimeError('native library does not support proof export') from exc
        call.argtypes = [ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double,
                         ctypes.c_uint, ctypes.c_size_t, ctypes.POINTER(_ProofInfo),
                         ctypes.POINTER(_DyadicLeaf), ctypes.c_size_t]
        call.restype = ctypes.c_int
        info = _ProofInfo()
        info.struct_size = ctypes.sizeof(_ProofInfo)
        info.abi_version = 1
        capacity = _NATIVE_INLINE_LEAVES
        buffer = (_DyadicLeaf*capacity)()
        code = call(native_rows, len(frozen), gamma, max_depth, max_nodes,
                    ctypes.byref(info), buffer, capacity)
        if code == -4:
            required = info.required_leaves
            if (info.math_status != 1 or info.flags != 3 or info.reserved != 0
                    or not capacity < required <= 50000):
                raise RuntimeError('native proof returned invalid capacity metadata')
            buffer = (_DyadicLeaf*required)()
            code = call(native_rows, len(frozen), gamma, max_depth, max_nodes,
                        ctypes.byref(info), buffer, required)
            if code == 1 and info.required_leaves != required:
                raise RuntimeError('native proof size changed for immutable input')
            capacity = required
        if code == -1:
            raise ValueError('native proof rejected invalid input')
        if code not in (0, 1, -3):
            raise RuntimeError(f'native proof returned error or unsupported code {code}')
        if (info.math_status != code or info.struct_size != ctypes.sizeof(_ProofInfo)
                or info.abi_version != 1 or info.reserved != 0 or info.flags & ~7
                or info.degree > 64 or info.nodes > max_nodes or info.max_depth > max_depth):
            raise RuntimeError('native proof returned inconsistent metadata')
        stable = bool(info.flags & 1)
        status = ('certified' if code == 1 else 'unknown' if code == -3
                  else 'condition_failed' if stable else 'denominator_not_schur')
        report = {'schema': 'dexted-dsp/cascade/v1', 'method': 'integer-bernstein-subdivision',
                  'status': status, 'certified': code == 1, 'strict': True,
                  'denominator_stable': stable, 'max_gain_hex': gamma.hex(),
                  'sections_hex': [section.hex_coefficients() for section in frozen],
                  'degree': info.degree, 'nodes': info.nodes, 'max_depth': info.max_depth,
                  'scope': _CASCADE_SCOPE}
        if code == 1:
            if info.flags != 7 or not 1 <= info.required_leaves <= min(capacity, 50000, info.nodes):
                raise RuntimeError('native proof is incomplete')
            cover = []
            for leaf in buffer[:info.required_leaves]:
                index = (leaf.index_hi << 64) | leaf.index_lo
                if leaf.reserved or leaf.depth > info.max_depth or index >= 1 << leaf.depth:
                    raise RuntimeError('native proof contains an invalid leaf')
                cover.append([index, leaf.depth])
            report['cover'] = cover
        else:
            if info.flags & 4 or info.required_leaves != 0:
                raise RuntimeError('native proof exposed a partial cover as complete')
            report['reason'] = ('depth/node/integer budget exhausted' if code == -3
                                else 'original denominator is not strictly Schur' if not stable
                                else 'exact nonpositive gain gap encountered')
        return report

    def certify_bytes(self, sections, max_gain=1.0, *, max_depth=48, max_nodes=20000,
                      max_proof_bytes=4_194_304) -> bytes:
        """Canonical UTF-8 v1 JSON, retaining caller coefficient/threshold identity.

        Serialization is included in this call. Acceptance still requires an
        independent consumer; exceeding the caller's byte budget raises ValueError.
        """
        if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
            raise ValueError('max_proof_bytes must be 1..4194304')
        proof = self.certify(sections, max_gain, max_depth=max_depth, max_nodes=max_nodes)
        payload = canonical_json_bytes(proof)
        if len(payload) > max_proof_bytes:
            raise ValueError('serialized native proof exceeds byte budget')
        return payload


_NATIVE_INLINE_LEAVES = 64


class _DyadicLeaf(ctypes.Structure):
    _fields_ = [('index_hi', ctypes.c_uint64), ('index_lo', ctypes.c_uint64),
                ('depth', ctypes.c_uint32), ('reserved', ctypes.c_uint32)]


class _ProofInfo(ctypes.Structure):
    _fields_ = [('struct_size', ctypes.c_uint32), ('abi_version', ctypes.c_uint32),
                ('math_status', ctypes.c_int32), ('flags', ctypes.c_uint32),
                ('degree', ctypes.c_uint32), ('nodes', ctypes.c_uint32),
                ('max_depth', ctypes.c_uint32), ('reserved', ctypes.c_uint32),
                ('required_leaves', ctypes.c_uint64)]


class NativeCascadeVerifier:
    """Independent native rational verifier for legacy cascade/v1 covers.

    Metadata is bound to caller data before the C ABI receives the cover. The
    C++ checker reconstructs rational polynomials without producer helpers.
    It shares Boost arithmetic with the producer, not an external trust base.
    """
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._call = getattr(self._library, 'dexted_dsp_verify_cascade_cover_f32'
                             if precision == 'float32' else 'dexted_dsp_verify_cascade_cover_f64')
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        self._call.argtypes = [ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double,
                              ctypes.POINTER(_DyadicLeaf), ctypes.c_size_t,
                              ctypes.c_uint, ctypes.c_size_t]
        self._call.restype = ctypes.c_int

    def verify(self, report, expected_sections, max_gain=1.0, *, max_operations=2_000_000):
        """True only after metadata binding, complete coverage and strict signs.

        A resource-limited, unsupported or malformed proof returns False.
        The operation/bit budgets are not hard wall-clock/RSS enforcement.
        """
        try:
            if type(max_operations) is not int or not 1 <= max_operations <= 20_000_000:
                return False
            rows = validate_sections(expected_sections)
            gamma = positive_gamma(max_gain)
            if not isinstance(report, dict) or len(report) > 16:
                return False
            fields = {'schema', 'method', 'status', 'certified', 'strict', 'denominator_stable',
                      'max_gain_hex', 'sections_hex', 'degree', 'scope', 'nodes', 'max_depth', 'cover'}
            if set(report) != fields:
                return False
            if (report.get('schema') != 'dexted-dsp/cascade/v1'
                    or report.get('method') != 'integer-bernstein-subdivision'
                    or report.get('status') != 'certified'
                    or report.get('certified') is not True or report.get('strict') is not True
                    or report.get('denominator_stable') is not True
                    or report.get('scope') != _CASCADE_SCOPE
                    or report.get('sections_hex') != [s.hex_coefficients() for s in rows]
                    or report.get('max_gain_hex') != gamma.hex()):
                return False
            nodes, depth, degree = report.get('nodes'), report.get('max_depth'), report.get('degree')
            if (type(nodes) is not int or not 1 <= nodes <= 100000
                    or type(depth) is not int or not 0 <= depth <= 128
                    or type(degree) is not int or not 0 <= degree <= 64):
                return False
            cover = report.get('cover')
            if not isinstance(cover, list) or not 1 <= len(cover) <= min(nodes, 50000):
                return False
            leaves = []
            for item in cover:
                if not isinstance(item, list) or len(item) != 2:
                    return False
                index, d = item
                if (type(index) is not int or type(d) is not int or not 0 <= d <= depth
                        or index < 0 or index.bit_length() > d or index >= 1 << d):
                    return False
                leaves.append(_DyadicLeaf(index >> 64, index & ((1 << 64) - 1), d, 0))
            if nodes != 2*len(cover)-1 or depth != max(d for _,d in cover):
                return False
            packed = []
            for section in rows:
                represented = Biquad.from_coefficients(section.coefficients, precision=self.precision)
                if represented.hex_coefficients() != section.hex_coefficients():
                    return False
                packed.extend(represented.coefficients)
            ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
            native_rows = (ctype*len(packed))(*packed)
            native_cover = (_DyadicLeaf*len(leaves))(*leaves)
            code = self._call(native_rows, len(rows), gamma, native_cover, len(leaves), degree, max_operations)
            return code == 1
        except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
            return False


class _PeakBounds(ctypes.Structure):
    _fields_ = [
        ('lower_bound', ctypes.c_double),
        ('upper_bound', ctypes.c_double),
        ('refinements', ctypes.c_uint32),
        ('status', ctypes.c_int32),
    ]


class NativePartitionedCascade:
    """1..64-section native C++20 partitioned producer (`dexted-dsp/cascade-partitioned/v1`)."""
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._call = getattr(
            self._library,
            'dexted_dsp_partitioned_f32' if precision == 'float32' else 'dexted_dsp_partitioned_f64',
        )
        self._call.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double, ctypes.c_uint, ctypes.c_size_t
        ]
        self._call.restype = ctypes.c_int

    def check(self, sections, max_gain=1.0, *, max_depth=48, max_nodes=20000) -> str:
        rows = validate_sections(sections)
        if len(rows) > 64:
            raise ValueError('at most 64 sections are supported')
        if type(max_depth) is not int or not 0 <= max_depth <= 128:
            raise ValueError('max_depth must be in [0,128]')
        if type(max_nodes) is not int or not 1 <= max_nodes <= 100000:
            raise ValueError('max_nodes must be in [1,100000]')
        packed = []
        for s in rows:
            rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
            if rep.hex_coefficients() != s.hex_coefficients():
                raise ValueError('every section must have deployed ' + self.precision + ' coefficients')
            packed.extend(rep.coefficients)
        ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
        arr = (ctype * len(packed))(*packed)
        code = self._call(arr, len(rows), positive_gamma(max_gain), max_depth, max_nodes)
        if code == 1:
            return 'certified'
        if code == 0:
            return 'condition_failed'
        if code == -3:
            return 'unknown'
        if code == -1:
            raise ValueError('native partitioned cascade rejected invalid input')
        raise RuntimeError(f'native partitioned cascade returned error code {code}')

    def certify(self, sections, max_gain=1.0, *, max_depth=48, max_nodes=20000) -> dict:
        from dexted_dsp.certification.partitioned import _input_digest, METHOD, SCHEMA
        rows = validate_sections(sections)
        if len(rows) > 64:
            raise ValueError('at most 64 sections are supported')
        gamma = positive_gamma(max_gain)
        if type(max_depth) is not int or not 0 <= max_depth <= 128:
            raise ValueError('max_depth must be in [0,128]')
        if type(max_nodes) is not int or not 1 <= max_nodes <= 100000:
            raise ValueError('max_nodes must be in [1,100000]')
        frozen = []
        for s in rows:
            rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
            if rep.hex_coefficients() != s.hex_coefficients():
                raise ValueError('every section must have deployed ' + self.precision + ' coefficients')
            frozen.append(rep)
        ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
        packed = [v for s in frozen for v in s.coefficients]
        native_rows = (ctype * len(packed))(*packed)
        call = getattr(
            self._library,
            'dexted_dsp_partitioned_proof_f32' if self.precision == 'float32' else 'dexted_dsp_partitioned_proof_f64',
        )
        call.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double, ctypes.c_uint,
            ctypes.c_size_t, ctypes.POINTER(_ProofInfo), ctypes.POINTER(_DyadicLeaf), ctypes.c_size_t,
        ]
        call.restype = ctypes.c_int
        info = _ProofInfo()
        info.struct_size = ctypes.sizeof(_ProofInfo)
        info.abi_version = 1
        capacity = _NATIVE_INLINE_LEAVES
        buffer = (_DyadicLeaf * capacity)()
        code = call(native_rows, len(frozen), gamma, max_depth, max_nodes, ctypes.byref(info), buffer, capacity)
        if code == -4:
            required = info.required_leaves
            if required > 50000 or required <= capacity:
                raise RuntimeError('native partitioned proof returned invalid capacity metadata')
            buffer = (_DyadicLeaf * required)()
            code = call(native_rows, len(frozen), gamma, max_depth, max_nodes, ctypes.byref(info), buffer, required)
            capacity = required
        if code == -1:
            raise ValueError('native partitioned proof rejected invalid input')
        if code not in (0, 1, -3):
            raise RuntimeError(f'native partitioned proof returned error code {code}')
        stable = bool(info.flags & 1)
        status = (
            'certified' if code == 1 else
            'unknown' if code == -3 else
            'condition_failed' if stable else 'denominator_not_schur'
        )
        digest = _input_digest(tuple(frozen), self.precision)
        report = {
            'schema': SCHEMA,
            'method': METHOD,
            'status': status,
            'certified': code == 1,
            'strict': True,
            'denominator_stable': stable,
            'precision': self.precision,
            'section_count': len(frozen),
            'max_gain_hex': gamma.hex(),
            'sections_hex': [s.hex_coefficients() for s in frozen],
            'input_digest': digest,
            'nodes': int(info.nodes),
            'max_depth': int(info.max_depth),
            'scope': _CASCADE_SCOPE,
        }
        if code == 1:
            cover = []
            for leaf in buffer[: info.required_leaves]:
                idx = (leaf.index_hi << 64) | leaf.index_lo
                cover.append([int(idx), int(leaf.depth)])
            report['cover'] = cover
        else:
            report['reason'] = (
                'dyadic depth or node budget exhausted' if code == -3 else
                'section denominator fails strict Jury stability' if not stable else
                'exact frequency witness violates strict gain ceiling'
            )
        return report


class NativePartitionedVerifier:
    """Independent native C++20 consumer for `dexted-dsp/cascade-partitioned/v1` certificates."""
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._call = getattr(
            self._library,
            'dexted_dsp_verify_partitioned_cover_f32' if precision == 'float32' else 'dexted_dsp_verify_partitioned_cover_f64',
        )
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        self._call.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_double,
            ctypes.POINTER(_DyadicLeaf), ctypes.c_size_t, ctypes.c_size_t,
        ]
        self._call.restype = ctypes.c_int

    def verify(self, report: dict, expected_sections, max_gain=1.0, *, max_operations=2_000_000) -> bool:
        try:
            from dexted_dsp.certification.partitioned import _input_digest, METHOD, SCHEMA
            if type(max_operations) is not int or not 1 <= max_operations <= 20_000_000:
                return False
            rows = validate_sections(expected_sections)
            if len(rows) > 64:
                return False
            gamma = positive_gamma(max_gain)
            if not isinstance(report, dict) or report.get('schema') != SCHEMA or report.get('method') != METHOD:
                return False
            if (
                report.get('status') != 'certified'
                or report.get('certified') is not True
                or report.get('strict') is not True
                or report.get('denominator_stable') is not True
                or report.get('precision') != self.precision
                or report.get('section_count') != len(rows)
                or report.get('max_gain_hex') != gamma.hex()
                or report.get('sections_hex') != [s.hex_coefficients() for s in rows]
                or report.get('input_digest') != _input_digest(rows, self.precision)
            ):
                return False
            cover = report.get('cover')
            if not isinstance(cover, list) or not 1 <= len(cover) <= 50_000:
                return False
            leaves = []
            for item in cover:
                if not isinstance(item, list) or len(item) != 2:
                    return False
                idx, d = item
                if type(idx) is not int or type(d) is not int or not 0 <= d <= 128 or idx < 0 or idx >= (1 << d):
                    return False
                leaves.append(_DyadicLeaf(idx >> 64, idx & ((1 << 64) - 1), d, 0))
            packed = []
            for s in rows:
                rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
                if rep.hex_coefficients() != s.hex_coefficients():
                    return False
                packed.extend(rep.coefficients)
            ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
            native_rows = (ctype * len(packed))(*packed)
            native_cover = (_DyadicLeaf * len(leaves))(*leaves)
            return self._call(native_rows, len(rows), gamma, native_cover, len(leaves), max_operations) == 1
        except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
            return False


class NativePeakBounder:
    """Native C++20 certified `[lower_bound, upper_bound]` peak-gain bounder."""
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._bq = getattr(
            self._library,
            'dexted_dsp_biquad_peak_f32' if precision == 'float32' else 'dexted_dsp_biquad_peak_f64',
        )
        self._bq.argtypes = [ctypes.POINTER(ctype), ctypes.c_uint, ctypes.POINTER(_PeakBounds)]
        self._bq.restype = ctypes.c_int
        self._cas = getattr(
            self._library,
            'dexted_dsp_cascade_peak_f32' if precision == 'float32' else 'dexted_dsp_cascade_peak_f64',
        )
        self._cas.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.c_uint,
            ctypes.c_uint, ctypes.c_size_t, ctypes.POINTER(_PeakBounds),
        ]
        self._cas.restype = ctypes.c_int

    def bound_biquad(self, section: Biquad, *, precision_bits: int = 24) -> dict | None:
        if not isinstance(section, Biquad):
            raise TypeError('expected Biquad')
        rep = Biquad.from_coefficients(section.coefficients, precision=self.precision)
        if rep.hex_coefficients() != section.hex_coefficients():
            raise ValueError('section coefficients are not rounded to ' + self.precision)
        ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
        arr = (ctype * 5)(*rep.coefficients)
        out = _PeakBounds()
        rc = self._bq(arr, precision_bits, ctypes.byref(out))
        if rc in (0, -3):
            return None
        if rc not in (1, 2):
            raise ValueError(f'native biquad peak failed with code {rc}')
        return {
            'lower_bound': out.lower_bound,
            'upper_bound': out.upper_bound,
            'refinements': int(out.refinements),
            'status': 'bounded' if rc == 1 else 'budget_limited',
        }

    def bound_cascade(self, sections, *, precision_bits: int = 12, max_depth: int = 48, max_nodes: int = 20000) -> dict | None:
        rows = validate_sections(sections)
        packed = []
        for s in rows:
            rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
            if rep.hex_coefficients() != s.hex_coefficients():
                raise ValueError('every section must have deployed ' + self.precision + ' coefficients')
            packed.extend(rep.coefficients)
        ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
        arr = (ctype * len(packed))(*packed)
        out = _PeakBounds()
        rc = self._cas(arr, len(rows), precision_bits, max_depth, max_nodes, ctypes.byref(out))
        if rc in (0, -3):
            return None
        if rc not in (1, 2):
            raise ValueError(f'native cascade peak failed with code {rc}')
        return {
            'lower_bound': out.lower_bound,
            'upper_bound': out.upper_bound,
            'refinements': int(out.refinements),
            'status': 'bounded' if rc == 1 else 'budget_limited',
        }


class _MaskBandSpec(ctypes.Structure):
    _fields_ = [
        ('low_hz', ctypes.c_double),
        ('high_hz', ctypes.c_double),
        ('sample_rate_hz', ctypes.c_double),
        ('min_gain', ctypes.c_double),
        ('max_gain', ctypes.c_double),
        ('has_min_gain', ctypes.c_uint32),
        ('has_max_gain', ctypes.c_uint32),
    ]


class _CosineQ64(ctypes.Structure):
    _fields_ = [
        ('lo_sign', ctypes.c_int32),
        ('hi_sign', ctypes.c_int32),
        ('lo_mag_hi', ctypes.c_uint64),
        ('lo_mag_lo', ctypes.c_uint64),
        ('hi_mag_hi', ctypes.c_uint64),
        ('hi_mag_lo', ctypes.c_uint64),
    ]


class NativeMaskCertifier:
    """Native C++20 1..64-section piecewise frequency-mask producer (`dexted-dsp/mask/v1`)."""
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._proof = getattr(
            self._library,
            'dexted_dsp_mask_band_proof_f32' if precision == 'float32' else 'dexted_dsp_mask_band_proof_f64',
        )
        self._proof.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.POINTER(_MaskBandSpec),
            ctypes.c_uint, ctypes.c_size_t, ctypes.POINTER(_ProofInfo),
            ctypes.POINTER(_CosineQ64), ctypes.POINTER(_DyadicLeaf), ctypes.c_size_t,
        ]
        self._proof.restype = ctypes.c_int

    def certify(self, sections, bands, *, sample_rate_hz: float, max_depth=48, max_nodes=40000) -> dict:
        from fractions import Fraction
        from dexted_dsp.certification.mask import _coerce_bands, _finite_nonneg_float, _mask_digest, METHOD, SCHEMA, SCOPE

        fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
        rows = validate_sections(sections)
        if len(rows) > 64:
            raise ValueError('at most 64 sections are supported')
        band_tuple = _coerce_bands(bands)
        frozen = []
        for s in rows:
            rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
            if rep.hex_coefficients() != s.hex_coefficients():
                raise ValueError('every section must have deployed ' + self.precision + ' coefficients')
            frozen.append(rep)
        frozen_t = tuple(frozen)
        ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
        packed = [v for s in frozen_t for v in s.coefficients]
        native_rows = (ctype * len(packed))(*packed)
        digest = _mask_digest(frozen_t, band_tuple, fs, self.precision)
        sections_hex = [s.hex_coefficients() for s in frozen_t]

        band_reports = []
        has_unknown = False
        for idx, b in enumerate(band_tuple):
            cspec = _MaskBandSpec(
                low_hz=b.low_hz,
                high_hz=b.high_hz,
                sample_rate_hz=fs,
                min_gain=0.0 if b.min_gain is None else b.min_gain,
                max_gain=0.0 if b.max_gain is None else b.max_gain,
                has_min_gain=0 if b.min_gain is None else 1,
                has_max_gain=0 if b.max_gain is None else 1,
            )
            info = _ProofInfo()
            info.struct_size = ctypes.sizeof(_ProofInfo)
            info.abi_version = 1
            bracket = _CosineQ64()
            cap = _NATIVE_INLINE_LEAVES
            buf = (_DyadicLeaf * cap)()
            rc = self._proof(
                native_rows, len(frozen_t), ctypes.byref(cspec), max_depth, max_nodes,
                ctypes.byref(info), ctypes.byref(bracket), buf, cap,
            )
            if rc == -4:
                req = int(info.required_leaves)
                buf = (_DyadicLeaf * req)()
                rc = self._proof(
                    native_rows, len(frozen_t), ctypes.byref(cspec), max_depth, max_nodes,
                    ctypes.byref(info), ctypes.byref(bracket), buf, req,
                )
            if rc == -1:
                raise ValueError('native mask band rejected invalid input')
            if rc not in (0, 1, -3):
                raise RuntimeError(f'native mask band failed with code {rc}')
            stable = bool(info.flags & 1)
            if not stable:
                return {
                    'schema': SCHEMA, 'method': METHOD, 'status': 'denominator_not_schur',
                    'certified': False, 'strict': True, 'denominator_stable': False,
                    'precision': self.precision, 'sample_rate_hz_hex': fs.hex(),
                    'section_count': len(frozen_t), 'sections_hex': sections_hex,
                    'input_digest': digest, 'scope': SCOPE,
                }
            if rc == 0:
                return {
                    'schema': SCHEMA, 'method': METHOD, 'status': 'condition_failed',
                    'certified': False, 'strict': True, 'denominator_stable': True,
                    'precision': self.precision, 'sample_rate_hz_hex': fs.hex(),
                    'section_count': len(frozen_t), 'failed_band': idx,
                    'sections_hex': sections_hex, 'input_digest': digest, 'scope': SCOPE,
                }
            if rc == -3:
                has_unknown = True
                band_reports.append({
                    'index': idx, 'label': b.label,
                    'low_hz_hex': b.low_hz.hex(), 'high_hz_hex': b.high_hz.hex(),
                    'min_gain_hex': None if b.min_gain is None else b.min_gain.hex(),
                    'max_gain_hex': None if b.max_gain is None else b.max_gain.hex(),
                    'nodes': int(info.nodes), 'max_depth': int(info.max_depth),
                })
                continue

            lo_mag = (int(bracket.lo_mag_hi) << 64) + int(bracket.lo_mag_lo)
            hi_mag = (int(bracket.hi_mag_hi) << 64) + int(bracket.hi_mag_lo)
            lo_q64 = -lo_mag if bracket.lo_sign < 0 else (lo_mag if bracket.lo_sign > 0 else 0)
            hi_q64 = -hi_mag if bracket.hi_sign < 0 else (hi_mag if bracket.hi_sign > 0 else 0)
            c_lo = Fraction(lo_q64, 1 << 64)
            c_hi = Fraction(hi_q64, 1 << 64)
            cover = [
                [(int(buf[i].index_hi) << 64) + int(buf[i].index_lo), int(buf[i].depth)]
                for i in range(int(info.required_leaves))
            ]
            band_reports.append({
                'index': idx,
                'label': b.label,
                'low_hz_hex': b.low_hz.hex(),
                'high_hz_hex': b.high_hz.hex(),
                'min_gain_hex': None if b.min_gain is None else b.min_gain.hex(),
                'max_gain_hex': None if b.max_gain is None else b.max_gain.hex(),
                'cos_lo_rational': f'{c_lo.numerator}/{c_lo.denominator}',
                'cos_hi_rational': f'{c_hi.numerator}/{c_hi.denominator}',
                'nodes': int(info.nodes),
                'max_depth': int(info.max_depth),
                'cover': cover,
            })

        return {
            'schema': SCHEMA,
            'method': METHOD,
            'status': 'unknown' if has_unknown else 'certified',
            'certified': not has_unknown,
            'strict': True,
            'denominator_stable': True,
            'precision': self.precision,
            'sample_rate_hz_hex': fs.hex(),
            'section_count': len(frozen_t),
            'sections_hex': sections_hex,
            'input_digest': digest,
            'bands': band_reports,
            'scope': SCOPE,
        }


class NativeMaskVerifier:
    """Independent C++20 rational consumer for `dexted-dsp/mask/v1` dyadic cover certificates."""
    def __init__(self, library_path, *, precision='float64'):
        if precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        self.precision = precision
        ctype = ctypes.c_float if precision == 'float32' else ctypes.c_double
        path = Path(library_path)
        if not path.is_absolute() or not path.is_file():
            raise ValueError('an existing absolute library path is required')
        self._library = ctypes.CDLL(str(path))
        self._verify = getattr(
            self._library,
            'dexted_dsp_verify_mask_band_cover_f32'
            if precision == 'float32'
            else 'dexted_dsp_verify_mask_band_cover_f64',
        )
        self._verify.argtypes = [
            ctypes.POINTER(ctype), ctypes.c_size_t, ctypes.POINTER(_MaskBandSpec),
            ctypes.POINTER(_CosineQ64), ctypes.POINTER(_DyadicLeaf),
            ctypes.c_size_t, ctypes.c_size_t,
        ]
        self._verify.restype = ctypes.c_int

    def verify(self, certificate: dict, expected_sections, bands, *, sample_rate_hz: float, max_operations=2_000_000) -> bool:
        try:
            from fractions import Fraction
            from dexted_dsp.certification.mask import _coerce_bands, _finite_nonneg_float, _mask_digest, SCHEMA

            if type(max_operations) is not int or not 1 <= max_operations <= 20_000_000:
                return False
            fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
            rows = validate_sections(expected_sections)
            if len(rows) > 64:
                return False
            band_tuple = _coerce_bands(bands)
            if not isinstance(certificate, dict) or certificate.get('schema') != SCHEMA:
                return False
            if (
                certificate.get('status') != 'certified'
                or certificate.get('certified') is not True
                or certificate.get('strict') is not True
                or certificate.get('denominator_stable') is not True
                or certificate.get('precision') != self.precision
                or certificate.get('sample_rate_hz_hex') != fs.hex()
                or certificate.get('section_count') != len(rows)
                or certificate.get('sections_hex') != [s.hex_coefficients() for s in rows]
                or certificate.get('input_digest') != _mask_digest(rows, band_tuple, fs, self.precision)
            ):
                return False

            cert_bands = certificate.get('bands')
            if not isinstance(cert_bands, list) or len(cert_bands) != len(band_tuple):
                return False

            packed = []
            for s in rows:
                rep = Biquad.from_coefficients(s.coefficients, precision=self.precision)
                if rep.hex_coefficients() != s.hex_coefficients():
                    return False
                packed.extend(rep.coefficients)
            ctype = ctypes.c_float if self.precision == 'float32' else ctypes.c_double
            native_rows = (ctype * len(packed))(*packed)

            for idx, (spec, c_band) in enumerate(zip(band_tuple, cert_bands)):
                if not isinstance(c_band, dict) or c_band.get('index') != idx:
                    return False
                if c_band.get('proof_kind', 'bernstein') != 'bernstein':
                    return False
                if (
                    c_band.get('low_hz_hex') != spec.low_hz.hex()
                    or c_band.get('high_hz_hex') != spec.high_hz.hex()
                    or c_band.get('min_gain_hex') != (None if spec.min_gain is None else spec.min_gain.hex())
                    or c_band.get('max_gain_hex') != (None if spec.max_gain is None else spec.max_gain.hex())
                ):
                    return False

                c_lo = Fraction(c_band['cos_lo_rational'])
                c_hi = Fraction(c_band['cos_hi_rational'])
                lo_scaled = c_lo * (1 << 64)
                hi_scaled = c_hi * (1 << 64)
                if lo_scaled.denominator != 1 or hi_scaled.denominator != 1:
                    return False
                lo_int = int(lo_scaled.numerator)
                hi_int = int(hi_scaled.numerator)
                lo_mag = abs(lo_int)
                hi_mag = abs(hi_int)
                bracket = _CosineQ64(
                    lo_sign=-1 if lo_int < 0 else (1 if lo_int > 0 else 0),
                    hi_sign=-1 if hi_int < 0 else (1 if hi_int > 0 else 0),
                    lo_mag_hi=lo_mag >> 64,
                    lo_mag_lo=lo_mag & ((1 << 64) - 1),
                    hi_mag_hi=hi_mag >> 64,
                    hi_mag_lo=hi_mag & ((1 << 64) - 1),
                )
                cover = c_band.get('cover')
                if not isinstance(cover, list) or not 1 <= len(cover) <= 50_000:
                    return False
                leaves = []
                for item in cover:
                    if not isinstance(item, list) or len(item) != 2:
                        return False
                    l_idx, l_dep = item
                    if type(l_idx) is not int or type(l_dep) is not int or not 0 <= l_dep <= 128 or l_idx < 0 or l_idx >= (1 << l_dep):
                        return False
                    leaves.append(_DyadicLeaf(l_idx >> 64, l_idx & ((1 << 64) - 1), l_dep, 0))
                native_cover = (_DyadicLeaf * len(leaves))(*leaves)
                cspec = _MaskBandSpec(
                    low_hz=spec.low_hz,
                    high_hz=spec.high_hz,
                    sample_rate_hz=fs,
                    min_gain=0.0 if spec.min_gain is None else spec.min_gain,
                    max_gain=0.0 if spec.max_gain is None else spec.max_gain,
                    has_min_gain=0 if spec.min_gain is None else 1,
                    has_max_gain=0 if spec.max_gain is None else 1,
                )
                if self._verify(
                    native_rows, len(rows), ctypes.byref(cspec), ctypes.byref(bracket),
                    native_cover, len(leaves), max_operations,
                ) != 1:
                    return False
            return True
        except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, MemoryError):
            return False
