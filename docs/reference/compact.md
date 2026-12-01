# Bounded compact transport for SOS certificates

`dexted_dsp.compact` adds an explicit zlib transport around existing
`dexted-dsp/cascade/v1` and `dexted-dsp/cascade/v2` JSON bytes. Mathematical
proofs, JSON schemas, the native C ABI and the original independent consumers
are unchanged. This is transport compression; it introduces no new
positivity algorithm or algebraic certificate.

## API

```text
encode_compact_certificate(json_payload: bytes, *, compression_level=6) -> bytes
decode_compact_certificate(compact_payload: bytes) -> bytes
verify_compact_certificate(compact_payload: bytes, expected_sections, max_gain,
                           *, precision: str) -> bool
```

The encoder accepts bounded, well-formed SOS certificate JSON and preserves
its exact bytes. Canonical JSON is recommended when stable raw-byte identity
is required. The codec does not rewrite whitespace or normalize proof fields.
Levels 0..9 are supported, with level 6 as the explicit default. Encoding a
rejection or UNKNOWN is allowed because transport and mathematical approval
are separate results.

The decoder validates the binary framing, lengths, one complete zlib stream
and the raw-byte digest, then returns the exact original bytes. It does not
validate JSON semantics or approve a filter. `verify_compact_certificate`
performs the bounded JSON parse and calls the original independent v1 or v2
consumer. Caller-owned sections, threshold and precision are mandatory.
Rejection, UNKNOWN, malformed input, unsupported schema, allocation failure
and verifier errors return False.

```python
import json
from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.compact import (
    encode_compact_certificate, decode_compact_certificate,
    verify_compact_certificate,
)

sections = (Biquad.from_coefficients([0.5, 0.0, 0.0, 0.0, 0.0]),)
gamma = 1.0
proof = certify_hybrid_cascade(sections, gamma, precision="float64")
raw = json.dumps(proof, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
wire = encode_compact_certificate(raw)
assert decode_compact_certificate(wire) == raw
assert verify_compact_certificate(wire, sections, gamma, precision="float64")
```

For legacy v1, the existing proof binds coefficient values but has no embedded
precision field. The compact helper additionally requires caller values to
round-trip as binary32 when that precision is requested. The v2 consumer also
checks its embedded precision identity. The transport header does not turn a
legacy proof into an artifact/policy approval. The separate
[artifact interface](artifact.md) binds actual coefficient bytes and caller
policy for that purpose.

## Binary framing, version 1

All integers use unsigned big-endian encoding. The fixed header is 52 bytes,
followed by exactly the declared number of compressed bytes.

| Offset | Bytes | Field | Required value or meaning |
|---:|---:|---|---|
| 0 | 8 | Magic | ASCII `DXTCERT` followed by one zero byte |
| 8 | 1 | Framing version | 1 |
| 9 | 1 | Codec ID | 1: zlib wrapper around DEFLATE, maximum 32 KiB window |
| 10 | 2 | Reserved flags | Zero |
| 12 | 4 | Raw JSON length | 1..4,194,304 bytes |
| 16 | 4 | Compressed length | Exact remaining packet length, within the packet cap |
| 20 | 32 | Raw SHA-256 | Digest of the exact uncompressed bytes |
| 52 | Variable | Compressed body | One complete zlib stream |

Public constants are `HEADER_BYTES=52`, `MAX_JSON_BYTES=4_194_304` and
`MAX_COMPACT_BYTES=4_259_840`. The compressed-packet cap includes the header;
the small allowance above the raw cap accommodates compression overhead.
Unknown versions/codecs/flags, inconsistent lengths, extra bytes and raw
digest mismatches are rejected. The raw digest detects byte changes; an
attacker can recompute it, so it supplies no authentication or mathematical
evidence.

The codec accepts the zlib wrapper only. Gzip, raw DEFLATE, preset dictionaries,
concatenated streams and trailing padding are not supported. Encoded bytes
can depend on the zlib version even when the recovered JSON bytes are equal;
record the runtime version when reproducing compression measurements.

## Bounded decompression and independent verification

The decoder checks input and declared lengths before constructing a
decompressor. It makes exactly one call with the output limit
`declared_raw_length + 1`. A result with the wrong length is rejected. It then
requires EOF and empty unused-data and unconsumed-tail fields. It never calls
an unbounded decompression function, continues an oversized stream, or flushes
pending unbounded output.

The [Python zlib documentation](https://docs.python.org/3.10/library/zlib.html)
distinguishes a nonzero `Decompress.decompress` maximum output length from an
initial buffer size, and exposes EOF and leftover input separately. The
implementation uses those controls to reject truncated and appended streams.
Its tests observe the actual output cap on a high-expansion input.

After transport validation, the usual bounded certificate parser still
rejects duplicate keys, excessive nesting, invalid numeric tokens, unknown
schemas and trailing JSON data. The independent consumer then reconstructs
the claim from caller coefficients and gamma. A forged PASS with a matching
compression checksum and raw SHA-256 still fails that mathematical check.

Encoder/decoder format errors raise `CompactCertificateError`, a `ValueError`
subclass. Allocation failures can propagate from those codec-only operations.
The approving verifier catches resource/runtime failures and returns False.
Transport byte caps do not constitute a hard wall-clock or resident-memory
guarantee for Python, zlib, JSON parsing or subsequent rational arithmetic.
Caller Python objects are treated as ordinary trusted values. Use independent
process supervision where hostile execution needs hard limits.

The module does not open sockets, choose remote peers, auto-detect compressed
network input, or replace existing JSON readers. Applications must opt into
these functions explicitly.

## Validation and measurement scope

The regression suite covers v1/v2 proofs, both declared precisions, supported
compression levels, exact byte preservation, external input/threshold/order
and precision mismatches, rejected and UNKNOWN reports, forged mathematical
claims with valid transport hashes, malformed headers, wrong sizes, corruption,
truncation, appended and concatenated streams, unsupported wrappers, a
decompression bomb, parser violations, maximum raw length and resource errors.

```sh
PYTHONPATH=src/python python -m unittest discover -s dev/tests -p test_compact.py -v
```

No size or speed reduction percentage follows from this implementation alone.
Small proofs can incur framing overhead. A meaningful comparison records all
frozen proof inputs, raw and compact wire bytes including the header, codec
level/runtime version, and separate first/warmup/untrimmed timed trials. The
JSON and compact paths must use the same independent consumer, retain
rejections and UNKNOWN as non-approvals, and state whether timing includes
serialization, encoding, decoding and parsing. Such transport timing is
distinct from producer or complete-engine performance.
