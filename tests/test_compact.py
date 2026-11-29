"""Bounded transport is necessary but never sufficient for certificate approval."""
from hashlib import sha256
import gzip
import json
import struct
import unittest
from unittest.mock import patch
import zlib

from dexted_dsp import Biquad
from dexted_dsp.cascade import certify_cascade
from dexted_dsp.compact import (
    CompactCertificateError, HEADER_BYTES, MAX_COMPACT_BYTES, MAX_JSON_BYTES,
    decode_compact_certificate, encode_compact_certificate, verify_compact_certificate,
)
from dexted_dsp.hybrid import certify_hybrid_cascade


WIRE = struct.Struct('!8sBBHII32s')


def serialized(report):
    return json.dumps(report, sort_keys=True, separators=(',', ':')).encode()


def packet(raw, *, body=None, raw_size=None, compressed_size=None,
           magic=b'DXTCERT\x00', version=1, codec=1, flags=0, digest=None):
    body = zlib.compress(raw) if body is None else body
    return WIRE.pack(magic, version, codec, flags,
                     len(raw) if raw_size is None else raw_size,
                     len(body) if compressed_size is None else compressed_size,
                     sha256(raw).digest() if digest is None else digest) + body


def rows(precision='float64'):
    return (Biquad.from_coefficients([.5, -0., .125, -.25, .125], precision=precision),
            Biquad.from_coefficients([.25, .125, 0., 0., 0.], precision=precision))


