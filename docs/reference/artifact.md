# Coefficient artifact and caller-policy binding

`dexted_dsp.artifact` binds the exact coefficient bytes intended for release
to an explicit caller policy and an independently checked strict-gain proof.
The result contains immutable bytes that the caller can hand to its next
stage. It does not establish physical runtime safety, device compatibility,
roundoff bounds or authorization to deploy. Existing `CheckResult` values
continue to report `deployment_allowed=False`.

## Supported artifact and policy

The `dexted-dsp/sos-coefficients/v1` format is a headerless, dense, section-major
sequence of IEEE binary32 or binary64 numbers. Each row contains exactly
`[b0,b1,b2,a1,a2]`, with normalized `a0=1` implicit. The caller explicitly
declares little or big endian byte order and an ordered list of 1..32 unique
section IDs. There is no host-native byte order, padding, row sorting,
normalization, implicit quantization, complex coefficient support or arbitrary
device-format inference. The maximum coefficient artifact is 1,280 bytes.

`ArtifactPolicy` owns an immutable copy of the section IDs and stores:

| Field | Meaning |
|---|---|
| `policy_id`, `policy_version` | Caller-approved policy identity and positive integer revision |
| `precision` | Exactly `float32` or `float64` |
| `byte_order` | Exactly `little` or `big` |
| `section_order` | Declared row order; each ID is bounded ASCII and unique |
| `max_gain` | Positive finite binary64 threshold, serialized in canonical hexadecimal form |
| `proof_schema` | Exactly `dexted-dsp/cascade/v1` or `dexted-dsp/cascade/v2` |
| `model` | Exactly `fixed-real-lti-sos` |

The canonical policy also fixes strict comparison, coefficient order, implicit
`a0`, section count and artifact-format version. `ArtifactPolicy.to_bytes()`
returns canonical JSON; its SHA-256 defines the policy identity.
`ArtifactPolicy.from_bytes()` parses an externally approved policy with the
bounded duplicate-key-rejecting parser. Unknown fields or semantics fail.
Section IDs express the caller's order; their names cannot be inferred from
unlabelled floating-point bytes.

At every approval, bundle-read and publication boundary, the caller must also
supply the expected coefficient SHA-256 **from its own trusted workflow**.
The functions never derive an approving policy or expected artifact identity
from the submitted proof or bundle. A hash is an identity check, not a
signature or evidence that a particular person approved a policy.

## Example: approve the bytes that will be released

This example uses already represented binary64 values. A binary32 pipeline
must perform its deliberate quantization before creating the artifact.

```python
from hashlib import sha256
import json
import struct

from dexted_dsp.artifact import (
    ArtifactPolicy, approve_artifact, decode_coefficient_artifact,
)
from dexted_dsp.hybrid import certify_hybrid_cascade

policy = ArtifactPolicy(
    policy_id="monitor-eq",
    policy_version=1,
    precision="float64",
    byte_order="little",
    section_order=("output-gain",),
    max_gain=0.75,
)
coefficient_bytes = struct.pack("<5d", 0.5, 0.0, 0.0, 0.0, 0.0)
expected_sha256 = sha256(coefficient_bytes).hexdigest()
sections = decode_coefficient_artifact(coefficient_bytes, policy)
proof = certify_hybrid_cascade(sections, policy.max_gain, precision=policy.precision)
proof_bytes = json.dumps(proof, sort_keys=True, separators=(",", ":")).encode()

result = approve_artifact(
    coefficient_bytes, proof_bytes, policy,
    expected_artifact_sha256=expected_sha256,
)
assert result.artifact_release_allowed
assert not result.deployment_allowed
validated_bytes = result.artifact.artifact_bytes
assert validated_bytes == coefficient_bytes
```

`approve_artifact` requires immutable `bytes`, not mutable buffers or arbitrary
iterators. `decode_coefficient_artifact` reconstructs actual represented values
using the declared endian and width, rejects nonfinite values and requires an
exact byte round trip, including signed zero. The consumer rechecks the proof
against those reconstructed values and the external threshold. A certificate
with another schema, threshold or model-scope string is blocked. A larger
claimed gain threshold cannot weaken the caller's policy.

The proof must be at most 1 MiB, and its existing schema must verify a strict
PASS. An exact rejection, UNKNOWN, malformed proof or verifier error yields
no `VerifiedArtifact`. Integer/work budgets are supplied by the independent
consumers; this in-process API is not a hard wall-clock or RSS boundary.
Use independently supervised execution when hostile work requires those
guarantees. The current [worker interface](worker.md) is a separate API; this
module does not claim automatic worker integration.

The returned `VerifiedArtifact` contains only immutable coefficient, policy,
proof, receipt and bundle byte strings, plus their digests. Its receipt binds
the exact serialized proof bytes as well as the actual coefficient and
canonical policy bytes. The receipt's release scope is
`coefficient-artifact-only`, with runtime safety explicitly unassessed.
`ArtifactResult` and `PublicationResult` reject implicit Boolean conversion.

