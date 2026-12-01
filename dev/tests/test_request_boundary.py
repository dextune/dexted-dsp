"""Byte-bound request snapshots and CLI transport regressions (CW-02/07)."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from dexted_dsp.cli import main
from dexted_dsp.envelope import (MAX_INPUT_BYTES, parse_json_object,
                                  read_bounded_file)
from dexted_dsp.request import parse_filter_request


def payload(**changes):
    obj = {'type': 'biquad', 'precision': 'float64',
           'coefficients': [0.25, 0, 0, -0.5, 0]}
    obj.update(changes)
    return json.dumps(obj).encode()


class RequestBoundaryTests(unittest.TestCase):
    def test_snapshot_is_immutable_and_binds_metadata_and_signed_zero(self):
        first = parse_filter_request(payload())
        with self.assertRaises(FrozenInstanceError):
            first.precision = 'float32'
        with self.assertRaises(TypeError):
            first.sections[0].b[0] = 2.0
        variants = [payload(precision='float32'), payload(sample_rate_hz=48000),
                    payload(max_gain=2), payload(coefficients=[0.25, -0.0, 0, -0.5, 0])]
        for candidate in variants:
            self.assertNotEqual(first.input_digest, parse_filter_request(candidate).input_digest)
        spaced = parse_filter_request(payload() + b'\n')
        self.assertEqual(first.input_digest, spaced.input_digest)
        self.assertNotEqual(first.payload_digest, spaced.payload_digest)

    def test_only_bytes_cross_boundary(self):
        class Hostile:
            def __iter__(self):
                raise AssertionError('untrusted iterator executed')
            def __bytes__(self):
                raise AssertionError('untrusted conversion executed')
        for candidate in (Hostile(), bytearray(payload()), payload().decode()):
            with self.assertRaises(TypeError):
                parse_filter_request(candidate)

    def test_parser_rejects_duplicate_and_unbounded_number_tokens(self):
        for raw in [b'{"a":1,"a":2}', b'{"x":NaN}', b'{"x":1e9999}',
                    b'{"x":' + b'9'*41 + b'}',
                    b'{"x":0.' + b'0'*1024 + b'1}',
                    b'{"x":' + b'['*17 + b'0' + b']'*17 + b'}',
                    b'{"x":1} garbage']:
            with self.subTest(raw=raw[:40]), self.assertRaises(ValueError):
                parse_json_object(raw)

    def test_request_types_and_unknown_fields(self):
        for changes in ({'max_gain': True}, {'coefficients': [True,0,0,0,0]},
                        {'coefficients': ['0.25',0,0,0,0]}, {'sample_rate_hz': 0},
                        {'max_gian': 2}, {'precision': 'float16'},
                        {'sections': []}, {'coefficients': {'0': 0}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                parse_filter_request(payload(**changes))

    def test_sparse_oversize_and_nonregular_file_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'large.json'
            with path.open('wb') as f:
                f.truncate(MAX_INPUT_BYTES + 1)
            with self.assertRaises(ValueError):
                read_bounded_file(path)
            small = Path(tmp) / 'small.json'
            small.write_bytes(b'{}')
            self.assertEqual(read_bounded_file(small, max_bytes=2), b'{}')
            with self.assertRaises(ValueError):
                read_bounded_file(small, max_bytes=1)
            if hasattr(os, 'mkfifo'):
                fifo = Path(tmp) / 'fifo'
                os.mkfifo(fifo)
                with self.assertRaises(ValueError):
                    read_bounded_file(fifo)


class CLISnapshotTests(unittest.TestCase):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def test_inspect_uses_one_snapshot_when_path_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'input.json'
            path.write_bytes(payload(sample_rate_hz=48000))
            def replacing_read(candidate, **kwargs):
                value = read_bounded_file(candidate, **kwargs)
                path.write_bytes(payload(precision='float32', sample_rate_hz=96000,
                                         coefficients=[2,0,0,0,0]))
                return value
            with patch('dexted_dsp.cli.read_bounded_file', side_effect=replacing_read) as reader:
                code, out, err = self.call('inspect', path, '--peak-bits', 1, '--region-bits', 2)
            self.assertEqual(code, 0, err)
            self.assertEqual(reader.call_count, 1)
            report = json.loads(out)
            self.assertEqual(report['precision'], 'float64')
            self.assertEqual(report['sample_rate_hex'], float(48000).hex())

    def test_duplicate_filter_and_proof_keys_fail_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'input.json'
            proof = Path(tmp) / 'proof.json'
            path.write_bytes(payload()[:-1] + b',"max_gain":1,"max_gain":2}')
            self.assertEqual(self.call('check', path)[0], 2)
            path.write_bytes(payload())
            self.assertEqual(self.call('check', path, '--output', proof)[0], 0)
            raw = proof.read_bytes().rstrip()
            proof.write_bytes(raw[:-1] + b',"certified":true}')
            self.assertEqual(self.call('verify', path, proof)[0], 2)

    def test_output_hardlink_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, alias = Path(tmp)/'input.json', Path(tmp)/'alias.json'
            original = payload()
            path.write_bytes(original)
            try:
                os.link(path, alias)
            except OSError as exc:
                self.skipTest(f'hard links unavailable: {exc}')
            self.assertEqual(self.call('check', path, '--output', alias)[0], 2)
            self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