class CompactTransportTests(unittest.TestCase):
    def test_exact_roundtrip_v1_v2_all_levels_and_precisions(self):
        self.assertEqual(HEADER_BYTES, 52)
        for precision in ('float32', 'float64'):
            inputs = rows(precision)
            reports = (certify_cascade(inputs), certify_hybrid_cascade(inputs, precision=precision))
            for report in reports:
                for level in (0, 1, 6, 9):
                    raw = serialized(report)
                    compact = encode_compact_certificate(raw, compression_level=level)
                    self.assertEqual(decode_compact_certificate(compact), raw)
                    self.assertTrue(verify_compact_certificate(compact, inputs, 1., precision=precision))
                    self.assertLessEqual(len(compact), MAX_COMPACT_BYTES)
                # Formatting is preserved exactly; the codec does not rewrite proofs.
                formatted = json.dumps(report, indent=2).encode() + b'\n'
                self.assertEqual(decode_compact_certificate(encode_compact_certificate(formatted)), formatted)

    def test_wrong_caller_input_threshold_precision_and_scope(self):
        inputs = rows()
        raw = serialized(certify_hybrid_cascade(inputs))
        compact = encode_compact_certificate(raw)
        self.assertFalse(verify_compact_certificate(compact, inputs, .5, precision='float64'))
        self.assertFalse(verify_compact_certificate(compact, inputs[::-1], 1., precision='float64'))
        self.assertFalse(verify_compact_certificate(compact, inputs, 1., precision='float32'))
        self.assertFalse(verify_compact_certificate(compact, inputs, 1., precision='float16'))
        changed = (Biquad.from_coefficients([.5, 0., .125, -.25, .125]), inputs[1])
        self.assertFalse(verify_compact_certificate(compact, changed, 1., precision='float64'))
        report = json.loads(raw)
        report['scope'] = 'time-varying runtime safety'
        altered = encode_compact_certificate(serialized(report))
        self.assertFalse(verify_compact_certificate(altered, inputs, 1., precision='float64'))
        non_binary32 = (Biquad.from_coefficients([.1, 0., 0., 0., 0.]),)
        legacy = encode_compact_certificate(serialized(certify_cascade(non_binary32)))
        self.assertFalse(verify_compact_certificate(legacy, non_binary32, 1., precision='float32'))
        with self.assertRaises(TypeError):
            verify_compact_certificate(compact, inputs)
        with self.assertRaises(TypeError):
            verify_compact_certificate(compact, inputs, 1.)

    def test_rejection_unknown_and_forged_pass_with_valid_digest(self):
        rejected_rows = (Biquad.from_coefficients([1., 0., 0., 0., 0.]),)
        rejected = certify_hybrid_cascade(rejected_rows)
        self.assertEqual(rejected['status'], 'condition_failed')
        compact = encode_compact_certificate(serialized(rejected))
        self.assertFalse(verify_compact_certificate(compact, rejected_rows, 1., precision='float64'))
        rejected['status'], rejected['certified'] = 'certified', True
        forged = encode_compact_certificate(serialized(rejected))
        self.assertEqual(decode_compact_certificate(forged), serialized(rejected))
        self.assertFalse(verify_compact_certificate(forged, rejected_rows, 1., precision='float64'))
        tangent = tuple(Biquad.from_coefficients(v) for v in
                        ([-.625, 0., .625, -.625, -.25], [.125, .25, 1., .25, .125]))
        unknown = certify_hybrid_cascade(tangent, max_depth=0, max_nodes=1, max_sturm_steps=0)
        self.assertEqual(unknown['status'], 'unknown')
        wire = encode_compact_certificate(serialized(unknown))
        self.assertFalse(verify_compact_certificate(wire, tangent, 1., precision='float64'))

    def test_bad_header_declared_lengths_and_digest(self):
        raw = serialized(certify_hybrid_cascade(rows()))
        for kwargs in ({'magic': b'OTHER\x00\x00\x00'}, {'version': 2}, {'codec': 2}, {'flags': 1},
                       {'raw_size': 0}, {'raw_size': len(raw) - 1}, {'raw_size': len(raw) + 1},
                       {'raw_size': MAX_JSON_BYTES + 1}, {'raw_size': 2**32 - 1},
                       {'compressed_size': 0}, {'compressed_size': 2**32 - 1},
                       {'digest': b'\x00' * 32}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(CompactCertificateError):
                    decode_compact_certificate(packet(raw, **kwargs))
        for bad in (b'', b'\x00' * HEADER_BYTES, b'\x00' * (MAX_COMPACT_BYTES + 1), bytearray(packet(raw))):
            with self.assertRaises(CompactCertificateError):
                decode_compact_certificate(bad)
        with patch('dexted_dsp.compact.zlib.decompressobj') as decompress:
            for bad in (packet(raw, raw_size=MAX_JSON_BYTES + 1),
                        packet(raw, compressed_size=2**32 - 1),
                        b'\x00' * (MAX_COMPACT_BYTES + 1)):
                with self.assertRaises(CompactCertificateError):
                    decode_compact_certificate(bad)
            decompress.assert_not_called()

    def test_corrupt_truncated_concatenated_and_wrong_wrapper_streams(self):
        raw = serialized(certify_hybrid_cascade(rows()))
        stream = zlib.compress(raw)
        corrupt = bytearray(stream)
        corrupt[-1] ^= 1
        raw_deflate = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        deflated = raw_deflate.compress(raw) + raw_deflate.flush()
        dictionary_stream = zlib.compressobj(zdict=b'dexted-dsp/cascade/v2')
        with_dictionary = dictionary_stream.compress(raw) + dictionary_stream.flush()
        bodies = [stream[:-1], stream[:-4], stream[:len(stream)//2], bytes(corrupt),
                  stream + b'\x00', stream + zlib.compress(b'another stream'),
                  gzip.compress(raw), deflated, with_dictionary]
        for body in bodies:
            with self.subTest(length=len(body)):
                with self.assertRaises(CompactCertificateError):
                    decode_compact_certificate(packet(raw, body=body))
        with self.assertRaises(CompactCertificateError):
            decode_compact_certificate(packet(raw) + b'trailing')
        with self.assertRaises(CompactCertificateError):
            decode_compact_certificate(packet(raw)[:-1])

    def test_bomb_uses_one_bounded_decompress_and_never_flush(self):
        compressed = zlib.compress(b'X' * (MAX_JSON_BYTES + 1))
        wire = packet(b'X' * 64, body=compressed)
        real_decoder = zlib.decompressobj()
        calls = []
        class ObservedDecoder:
            def decompress(self, payload, maximum):
                result = real_decoder.decompress(payload, maximum)
                calls.append((maximum, len(result)))
                return result
            @property
            def eof(self):
                return real_decoder.eof
            @property
            def unused_data(self):
                return real_decoder.unused_data
            @property
            def unconsumed_tail(self):
                return real_decoder.unconsumed_tail
            def flush(self, *args):
                raise AssertionError('unbounded decoder flush must not occur')
        with patch('dexted_dsp.compact.zlib.decompressobj', return_value=ObservedDecoder()):
            with self.assertRaises(CompactCertificateError):
                decode_compact_certificate(wire)
        self.assertEqual(calls, [(65, 65)])

    def test_json_parser_remains_mandatory_after_transport(self):
        # Valid compression and matching SHA-256 do not validate JSON or schema.
        raw = serialized(certify_hybrid_cascade(rows()))
        duplicate = b'{"schema":"dexted-dsp/cascade/v2",' + raw[1:]
        payloads = [duplicate, b'{"schema":"dexted-dsp/cascade/v99"}',
                    b'{"schema":"dexted-dsp/inspection/v2"}', raw + b'trailing',
                    b'{"schema":"dexted-dsp/cascade/v2","x":' + b'[' * 20 + b']' * 20 + b'}']
        for malformed in payloads:
            wire = packet(malformed)
            self.assertEqual(decode_compact_certificate(wire), malformed)
            self.assertFalse(verify_compact_certificate(wire, rows(), 1., precision='float64'))
            with self.assertRaises(CompactCertificateError):
                encode_compact_certificate(malformed)

    def test_encoding_caps_levels_and_resource_failures(self):
        raw = serialized(certify_hybrid_cascade(rows()))
        for bad in (b'', bytearray(raw), b' ' * (MAX_JSON_BYTES + 1)):
            with self.assertRaises(CompactCertificateError):
                encode_compact_certificate(bad)
        for level in (True, -1, 10, 1.5):
            with self.assertRaises(CompactCertificateError):
                encode_compact_certificate(raw, compression_level=level)
        with patch('dexted_dsp.compact.zlib.compress', side_effect=MemoryError):
            with self.assertRaises(MemoryError):
                encode_compact_certificate(raw)
        wire = encode_compact_certificate(raw)
        with patch('dexted_dsp.compact.zlib.decompressobj', side_effect=MemoryError):
            self.assertFalse(verify_compact_certificate(wire, rows(), 1., precision='float64'))
        with patch('dexted_dsp.verify_hybrid.verify_hybrid_cascade', side_effect=RuntimeError('injected')):
            self.assertFalse(verify_compact_certificate(wire, rows(), 1., precision='float64'))

    def test_maximum_raw_size_is_bounded_and_not_automatically_approved(self):
        prefix = b'{"schema":"dexted-dsp/cascade/v2","padding":"'
        raw = prefix + b'0' * (MAX_JSON_BYTES - len(prefix) - 2) + b'"}'
        self.assertEqual(len(raw), MAX_JSON_BYTES)
        wire = encode_compact_certificate(raw)
        self.assertEqual(decode_compact_certificate(wire), raw)
        self.assertFalse(verify_compact_certificate(wire, rows(), 1., precision='float64'))


if __name__ == '__main__':
    unittest.main()