## File snapshots and TOCTOU

`approve_artifact_file(path, proof_bytes, policy, expected_artifact_sha256=...)`
opens one bounded regular-file snapshot and performs the same approval.
The returned coefficient bytes are the checked snapshot even if the source
path changes during or after verification. Reopening that path later would
create a different trust boundary. Pass the returned bytes onward instead.

`verify_artifact_bundle(bundle_bytes, expected_policy, expected_artifact_sha256=...)`
requires the external policy and artifact digest again. It checks the bounded
bundle schema, canonical base64 components, exact policy equality, receipt
hashes and the mathematics anew. It does not trust a previous success flag.
The outer JSON has a 2 MiB cap; policy bytes have an 8 KiB cap. Duplicate keys,
excessive nesting, unknown fields, altered receipts and trailing data fail.

`read_artifact_bundle(path, expected_policy, expected_artifact_sha256=...)`
reads one bounded regular-file snapshot, then performs that verification. A
consumer receives immutable coefficient bytes; a file path is never returned
as the approved object. Replacing the bundle after this read cannot change
the verified snapshot held by the caller.

## Atomic local publication

The CLI exposes the same byte/policy boundary. The coefficient digest must come
from the caller's workflow, and the policy file must be supplied independently:

```sh
dexted-dsp artifact-check coefficients.bin --proof proof.json --policy policy.json \
  --expected-sha256 COEFFICIENT_SHA256 --output approved-filter.bundle
dexted-dsp artifact-verify approved-filter.bundle --policy policy.json \
  --expected-sha256 COEFFICIENT_SHA256
```

Omitting `--output` checks without publishing. An existing output name is never
overwritten. Exit zero means the requested operation completed successfully;
only inspect `artifact_release_allowed` for mathematical coefficient release,
and `published` for a requested publication. `deployment_allowed` stays false.
These commands are synchronous; they do not silently inherit worker isolation.

```python
from dexted_dsp.artifact import publish_artifact_bundle, read_artifact_bundle

publication = publish_artifact_bundle(
    "approved-filter.bundle", result.artifact.bundle_bytes, policy,
    expected_artifact_sha256=expected_sha256,
)
assert publication.published

received = read_artifact_bundle(
    "approved-filter.bundle", policy,
    expected_artifact_sha256=expected_sha256,
)
assert received.artifact_release_allowed
next_stage_bytes = received.artifact.artifact_bytes
```

The supported publication profile requires POSIX directory descriptors,
non-following opens, hard-link creation and directory fsync. Unsupported
platform capabilities return `unsupported`; unsupported or failing filesystem
operations return a non-success status. No Windows atomicity claim is made.
The destination directory must already exist and be controlled by the caller
against hostile writers; the caller must also control resolution of its
ancestor path components. This is a local publication mechanism, not a
security sandbox against another process with the same filesystem authority.

The publisher first independently verifies the bundle. It opens and pins the
parent directory, rejects a symlink as that final directory component, creates
a private temporary regular file there, writes the complete canonical bundle,
sets owner-read-only mode and fsyncs the file. A hard link to the requested
destination name is the atomic commit point. Existing files, directories and
symlinks cannot be overwritten. Concurrent publishers for the same name
therefore have one winner; the others return `conflict`. The temporary name is
removed and the directory is fsynced before returning `published`.

Owner-read-only mode discourages accidental edits; it is not an immutability
guarantee against the owner or an administrator. An opened directory descriptor
pins that directory if it or an ancestor is later renamed: the commit applies
to the opened directory, while the original textual path may then resolve
elsewhere. Consumers still recheck the actual file snapshot and external pins
before using its bytes.

Failures before the commit point leave no destination entry from that attempt
and attempt to remove the private temporary file. If an error occurs after
the commit point, `publication_uncertain` reports that durability was not
acknowledged; a complete bundle may already exist. An interrupt can similarly
arrive after commit but before acknowledgement. Neither a pathname's existence
nor a publication status replaces consumer verification. There is no separate
success marker that could authorize an incomplete set of files.

## Evidence and remaining scope

The regression suite covers both widths, both byte orders and both supported
proof schemas, a 32-section artifact, signed-zero identity, incorrect lengths,
nonfinite coefficients, immutable snapshots, threshold/scope/schema changes,
policy revisions, reordered sections, tampered proof/receipt bytes, actual
producer UNKNOWN, independent verifier crashes, competing publishers, symlink
targets, disk-write failures, cancellation and post-commit fsync failure.

```sh
PYTHONPATH=src/python python -m unittest discover -s dev/tests -p test_artifact.py -v
```

These tests establish finite internal evidence. Device-specific layouts,
runtime processing, cryptographic authorization, a release provenance service,
automatic process isolation, Windows publication semantics and external
adoption remain outside this implementation.
