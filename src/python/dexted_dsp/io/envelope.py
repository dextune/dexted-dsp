"""Size-capped JSON certificate parsing; duplicate-key and unknown-schema rejection.

This parser checks transport safety. It does NOT prove the mathematical claim:
call verify_serialized_certificate with independent, caller-supplied inputs.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import stat

MAX_PROOF_BYTES = 4_194_304
MAX_INPUT_BYTES = 131_072
MAX_NESTING = 16
KNOWN_SCHEMAS = {
    'dexted-dsp/biquad/v1',
    'dexted-dsp/cascade/v1',
    'dexted-dsp/cascade/v2',
    'dexted-dsp/cascade-partitioned/v1',
    'dexted-dsp/mask/v1',
    'dexted-dsp/phase-delay/v1',
    'dexted-dsp/wcpg/v1',
    'dexted-dsp/fdn/v1',
    'dexted-dsp/tv-svf/v1',
    'dexted-dsp/rational-sos/v1',
    'dexted-dsp/inspection/v1',
    'dexted-dsp/inspection/v2',
}


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON object key')
        result[key] = value
    return result


def _bounded_integer(token):
    if len(token) > 40:
        raise ValueError('JSON integer token exceeds limit')
    return int(token)


def _finite_decimal(token):
    if len(token) > 1024:
        raise ValueError('JSON decimal token exceeds limit')
    number = float(token)
    if not math.isfinite(number):
        raise ValueError('non-finite JSON float')
    return number


def _forbid_constant(token):
    raise ValueError('non-standard JSON constant')


def _preflight_structure(payload: bytes) -> None:
    """Bound JSON nesting before building a potentially hostile object graph."""
    depth = 0
    tokens = 0
    quoted = False
    escaped = False
    for byte in payload:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:   # reverse solidus
                escaped = True
            elif byte == 34:   # quote
                quoted = False
            continue
        if byte == 34:
            quoted = True
            tokens += 1
        elif byte in (123, 91):
            depth += 1
            tokens += 1
            if depth > MAX_NESTING:
                raise ValueError('JSON nesting exceeds budget')
        elif byte in (125, 93):
            depth -= 1
            if depth < 0:
                raise ValueError('unbalanced JSON structure')
        elif byte in (44, 58):
            tokens += 1
        if tokens > 1_000_000:
            raise ValueError('JSON token budget exhausted')
    if depth != 0 or quoted:
        raise ValueError('incomplete JSON structure')


def read_bounded_file(path, *, max_bytes: int = MAX_INPUT_BYTES) -> bytes:
    """Read at most cap+1 bytes from one opened regular file.

    The opened descriptor is checked, rather than trusting a prior path stat.
    Nonblocking open avoids waiting for a FIFO writer on POSIX. A changing file
    can yield an invalid snapshot, but cannot trigger an unbounded read.
    """
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_PROOF_BYTES:
        raise ValueError('invalid file byte limit')
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0)
    flags |= getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_CLOEXEC', 0)
    descriptor = os.open(Path(path), flags)
    try:
        stream = os.fdopen(descriptor, 'rb')
    except BaseException:
        os.close(descriptor)
        raise
    with stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('input must be a regular file')
        if info.st_size > max_bytes:
            raise ValueError('file exceeds byte limit')
        payload = stream.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ValueError('file exceeds byte limit')
    return payload


def parse_json_document(payload: bytes, *, max_bytes: int = MAX_INPUT_BYTES):
    """Parse bounded UTF-8 JSON with the shared strict transport policy."""
    if type(payload) is not bytes:
        raise TypeError('JSON payload must be a byte string')
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_PROOF_BYTES:
        raise ValueError('invalid maximum JSON length')
    if len(payload) > max_bytes:
        raise ValueError('JSON payload exceeds byte limit')
    _preflight_structure(payload)
    document = json.loads(payload.decode('utf-8'), object_pairs_hook=_no_duplicate_keys,
                          parse_int=_bounded_integer, parse_float=_finite_decimal,
                          parse_constant=_forbid_constant)
    stack = [(document, 1)]
    visited = 0
    while stack:
        item, depth = stack.pop()
        visited += 1
        if depth > MAX_NESTING or visited > 1_000_000:
            raise ValueError('JSON nesting or token count exceeds budget')
        if isinstance(item, dict):
            stack.extend((key, depth+1) for key in item.keys())
            stack.extend((value, depth+1) for value in item.values())
        elif isinstance(item, list):
            stack.extend((value, depth+1) for value in item)
        elif isinstance(item, str) and len(item) > max_bytes:
            raise ValueError('oversized JSON token')
    return document


def parse_json_object(payload: bytes, *, max_bytes: int = MAX_INPUT_BYTES) -> dict:
    """Require an object under the strict JSON transport policy."""
    document = parse_json_document(payload, max_bytes=max_bytes)
    if not isinstance(document, dict):
        raise ValueError('JSON root must be an object')
    return document


def parse_certificate_json(payload: bytes, *, max_bytes: int = MAX_PROOF_BYTES) -> dict:
    """Accept legacy layouts, but not duplicates, unknown schemas or overrun."""
    document = parse_json_object(payload, max_bytes=max_bytes)
    if type(document.get('schema')) is not str or document['schema'] not in KNOWN_SCHEMAS:
        raise ValueError('unsupported certificate schema')
    return document


def verify_serialized_certificate(payload: bytes, expected, max_gain: float = 1.0, *,
                                  precision: str = 'float64',
                                  fs: float | None = None,
                                  bands=None,
                                  minimum_phase: str = 'none',
                                  fmt: str = 'q31',
                                  topology: str = 'df1',
                                  quantization: str = 'round',
                                  post_shift: int | None = None,
                                  max_input: float = 1.0,
                                  accumulator_guard_bits: int | None = None,
                                  mixing_matrix=None,
                                  horizon: int | None = None,
                                  max_contraction: float | None = None,
                                  input_kind: str = 'auto',
                                  g_min: float | None = None,
                                  g_max: float | None = None,
                                  k_min: float | None = None,
                                  k_max: float | None = None,
                                  contraction: float | None = None) -> bool:
    """Reject malformed or unsupported payload and recheck it against caller data."""
    try:
        report = parse_certificate_json(payload)
        schema = report['schema']
        if schema == 'dexted-dsp/biquad/v1':
            from dexted_dsp.certification.verify import verify_biquad
            return verify_biquad(report, expected, max_gain)
        if schema == 'dexted-dsp/cascade/v1':
            from dexted_dsp.certification.verify import verify_cascade
            return verify_cascade(report, expected, max_gain)
        if schema == 'dexted-dsp/cascade/v2':
            from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade
            return verify_hybrid_cascade(report, expected, max_gain, precision=precision)
        if schema == 'dexted-dsp/cascade-partitioned/v1':
            from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
            return verify_partitioned_cascade(report, expected, max_gain, precision=precision)
        if schema == 'dexted-dsp/mask/v1':
            if bands is None or fs is None:
                return False
            from dexted_dsp.certification.verify_mask import verify_mask_certificate
            return verify_mask_certificate(report, expected, bands, sample_rate_hz=fs, precision=precision)
        if schema == 'dexted-dsp/phase-delay/v1':
            from dexted_dsp.certification.verify_phase_delay import verify_phase_delay_certificate
            return verify_phase_delay_certificate(
                report,
                expected,
                bands=() if bands is None else bands,
                sample_rate_hz=fs,
                minimum_phase=minimum_phase,
                precision=precision,
            )
        if schema == 'dexted-dsp/wcpg/v1':
            from dexted_dsp.certification.verify_wcpg import verify_wcpg_certificate
            return verify_wcpg_certificate(
                report,
                expected,
                fmt=fmt,
                topology=topology,
                quantization=quantization,
                post_shift=post_shift,
                max_input=max_input,
                accumulator_guard_bits=accumulator_guard_bits,
                precision=precision,
            )
        if schema == 'dexted-dsp/fdn/v1':
            if mixing_matrix is None:
                return False
            from dexted_dsp.certification.verify_fdn import verify_fdn_certificate
            return verify_fdn_certificate(report, mixing_matrix, expected, precision=precision)
        if schema == 'dexted-dsp/tv-svf/v1':
            from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate
            return verify_tv_svf_certificate(
                report,
                expected,
                horizon=horizon,
                max_contraction=max_contraction,
                input_kind=input_kind,
                g_min=g_min,
                g_max=g_max,
                k_min=k_min,
                k_max=k_max,
                contraction=contraction,
            )
        if schema == 'dexted-dsp/rational-sos/v1':
            from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
            return verify_rational_sos_certificate(report, expected, max_gain, precision=precision)
        from dexted_dsp.certification.inspection import verify_inspection
        return verify_inspection(report, expected, precision=precision, max_gain=max_gain, fs=fs)
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError, MemoryError):
        return False
