"""CW-16: actual coefficient bytes, external policy and atomic bundle boundaries."""
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
import errno
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct
import tempfile
import threading
import unittest
from unittest.mock import patch

from dexted_dsp import Biquad
from dexted_dsp.artifact import (
    ArtifactPolicy, approve_artifact, approve_artifact_file, decode_coefficient_artifact,
    publish_artifact_bundle, read_artifact_bundle, verify_artifact_bundle,
)
from dexted_dsp.artifact import _publication_supported
from dexted_dsp.cascade import certify_cascade
from dexted_dsp.gate import check_sos
from dexted_dsp.hybrid import certify_hybrid_cascade


def digest(value):
    return sha256(value).hexdigest()


def serialized(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def fixture(*, precision='float64', byte_order='little', count=1, value=.5,
            gamma=.75, schema='dexted-dsp/cascade/v2'):
    policy = ArtifactPolicy('test-filter', 1, precision, byte_order,
                            tuple('s' + str(i) for i in range(count)), gamma, schema)
    rows = tuple(Biquad.from_coefficients([value / (i + 1), -0., 0., 0., 0.],
                                         precision=precision) for i in range(count))
    fmt = ('<' if byte_order == 'little' else '>') + ('5f' if precision == 'float32' else '5d')
    raw = b''.join(struct.pack(fmt, *row.coefficients) for row in rows)
    report = (certify_cascade(rows, gamma) if schema.endswith('/v1') else
              certify_hybrid_cascade(rows, gamma, precision=precision))
    proof = serialized(report)
    approved = approve_artifact(raw, proof, policy, expected_artifact_sha256=digest(raw))
    assert approved.artifact_release_allowed, approved
    return policy, rows, raw, proof, approved


class ArtifactBoundaryTests(unittest.TestCase):
    def test_explicit_ieee_width_byte_order_and_legacy_proof(self):
        for precision in ('float32', 'float64'):
            for byte_order in ('little', 'big'):
                for schema in ('dexted-dsp/cascade/v1', 'dexted-dsp/cascade/v2'):
                    p, rows, raw, proof, result = fixture(precision=precision,
                                                         byte_order=byte_order, schema=schema)
                    actual = decode_coefficient_artifact(raw, p)
                    self.assertEqual(actual[0].hex_coefficients(), rows[0].hex_coefficients())
                    self.assertTrue(result.artifact_release_allowed)
                    self.assertFalse(result.deployment_allowed)
                    self.assertEqual(result.artifact.artifact_bytes, raw)
                    self.assertEqual(result.artifact.proof_bytes, proof)
                    checked = verify_artifact_bundle(result.artifact.bundle_bytes, p,
                                                      expected_artifact_sha256=digest(raw))
                    self.assertTrue(checked.artifact_release_allowed)
        p = ArtifactPolicy('known-bits', 1, 'float32', 'big', ('one',), 1.)
        raw = bytes.fromhex('3f00000080000000000000000000000000000000')
        row = decode_coefficient_artifact(raw, p)[0]
        self.assertEqual(row.b[0], .5)
        self.assertEqual(row.b[1].hex(), '-0x0.0p+0')
        _, _, largest, _, approved = fixture(count=32)
        self.assertEqual(len(largest), 1280)
        self.assertTrue(approved.artifact_release_allowed)

    def test_immutable_result_policy_and_unchanged_decision_only_gate(self):
        names = ['one']
        policy = ArtifactPolicy('owned', 1, 'float64', 'little', names, 1.)
        names[0] = 'changed'
        self.assertEqual(policy.section_order, ('one',))
        p, rows, raw, proof, result = fixture()
        self.assertIs(type(result.artifact.artifact_bytes), bytes)
        with self.assertRaises(FrozenInstanceError):
            result.artifact.artifact_bytes = b'changed'
        with self.assertRaises(FrozenInstanceError):
            p.max_gain = 2.
        with self.assertRaises(TypeError):
            bool(result)
        self.assertFalse(check_sos(rows, p.max_gain).deployment_allowed)
        mutable = bytearray(raw)
        blocked = approve_artifact(mutable, proof, p, expected_artifact_sha256=digest(raw))
        self.assertFalse(blocked.artifact_release_allowed)

    def test_lengths_nonfinite_values_and_signed_zero_identity(self):
        p, _, raw, proof, _ = fixture()
        for bad in (b'', raw[:-1], raw + b'\x00', raw * 33):
            blocked = approve_artifact(bad, proof, p, expected_artifact_sha256=digest(bad))
            self.assertFalse(blocked.artifact_release_allowed)
        for value in (math.nan, math.inf, -math.inf):
            bad = struct.pack('<5d', value, 0., 0., 0., 0.)
            blocked = approve_artifact(bad, proof, p, expected_artifact_sha256=digest(bad))
            self.assertEqual(blocked.status, 'invalid_artifact')
        plus_zero = struct.pack('<5d', .5, 0., 0., 0., 0.)
        blocked = approve_artifact(plus_zero, proof, p, expected_artifact_sha256=digest(plus_zero))
        self.assertFalse(blocked.artifact_release_allowed)

    def test_invalid_and_unknown_policy_semantics(self):
        p, _, _, _, _ = fixture()
        for kwargs in ({'policy_version': True}, {'section_order': ('x', 'x')},
                       {'byte_order': 'native'}, {'precision': 'float16'}, {'max_gain': True},
                       {'max_gain': math.nan}, {'model': 'time-varying'},
                       {'proof_schema': 'dexted-dsp/inspection/v2'}):
            with self.assertRaises(ValueError):
                replace(p, **kwargs)
        self.assertEqual(ArtifactPolicy.from_bytes(p.to_bytes()), p)
        obj = json.loads(p.to_bytes())
        for key, value in [('schema', 'dexted-dsp/artifact-policy/v2'), ('strict', 1),
                           ('section_count', True), ('a0', 'normalize-first'),
                           ('max_gain_hex', '0x1.8p-1')]:
            bad = dict(obj)
            bad[key] = value
            with self.assertRaises(ValueError):
                ArtifactPolicy.from_bytes(serialized(bad))
        duplicate = b'{"schema":"bad",' + p.to_bytes()[1:]
        with self.assertRaises(ValueError):
            ArtifactPolicy.from_bytes(duplicate)

    def test_scope_threshold_precision_and_schema_cannot_be_weakened(self):
        p, rows, raw, proof, good = fixture()
        high_threshold = serialized(certify_hybrid_cascade(rows, 2.))
        altered = json.loads(proof)
        altered['scope'] = 'time-varying runtime-roundoff-safe'
        for bad in (high_threshold, serialized(altered), b'{"schema":"bad",' + proof[1:]):
            self.assertFalse(approve_artifact(raw, bad, p,
                                             expected_artifact_sha256=digest(raw)).artifact_release_allowed)
        missing = json.loads(proof)
        del missing['scope']
        self.assertFalse(approve_artifact(raw, serialized(missing), p,
                                         expected_artifact_sha256=digest(raw)).artifact_release_allowed)
        for policy in (replace(p, max_gain=2.), replace(p, byte_order='big'),
                       replace(p, precision='float32'), replace(p, policy_version=2),
                       replace(p, policy_id='other'), replace(p, section_order=('other',)),
                       replace(p, proof_schema='dexted-dsp/cascade/v1')):
            checked = verify_artifact_bundle(good.artifact.bundle_bytes, policy,
                                              expected_artifact_sha256=digest(raw))
            self.assertFalse(checked.artifact_release_allowed)
        weak_policy = replace(p, max_gain=2.)
        bundle = json.loads(good.artifact.bundle_bytes)
        bundle['policy_b64'] = base64.b64encode(weak_policy.to_bytes()).decode()
        self.assertFalse(verify_artifact_bundle(serialized(bundle), p,
                                               expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_byte_order_and_section_order_bind_actual_input(self):
        p, _, raw, proof, good = fixture(count=2)
        self.assertFalse(approve_artifact(raw, proof, replace(p, byte_order='big'),
                                         expected_artifact_sha256=digest(raw)).artifact_release_allowed)
        reordered = raw[40:] + raw[:40]
        self.assertFalse(approve_artifact(reordered, proof, p,
                                         expected_artifact_sha256=digest(reordered)).artifact_release_allowed)
        swapped_policy = replace(p, section_order=p.section_order[::-1])
        self.assertFalse(verify_artifact_bundle(good.artifact.bundle_bytes, swapped_policy,
                                               expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_artifact_proof_and_receipt_tampering_are_distinct_checks(self):
        p, _, raw, proof, good = fixture()
        changed = struct.pack('<5d', .25, -0., 0., 0., 0.)
        self.assertEqual(approve_artifact(changed, proof, p,
                                         expected_artifact_sha256=digest(raw)).status, 'binding_mismatch')
        self.assertFalse(approve_artifact(changed, proof, p,
                                         expected_artifact_sha256=digest(changed)).artifact_release_allowed)
        # This prose change preserves the mathematical claim but invalidates
        # the receipt's hash of the exact serialized proof bytes.
        report = json.loads(proof)
        report['reason'] = 'another valid description'
        changed_proof = serialized(report)
        self.assertTrue(approve_artifact(raw, changed_proof, p,
                                        expected_artifact_sha256=digest(raw)).artifact_release_allowed)
        bundle = json.loads(good.artifact.bundle_bytes)
        bundle['proof_b64'] = base64.b64encode(changed_proof).decode()
        self.assertEqual(verify_artifact_bundle(serialized(bundle), p,
                                               expected_artifact_sha256=digest(raw)).status, 'binding_mismatch')
        bundle = json.loads(good.artifact.bundle_bytes)
        bundle['receipt']['runtime_safety'] = 'safe'
        self.assertFalse(verify_artifact_bundle(serialized(bundle), p,
                                               expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_unknown_rejection_unstable_and_errors_never_release(self):
        p, _, raw, proof, _ = fixture()
        unknown = json.loads(proof)
        unknown['status'], unknown['certified'], unknown['proof'] = 'unknown', False, None
        self.assertFalse(approve_artifact(raw, serialized(unknown), p,
                                         expected_artifact_sha256=digest(raw)).artifact_release_allowed)
        tangency = tuple(Biquad.from_coefficients(values) for values in
                         ([-.625, 0., .625, -.625, -.25], [.125, .25, 1., .25, .125]))
        bounded_unknown = certify_hybrid_cascade(tangency, max_depth=0, max_nodes=1,
                                                 max_sturm_steps=0)
        self.assertEqual(bounded_unknown['status'], 'unknown')
        unknown_bytes = b''.join(struct.pack('<5d', *row.coefficients) for row in tangency)
        unknown_policy = replace(p, section_order=('one', 'two'), max_gain=1.)
        self.assertFalse(approve_artifact(unknown_bytes, serialized(bounded_unknown), unknown_policy,
                                         expected_artifact_sha256=digest(unknown_bytes)).artifact_release_allowed)
        for b0, a2 in ((1., 0.), (0., 1.)):
            bad = struct.pack('<5d', b0, -0., 0., 0., a2)
            rows = (Biquad.from_coefficients([b0, -0., 0., 0., a2]),)
            report = serialized(certify_hybrid_cascade(rows, p.max_gain))
            self.assertFalse(approve_artifact(bad, report, p,
                                             expected_artifact_sha256=digest(bad)).artifact_release_allowed)
        for error, expected in ((MemoryError(), 'resource_limited'),
                                (RuntimeError('injected verifier crash'), 'verification_error')):
            with patch('dexted_dsp.artifact.verify_serialized_certificate', side_effect=error):
                result = approve_artifact(raw, proof, p, expected_artifact_sha256=digest(raw))
                self.assertEqual(result.status, expected)
                self.assertIsNone(result.artifact)

    def test_bundle_schema_base64_duplicates_and_bounds(self):
        p, _, raw, _, good = fixture()
        original = good.artifact.bundle_bytes
        malformed = [b'{"schema":"other",' + original[1:], original + b' trailing',
                     b'{"x":' + b'[' * 20 + b']' * 20 + b'}', b' ' * (2_097_152 + 1)]
        for key, value in [('schema', 'dexted-dsp/artifact-bundle/v2'), ('artifact_b64', '*'),
                           ('proof_b64', 'A' * (1_500_000)), ('receipt', [])]:
            bundle = json.loads(original)
            bundle[key] = value
            malformed.append(serialized(bundle))
        for payload in malformed:
            self.assertFalse(verify_artifact_bundle(payload, p,
                                                   expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_fabricated_verified_value_cannot_bypass_bundle_revalidation(self):
        p, _, raw, _, good = fixture()
        changed = struct.pack('<5d', .25, -0., 0., 0., 0.)
        self.assertFalse(verify_artifact_bundle(good.artifact.bundle_bytes, p,
                                               expected_artifact_sha256=digest(changed)).artifact_release_allowed)
        forged_bundle = json.loads(good.artifact.bundle_bytes)
        forged_bundle['receipt']['proof_sha256'] = '0' * 64
        forged = replace(good.artifact, artifact_bytes=changed, artifact_sha256=digest(changed),
                         bundle_bytes=serialized(forged_bundle))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'forged.bundle'
            # A public dataclass instance is not an authorization token.
            for argument in (forged, forged.bundle_bytes):
                result = publish_artifact_bundle(path, argument, p,
                                                  expected_artifact_sha256=digest(raw))
                self.assertEqual(result.status, 'not_verified')
                self.assertFalse(path.exists())

    def test_file_snapshot_survives_source_replacement(self):
        p, _, raw, proof, _ = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'coefficients.bin'
            path.write_bytes(raw)
            from dexted_dsp.artifact import verify_serialized_certificate as real_verify
            def replace_source(*args, **kwargs):
                path.write_bytes(b'changed after snapshot')
                return real_verify(*args, **kwargs)
            with patch('dexted_dsp.artifact.verify_serialized_certificate', side_effect=replace_source):
                result = approve_artifact_file(path, proof, p, expected_artifact_sha256=digest(raw))
            self.assertTrue(result.artifact_release_allowed)
            self.assertEqual(result.artifact.artifact_bytes, raw)
            self.assertNotEqual(path.read_bytes(), raw)
            self.assertTrue(verify_artifact_bundle(result.artifact.bundle_bytes, p,
                                                    expected_artifact_sha256=digest(raw)).artifact_release_allowed)
            self.assertFalse(approve_artifact_file(path, proof, p,
                                                  expected_artifact_sha256=digest(raw)).artifact_release_allowed)


@unittest.skipUnless(_publication_supported(), 'supported POSIX atomic publication profile')
class ArtifactPublicationTests(unittest.TestCase):
    def test_publish_reverify_and_immutable_consumer_snapshot(self):
        p, _, raw, _, good = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'release.bundle'
            published = publish_artifact_bundle(path, good.artifact.bundle_bytes, p,
                                                 expected_artifact_sha256=digest(raw))
            self.assertTrue(published.published)
            self.assertFalse(published.deployment_allowed)
            with self.assertRaises(TypeError):
                bool(published)
            self.assertEqual(published.bundle_sha256, digest(path.read_bytes()))
            consumed = read_artifact_bundle(path, p, expected_artifact_sha256=digest(raw))
            self.assertTrue(consumed.artifact_release_allowed)
            path.unlink()
            path.write_bytes(b'replaced')
            self.assertEqual(consumed.artifact.artifact_bytes, raw)
            self.assertFalse(read_artifact_bundle(path, p,
                                                  expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_existing_file_symlink_and_concurrent_publishers_never_overwrite(self):
        p, _, raw, _, first = fixture()
        _, _, other_raw, _, second = fixture(value=.25)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            victim = root / 'victim'
            victim.write_bytes(b'preserve me')
            link = root / 'symlink'
            link.symlink_to(victim)
            for path in (victim, link):
                status = publish_artifact_bundle(path, first.artifact.bundle_bytes, p,
                                                  expected_artifact_sha256=digest(raw))
                self.assertEqual(status.status, 'conflict')
                self.assertEqual(victim.read_bytes(), b'preserve me')
            barrier = threading.Barrier(2)
            target = root / 'raced.bundle'
            def publish(item):
                payload, artifact = item
                barrier.wait()
                return publish_artifact_bundle(target, payload, p,
                                                 expected_artifact_sha256=digest(artifact))
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(publish, [(first.artifact.bundle_bytes, raw),
                                                  (second.artifact.bundle_bytes, other_raw)]))
            self.assertEqual(sorted(r.status for r in results), ['conflict', 'published'])
            winner = next(r for r in results if r.published)
            self.assertEqual(digest(target.read_bytes()), winner.bundle_sha256)
            self.assertTrue(read_artifact_bundle(target, p,
                                                  expected_artifact_sha256=winner.artifact_sha256).artifact_release_allowed)
            self.assertFalse(list(root.glob('*.tmp')))

    def test_failures_before_commit_leave_no_target_or_temporary(self):
        p, _, raw, _, good = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'release.bundle'
            for operation in ('write', 'fsync'):
                with patch('dexted_dsp.artifact.os.' + operation,
                           side_effect=OSError(errno.ENOSPC, 'injected full disk')):
                    result = publish_artifact_bundle(path, good.artifact.bundle_bytes, p,
                                                      expected_artifact_sha256=digest(raw))
                self.assertFalse(result.published)
                self.assertFalse(path.exists())
                self.assertEqual(list(Path(directory).iterdir()), [])
            with patch('dexted_dsp.artifact.os.write', side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    publish_artifact_bundle(path, good.artifact.bundle_bytes, p,
                                             expected_artifact_sha256=digest(raw))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_post_commit_error_is_uncertain_and_requires_reverification(self):
        p, _, raw, _, good = fixture()
        real_fsync = os.fsync
        calls = 0
        def fsync(fd):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError(errno.EIO, 'injected directory sync failure')
            return real_fsync(fd)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'release.bundle'
            with patch('dexted_dsp.artifact.os.fsync', side_effect=fsync):
                result = publish_artifact_bundle(path, good.artifact.bundle_bytes, p,
                                                  expected_artifact_sha256=digest(raw))
            self.assertEqual(result.status, 'publication_uncertain')
            self.assertFalse(result.published)
            self.assertTrue(read_artifact_bundle(path, p,
                                                  expected_artifact_sha256=digest(raw)).artifact_release_allowed)

    def test_invalid_bundle_unsupported_platform_and_symlink_parent(self):
        p, _, raw, _, good = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'release.bundle'
            invalid = publish_artifact_bundle(path, b'{}', p,
                                               expected_artifact_sha256=digest(raw))
            self.assertEqual(invalid.status, 'not_verified')
            self.assertFalse(path.exists())
            with patch('dexted_dsp.artifact._publication_supported', return_value=False):
                unsupported = publish_artifact_bundle(path, good.artifact.bundle_bytes, p,
                                                      expected_artifact_sha256=digest(raw))
            self.assertEqual(unsupported.status, 'unsupported')
            self.assertFalse(path.exists())
            actual = root / 'actual'
            actual.mkdir()
            linked = root / 'linked'
            linked.symlink_to(actual, target_is_directory=True)
            rejected = publish_artifact_bundle(linked / 'release.bundle', good.artifact.bundle_bytes, p,
                                                expected_artifact_sha256=digest(raw))
            self.assertFalse(rejected.published)
            self.assertEqual(list(actual.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
