"""Optional bounded zlib transport for existing SOS JSON certificates.

Compression changes only transport bytes. The compact header and SHA-256 do
not establish a mathematical claim. Approval requires the existing independent
consumer with caller-owned coefficients, threshold and declared precision.
"""
from __future__ import annotations

import hashlib
import struct
import zlib

from dexted_dsp.io.envelope import MAX_PROOF_BYTES, parse_certificate_json
from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.io.request import bounded_take

__all__ = ['CompactCertificateError', 'MAX_JSON_BYTES', 'MAX_COMPACT_BYTES',
           'HEADER_BYTES', 'encode_compact_certificate', 'decode_compact_certificate',
           'verify_compact_certificate']

MAX_JSON_BYTES = MAX_PROOF_BYTES
MAX_COMPACT_BYTES = MAX_JSON_BYTES + 65_536
_MAGIC = b'DXTCERT\x00'
_VERSION = 1
_CODEC_ZLIB = 1
_HEADER = struct.Struct('>8sBBHII32s')
HEADER_BYTES = _HEADER.size
_SCHEMAS = ('dexted-dsp/cascade/v1', 'dexted-dsp/cascade/v2')


class CompactCertificateError(ValueError):
    """Malformed, unsupported or oversized compact certificate transport."""


def encode_compact_certificate(json_payload: bytes, *, compression_level: int = 6) -> bytes:
    """Compress exact bounded v1/v2 SOS JSON bytes; this does not verify a PASS.

    Canonical JSON is recommended for reproducible raw-byte identity. Valid
    noncanonical JSON is preserved exactly, rather than silently rewritten.
    Rejection and UNKNOWN reports can be transported but cannot approve DSP.
    """
    if type(json_payload) is not bytes or not 1 <= len(json_payload) <= MAX_JSON_BYTES:
        raise CompactCertificateError('bounded immutable JSON bytes are required')
    if type(compression_level) is not int or not 0 <= compression_level <= 9:
        raise CompactCertificateError('compression_level must be an integer in [0,9]')
    try:
        report = parse_certificate_json(json_payload, max_bytes=MAX_JSON_BYTES)
    except (TypeError, ValueError, KeyError, RecursionError) as exc:
        raise CompactCertificateError('invalid bounded certificate JSON') from exc
    if report['schema'] not in _SCHEMAS:
        raise CompactCertificateError('compact v1 supports only SOS cascade/v1 and cascade/v2 JSON')
    try:
        compressed = zlib.compress(json_payload, compression_level)
    except zlib.error as exc:
        raise CompactCertificateError('zlib certificate encoding failed') from exc
    if len(compressed) + HEADER_BYTES > MAX_COMPACT_BYTES:
        raise CompactCertificateError('compressed certificate exceeds byte cap')
    header = _HEADER.pack(_MAGIC, _VERSION, _CODEC_ZLIB, 0,
                          len(json_payload), len(compressed), hashlib.sha256(json_payload).digest())
    return header + compressed


def decode_compact_certificate(compact_payload: bytes) -> bytes:
    """Validate transport and recover at most the declared bounded JSON bytes.

    Exactly one bounded decompression call is made. No unbounded flush or
    continuation is used. The returned bytes still require JSON parsing and
    independent mathematical verification against separate expected inputs.
    """
    if (type(compact_payload) is not bytes
            or not HEADER_BYTES < len(compact_payload) <= MAX_COMPACT_BYTES):
        raise CompactCertificateError('bounded immutable compact bytes are required')
    magic, version, codec, flags, raw_length, compressed_length, digest = _HEADER.unpack_from(compact_payload)
    if magic != _MAGIC or version != _VERSION or codec != _CODEC_ZLIB or flags != 0:
        raise CompactCertificateError('unsupported compact certificate header')
    if not 1 <= raw_length <= MAX_JSON_BYTES:
        raise CompactCertificateError('declared JSON size exceeds byte cap')
    if (not 1 <= compressed_length <= MAX_COMPACT_BYTES - HEADER_BYTES
            or len(compact_payload) != HEADER_BYTES + compressed_length):
        raise CompactCertificateError('compressed size does not match the exact packet length')
    try:
        decoder = zlib.decompressobj(zlib.MAX_WBITS)
        raw = decoder.decompress(compact_payload[HEADER_BYTES:], raw_length + 1)
    except zlib.error as exc:
        raise CompactCertificateError('invalid or incomplete zlib certificate stream') from exc
    if (len(raw) != raw_length or not decoder.eof
            or decoder.unused_data or decoder.unconsumed_tail):
        raise CompactCertificateError('truncated, oversized or trailing compressed stream')
    if hashlib.sha256(raw).digest() != digest:
        raise CompactCertificateError('uncompressed certificate digest mismatch')
    return raw


def verify_compact_certificate(compact_payload: bytes, expected_sections, max_gain,
                                *, precision: str) -> bool:
    """True only for an independently checked strict PASS for caller inputs.

    Coefficients, gamma and precision are mandatory external expectations.
    This in-process API has bounded transport and arithmetic profiles, not a
    hard wall-clock/RSS sandbox. Caller Python objects are trusted as ordinary
    values; use process supervision for hostile execution boundaries.
    """
    try:
        raw = decode_compact_certificate(compact_payload)
        report = parse_certificate_json(raw, max_bytes=MAX_JSON_BYTES)
        if (report['schema'] not in _SCHEMAS or type(precision) is not str
                or precision not in ('float32', 'float64')):
            return False
        rows = bounded_take(expected_sections, 32, 'SOS sections')
        if not 1 <= len(rows) <= 32 or any(not isinstance(row, Biquad) for row in rows):
            return False
        gamma = positive_gamma(max_gain)
        if precision == 'float32' and any(
                Biquad.from_coefficients(row.coefficients, precision='float32').hex_coefficients()
                != row.hex_coefficients() for row in rows):
            return False
        if report['schema'] == 'dexted-dsp/cascade/v1':
            from dexted_dsp.certification.verify import verify_cascade
            return verify_cascade(report, rows, gamma)
        from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade
        return verify_hybrid_cascade(report, rows, gamma, precision=precision)
    except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError,
            RecursionError, MemoryError, zlib.error):
        return False
    except Exception:
        # A transport/runtime failure is never interpreted as verification.
        return False
