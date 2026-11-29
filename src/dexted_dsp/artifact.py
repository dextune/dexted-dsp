"""Bind exact SOS coefficient bytes to a caller policy and independent proof.

This module approves a bounded coefficient artifact for release. It does not
approve physical deployment or runtime DSP behavior. Callers must use returned
immutable coefficient bytes, not reopen a previously checked source path.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import struct

from .envelope import (parse_certificate_json, parse_json_object,
                       read_bounded_file, verify_serialized_certificate)
from .model import Biquad

__all__ = ['ArtifactPolicy', 'VerifiedArtifact', 'ArtifactResult',
           'PublicationResult', 'decode_coefficient_artifact', 'approve_artifact',
           'approve_artifact_file', 'verify_artifact_bundle',
           'read_artifact_bundle', 'publish_artifact_bundle']

POLICY_SCHEMA = 'dexted-dsp/artifact-policy/v1'
ARTIFACT_FORMAT = 'dexted-dsp/sos-coefficients/v1'
BINDING_SCHEMA = 'dexted-dsp/artifact-binding/v1'
BUNDLE_SCHEMA = 'dexted-dsp/artifact-bundle/v1'
MODEL = 'fixed-real-lti-sos'
SCOPE = 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'
MAX_ARTIFACT_BYTES = 32 * 5 * 8
MAX_POLICY_BYTES = 8192
MAX_ARTIFACT_PROOF_BYTES = 1_048_576
MAX_BUNDLE_BYTES = 2_097_152
_PROOF_SCHEMAS = ('dexted-dsp/cascade/v1', 'dexted-dsp/cascade/v2')
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,63}\Z')
_DIGEST = re.compile(r'[0-9a-f]{64}\Z')


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def _digest(value):
    return hashlib.sha256(value).hexdigest()


@dataclass(frozen=True, slots=True)
class ArtifactPolicy:
    """An explicit, caller-owned policy; never inferred from a proof or bundle.

    Section IDs name the exact order of rows in the binary artifact. They are
    caller declarations, not labels recoverable from raw floating-point bits.
    Coefficients are section-major [b0,b1,b2,a1,a2], with implicit a0=1.
    """
    policy_id: str
    policy_version: int
    precision: str
    byte_order: str
    section_order: tuple[str, ...]
    max_gain: float
    proof_schema: str = 'dexted-dsp/cascade/v2'
    model: str = MODEL

    def __post_init__(self):
        if type(self.policy_id) is not str or not _ID.fullmatch(self.policy_id):
            raise ValueError('policy_id must be a bounded ASCII identifier')
        if type(self.policy_version) is not int or not 1 <= self.policy_version <= 2**31 - 1:
            raise ValueError('policy_version must be an integer in [1,2147483647]')
        if type(self.precision) is not str or self.precision not in ('float32', 'float64'):
            raise ValueError('precision must be float32 or float64')
        if type(self.byte_order) is not str or self.byte_order not in ('little', 'big'):
            raise ValueError('byte_order must be little or big')
        if type(self.section_order) not in (list, tuple) or not 1 <= len(self.section_order) <= 32:
            raise ValueError('section_order must contain 1..32 distinct bounded ASCII IDs')
        order = tuple(self.section_order)
        if (not 1 <= len(order) <= 32
                or any(type(v) is not str or not _ID.fullmatch(v) for v in order)
                or len(set(order)) != len(order)):
            raise ValueError('section_order must contain 1..32 distinct bounded ASCII IDs')
        object.__setattr__(self, 'section_order', order)
        if type(self.max_gain) not in (float, int):
            raise ValueError('max_gain must be a finite positive binary64 threshold')
        try:
            gamma = float(self.max_gain)
        except OverflowError as exc:
            raise ValueError('max_gain exceeds binary64') from exc
        if not math.isfinite(gamma) or gamma <= 0:
            raise ValueError('max_gain must be a finite positive binary64 threshold')
        object.__setattr__(self, 'max_gain', gamma)
        if type(self.proof_schema) is not str or self.proof_schema not in _PROOF_SCHEMAS:
            raise ValueError('unsupported artifact proof schema')
        if type(self.model) is not str or self.model != MODEL:
            raise ValueError('unsupported artifact model')

    def to_bytes(self) -> bytes:
        return _canonical({
            'schema': POLICY_SCHEMA, 'policy_id': self.policy_id,
            'policy_version': self.policy_version, 'artifact_format': ARTIFACT_FORMAT,
            'precision': self.precision, 'byte_order': self.byte_order,
            'section_order': list(self.section_order), 'section_count': len(self.section_order),
            'coefficient_order': ['b0', 'b1', 'b2', 'a1', 'a2'], 'a0': 'implicit-one',
            'max_gain_hex': self.max_gain.hex(), 'strict': True,
            'proof_schema': self.proof_schema, 'model': self.model,
        })

    @property
    def sha256(self) -> str:
        return _digest(self.to_bytes())

    @classmethod
    def from_bytes(cls, payload: bytes):
        """Decode an externally approved policy, enforcing its exact v1 schema."""
        obj = parse_json_object(payload, max_bytes=MAX_POLICY_BYTES)
        fields = {'schema', 'policy_id', 'policy_version', 'artifact_format', 'precision',
                  'byte_order', 'section_order', 'section_count', 'coefficient_order',
                  'a0', 'max_gain_hex', 'strict', 'proof_schema', 'model'}
        if set(obj) != fields:
            raise ValueError('unsupported artifact policy fields')
        if (obj['schema'] != POLICY_SCHEMA or obj['artifact_format'] != ARTIFACT_FORMAT
                or obj['coefficient_order'] != ['b0', 'b1', 'b2', 'a1', 'a2']
                or obj['a0'] != 'implicit-one' or obj['strict'] is not True
                or type(obj['section_count']) is not int
                or type(obj['section_order']) is not list
                or obj['section_count'] != len(obj['section_order'])
                or type(obj['max_gain_hex']) is not str or len(obj['max_gain_hex']) > 32):
            raise ValueError('unsupported artifact policy semantics')
        gamma = float.fromhex(obj['max_gain_hex'])
        if gamma.hex() != obj['max_gain_hex']:
            raise ValueError('noncanonical threshold encoding')
        return cls(obj['policy_id'], obj['policy_version'], obj['precision'],
                   obj['byte_order'], obj['section_order'], gamma,
                   obj['proof_schema'], obj['model'])


@dataclass(frozen=True, slots=True)
class VerifiedArtifact:
    """Immutable verified bytes; hashes are identities, not digital signatures."""
    artifact_bytes: bytes
    policy_bytes: bytes
    proof_bytes: bytes
    receipt_bytes: bytes
    bundle_bytes: bytes
    artifact_sha256: str
    policy_sha256: str
    proof_sha256: str


@dataclass(frozen=True, slots=True)
class ArtifactResult:
    status: str
    reason: str
    artifact: VerifiedArtifact | None = None

    @property
    def artifact_release_allowed(self) -> bool:
        return self.status == 'verified' and self.artifact is not None

    @property
    def deployment_allowed(self) -> bool:
        return False

    def __bool__(self):
        raise TypeError('ArtifactResult requires an explicit artifact_release_allowed check')


@dataclass(frozen=True, slots=True)
class PublicationResult:
    status: str
    reason: str
    bundle_sha256: str = ''
    artifact_sha256: str = ''

    @property
    def published(self) -> bool:
        return self.status == 'published'

    @property
    def deployment_allowed(self) -> bool:
        return False

    def __bool__(self):
        raise TypeError('PublicationResult requires an explicit published check')


def _caller_inputs(policy, expected_artifact_sha256):
    if type(policy) is not ArtifactPolicy:
        raise ValueError('a caller-owned ArtifactPolicy is required')
    if type(expected_artifact_sha256) is not str or not _DIGEST.fullmatch(expected_artifact_sha256):
        raise ValueError('an external lowercase artifact SHA-256 is required')


def decode_coefficient_artifact(artifact_bytes: bytes, policy: ArtifactPolicy) -> tuple[Biquad, ...]:
    """Decode only the declared dense IEEE layout, preserving signed-zero bits."""
    if type(policy) is not ArtifactPolicy:
        raise ValueError('a caller-owned ArtifactPolicy is required')
    if type(artifact_bytes) is not bytes:
        raise TypeError('coefficient artifact must be immutable bytes')
    codec = struct.Struct(('<' if policy.byte_order == 'little' else '>') +
                          ('5f' if policy.precision == 'float32' else '5d'))
    if len(artifact_bytes) != codec.size * len(policy.section_order):
        raise ValueError('coefficient byte count does not match caller policy')
    rows = []
    for offset in range(0, len(artifact_bytes), codec.size):
        row_bytes = artifact_bytes[offset:offset + codec.size]
        section = Biquad.from_coefficients(codec.unpack(row_bytes))
        if codec.pack(*section.coefficients) != row_bytes:
            raise ValueError('coefficient artifact does not round-trip exactly')
        rows.append(section)
    return tuple(rows)


def _b64(payload):
    return base64.b64encode(payload).decode('ascii')


def _unb64(encoded, limit):
    if type(encoded) is not str or len(encoded) > 4 * ((limit + 2) // 3):
        raise ValueError('encoded artifact component exceeds byte cap')
    result = base64.b64decode(encoded, validate=True)
    if len(result) > limit or _b64(result) != encoded:
        raise ValueError('noncanonical or oversized base64 component')
    return result


def approve_artifact(artifact_bytes: bytes, proof_bytes: bytes, policy: ArtifactPolicy,
                     *, expected_artifact_sha256: str) -> ArtifactResult:
    """Independently verify actual bytes against external policy and identity.

    This bounded in-process consumer has no hard wall-clock/RSS guarantee.
    UNKNOWN, rejection, unsupported proof schemas and verifier errors block
    artifact release. Physical runtime safety remains outside its scope.
    """
    try:
        _caller_inputs(policy, expected_artifact_sha256)
    except ValueError:
        return ArtifactResult('invalid_policy', 'caller policy or artifact identity is invalid')
    if type(artifact_bytes) is not bytes or len(artifact_bytes) > MAX_ARTIFACT_BYTES:
        return ArtifactResult('invalid_artifact', 'bounded immutable coefficient bytes required')
    if _digest(artifact_bytes) != expected_artifact_sha256:
        return ArtifactResult('binding_mismatch', 'actual artifact differs from caller SHA-256')
    if type(proof_bytes) is not bytes or len(proof_bytes) > MAX_ARTIFACT_PROOF_BYTES:
        return ArtifactResult('invalid_proof', 'bounded immutable proof bytes required')
    try:
        rows = decode_coefficient_artifact(artifact_bytes, policy)
    except MemoryError:
        return ArtifactResult('resource_limited', 'coefficient decoding allocation failed')
    except (TypeError, ValueError, OverflowError, struct.error):
        return ArtifactResult('invalid_artifact', 'coefficient layout or finite-value validation failed')
    try:
        report = parse_certificate_json(proof_bytes, max_bytes=MAX_ARTIFACT_PROOF_BYTES)
        if (report['schema'] != policy.proof_schema or report.get('scope') != SCOPE
                or report.get('max_gain_hex') != policy.max_gain.hex()):
            return ArtifactResult('binding_mismatch', 'proof schema, scope or threshold differs from policy')
        if not verify_serialized_certificate(proof_bytes, rows, policy.max_gain,
                                             precision=policy.precision):
            return ArtifactResult('proof_not_verified', 'independent consumer did not verify a strict PASS')
        policy_bytes = policy.to_bytes()
        artifact_hash, policy_hash, proof_hash = (_digest(artifact_bytes), _digest(policy_bytes),
                                                 _digest(proof_bytes))
        receipt = {
            'schema': BINDING_SCHEMA, 'verifier_profile': 'dexted-dsp/artifact-verifier/v1',
            'artifact_format': ARTIFACT_FORMAT, 'artifact_sha256': artifact_hash,
            'artifact_bytes': len(artifact_bytes), 'policy_sha256': policy_hash,
            'proof_sha256': proof_hash, 'release_scope': 'coefficient-artifact-only',
            'runtime_safety': 'not-assessed',
        }
        receipt_bytes = _canonical(receipt)
        bundle_bytes = _canonical({'schema': BUNDLE_SCHEMA, 'artifact_b64': _b64(artifact_bytes),
                                   'policy_b64': _b64(policy_bytes), 'proof_b64': _b64(proof_bytes),
                                   'receipt': receipt})
        if len(bundle_bytes) > MAX_BUNDLE_BYTES:
            return ArtifactResult('resource_limited', 'bound bundle exceeds byte cap')
        artifact = VerifiedArtifact(artifact_bytes, policy_bytes, proof_bytes, receipt_bytes,
                                    bundle_bytes, artifact_hash, policy_hash, proof_hash)
        return ArtifactResult('verified', 'artifact bytes, caller policy and strict proof verified', artifact)
    except MemoryError:
        return ArtifactResult('resource_limited', 'artifact verification allocation failed')
    except (TypeError, ValueError, KeyError, OverflowError, ArithmeticError, RecursionError):
        return ArtifactResult('invalid_proof', 'malformed proof or verification budget exhausted')
    except Exception:
        return ArtifactResult('verification_error', 'independent artifact verification failed')


def approve_artifact_file(path, proof_bytes, policy, *, expected_artifact_sha256):
    """Read one bounded regular-file snapshot; release only the verified bytes."""
    try:
        snapshot = read_bounded_file(path, max_bytes=MAX_ARTIFACT_BYTES)
    except MemoryError:
        return ArtifactResult('resource_limited', 'coefficient snapshot allocation failed')
    except (OSError, TypeError, ValueError):
        return ArtifactResult('io_error', 'could not capture bounded coefficient artifact')
    return approve_artifact(snapshot, proof_bytes, policy,
                            expected_artifact_sha256=expected_artifact_sha256)


def verify_artifact_bundle(bundle_bytes: bytes, expected_policy: ArtifactPolicy,
                           *, expected_artifact_sha256: str) -> ArtifactResult:
    """Recheck a bundle against external policy and artifact pins, never its own."""
    try:
        _caller_inputs(expected_policy, expected_artifact_sha256)
    except ValueError:
        return ArtifactResult('invalid_policy', 'caller policy or artifact identity is invalid')
    try:
        bundle = parse_json_object(bundle_bytes, max_bytes=MAX_BUNDLE_BYTES)
        if (set(bundle) != {'schema', 'artifact_b64', 'policy_b64', 'proof_b64', 'receipt'}
                or bundle['schema'] != BUNDLE_SCHEMA):
            return ArtifactResult('unsupported', 'unsupported artifact bundle schema')
        artifact = _unb64(bundle['artifact_b64'], MAX_ARTIFACT_BYTES)
        policy = _unb64(bundle['policy_b64'], MAX_POLICY_BYTES)
        proof = _unb64(bundle['proof_b64'], MAX_ARTIFACT_PROOF_BYTES)
        if policy != expected_policy.to_bytes():
            return ArtifactResult('binding_mismatch', 'bundle policy differs from external caller policy')
        result = approve_artifact(artifact, proof, expected_policy,
                                   expected_artifact_sha256=expected_artifact_sha256)
        if not result.artifact_release_allowed:
            return result
        if type(bundle['receipt']) is not dict or _canonical(bundle['receipt']) != result.artifact.receipt_bytes:
            return ArtifactResult('binding_mismatch', 'artifact, policy or proof receipt differs from checked bytes')
        return result
    except MemoryError:
        return ArtifactResult('resource_limited', 'bundle verification allocation failed')
    except (OSError, TypeError, ValueError, KeyError, OverflowError, ArithmeticError,
            RecursionError, binascii.Error):
        return ArtifactResult('invalid_bundle', 'invalid bounded artifact bundle or caller policy')


def read_artifact_bundle(path, expected_policy, *, expected_artifact_sha256):
    """Consume one file snapshot and return immutable reverified coefficient bytes."""
    try:
        snapshot = read_bounded_file(path, max_bytes=MAX_BUNDLE_BYTES)
    except MemoryError:
        return ArtifactResult('resource_limited', 'bundle snapshot allocation failed')
    except (OSError, TypeError, ValueError):
        return ArtifactResult('io_error', 'could not capture bounded artifact bundle')
    return verify_artifact_bundle(snapshot, expected_policy,
                                  expected_artifact_sha256=expected_artifact_sha256)


def _publication_supported():
    return (os.name == 'posix' and hasattr(os, 'O_DIRECTORY') and hasattr(os, 'O_NOFOLLOW')
            and os.open in os.supports_dir_fd and os.link in os.supports_dir_fd
            and os.unlink in os.supports_dir_fd and os.link in os.supports_follow_symlinks)


def publish_artifact_bundle(path, bundle_bytes, expected_policy, *, expected_artifact_sha256):
    """Verify, then publish one complete bundle without replacing any target.

    The POSIX profile pins an opened parent directory, fsyncs a private regular
    file, and commits it with atomic non-overwriting hard-link creation. The
    caller must control the destination directory against hostile writers.
    Readers must independently reverify and use their returned byte snapshot.
    A failure after the commit point is publication_uncertain, never success.
    """
    checked = verify_artifact_bundle(bundle_bytes, expected_policy,
                                     expected_artifact_sha256=expected_artifact_sha256)
    if not checked.artifact_release_allowed:
        return PublicationResult('not_verified', checked.reason)
    if not _publication_supported():
        return PublicationResult('unsupported', 'atomic publication profile requires supported POSIX operations')
    payload = checked.artifact.bundle_bytes
    bundle_hash, artifact_hash = _digest(payload), checked.artifact.artifact_sha256
    directory_fd = file_fd = None
    temporary = None
    committed = False
    try:
        target = Path(path)
        if not target.name or target.name in ('.', '..'):
            raise ValueError('a destination file name is required')
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0)
        directory_fd = os.open(target.parent, flags)
        # Reject filesystems without directory fsync before creating a commit.
        os.fsync(directory_fd)
        for _ in range(8):
            name = '.dexted-release-' + secrets.token_hex(16) + '.tmp'
            try:
                file_fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                                  | getattr(os, 'O_CLOEXEC', 0), 0o600, dir_fd=directory_fd)
                temporary = name
                break
            except FileExistsError:
                continue
        if file_fd is None:
            raise FileExistsError('could not allocate private publication file')
        position = 0
        while position < len(payload):
            count = os.write(file_fd, payload[position:])
            if count <= 0:
                raise OSError(errno.EIO, 'publication write made no progress')
            position += count
        os.fchmod(file_fd, 0o400)
        os.fsync(file_fd)
        descriptor, file_fd = file_fd, None
        os.close(descriptor)
        # No check-then-rename race: an existing file, directory or symlink wins.
        os.link(temporary, target.name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
                follow_symlinks=False)
        committed = True
        os.unlink(temporary, dir_fd=directory_fd)
        temporary = None
        os.fsync(directory_fd)
        return PublicationResult('published', 'complete verified bundle atomically published',
                                 bundle_hash, artifact_hash)
    except FileExistsError:
        return PublicationResult('publication_uncertain' if committed else 'conflict',
                                 'destination conflict or unacknowledged committed publication',
                                 bundle_hash, artifact_hash)
    except (OSError, TypeError, ValueError):
        status = 'publication_uncertain' if committed else 'io_error'
        return PublicationResult(status, 'publication did not complete with a durability acknowledgement',
                                 bundle_hash, artifact_hash)
    finally:
        if file_fd is not None:
            try:
                os.close(file_fd)
            except OSError:
                pass
        if temporary is not None and directory_fd is not None:
            try:
                os.unlink(temporary, dir_fd=directory_fd)
            except OSError:
                pass
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                pass
